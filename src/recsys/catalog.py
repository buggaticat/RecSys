"""Catalog loading and point-in-time eligibility for retrieval."""

import csv
from datetime import date
from pathlib import Path

Timestamp = tuple[int, int]


def load_catalog(path: Path) -> dict[int, int | None]:
    catalog: dict[int, int | None] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        header = reader.fieldnames or []
        if not {"video_id", "upload_dt"} <= set(header) or len(set(header)) != len(header):
            raise ValueError(f"{path.name}: catalog needs unique video_id and upload_dt columns.")
        for row in reader:
            location = f"{path.name}, line {reader.line_num}"
            if None in row or None in row.values():
                raise ValueError(f"{location}: row does not match its CSV header.")
            try:
                video_id = int(row["video_id"])
                raw_day = row["upload_dt"].strip()
                day = int(date.fromisoformat(raw_day).strftime("%Y%m%d")) if raw_day else None
            except ValueError as exc:
                raise ValueError(f"{location}: invalid video_id or upload_dt.") from exc
            if video_id < 0 or video_id in catalog:
                raise ValueError(f"{location}: invalid or duplicate catalog video_id {video_id}.")
            catalog[video_id] = day
    if not catalog:
        raise ValueError("The video catalog is empty.")
    return catalog


def eligible_video(
    video_id: int, timestamp: Timestamp, catalog: dict[int, int | None],
    first_seen: dict[int, Timestamp],
) -> bool:
    if video_id not in catalog:
        return False
    upload_day = catalog[video_id]
    return (upload_day is not None and upload_day < timestamp[0]) or (
        first_seen.get(video_id, timestamp) < timestamp
    )
