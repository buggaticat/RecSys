"""Evaluate an exact training-only popularity baseline."""

import csv
from collections import Counter, defaultdict
from pathlib import Path

from recsys.artifacts import InputFiles, publish_directory, require_new, write_json
from recsys.data.catalog import Timestamp, eligible_video, load_catalog
from recsys.data.splits import TRAIN, VALIDATION, Impression, read_prepared_split
from recsys.filtering.hard_filter import filter_candidates

REPORT_K = (100, 200, 300)


def benchmark_popularity(
    splits_dir: Path, catalog_path: Path, output_dir: Path, k: int = 100, hide_seen: bool = False
) -> dict:
    """Fit on standard train and write a replayable standard-validation report.

    ``hide_seen`` skips videos shown to the same user strictly before the query.
    """
    if k < 1:
        raise ValueError("k must be positive.")
    require_new(output_dir)

    paths = {
        TRAIN: splits_dir / f"{TRAIN}.csv",
        VALIDATION: splits_dir / f"{VALIDATION}.csv",
        "video_catalog": catalog_path,
    }
    inputs = InputFiles(paths)

    catalog = load_catalog(catalog_path)
    counts: Counter[int] = Counter()
    first_seen: dict[int, Timestamp] = {}
    shown: defaultdict[int, dict[int, Timestamp]] = defaultdict(dict)
    train_rows = 0
    for train_rows, (_, event) in enumerate(read_prepared_split(paths[TRAIN], TRAIN), start=1):
        counts[event.video_id] += event.long_view
        _observe(first_seen, event)
        if hide_seen:
            _observe(shown[event.user_id], event)
    if not train_rows:
        raise ValueError("The standard training split is empty.")

    queries: list[tuple[str, Impression]] = []
    validation_rows = 0
    for validation_rows, (impression_id, event) in enumerate(
        read_prepared_split(paths[VALIDATION], VALIDATION), start=1
    ):
        _observe(first_seen, event)
        if hide_seen:
            _observe(shown[event.user_id], event)
        if event.long_view:
            queries.append((impression_id, event))
    if not queries:
        raise ValueError("The standard validation split has no long-view queries.")

    with publish_directory(output_dir) as pending:
        popularity_file = pending / "popularity.csv"
        with popularity_file.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("video_id", "training_long_views"))
            for video_id in sorted(catalog, key=lambda video_id: (-counts[video_id], video_id)):
                writer.writerow((video_id, counts[video_id]))

        # Score the predictions using the persisted training-only item order.
        with popularity_file.open(encoding="utf-8", newline="") as stream:
            ranked_ids = [int(row["video_id"]) for row in csv.DictReader(stream)]
        results = _evaluate(
            queries, ranked_ids, catalog, first_seen, shown if hide_seen else None, counts, k,
            pending / "validation_predictions.csv",
        )
        inputs.check_unchanged()
        report = {
            "schema_version": 1,
            "dataset": "KuaiRand-Pure",
            "baseline": "training_long_view_count",
            "k": k,
            "training_split": TRAIN,
            "evaluation_split": VALIDATION,
            "eligibility": "catalog member with earlier upload day or strictly earlier standard impression",
            "hide_seen": hide_seen,
            "tie_break": "ascending video_id",
            "inputs": inputs.record,
            "training_rows": train_rows,
            "validation_rows": validation_rows,
            "catalog_items": len(catalog),
            "catalog_items_without_upload_date": sum(day is None for day in catalog.values()),
            "training_long_views": counts.total(),
            **results,
        }
        write_json(pending / "metrics.json", report)
    return report


def _observe(first_seen: dict[int, Timestamp], event: Impression) -> None:
    timestamp = (event.event_day, event.time_ms)
    first_seen[event.video_id] = min(first_seen.get(event.video_id, timestamp), timestamp)


def _evaluate(
    queries: list[tuple[str, Impression]], ranked_ids: list[int],
    catalog: dict[int, int | None], first_seen: dict[int, Timestamp],
    shown: dict[int, dict[int, Timestamp]] | None, training_counts: Counter[int], k: int, predictions_path: Path,
) -> dict:
    hits = eligible_targets = missing_catalog = cold_targets = cold_hits = 0
    full_lists = candidate_total = seen_targets = 0
    removed: Counter[str] = Counter()
    hits_at: Counter[int] = Counter()
    with predictions_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ("impression_id", "target_video_id", "target_eligible", "has_training_impression",
             "target_rank", "returned_candidates")
        )
        for impression_id, event in queries:
            timestamp = (event.event_day, event.time_ms)
            target = event.video_id
            rules = {"unavailable": lambda video_id: not eligible_video(
                video_id, timestamp, catalog, first_seen)}  # noqa: B023
            if shown is not None:
                viewed = shown[event.user_id]
                rules["seen"] = lambda video_id: viewed.get(video_id, timestamp) < timestamp  # noqa: B023
                seen_targets += rules["seen"](target)
            filtered = filter_candidates(ranked_ids, rules, k)
            candidates = filtered.kept
            removed.update(filtered.removed)
            target_eligible = eligible_video(target, timestamp, catalog, first_seen)
            has_training_impression = target in training_counts
            rank = next((i for i, video_id in enumerate(candidates, 1) if video_id == target), None)
            eligible_targets += target_eligible
            missing_catalog += target not in catalog
            cold_targets += not has_training_impression
            hits += rank is not None
            hits_at.update(size for size in REPORT_K if rank is not None and rank <= size)
            cold_hits += not has_training_impression and rank is not None
            full_lists += len(candidates) == k
            candidate_total += len(candidates)
            writer.writerow(
                (impression_id, target, int(target_eligible), int(has_training_impression),
                 rank, len(candidates))
            )

    total = len(queries)
    return {
        "positive_queries": total,
        "eligible_targets": eligible_targets,
        "targets_missing_from_catalog": missing_catalog,
        "hits": hits,
        "recall_at_k": hits / total,
        "recall_by_pool_size": {str(size): hits_at[size] / total for size in REPORT_K if size <= k},
        "eligible_recall_at_k": hits / eligible_targets if eligible_targets else None,
        "target_coverage": eligible_targets / total,
        "full_candidate_list_rate": full_lists / total,
        "mean_candidate_count": candidate_total / total,
        "mean_removed_by_rule": {name: count / total for name, count in removed.items()},
        "targets_hidden_as_seen": seen_targets,
        "targets_without_training_impressions": cold_targets,
        "hits_without_training_impressions": cold_hits,
    }
