"""What the two-tower knows about each catalog video: its creator, labels, length, and upload type."""

import csv
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from recsys.data.interest_topics import MIN_PROBABILITY

LENGTHS = 32  # Length groups. Each one is about 40% longer than the one before, and 0 means unknown.


@dataclass(frozen=True)
class VideoInputs:
    """One row per catalog video. Labels are padded with 0, and 0 also means unknown elsewhere."""

    creator: np.ndarray  # A position in the list of creators.
    labels: np.ndarray  # (videos, most labels on one video).
    length: np.ndarray
    upload_type: np.ndarray
    creators: int
    label_count: int
    upload_types: int

    def __len__(self) -> int:
        return len(self.creator)


def read_video_inputs(catalog_path: Path, topics: Mapping[int, Mapping[str, float]]) -> VideoInputs:
    """Read the catalog file and join the topics, in ascending video ID order."""
    rows: dict[int, tuple[str, str, float]] = {}
    with catalog_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if missing := {"video_id", "author_id", "upload_type", "video_duration"} - set(reader.fieldnames or []):
            raise ValueError(f"{catalog_path.name} is missing columns: {', '.join(sorted(missing))}.")
        for row in reader:
            rows[int(row["video_id"])] = row["author_id"], row["upload_type"], float(row["video_duration"] or 0)
    if set(rows) != set(topics):
        raise ValueError("The catalog and the topics describe different videos.")
    creators, upload_types, durations = zip(*(rows[video] for video in sorted(rows)), strict=True)
    # A category that KuaiRand's classifier was unsure about is left out.
    names = [[name for name, sure in topics[video].items() if sure >= MIN_PROBABILITY] for video in sorted(topics)]
    labels, label_count = _codes([name for video in names for name in video])
    owner = np.repeat(np.arange(len(names)), [len(video) for video in names])
    column = np.array([place for video in names for place in range(len(video))], dtype=np.int64)
    padded = np.zeros((len(names), max(1, max(map(len, names)))), dtype=np.int32)
    padded[owner, column] = labels
    creator, creator_count = _codes(creators)
    upload_type, upload_type_count = _codes(upload_types)
    seconds = np.array(durations) / 1000
    length = np.where(seconds > 0, 1 + np.floor(2 * np.log2(1 + seconds)), 0).clip(max=LENGTHS - 1)
    return VideoInputs(creator, padded, length.astype(np.int32), upload_type, creator_count, label_count,
                       upload_type_count)


def _codes(values: list[str] | tuple[str, ...]) -> tuple[np.ndarray, int]:
    """Number the distinct values from 1, keeping 0 for an empty one."""
    code = {value: number for number, value in enumerate(sorted(set(values) - {""}), start=1)} | {"": 0}
    return np.array([code[value] for value in values], dtype=np.int32), len(code)


def shared_slots(counts: np.ndarray, min_count: int, shared: int) -> tuple[np.ndarray, int]:
    """Give each ID seen at least `min_count` times its own slot. The rest share `shared` slots.

    Return each ID's slot and the total number of slots, so a table's size does not depend on
    how many rare IDs there are.
    """
    if shared < 1:
        raise ValueError("There must be at least one shared slot.")
    mixed = np.arange(len(counts), dtype=np.uint64) * np.uint64(0x9E3779B97F4A7C15) >> np.uint64(32)
    slot = (mixed % np.uint64(shared)).astype(np.int64)
    own = counts >= min_count
    slot[own] = shared + np.arange(np.count_nonzero(own))
    return slot, shared + int(np.count_nonzero(own))
