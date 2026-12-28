"""Read ranking rows and encode their input fields."""

import csv
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from recsys.data.splits import REQUIRED, ROW_ID, WINDOWS, parse_impression

FIELDS = ("user_id", "video_id", "author_id", "tab", "duration_bucket")
ROW_DTYPE = np.dtype([
    ("user_id", "i8"), ("video_id", "i8"), ("author_id", "i8"),
    ("tab", "i8"), ("duration_ms", "f8"), ("long_view", "u1"), ("event_day", "i4"),
])


def read_authors(path: Path) -> dict[int, int]:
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


def read_rows(path: Path, split: str, authors: dict[int, int]) -> tuple[np.ndarray, dict[str, None]]:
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
                       tab, duration, event.long_view, event.event_day)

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
