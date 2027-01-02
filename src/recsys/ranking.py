"""Train the TechJam-style factorization-machine reference on prepared Pure logs."""

import csv
import hashlib
import json
import math
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from recsys.data import REQUIRED, ROW_ID, WINDOWS, parse_impression
from recsys.factorization_machine import FactorizationMachine
from recsys.ranking_metrics import paired_intervals, summarize, user_contributions

FIELDS = ("user_id", "video_id", "author_id", "tab", "duration_bucket")
TRAIN = "standard_train"
VALIDATION = "standard_validation"
ROW_DTYPE = np.dtype([
    ("user_id", "i8"), ("video_id", "i8"), ("author_id", "i8"),
    ("tab", "i8"), ("duration_ms", "f8"), ("long_view", "u1"),
])


@dataclass(frozen=True)
class RankingConfig:
    factors: int = 16
    learning_rate: float = 0.001
    epochs: int = 40
    batch_size: int = 8192
    patience: int = 4
    l2: float = 1e-6
    seed: int = 0


def _authors(path: Path) -> dict[int, int]:
    authors = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        _check_header(reader, {"video_id", "author_id"}, path)
        for row in reader:
            _check_row(row, path, reader.line_num)
            try:
                video_id = int(row["video_id"])
                author = int(row["author_id"]) if row["author_id"].strip() else -1
            except ValueError as exc:
                raise ValueError(f"{path.name}:{reader.line_num}: invalid catalog ID.") from exc
            if video_id < 0 or author < -1 or video_id in authors:
                raise ValueError(f"{path.name}:{reader.line_num}: invalid or duplicate catalog ID.")
            authors[video_id] = author
    if not authors:
        raise ValueError(f"{path.name}: empty video catalog.")
    return authors


def _check_header(reader: csv.DictReader, required: set[str], path: Path) -> None:
    header = reader.fieldnames or []
    if required - set(header) or len(set(header)) != len(header):
        raise ValueError(f"{path.name}: missing or duplicate columns. Required: {sorted(required)}.")


def _check_row(row: dict, path: Path, line: int) -> None:
    if None in row or None in row.values():
        raise ValueError(f"{path.name}:{line}: row does not match its CSV header.")


def _read_rows(path: Path, split: str, authors: dict[int, int]) -> tuple[np.ndarray, dict[str, None]]:
    ids: dict[str, None] = {}

    def records():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            _check_header(reader, REQUIRED | {ROW_ID, "tab", "duration_ms"}, path)
            for row in reader:
                line = reader.line_num
                _check_row(row, path, line)
                impression_id = row[ROW_ID]
                if not impression_id.strip() or impression_id in ids:
                    raise ValueError(f"{path.name}:{line}: missing or duplicate impression ID.")
                ids[impression_id] = None
                event = parse_impression(row, f"{path.name}:{line}", *WINDOWS[split])
                try:
                    tab, duration = int(row["tab"]), float(row["duration_ms"])
                except ValueError as exc:
                    raise ValueError(f"{path.name}:{line}: invalid tab or duration.") from exc
                if tab < 0 or not math.isfinite(duration) or duration < 0:
                    raise ValueError(f"{path.name}:{line}: invalid tab or duration.")
                yield (event.user_id, event.video_id, authors.get(event.video_id, -1),
                       tab, duration, event.long_view)

    rows = np.fromiter(records(), dtype=ROW_DTYPE)
    if not len(rows):
        raise ValueError(f"{path.name}: no impressions.")
    return rows, ids


