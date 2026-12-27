"""Keep runs and numbered model versions in a local MLflow store.

Run folders stay the source of truth. The store adds one searchable table of runs, a private
copy of each registered version, and the `champion` label that says which version is current.
"""

import hashlib
import json
import logging
import os
import time
from pathlib import Path

# MLflow reads these when it is imported.
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
os.environ.setdefault("MLFLOW_SQLALCHEMYSTORE_POOLCLASS", "NullPool")  # Do not hold the file open.

from mlflow import MlflowClient
from mlflow.entities import Metric, Param, RunTag
from mlflow.exceptions import MlflowException

from recsys.artifacts import fingerprint

RANKER = "long-view-ranker"
CHAMPION, PREVIOUS = "champion", "previous"
_RUN_KEY = "recsys.metrics_sha256"
_FOLDER = "run"


class Registry:
    def __init__(self, store: Path, model: str = RANKER) -> None:
        store.mkdir(parents=True, exist_ok=True)
        for name in ("alembic", "mlflow"):
            logging.getLogger(name).setLevel(logging.WARNING)
        self._files, self._model = (store / "files").resolve(), model
        self._client = MlflowClient(tracking_uri=f"sqlite:///{(store / 'mlflow.db').resolve().as_posix()}")

    def log_run(self, run_dir: Path, experiment: str) -> str:
        """Add a ranking run to the table, or return its existing entry."""
        key = fingerprint(run_dir / "metrics.json")
        experiment_id = self._experiment(experiment)
        existing = self._client.search_runs(
            [experiment_id], f"tags.`{_RUN_KEY}` = '{key}' and attributes.status = 'FINISHED'", max_results=1)
        if existing:
            return existing[0].info.run_id
        report = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
        now = int(time.time() * 1000)
        metrics = [Metric(_metric_name(name), report["validation"]["factorization_machine"][name], now, 0)
                   for name in ("GAUC", "nDCG@5", "primary")]
        metrics += [Metric(f"epoch_{_metric_name(name)}", epoch[name], now, epoch["epoch"])
                    for epoch in report["epoch_history"] for name in ("train_log_loss", "primary")]
        metrics.append(Metric("training_seconds", report["elapsed_seconds"], now, 0))
        revision = report.get("source_revision") or {}
        tags = {
            _RUN_KEY: key, "training_key": training_key(report), "evaluation_split": report["evaluation_split"],
            "git_commit": revision.get("commit", "unknown"),
            "uncommitted_changes": revision.get("uncommitted_changes", "unknown"),
            "training_data_sha256": report["inputs"]["standard_train"]["sha256"],
        }
        run_id = self._client.create_run(experiment_id, run_name=run_dir.name).info.run_id
        try:
            self._client.log_batch(run_id, metrics, [Param(k, str(v)) for k, v in report["config"].items()],
                                   [RunTag(k, str(v)) for k, v in tags.items()])
        except Exception:
            self._client.set_terminated(run_id, "FAILED")
            raise
        self._client.set_terminated(run_id)
        return run_id

    def register(self, run_dir: Path) -> int:
        """Copy a run into the store as the next model version. The same run keeps its version."""
        run_id = self.log_run(run_dir, "ranking")
        for version in self._versions():
            if version.run_id == run_id:
                return int(version.version)
        self._client.log_artifacts(run_id, str(run_dir), _FOLDER)
        if not self._client.search_registered_models(f"name = '{self._model}'"):
            self._client.create_registered_model(self._model)
        source = f"{self._client.get_run(run_id).info.artifact_uri}/{_FOLDER}"
        return int(self._client.create_model_version(self._model, source, run_id).version)

    def find(self, key: str) -> int | None:
        """Return the newest version trained from the same data, settings, and code."""
        for version in self._versions():
            if self._client.get_run(version.run_id).data.tags.get("training_key") == key:
                return int(version.version)
        return None

    def folder(self, version: int) -> Path:
        """Return the stored copy of a version's run folder."""
        try:
            run_id = self._client.get_model_version(self._model, str(version)).run_id
        except MlflowException as exc:
            raise ValueError(f"There is no version {version}. The models command lists them.") from exc
        return Path(self._client.download_artifacts(run_id, _FOLDER))

    def label(self, name: str) -> int | None:
        """Return the version that a label points to."""
        try:
            return int(self._client.get_model_version_by_alias(self._model, name).version)
        except MlflowException as exc:
            if exc.error_code in ("RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"):
                return None
            raise

    def record_gate(self, version: int, passed: bool, compared_with: str) -> None:
        for key, value in (("checks", "passed" if passed else "failed"), ("compared_with", compared_with)):
            self._client.set_model_version_tag(self._model, str(version), key, value)

    def promote(self, version: int) -> None:
        """Make a version the champion and remember the one it replaced."""
        current = self.label(CHAMPION)
        if current == version:
            return
        if current is not None:
            self._client.set_registered_model_alias(self._model, PREVIOUS, str(current))
        self._client.set_registered_model_alias(self._model, CHAMPION, str(version))

    def rollback(self) -> tuple[int, int]:
        """Return the champion label to the previous version. Report the old and the restored version."""
        current, previous = self.label(CHAMPION), self.label(PREVIOUS)
        if current is None or previous is None or current == previous:
            raise ValueError("There is no previous version to roll back to.")
        self._client.set_registered_model_alias(self._model, CHAMPION, str(previous))
        self._client.delete_registered_model_alias(self._model, PREVIOUS)
        self._client.set_model_version_tag(self._model, str(current), "checks", "rolled back")
        return current, previous

    def describe(self) -> list[dict]:
        """List versions, newest first."""
        labels = {self.label(name): name for name in (PREVIOUS, CHAMPION)}
        found = []
        for version in self._versions():
            run = self._client.get_run(version.run_id)
            found.append({
                "version": int(version.version), "label": labels.get(int(version.version)),
                "checks": version.tags.get("checks", "not run"), "compared_with": version.tags.get("compared_with"),
                **{name: round(run.data.metrics[name], 4) for name in ("GAUC", "nDCG_at_5", "primary")},
                "settings": run.data.params, "git_commit": run.data.tags["git_commit"][:12], "run": run.info.run_name,
            })
        return found

    def _versions(self) -> list:
        found = self._client.search_model_versions(f"name = '{self._model}'", max_results=1000)
        return sorted(found, key=lambda version: int(version.version), reverse=True)

    def _experiment(self, name: str) -> str:
        experiment = self._client.get_experiment_by_name(name)
        if experiment:
            return experiment.experiment_id
        return self._client.create_experiment(name, artifact_location=(self._files / name).as_uri())


def training_key(report: dict) -> str:
    """Identify everything that decides the trained weights: data, settings, and code."""
    parts = {name: report[name] for name in ("inputs", "config", "implementation_sha256")}
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def _metric_name(name: str) -> str:
    return name.replace("@", "_at_")  # MLflow does not allow @ in metric names.
