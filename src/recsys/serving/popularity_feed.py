"""Build the default KuaiRand feed for an empty viewer profile."""

import csv
import json
from datetime import date
from pathlib import Path

from recsys.data.catalog import Timestamp, eligible_video, load_catalog
from recsys.data.splits import TRAIN, WINDOWS, read_prepared_split
from recsys.run_folders import fingerprint

TRAIN_END = WINDOWS[TRAIN][2]
POPULARITY_KINDS = ("recent_long_view_count", "training_long_view_count")  # The second is the older all-days list.


def empty_profile_feed(
    splits_dir: Path, catalog_path: Path, popularity_run: Path, as_of: date, limit: int = 10
) -> dict:
    """Return the most popular eligible videos for a viewer with no profile."""
    if limit < 1:
        raise ValueError("Feed limit must be positive.")
    ranked = eligible_popularity(splits_dir, catalog_path, popularity_run, as_of)
    items = [
        {"video_id": video_id, "training_long_views": score}
        for video_id, score in ranked[:limit]
    ]
    return {
        "as_of": as_of.isoformat(), "source": "popularity", "requested": limit,
        "returned": len(items), "shortfall": limit - len(items), "items": items,
    }


def eligible_popularity(
    splits_dir: Path, catalog_path: Path, popularity_run: Path, as_of: date
) -> list[tuple[int, int]]:
    """Rank all videos eligible at the start of an event day by fitted popularity."""
    day = int(as_of.strftime("%Y%m%d"))
    if day <= TRAIN_END:
        raise ValueError("Feed date must be after the popularity training window (2022-04-21).")

    train = splits_dir / f"{TRAIN}.csv"
    metrics = _validate_bundle(popularity_run, train, catalog_path)
    catalog = load_catalog(catalog_path)
    scores = _load_scores(popularity_run / "popularity.csv")
    if scores.keys() != catalog.keys():
        raise ValueError("Popularity scores and catalog must contain the same video IDs.")
    # The run records the sum over all training rows. Some observed videos may
    # lack a catalog row, so the published catalog score total can be smaller.
    if sum(scores.values()) > metrics["training_long_views"]:
        raise ValueError("Popularity score total exceeds the run's training long views.")

    # Earlier training exposures are also evidence for videos with no upload day.
    first_seen: dict[int, Timestamp] = {}
    for _, event in read_prepared_split(train, TRAIN):
        timestamp = (event.event_day, event.time_ms)
        first_seen[event.video_id] = min(first_seen.get(event.video_id, timestamp), timestamp)

    order = sorted(scores, key=lambda video_id: (-scores[video_id], video_id))
    request = (day, 0)
    return [
        (video_id, scores[video_id]) for video_id in order
        if (catalog[video_id] is None or catalog[video_id] <= day)
        and eligible_video(video_id, request, catalog, first_seen)
    ]


def _validate_bundle(run: Path, train: Path, catalog: Path) -> dict:
    report = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
    if (not isinstance(report, dict) or report.get("schema_version") != 1
            or report.get("dataset") != "KuaiRand-Pure"
            or report.get("baseline") not in POPULARITY_KINDS
            or report.get("training_split") != TRAIN
            or type(report.get("training_long_views")) is not int
            or report["training_long_views"] < 0):
        raise ValueError("Feed requires a supported KuaiRand-Pure popularity run.")
    try:
        input_hashes = {name: report["inputs"][name]["sha256"]
                        for name in (TRAIN, "video_catalog")}
    except (KeyError, TypeError) as exc:
        raise ValueError("Popularity run is missing its training or catalog fingerprint.") from exc
    for name, path in ((TRAIN, train), ("video_catalog", catalog)):
        if fingerprint(path) != input_hashes[name]:
            raise ValueError(f"{path.name} differs from the popularity run input.")
    return report


def _load_scores(path: Path) -> dict[int, int]:
    scores = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["video_id", "training_long_views"]:
            raise ValueError(f"{path.name}: invalid popularity score header.")
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("row does not match the popularity header")
                video_id, count = int(row["video_id"]), int(row["training_long_views"])
                if video_id < 0 or count < 0 or video_id in scores:
                    raise ValueError("negative value or duplicate video ID")
            except ValueError as exc:
                raise ValueError(f"{path.name}:{reader.line_num}: {exc}.") from exc
            scores[video_id] = count
    return scores