@dataclass(frozen=True)
class FeatureEncoder:
    duration_edges: np.ndarray
    categories: tuple[np.ndarray, ...]
    codes: tuple[np.ndarray, ...]

    @classmethod
    def fit(cls, rows: np.ndarray) -> "FeatureEncoder":
        edges = np.quantile(rows["duration_ms"], np.linspace(0, 1, 11)[1:-1])
        categories, codes = [], []
        offset = 0
        for values in cls._values(rows, edges):
            keys, first = np.unique(values, return_index=True)
            # Keep the reference's first-seen IDs while using sorted keys for lookup.
            ids = np.empty(len(keys), dtype=np.int32)
            ids[np.argsort(first)] = np.arange(offset, offset + len(keys))
            categories.append(keys)
            codes.append(ids)
            offset += len(keys) + 1
        return cls(edges, tuple(categories), tuple(codes))

    @staticmethod
    def _values(rows: np.ndarray, edges: np.ndarray) -> tuple[np.ndarray, ...]:
        return (*(rows[field] for field in FIELDS[:-1]), np.searchsorted(edges, rows["duration_ms"]))

    @property
    def size(self) -> int:
        return sum(len(keys) + 1 for keys in self.categories)

    def transform(self, rows: np.ndarray) -> tuple[np.ndarray, dict[str, int]]:
        encoded = np.empty((len(rows), len(FIELDS)), dtype=np.int32)
        unknown = {}
        offset = 0
        for column, (field, values, keys, ids) in enumerate(zip(
            FIELDS, self._values(rows, self.duration_edges), self.categories, self.codes, strict=True
        )):
            indices = np.searchsorted(keys, values).clip(max=len(keys) - 1)
            known = keys[indices] == values
            encoded[:, column] = np.where(known, ids[indices], offset + len(keys))
            unknown[field] = int((~known).sum())
            offset += len(keys) + 1
        return encoded, unknown


def _popularity(train: np.ndarray, validation: np.ndarray) -> np.ndarray:
    positives = Counter(train["video_id"][train["long_view"] == 1])
    impressions = Counter(train["video_id"])
    mean = float(train["long_view"].mean())
    prior = 20.0
    return np.fromiter(
        ((positives[video] + prior * mean) / (impressions[video] + prior)
         for video in validation["video_id"]), dtype=np.float64, count=len(validation)
    )


def _fit(train_x: np.ndarray, train_y: np.ndarray, val_x: np.ndarray, val: np.ndarray,
         config: RankingConfig, size: int) -> tuple[FactorizationMachine, list[dict], int]:
    fm = FactorizationMachine(size, config.factors, config.learning_rate, config.seed)
    rng = np.random.default_rng(config.seed)
    train_y = train_y.astype(np.float32)
    history = []
    best = -math.inf
    best_epoch = 0
    for epoch in range(1, config.epochs + 1):
        order = rng.permutation(len(train_x))
        loss = 0.0
        for start in range(0, len(order), config.batch_size):
            indices = order[start:start + config.batch_size]
            loss += len(indices) * fm.update(train_x[indices], train_y[indices], config.l2)
        if not math.isfinite(loss):
            raise ValueError("Ranking training produced a non-finite loss.")
        scores = fm.predict(val_x)
        result = summarize(user_contributions(val["user_id"], val["long_view"], scores), len(val))
        history.append({"epoch": epoch, "train_log_loss": loss / len(train_x), **result})
        if result["primary"] > best + 1e-5:
            best = result["primary"]
            best_epoch = epoch
            checkpoint = (fm.weights.copy(), fm.factors.copy(), fm.bias)
        if epoch - best_epoch >= config.patience:
            break
    fm.weights, fm.factors, fm.bias = checkpoint
    return fm, history, best_epoch


def _compare(rows: np.ndarray, fm: np.ndarray, popularity: np.ndarray) -> tuple[dict, np.ndarray, np.ndarray]:
    fm_users = user_contributions(rows["user_id"], rows["long_view"], fm)
    pop_users = user_contributions(rows["user_id"], rows["long_view"], popularity)
    return {
        "positives": int(rows["long_view"].sum()),
        "factorization_machine": summarize(fm_users, len(rows)),
        "smoothed_popularity": summarize(pop_users, len(rows)),
    }, fm_users, pop_users


def _slices(train: np.ndarray, val: np.ndarray, fm: np.ndarray, pop: np.ndarray) -> dict:
    durations = val["duration_ms"]
    bins = (0, 7000, 18000, 30000, 60000, 120000, math.inf)
    duration_masks = {"zero": durations == 0}
    for lo, hi in zip(bins, bins[1:]):
        duration_masks[f"({lo},{hi}]"] = (durations > lo) & (durations <= hi)
    tabs = Counter(val["tab"]).most_common(5)
    known_user = np.isin(val["user_id"], np.unique(train["user_id"]))
    masks = {
        "duration_ms": duration_masks,
        "tab": {str(tab): val["tab"] == tab for tab, _ in tabs},
        "user_history": {"unseen_in_train": ~known_user, "seen_in_train": known_user},
    }
    return {
        key: {label: _compare(val[mask], fm[mask], pop[mask])[0] for label, mask in group.items() if mask.any()}
        for key, group in masks.items()
    }


