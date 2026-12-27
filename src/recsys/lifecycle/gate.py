"""Decide whether a trained ranker is good enough to replace the current one."""

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np

from recsys.artifacts import fingerprint
from recsys.data.splits import ROW_ID, VALIDATION
from recsys.evaluation.ranking_metrics import paired_intervals, summarize, user_contributions
from recsys.ranking.benchmark import slice_masks
from recsys.ranking.checkpoint import Ranker, load_ranker
from recsys.ranking.features import read_authors, read_rows

PREDICTIONS = "validation_predictions.csv"


@dataclass(frozen=True)
class GateLimits:
    slice_users: int = 500  # Smaller groups are too noisy to block a release.
    request_candidates: int = 30  # The planned fine-ranking pool.
    request_ms: float = 20.0
    requests: int = 300


def check_candidate(run_dir: Path, splits_dir: Path, catalog_path: Path, champion_dir: Path | None = None,
                    limits: GateLimits = GateLimits()) -> dict:
    """Compare a run with the champion, or with smoothed popularity when there is no champion.

    Every model is rescored here from its saved weights on the same validation rows.
    """
    report = _read_verified_report(run_dir)
    if report["evaluation_split"] != VALIDATION:
        raise ValueError(f"{run_dir.name} was scored on {report['evaluation_split']}. Retrain it on all of training.")
    validation_path = splits_dir / f"{VALIDATION}.csv"
    if report["inputs"][VALIDATION]["sha256"] != fingerprint(validation_path):
        raise ValueError(f"{run_dir.name} was scored on a different validation file.")

    rows, row_ids = read_rows(validation_path, VALIDATION, read_authors(catalog_path))
    ranker = load_ranker(run_dir)
    scores = ranker.score(rows)
    saved_ids, saved_scores, popularity = _read_predictions(run_dir)
    if saved_ids != list(row_ids):
        raise ValueError(f"{run_dir.name}/{PREDICTIONS} does not cover the validation rows in order.")
    if champion_dir is None:
        reference = popularity
    else:
        _read_verified_report(champion_dir)
        reference = load_ranker(champion_dir).score(rows)

    checks = {
        "saved_scores_reproduce": _reproduces(scores, saved_scores),
        "better_overall": _better_overall(rows, scores, reference),
        "no_group_clearly_worse": _no_group_worse(rows, ranker.encoder.categories[0], scores, reference, limits),
        "fast_enough": _fast_enough(ranker, rows, limits),
    }
    return {"passed": all(check["passed"] for check in checks.values()), "checks": checks}


def _read_verified_report(run_dir: Path) -> dict:
    report = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    for name, expected in report["artifacts"].items():
        if fingerprint(run_dir / name) != expected:
            raise ValueError(f"{run_dir.name}/{name} has changed since the run was saved.")
    return report


def _read_predictions(run_dir: Path) -> tuple[list[str], np.ndarray, np.ndarray]:
    with (run_dir / PREDICTIONS).open(encoding="utf-8", newline="") as stream:
        rows = [(row[ROW_ID], float(row["fm_logit"]), float(row["smoothed_popularity"]))
                for row in csv.DictReader(stream, strict=True)]
    ids, scores, popularity = zip(*rows, strict=True)
    return list(ids), np.array(scores), np.array(popularity)


def _reproduces(scores: np.ndarray, saved: np.ndarray) -> dict:
    # A run trained on another machine can differ in the last bits.
    difference = float(np.abs(scores - saved).max())
    return {"passed": difference <= 1e-4, "largest_difference": difference}


def _compare(rows: np.ndarray, scores: np.ndarray, reference: np.ndarray) -> dict:
    ours, theirs = (user_contributions(rows["user_id"], rows["long_view"], values) for values in (scores, reference))
    candidate, current = summarize(ours, len(rows)), summarize(theirs, len(rows))
    return {
        "candidate": candidate["primary"], "reference": current["primary"],
        "difference": candidate["primary"] - current["primary"],
        "difference_95_ci": paired_intervals(ours, theirs, seed=0)["primary"],
        "mixed_label_users": candidate["mixed_label_users"],
    }


def _better_overall(rows: np.ndarray, scores: np.ndarray, reference: np.ndarray) -> dict:
    result = _compare(rows, scores, reference)
    return {"passed": result["difference_95_ci"][0] > 0, **result}


def _no_group_worse(rows: np.ndarray, known_users: np.ndarray, scores: np.ndarray, reference: np.ndarray,
                    limits: GateLimits) -> dict:
    groups, skipped = {}, []
    for kind, masks in slice_masks(rows, known_users).items():
        for label, mask in masks.items():
            name = f"{kind}={label}"
            users = user_contributions(rows["user_id"][mask], rows["long_view"][mask], scores[mask])
            if np.count_nonzero(users[:, 1]) < limits.slice_users:
                skipped.append(name)
            else:
                groups[name] = _compare(rows[mask], scores[mask], reference[mask])
    worse = [name for name, group in groups.items() if group["difference_95_ci"][1] < 0]
    return {"passed": not worse, "worse": worse, "too_small_to_judge": skipped, "groups": groups}


def _fast_enough(ranker: Ranker, rows: np.ndarray, limits: GateLimits) -> dict:
    starts = np.linspace(0, max(0, len(rows) - limits.request_candidates), limits.requests).astype(int)
    times = []
    for start in starts:
        began = perf_counter()
        ranker.score(rows[start:start + limits.request_candidates])
        times.append((perf_counter() - began) * 1000)
    p95 = float(np.quantile(times, 0.95))
    return {"passed": p95 <= limits.request_ms, "p95_ms": p95, "limit_ms": limits.request_ms,
            "candidates": limits.request_candidates}
