"""Train the TechJam-style factorization-machine reference on prepared Pure logs."""

import csv
import math
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

import numpy as np

from recsys.data.splits import ROW_ID, TRAIN, VALIDATION
from recsys.evaluation.ranking_metrics import paired_intervals, summarize, user_contributions
from recsys.models.factorization_machine import FactorizationMachine
from recsys.ranking.factorization_machine_inputs import FIELDS, FeatureEncoder, read_authors, read_rows
from recsys.run_folders import InputFiles, fingerprint, publish_directory, require_new, source_fingerprints, write_json


@dataclass(frozen=True)
class RankingConfig:
    factors: int = 16
    learning_rate: float = 0.001
    epochs: int = 40
    batch_size: int = 8192
    patience: int = 4
    l2: float = 1e-6
    seed: int = 0


def _smoothed_rate(train: np.ndarray, validation: np.ndarray, field: str) -> np.ndarray:
    """Return each validation row's training long-view rate for its `field` value, pulled toward the overall rate."""
    positives = Counter(train[field][train["long_view"] == 1])
    impressions = Counter(train[field])
    mean = float(train["long_view"].mean())
    prior = 20.0
    return np.fromiter(
        ((positives[value] + prior * mean) / (impressions[value] + prior)
         for value in validation[field]), dtype=np.float64, count=len(validation)
    )


def _popularity(train: np.ndarray, validation: np.ndarray) -> dict[str, np.ndarray]:
    """Score by the video's rate, alone and shifted by how far its tab's log-odds sit from the overall log-odds.

    Every video on a tab gets the same shift, so the two differ only when a list mixes tabs.
    """
    video, tab = (_smoothed_rate(train, validation, field) for field in ("video_id", "tab"))
    mean = float(train["long_view"].mean())
    odds = video / (1 - video) * tab / (1 - tab) * (1 - mean) / mean
    return {"smoothed_popularity": video, "tab_aware_popularity": odds / (1 + odds)}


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
        per_user, result = (summarize(user_contributions(val["user_id"], val["long_view"], scores, tabs), len(val))
                            for tabs in (None, val["tab"]))
        history.append({"epoch": epoch, "train_log_loss": loss / len(train_x), **per_user, "by_user_tab": result})
        if result["primary"] > best + 1e-5:
            best = result["primary"]
            best_epoch = epoch
            checkpoint = (fm.weights.copy(), fm.factors.copy(), fm.bias)
        if epoch - best_epoch >= config.patience:
            break
    fm.weights, fm.factors, fm.bias = checkpoint
    return fm, history, best_epoch


def _compare(rows: np.ndarray, scores: dict[str, np.ndarray], by_tab: bool) -> tuple[dict, dict[str, np.ndarray]]:
    tabs = rows["tab"] if by_tab else None
    users = {name: user_contributions(rows["user_id"], rows["long_view"], values, tabs)
             for name, values in scores.items()}
    return {"positives": int(rows["long_view"].sum()),
            **{name: summarize(values, len(rows)) for name, values in users.items()}}, users


def _evaluate(train: np.ndarray, val: np.ndarray, scores: dict[str, np.ndarray], by_tab: bool, seed: int) -> dict:
    """Compare every model on one definition of a list: all of a user's impressions, or those on one tab."""
    comparison, users = _compare(val, scores, by_tab)
    fm = users["factorization_machine"]
    return {
        "validation": comparison, "validation_slices": _slices(train, val, scores, by_tab),
        "paired_user_bootstrap": {
            "replicates": 2000, "seed": seed,
            "fm_minus_popularity_95_ci": paired_intervals(fm, users["smoothed_popularity"], seed),
            "fm_minus_tab_aware_popularity_95_ci": paired_intervals(fm, users["tab_aware_popularity"], seed),
        },
    }


def _slices(train: np.ndarray, val: np.ndarray, scores: dict[str, np.ndarray], by_tab: bool) -> dict:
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
        key: {label: _compare(val[mask], {name: values[mask] for name, values in scores.items()}, by_tab)[0]
              for label, mask in group.items() if mask.any()}
        for key, group in masks.items()
    }


