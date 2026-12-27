"""Train the TechJam-style factorization-machine reference on prepared Pure logs."""

import csv
import math
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from itertools import pairwise
from pathlib import Path
from time import perf_counter

import numpy as np

from recsys.artifacts import (
    InputFiles,
    fingerprint,
    publish_directory,
    require_new,
    source_fingerprints,
    source_revision,
    write_json,
)
from recsys.data.splits import ROW_ID, TRAIN, VALIDATION
from recsys.evaluation.ranking_metrics import paired_intervals, summarize, user_contributions
from recsys.models.factorization_machine import FactorizationMachine
from recsys.ranking.checkpoint import Ranker, save_ranker
from recsys.ranking.features import FIELDS, FeatureEncoder, read_authors, read_rows


@dataclass(frozen=True)
class RankingConfig:
    factors: int = 16
    learning_rate: float = 0.001
    epochs: int = 40
    batch_size: int = 8192
    patience: int = 4
    l2: float = 1e-6
    seed: int = 0

    def __post_init__(self) -> None:
        if (min(self.factors, self.epochs, self.batch_size, self.patience) < 1
                or self.seed < 0 or not math.isfinite(self.learning_rate) or self.learning_rate <= 0
                or not math.isfinite(self.l2) or self.l2 < 0):
            raise ValueError("Invalid ranking configuration.")


@dataclass(frozen=True)
class RankingData:
    """Rows to train on and to score. Several configurations can share one copy."""

    train: np.ndarray
    evaluation: np.ndarray
    evaluation_ids: list[str]
    training_split: str
    evaluation_split: str
    inputs: InputFiles


def load_ranking_data(splits_dir: Path, catalog_path: Path, tuning_days: int = 0) -> RankingData:
    """Score standard validation, or the last `tuning_days` of training when choosing settings."""
    if tuning_days < 0:
        raise ValueError("The number of tuning days cannot be negative.")
    paths = {TRAIN: splits_dir / f"{TRAIN}.csv", "video_catalog": catalog_path}
    if not tuning_days:
        paths[VALIDATION] = splits_dir / f"{VALIDATION}.csv"
    inputs = InputFiles(paths)
    authors = read_authors(catalog_path)
    train, train_ids = read_rows(paths[TRAIN], TRAIN, authors)
    if tuning_days:
        days = np.unique(train["event_day"])
        if len(days) <= tuning_days:
            raise ValueError(f"Training covers {len(days)} days, too few to hold out {tuning_days}.")
        held_out = train["event_day"] >= days[-tuning_days]
        ids = [row_id for row_id, held in zip(train_ids, held_out, strict=True) if held]
        data = RankingData(train[~held_out], train[held_out], ids, f"{TRAIN} before the last {tuning_days} days",
                           f"{TRAIN} last {tuning_days} days", inputs)
    else:
        validation, validation_ids = read_rows(paths[VALIDATION], VALIDATION, authors)
        if not train_ids.keys().isdisjoint(validation_ids):
            raise ValueError("Standard ranking splits share impression IDs.")
        data = RankingData(train, validation, list(validation_ids), TRAIN, VALIDATION, inputs)
    if data.train["long_view"].min() == data.train["long_view"].max():
        raise ValueError("Ranking training needs both positive and negative examples.")
    inputs.check_unchanged()
    return data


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


def slice_masks(rows: np.ndarray, known_users: np.ndarray) -> dict[str, dict[str, np.ndarray]]:
    """Group rows by duration, the five largest feed tabs, and whether training had the user."""
    durations = rows["duration_ms"]
    bins = (0, 7000, 18000, 30000, 60000, 120000, math.inf)
    duration_masks = {"zero": durations == 0}
    for lo, hi in pairwise(bins):
        duration_masks[f"({lo},{hi}]"] = (durations > lo) & (durations <= hi)
    tabs = Counter(rows["tab"]).most_common(5)
    known_user = np.isin(rows["user_id"], known_users)
    masks = {
        "duration_ms": duration_masks,
        "tab": {str(tab): rows["tab"] == tab for tab, _ in tabs},
        "user_history": {"unseen_in_train": ~known_user, "seen_in_train": known_user},
    }
    return {key: {label: mask for label, mask in group.items() if mask.any()} for key, group in masks.items()}


def benchmark_ranking(splits_dir: Path, catalog_path: Path, output_dir: Path,
                      config: RankingConfig = RankingConfig()) -> dict:
    """Fit on standard train and publish validation scores and a model checkpoint."""
    require_new(output_dir)
    return train_ranker(load_ranking_data(splits_dir, catalog_path), output_dir, config)


def train_ranker(data: RankingData, output_dir: Path, config: RankingConfig) -> dict:
    """Fit one configuration and publish its scores, metrics, and checkpoint."""
    require_new(output_dir)
    started = perf_counter()
    source, revision = source_fingerprints("data", "evaluation", "models", "ranking"), source_revision()
    train, val = data.train, data.evaluation
    encoder = FeatureEncoder.fit(train)
    train_x, _ = encoder.transform(train)
    val_x, unknown = encoder.transform(val)
    fm, history, best_epoch = _fit(train_x, train["long_view"], val_x, val, config, encoder.size)
    fm_scores = fm.predict(val_x)
    pop_scores = _popularity(train, val)
    comparison, fm_users, pop_users = _compare(val, fm_scores, pop_scores)
    slices = {
        key: {label: _compare(val[mask], fm_scores[mask], pop_scores[mask])[0] for label, mask in group.items()}
        for key, group in slice_masks(val, encoder.categories[0]).items()
    }
    report = {
        "schema_version": 1, "dataset": "KuaiRand-Pure", "label": "long_view",
        "inputs": data.inputs.record, "training_split": data.training_split,
        "evaluation_split": data.evaluation_split,
        "training_rows": len(train), "training_positives": int(train["long_view"].sum()),
        "fields": list(FIELDS), "feature_version": "techjam_five_fields_v1",
        "validation_unknown_categories": unknown,
        "missing_author_rows": {data.training_split: int((train["author_id"] == -1).sum()),
                                data.evaluation_split: int((val["author_id"] == -1).sum())},
        "config": asdict(config), "best_epoch": best_epoch, "epoch_history": history,
        "validation": comparison, "validation_slices": slices,
        "paired_user_bootstrap": {"replicates": 2000, "seed": config.seed,
                                  "fm_minus_popularity_95_ci": paired_intervals(fm_users, pop_users, config.seed)},
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "device": "cpu"},
        "source_revision": revision, "implementation_sha256": source,
    }
    data.inputs.check_unchanged()

    with publish_directory(output_dir) as pending:
        with (pending / "validation_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow((ROW_ID, "user_id", "video_id", "long_view", "fm_logit", "smoothed_popularity"))
            writer.writerows(zip(data.evaluation_ids, val["user_id"], val["video_id"], val["long_view"],
                                 fm_scores.tolist(), pop_scores, strict=True))
        save_ranker(pending, Ranker(encoder, fm))
        report["artifacts"] = {path.name: fingerprint(path) for path in sorted(pending.iterdir())}
        report["elapsed_seconds"] = round(perf_counter() - started, 3)
        write_json(pending / "metrics.json", report)
    return report