def _fingerprint(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def benchmark_ranking(splits_dir: Path, catalog_path: Path, output_dir: Path,
                      config: RankingConfig = RankingConfig()) -> dict:
    """Fit on standard train and publish validation scores and a model checkpoint."""
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    if (min(config.factors, config.epochs, config.batch_size, config.patience) < 1
            or config.seed < 0 or not math.isfinite(config.learning_rate) or config.learning_rate <= 0
            or not math.isfinite(config.l2) or config.l2 < 0):
        raise ValueError("Invalid ranking configuration.")
    started = perf_counter()
    paths = {TRAIN: splits_dir / f"{TRAIN}.csv", VALIDATION: splits_dir / f"{VALIDATION}.csv",
             "video_catalog": catalog_path}
    inputs = {name: {"file": path.name, "sha256": _fingerprint(path)} for name, path in paths.items()}
    authors = _authors(catalog_path)
    train, train_ids = _read_rows(paths[TRAIN], TRAIN, authors)
    val, val_ids = _read_rows(paths[VALIDATION], VALIDATION, authors)
    if not train_ids.keys().isdisjoint(val_ids):
        raise ValueError("Standard ranking splits share impression IDs.")
    del train_ids
    if train["long_view"].min() == train["long_view"].max():
        raise ValueError("Ranking training needs both positive and negative examples.")

    encoder = FeatureEncoder.fit(train)
    train_x, _ = encoder.transform(train)
    val_x, unknown = encoder.transform(val)
    fm, history, best_epoch = _fit(train_x, train["long_view"], val_x, val, config, encoder.size)
    fm_scores = fm.predict(val_x)
    pop_scores = _popularity(train, val)
    comparison, fm_users, pop_users = _compare(val, fm_scores, pop_scores)
    report = {
        "schema_version": 1, "dataset": "KuaiRand-Pure", "label": "long_view",
        "inputs": inputs, "training_split": TRAIN, "evaluation_split": VALIDATION,
        "training_rows": len(train), "training_positives": int(train["long_view"].sum()),
        "fields": list(FIELDS), "feature_version": "techjam_five_fields_v1",
        "validation_unknown_categories": unknown,
        "missing_author_rows": {TRAIN: int((train["author_id"] == -1).sum()),
                                VALIDATION: int((val["author_id"] == -1).sum())},
        "config": asdict(config), "best_epoch": best_epoch, "epoch_history": history,
        "validation": comparison, "validation_slices": _slices(train, val, fm_scores, pop_scores),
        "paired_user_bootstrap": {"replicates": 2000, "seed": config.seed,
                                  "fm_minus_popularity_95_ci": paired_intervals(fm_users, pop_users, config.seed)},
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "device": "cpu"},
        "implementation_sha256": {name: _fingerprint(Path(__file__).with_name(name)) for name in
                                  ("ranking.py", "ranking_metrics.py", "factorization_machine.py")},
    }
    for name, path in paths.items():
        if _fingerprint(path) != inputs[name]["sha256"]:
            raise ValueError(f"{path.name} changed while the ranking run was in progress.")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".ranking-", dir=output_dir.parent) as temporary:
        pending = Path(temporary) / "ready"
        pending.mkdir()
        with (pending / "validation_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow((ROW_ID, "user_id", "video_id", "long_view", "fm_logit", "smoothed_popularity"))
            writer.writerows(zip(val_ids, val["user_id"], val["video_id"], val["long_view"],
                                 fm_scores.tolist(), pop_scores, strict=True))
        categories = {f"{field}_keys": keys for field, keys in zip(FIELDS, encoder.categories, strict=True)}
        codes = {f"{field}_codes": ids for field, ids in zip(FIELDS, encoder.codes, strict=True)}
        np.savez_compressed(pending / "factorization_machine.npz", weights=fm.weights, factors=fm.factors,
                            bias=fm.bias, duration_edges=encoder.duration_edges, **categories, **codes)
        report["artifacts"] = {path.name: _fingerprint(path) for path in sorted(pending.iterdir())}
        report["elapsed_seconds"] = round(perf_counter() - started, 3)
        (pending / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        pending.rename(output_dir)
    return report