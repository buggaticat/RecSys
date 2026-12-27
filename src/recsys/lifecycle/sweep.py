"""Train many ranking configurations side by side and compare them on the last training days."""

import json
import os
import tomllib
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import asdict, fields
from itertools import product
from multiprocessing import get_context
from pathlib import Path
from typing import TYPE_CHECKING

from recsys.artifacts import source_fingerprints
from recsys.ranking.benchmark import RankingConfig, RankingData, load_ranking_data, train_ranker

if TYPE_CHECKING:  # Worker processes load this module and do not need MLflow, which is slow to import.
    from recsys.lifecycle.registry import Registry

_THREAD_LIMITS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
_data: RankingData | None = None  # Set once in each worker process.


def read_variants(path: Path) -> tuple[int, dict[str, RankingConfig]]:
    """Return the number of tuning days and every combination in an experiment file."""
    spec = tomllib.loads(path.read_text(encoding="utf-8"))
    if unknown := spec.keys() - {"tuning_days", "fixed", "grid"}:
        raise ValueError(f"{path.name}: unknown sections {sorted(unknown)}.")
    fixed, grid = spec.get("fixed", {}), spec.get("grid", {})
    known = {field.name for field in fields(RankingConfig)}
    if unknown := (fixed.keys() | grid.keys()) - known:
        raise ValueError(f"{path.name}: unknown settings {sorted(unknown)}. Choose from {sorted(known)}.")
    if fixed.keys() & grid.keys() or not grid or not all(isinstance(v, list) and v for v in grid.values()):
        raise ValueError(f"{path.name}: give each [grid] setting a list of values, and do not repeat it in [fixed].")
    if spec.get("tuning_days", 3) < 1:
        raise ValueError(f"{path.name}: compare settings on at least one training day, not on validation.")
    variants = {}
    for values in product(*grid.values()):
        chosen = dict(zip(grid, values, strict=True))
        variants["_".join(f"{name}-{value}" for name, value in chosen.items())] = RankingConfig(**fixed, **chosen)
    return spec.get("tuning_days", 3), variants


def run_sweep(spec: Path, splits_dir: Path, catalog_path: Path, output_dir: Path, registry: "Registry",
              parallel: int = 3, say: Callable[[str], None] = lambda message: None) -> dict:
    """Train every variant that has no finished run yet, then rank settings by their mean over seeds."""
    if parallel < 1:
        raise ValueError("Run at least one variant at a time.")
    tuning_days, variants = read_variants(spec)
    data = load_ranking_data(splits_dir, catalog_path, tuning_days)
    waiting = {name: config for name, config in variants.items()
               if not _finished(output_dir / name, data, config)}
    say(f"{len(variants)} variants, {len(variants) - len(waiting)} already finished, {parallel} at a time")
    failures = {}
    if waiting:
        with _one_thread_each(), ProcessPoolExecutor(
            min(parallel, len(waiting)), get_context("spawn"), _set_data, (data,)
        ) as pool:
            jobs = {pool.submit(_train, output_dir / name, config): name for name, config in waiting.items()}
            for job in as_completed(jobs):
                name = jobs[job]
                if error := job.exception():
                    failures[name] = f"{type(error).__name__}: {error}"
                say(f"{'Failed' if error else 'Finished'} {name}")

    scores: dict[str, list[tuple[int, float]]] = {}
    for name, config in variants.items():
        if name not in failures:
            registry.log_run(output_dir / name, f"ranking-sweep-{spec.stem}")
            report = json.loads((output_dir / name / "metrics.json").read_text(encoding="utf-8"))
            settings = {key: value for key, value in asdict(config).items() if key != "seed"}
            scores.setdefault(json.dumps(settings), []).append(
                (config.seed, report["validation"]["factorization_machine"]["primary"]))
    ranking = [{"settings": json.loads(settings), "seeds": [seed for seed, _ in runs],
                "mean_primary": sum(score for _, score in runs) / len(runs),
                "lowest": min(score for _, score in runs), "highest": max(score for _, score in runs)}
               for settings, runs in scores.items()]
    ranking.sort(key=lambda row: row["mean_primary"], reverse=True)
    return {"scored_on": data.evaluation_split, "rows": len(data.evaluation), "failures": failures, "ranking": ranking}


def _finished(run_dir: Path, data: RankingData, config: RankingConfig) -> bool:
    if not run_dir.exists():
        return False
    report = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    wanted = {"inputs": data.inputs.record, "evaluation_split": data.evaluation_split, "config": asdict(config),
              "implementation_sha256": source_fingerprints("data", "evaluation", "models", "ranking")}
    if changed := [name for name, value in wanted.items() if report[name] != value]:
        raise ValueError(f"{run_dir} came from different {', '.join(changed)}. Use a new output directory.")
    return True


@contextmanager
def _one_thread_each() -> Iterator[None]:
    """Give each worker one math thread, so that parallel variants do not fight over the processor."""
    before = {name: os.environ.get(name) for name in _THREAD_LIMITS}
    os.environ.update(dict.fromkeys(_THREAD_LIMITS, "1"))
    try:
        yield
    finally:
        for name, value in before.items():
            if value is None:
                del os.environ[name]
            else:
                os.environ[name] = value


def _set_data(data: RankingData) -> None:
    global _data
    _data = data


def _train(output_dir: Path, config: RankingConfig) -> None:
    train_ranker(_data, output_dir, config)
