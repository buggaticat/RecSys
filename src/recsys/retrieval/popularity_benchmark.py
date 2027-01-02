"""Score recent popularity on standard validation, the baseline every other channel has to beat."""

import csv
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

from recsys.data.catalog import Timestamp, eligible_video, load_catalog
from recsys.data.splits import TRAIN, VALIDATION, Impression, read_prepared_split
from recsys.filtering.filter_one_request import Showing, filter_candidates, hidden_as_not_interested, hidden_as_seen
from recsys.retrieval.recent_popularity import RecentPopularity
from recsys.run_folders import InputFiles, publish_directory, require_new, write_json

REPORT_K = (100, 200, 300)


@dataclass(frozen=True)
class PopularityConfig:
    """Settings from `configs/popularity.yaml`, which explains each one."""

    window_days: float | None
    pool_size: int
    hide_seen: bool
    skipped_return_hours: float | None

    def __post_init__(self) -> None:
        if self.pool_size < 1:
            raise ValueError("pool_size must be positive.")
        if self.window_days is not None and self.window_days <= 0:
            raise ValueError("window_days must be positive, or null for every earlier day.")
        if self.skipped_return_hours is not None and self.skipped_return_hours < 0:
            raise ValueError("skipped_return_hours cannot be negative.")


def benchmark_popularity(splits_dir: Path, catalog_path: Path, output_dir: Path, config: PopularityConfig) -> dict:
    """Recommend the most popular recent videos at each validation long view and publish a replayable report.

    Counts keep moving during validation, but each request sees only strictly earlier long views.
    """
    require_new(output_dir)

    paths = {
        TRAIN: splits_dir / f"{TRAIN}.csv",
        VALIDATION: splits_dir / f"{VALIDATION}.csv",
        "video_catalog": catalog_path,
    }
    inputs = InputFiles(paths)

    catalog = load_catalog(catalog_path)
    long_views: list[tuple[Timestamp, int]] = []
    training_videos: set[int] = set()
    training_end: Timestamp = (0, 0)
    first_seen: dict[int, Timestamp] = {}
    # Every showing, by user and video.
    shown: defaultdict[int, defaultdict[int, list[Showing]]] = defaultdict(lambda: defaultdict(list))
    rejected: defaultdict[int, dict[int, Timestamp]] = defaultdict(dict)  # First "not interested", by user and video.
    train_rows = 0
    for train_rows, (_, event) in enumerate(read_prepared_split(paths[TRAIN], TRAIN), start=1):
        timestamp = (event.event_day, event.time_ms)
        training_end = max(training_end, timestamp)
        training_videos.add(event.video_id)
        if event.long_view:
            long_views.append((timestamp, event.video_id))
        _observe(first_seen, event)
        if event.not_interested:
            _observe(rejected[event.user_id], event)
        if config.hide_seen:
            shown[event.user_id][event.video_id].append((timestamp, bool(event.long_view)))
    if not train_rows:
        raise ValueError("The standard training split is empty.")
    training_long_views = len(long_views)

    queries: list[tuple[str, Impression]] = []
    validation_rows = 0
    for validation_rows, (impression_id, event) in enumerate(
        read_prepared_split(paths[VALIDATION], VALIDATION), start=1
    ):
        timestamp = (event.event_day, event.time_ms)
        _observe(first_seen, event)
        if event.not_interested:
            _observe(rejected[event.user_id], event)
        if config.hide_seen:
            shown[event.user_id][event.video_id].append((timestamp, bool(event.long_view)))
        if event.long_view:
            long_views.append((timestamp, event.video_id))
            queries.append((impression_id, event))
    if not queries:
        raise ValueError("The standard validation split has no long-view queries.")

    with publish_directory(output_dir) as pending:
        popularity = RecentPopularity(catalog, long_views, config.window_days)
        # The feed serves the list as it stood when training ended.
        popularity.move_to((training_end[0], training_end[1] + 1))
        with (pending / "popularity.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("video_id", "training_long_views"))
            writer.writerows((video_id, popularity.counts[video_id]) for video_id in popularity.ranked())
        results = _evaluate(
            queries, popularity, catalog, first_seen, rejected, shown if config.hide_seen else None,
            config.skipped_return_hours, training_videos, config.pool_size, pending / "validation_predictions.csv",
        )
        inputs.check_unchanged()
        report = {
            "schema_version": 1,
            "dataset": "KuaiRand-Pure",
            "baseline": "recent_long_view_count",
            "config": asdict(config),
            "training_split": TRAIN,
            "evaluation_split": VALIDATION,
            "eligibility": "catalog member with earlier upload day or strictly earlier standard impression",
            "tie_break": "ascending video_id",
            "inputs": inputs.record,
            "training_rows": train_rows,
            "validation_rows": validation_rows,
            "catalog_items": len(catalog),
            "catalog_items_without_upload_date": sum(day is None for day in catalog.values()),
            "training_long_views": training_long_views,
            **results,
        }
        write_json(pending / "metrics.json", report)
    return report


def _observe(first: dict[int, Timestamp], event: Impression) -> None:
    """Keep the earliest time at which each video had this kind of event."""
    timestamp = (event.event_day, event.time_ms)
    first[event.video_id] = min(first.get(event.video_id, timestamp), timestamp)


def _evaluate(
    queries: list[tuple[str, Impression]], popularity: RecentPopularity,
    catalog: dict[int, int | None], first_seen: dict[int, Timestamp], rejected: Mapping[int, dict[int, Timestamp]],
    shown: Mapping[int, Mapping[int, list[Showing]]] | None, skipped_return_hours: float | None,
    training_videos: set[int], k: int, predictions_path: Path,
) -> dict:
    hits = eligible_targets = missing_catalog = cold_targets = cold_hits = 0
    full_lists = candidate_total = seen_targets = 0
    removed: Counter[str] = Counter()
    hits_at: Counter[int] = Counter()
    rows: dict[int, tuple] = {}
    # Popularity moves forward in time, so visit the requests in time order and save them in source order.
    for index in sorted(range(len(queries)), key=lambda i: (queries[i][1].event_day, queries[i][1].time_ms)):
        impression_id, event = queries[index]
        timestamp = (event.event_day, event.time_ms)
        target = event.video_id
        popularity.move_to(timestamp)
        rejections = rejected.get(event.user_id, {})
        rules = {
            "unavailable": lambda video_id: not eligible_video(video_id, timestamp, catalog, first_seen),  # noqa: B023
            "not_interested": lambda video_id: hidden_as_not_interested(rejections.get(video_id), timestamp),  # noqa: B023
        }
        if shown is not None:
            showings = shown[event.user_id]
            rules["seen"] = lambda video_id: hidden_as_seen(
                showings.get(video_id, ()), timestamp, skipped_return_hours)  # noqa: B023
            seen_targets += rules["seen"](target)
        filtered = filter_candidates(popularity.ranked(), rules, k)
        candidates = filtered.kept
        removed.update(filtered.removed)
        target_eligible = eligible_video(target, timestamp, catalog, first_seen)
        has_training_impression = target in training_videos
        rank = next((i for i, video_id in enumerate(candidates, 1) if video_id == target), None)
        eligible_targets += target_eligible
        missing_catalog += target not in catalog
        cold_targets += not has_training_impression
        hits += rank is not None
        hits_at.update(size for size in REPORT_K if rank is not None and rank <= size)
        cold_hits += not has_training_impression and rank is not None
        full_lists += len(candidates) == k
        candidate_total += len(candidates)
        rows[index] = (impression_id, target, int(target_eligible), int(has_training_impression),
                       rank, len(candidates))
    with predictions_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ("impression_id", "target_video_id", "target_eligible", "has_training_impression",
             "target_rank", "returned_candidates")
        )
        writer.writerows(rows[index] for index in range(len(queries)))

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
