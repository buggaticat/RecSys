"""Standard impressions as arrays, with each catalog video's first eligible time."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

from recsys.data.catalog import load_catalog
from recsys.data.splits import TRAIN, VALIDATION, Impression, read_prepared_split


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
    time_ms: np.ndarray  # The clock time, for measuring gaps. Use `time` to say what came first.
    day: np.ndarray
    long_view: np.ndarray
    not_interested: np.ndarray  # Whether the person tapped "not interested" on this showing.
    watched: np.ndarray  # Play time divided by the video's length. Known only after the view.
    tab: np.ndarray  # The part of the app that asked for the video.
    duration_ms: np.ndarray  # The video's length, as logged with this showing.

    @property
    def items(self) -> int:
        return len(self.video_ids)

    def time_ms_at(self, time: np.ndarray) -> np.ndarray:
        """Return the clock time behind each `time` value, which must occur in the log."""
        return self.time_ms[np.searchsorted(self.time, time)]

    def window(self, first_day: int, last_day: int) -> np.ndarray:
        """Return a row mask for an inclusive range of YYYYMMDD days."""
        return (self.day >= first_day) & (self.day <= last_day)


@dataclass(frozen=True)
class Requests:
    """Impressions to predict, each treated as a separate request. `target` is the video shown."""

    impression_id: np.ndarray
    user: np.ndarray
    target: np.ndarray
    time: np.ndarray
    time_ms: np.ndarray
    tab: np.ndarray

    def __len__(self) -> int:
        return len(self.user)

    def __getitem__(self, rows: slice | np.ndarray) -> "Requests":
        return Requests(self.impression_id[rows], self.user[rows], self.target[rows], self.time[rows],
                        self.time_ms[rows], self.tab[rows])


def read_log(splits_dir: Path, catalog_path: Path) -> Log:
    """Load standard train and validation. The test files are never opened."""
    # Only validation impressions are reported one by one, so training IDs are not kept in memory.
    events = ((impression_id if split == VALIDATION else "", event) for split in (TRAIN, VALIDATION)
              for impression_id, event in read_prepared_split(splits_dir / f"{split}.csv", split, details=True))
    return build_log(events, load_catalog(catalog_path))


def build_log(events: Iterable[tuple[str, Impression]], catalog: dict[int, int | None]) -> Log:
    ids: list[str] = []

    def columns() -> Iterable[tuple[int, ...]]:
        for impression_id, event in events:
            ids.append(impression_id)
            yield (event.user_id, event.video_id, event.event_day, event.time_ms, event.long_view,
                   event.not_interested, event.play_ms, event.duration_ms, event.tab)

    table = np.fromiter(columns(), dtype=np.dtype((np.int64, 9)))
    return log_from_columns(np.array(ids, dtype=object), table, catalog)


def log_from_columns(ids: np.ndarray, table: np.ndarray, catalog: dict[int, int | None]) -> Log:
    """Build a log from rows in the order that `build_log` yields them."""
    if not len(table):
        raise ValueError("The standard logs are empty.")
    table = table.reshape(-1, 9)
    order = np.lexsort((table[:, 3], table[:, 2]))
    ids, table = ids[order], table[order]
    day, time_ms = table[:, 2], table[:, 3]
    new_time = np.r_[False, (day[1:] != day[:-1]) | (time_ms[1:] != time_ms[:-1])]
    time = np.cumsum(new_time)

    video_ids = np.array(sorted(catalog), dtype=np.int64)
    position = np.searchsorted(video_ids, table[:, 1]).clip(max=len(video_ids) - 1)
    item = np.where(video_ids[position] == table[:, 1], position, -1)

    # Match recsys.data.catalog.eligible_video: an earlier upload day, or a strictly earlier impression.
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
        item=item, time=time, time_ms=time_ms, day=day, long_view=table[:, 4].astype(bool),
        not_interested=table[:, 5].astype(bool),
        watched=(table[:, 6] / np.maximum(table[:, 7], 1)).astype(np.float32), tab=table[:, 8].astype(np.int16),
        duration_ms=table[:, 7],
    )


def long_view_requests(log: Log, rows: np.ndarray) -> Requests:
    """Use every selected long view as a request, including repeat views."""
    return impression_requests(log, rows & log.long_view)


def impression_requests(log: Log, rows: np.ndarray) -> Requests:
    """Use every selected impression as a request, whatever its label."""
    return Requests(log.impression_id[rows], log.user[rows], log.item[rows], log.time[rows], log.time_ms[rows],
                    log.tab[rows])


def day_before(day: int, days: int = 1) -> int:
    """Shift a YYYYMMDD day back by calendar days."""
    shifted = date.fromordinal(date.fromisoformat(str(day)).toordinal() - days)
    return int(shifted.strftime("%Y%m%d"))
