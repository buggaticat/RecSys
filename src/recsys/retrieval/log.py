"""Impressions as arrays, with strictly-earlier history and catalog eligibility."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

from recsys.catalog import load_catalog
from recsys.data import Impression, read_prepared_split

TRAIN = "standard_train"
VALIDATION = "standard_validation"


@dataclass(frozen=True)
class Log:
    """Standard impressions in time order. `item` is a catalog position, or -1 if unknown.

    `time` ranks the distinct (event day, time_ms) pairs, so impressions loaded in the
    same millisecond share a value and never count as earlier than each other.
    """

    video_ids: np.ndarray
    available_from: np.ndarray  # First `time` at which each catalog video may be retrieved.
    impression_id: np.ndarray
    user: np.ndarray
    item: np.ndarray
    time: np.ndarray
    day: np.ndarray
    long_view: np.ndarray

    @property
    def items(self) -> int:
        return len(self.video_ids)

    def window(self, first_day: int, last_day: int) -> np.ndarray:
        """Return a row mask for an inclusive range of YYYYMMDD days."""
        return (self.day >= first_day) & (self.day <= last_day)


@dataclass(frozen=True)
class Requests:
    """Long-view impressions to predict. Each one is a separate request."""

    impression_id: np.ndarray
    user: np.ndarray
    target: np.ndarray
    time: np.ndarray

    def __len__(self) -> int:
        return len(self.user)

    def __getitem__(self, rows: slice | np.ndarray) -> "Requests":
        return Requests(self.impression_id[rows], self.user[rows], self.target[rows], self.time[rows])


def read_log(splits_dir: Path, catalog_path: Path) -> Log:
    """Load standard train and validation. The test files are never opened."""
    # Only validation impressions are reported one by one, so training IDs are not kept in memory.
    events = ((impression_id if split == VALIDATION else "", event) for split in (TRAIN, VALIDATION)
              for impression_id, event in read_prepared_split(splits_dir / f"{split}.csv", split))
    return build_log(events, load_catalog(catalog_path))


def build_log(events: Iterable[tuple[str, Impression]], catalog: dict[int, int | None]) -> Log:
    ids: list[str] = []

    def columns() -> Iterable[tuple[int, int, int, int, int]]:
        for impression_id, event in events:
            ids.append(impression_id)
            yield event.user_id, event.video_id, event.event_day, event.time_ms, event.long_view

    table = np.fromiter(columns(), dtype=np.dtype((np.int64, 5)))
    return log_from_columns(np.array(ids, dtype=object), table, catalog)


def log_from_columns(ids: np.ndarray, table: np.ndarray, catalog: dict[int, int | None]) -> Log:
    """Build a log from (user_id, video_id, event_day, time_ms, long_view) rows."""
    if not len(table):
        raise ValueError("The standard logs are empty.")
    table = table.reshape(-1, 5)
    order = np.lexsort((table[:, 3], table[:, 2]))
    ids, table = ids[order], table[order]
    day, time_ms = table[:, 2], table[:, 3]
    new_time = np.r_[False, (day[1:] != day[:-1]) | (time_ms[1:] != time_ms[:-1])]
    time = np.cumsum(new_time)

    video_ids = np.array(sorted(catalog), dtype=np.int64)
    position = np.searchsorted(video_ids, table[:, 1]).clip(max=len(video_ids) - 1)
    item = np.where(video_ids[position] == table[:, 1], position, -1)

    # Match recsys.catalog.eligible_video: an earlier upload day, or a strictly earlier impression.
    never = time[-1] + 1
    upload_day = np.array([catalog[video] or 99991231 for video in video_ids.tolist()])
    after_upload = np.searchsorted(day, upload_day, side="right")
    by_upload = np.where(after_upload < len(day), time[after_upload.clip(max=len(day) - 1)], never)
    first_seen = np.full(len(video_ids), never)
    known = item >= 0
    np.minimum.at(first_seen, item[known], time[known])
    return Log(
        video_ids=video_ids, available_from=np.minimum(by_upload, first_seen + 1),
        impression_id=ids, user=np.unique(table[:, 0], return_inverse=True)[1],
        item=item, time=time, day=day, long_view=table[:, 4].astype(bool),
    )


def long_view_requests(log: Log, rows: np.ndarray) -> Requests:
    """Use every long view in the window as a request, including repeat views."""
    rows = rows & log.long_view
    return Requests(log.impression_id[rows], log.user[rows], log.item[rows], log.time[rows])


class History:
    """Each user's events in time order, for lookups strictly before a request."""

    def __init__(self, log: Log, rows: np.ndarray) -> None:
        rows = rows & (log.item >= 0)
        self._span = int(log.time[-1]) + 2
        key = log.user[rows].astype(np.int64) * self._span + log.time[rows]
        order = np.argsort(key, kind="stable")
        self._key = key[order]
        self.item = log.item[rows][order]

    def before(self, requests: Requests, last: int | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Return start and stop offsets into `item`, optionally only the `last` events."""
        user = requests.user.astype(np.int64) * self._span
        start = np.searchsorted(self._key, user)
        stop = np.searchsorted(self._key, user + requests.time)
        if last is not None:
            start = np.maximum(start, stop - last)
        return start, stop


def expand(start: np.ndarray, stop: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Flatten [start, stop) ranges into (range index, offset) pairs."""
    lengths = stop - start
    owner = np.repeat(np.arange(len(start)), lengths)
    offset = np.arange(len(owner)) - np.repeat(np.cumsum(lengths) - lengths, lengths)
    return owner, offset + start[owner]


def day_before(day: int, days: int = 1) -> int:
    """Shift a YYYYMMDD day back by calendar days."""
    shifted = date.fromordinal(date.fromisoformat(str(day)).toordinal() - days)
    return int(shifted.strftime("%Y%m%d"))