def benchmark_ranking(splits_dir: Path, catalog_path: Path, output_dir: Path,
                      config: RankingConfig = RankingConfig()) -> dict:
    """Fit on standard train and publish validation scores and a model checkpoint."""
    require_new(output_dir)
    if (min(config.factors, config.epochs, config.batch_size, config.patience) < 1
            or config.seed < 0 or not math.isfinite(config.learning_rate) or config.learning_rate <= 0
            or not math.isfinite(config.l2) or config.l2 < 0):
        raise ValueError("Invalid ranking configuration.")
    started = perf_counter()
    paths = {TRAIN: splits_dir / f"{TRAIN}.csv", VALIDATION: splits_dir / f"{VALIDATION}.csv",
             "video_catalog": catalog_path}
    inputs = InputFiles(paths)
    source = source_fingerprints("data", "evaluation", "models", "ranking")
    authors = read_authors(catalog_path)
    train, train_ids = read_rows(paths[TRAIN], TRAIN, authors)
    val, val_ids = read_rows(paths[VALIDATION], VALIDATION, authors)
    if not train_ids.keys().isdisjoint(val_ids):
        raise ValueError("Standard ranking splits share impression IDs.")
    del train_ids
    if train["long_view"].min() == train["long_view"].max():
        raise ValueError("Ranking training needs both positive and negative examples.")

    encoder = FeatureEncoder.fit(train)
    train_x, _ = encoder.transform(train)
    val_x, unknown = encoder.transform(val)
    fm, history, best_epoch = _fit(train_x, train["long_view"], val_x, val, config, encoder.size)
    scores = {"factorization_machine": fm.predict(val_x), **_popularity(train, val)}
    report = {
        "schema_version": 2, "dataset": "KuaiRand-Pure", "label": "long_view",
        "inputs": inputs.record, "training_split": TRAIN, "evaluation_split": VALIDATION,
        "training_rows": len(train), "training_positives": int(train["long_view"].sum()),
        "fields": list(FIELDS), "feature_version": "techjam_five_fields_v1",
        "validation_unknown_categories": unknown,
        "missing_author_rows": {TRAIN: int((train["author_id"] == -1).sum()),
                                VALIDATION: int((val["author_id"] == -1).sum())},
        "config": asdict(config), "best_epoch": best_epoch, "epoch_history": history,
        # The user-by-tab mean picks the epoch and the winning model. The per-user numbers match TechJam's.
        "selection_metric": "by_user_tab.validation.*.primary",
        **_evaluate(train, val, scores, False, config.seed),
        "by_user_tab": _evaluate(train, val, scores, True, config.seed),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "device": "cpu"},
        "implementation_sha256": source,
    }
    inputs.check_unchanged()

    with publish_directory(output_dir) as pending:
        with (pending / "validation_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow((ROW_ID, "user_id", "video_id", "long_view", "fm_logit", "smoothed_popularity",
                             "tab", "tab_aware_popularity"))
            writer.writerows(zip(val_ids, val["user_id"], val["video_id"], val["long_view"],
                                 scores["factorization_machine"].tolist(), scores["smoothed_popularity"],
                                 val["tab"], scores["tab_aware_popularity"], strict=True))
        categories = {f"{field}_keys": keys for field, keys in zip(FIELDS, encoder.categories, strict=True)}
        codes = {f"{field}_codes": ids for field, ids in zip(FIELDS, encoder.codes, strict=True)}
        np.savez_compressed(pending / "factorization_machine.npz", weights=fm.weights, factors=fm.factors,
                            bias=fm.bias, duration_edges=encoder.duration_edges, **categories, **codes)
        report["artifacts"] = {path.name: fingerprint(path) for path in sorted(pending.iterdir())}
        report["elapsed_seconds"] = round(perf_counter() - started, 3)
        write_json(pending / "metrics.json", report)
    return report
