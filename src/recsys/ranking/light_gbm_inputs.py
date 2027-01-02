"""Describe each showing with the situation, the video, and counts of what happened before a snapshot.

Showings that compete in one list must share a snapshot. If the counts moved between them, the answers would
leak: a person's long-view rate falls with each skip and jumps after a long view, so the lowest rate in a list
marks the long view. Ranking by lowest rate first scored a GAUC of 0.83 when we tried it.

DuckDB does the counting, because it can work from disk when a log does not fit in memory.
"""

from collections.abc import Mapping
from dataclasses import dataclass

import duckdb
import numpy as np

from recsys.data.impression_log import Log
from recsys.data.video_categories import main_categories
from recsys.data.video_inputs import VideoInputs

HOUR_MS = 3_600_000
DAY_MS = 24 * HOUR_MS
CHINA_OFFSET_MS = 8 * HOUR_MS

# Each group lists the inputs it adds. Experiments leave groups out by name.
GROUPS = {
    "situation": ("tab", "hour"),
    "video": ("seconds", "category", "upload_type", "age_days"),
    "video_so_far": tuple(f"{key}_{measure}" for key in ("video", "creator")
                          for measure in ("shown", "rate", "shown_recent", "rate_recent")),
    "person_so_far": ("person_shown", "person_rate", "person_shown_recent", "person_rate_recent",
                      "person_share_watched", "hours_since_last"),
    "person_with_kind": tuple(f"person_{kind}_{measure}" for kind in ("creator", "category", "length", "tab")
                              for measure in ("shown", "rate")),
}
NAMES = tuple(name for group in GROUPS.values() for name in group)
CATEGORICAL = ("tab", "category", "upload_type")
EARLIER = "RANGE BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING"  # Strictly earlier, to the millisecond.


@dataclass(frozen=True)
class InputSettings:
    """`configs/light_gbm.yaml` explains each setting."""

    recent_days: int
    smoothing: float
    memory: str

    def __post_init__(self) -> None:
        if self.recent_days < 1 or self.smoothing <= 0:
            raise ValueError("recent_days and smoothing must be positive.")


@dataclass(frozen=True)
class VideoFacts:
    """One row per catalog video. In the codes, 0 means unknown."""

    creator: np.ndarray
    category: np.ndarray
    upload_type: np.ndarray
    length: np.ndarray
    upload_day: np.ndarray  # Days since 1970, or NaN if unknown.

    @classmethod
    def build(cls, video_ids: np.ndarray, videos: VideoInputs, topics: Mapping[int, Mapping[str, float]],
              catalog: Mapping[int, int | None]) -> "VideoFacts":
        uploaded = np.array([catalog[video] or 0 for video in video_ids.tolist()])
        return cls(videos.creator, main_categories(video_ids, topics), videos.upload_type, videos.length,
                   np.where(uploaded > 0, _day_number(np.where(uploaded > 0, uploaded, 19700101)), np.nan))


class HistoryInputs:
    """Builds the inputs for chosen rows of a log. `average` is the long-view rate that small counts lean on."""

    def __init__(self, log: Log, facts: VideoFacts, average: float, settings: InputSettings) -> None:
        if (log.item < 0).any():
            raise ValueError(f"{int((log.item < 0).sum())} showings have a video that is not in the catalog.")
        self.log, self.facts, self.average, self.settings = log, facts, average, settings

    def build(self, rows: np.ndarray, snapshot_ms: np.ndarray) -> np.ndarray:
        """Return one line per selected row, in log order, with the columns in `NAMES`.

        Only events strictly before a row's own `snapshot_ms` are counted. The snapshot cannot be later than
        the showing itself.
        """
        log, facts = self.log, self.facts
        if snapshot_ms.shape != (int(rows.sum()),) or (snapshot_ms > log.time_ms[rows]).any():
            raise ValueError("Give each selected row one snapshot, no later than the row.")
        item, time_ms = log.item[rows], log.time_ms[rows]
        columns = {
            "tab": log.tab[rows], "hour": (time_ms + CHINA_OFFSET_MS) % DAY_MS // HOUR_MS,
            "seconds": log.duration_ms[rows] / 1000, "category": facts.category[item],
            "upload_type": facts.upload_type[item],
            "age_days": _day_number(log.day[rows]) - facts.upload_day[item],
        }
        past = log.time_ms < snapshot_ms.max(initial=0)
        with duckdb.connect(config={"memory_limit": self.settings.memory}) as database:
            self._load(database, past, rows, snapshot_ms)
            for key in ("video", "creator"):
                columns |= self._counts(database, key, [key], None if key == "video" else facts.creator[item], True)
            columns |= self._counts(database, "person", ["person"], None, True)
            for kind, code in (("creator", facts.creator), ("category", facts.category), ("length", facts.length)):
                columns |= self._counts(database, f"person_{kind}", ["person", kind], code[item])
            columns |= self._counts(database, "person_tab", ["person", "tab"], None)
            extras = _query(
                database,
                ["avg(watched) FILTER (known) OVER past AS share, max(clock) FILTER (known) OVER past AS last"],
                [f"past AS (PARTITION BY person ORDER BY clock {EARLIER})"])
        columns |= {"person_share_watched": extras["share"], "hours_since_last": (time_ms - extras["last"]) / HOUR_MS}
        return np.column_stack([np.asarray(columns[name], dtype=np.float32) for name in NAMES])

    def _load(self, database: duckdb.DuckDBPyConnection, past: np.ndarray, rows: np.ndarray,
              snapshot_ms: np.ndarray) -> None:
        """Put the past events and the rows to describe on one timeline. Each row sits at its snapshot."""
        log, facts = self.log, self.facts

        def keys(chosen: np.ndarray) -> dict[str, np.ndarray]:
            item = log.item[chosen]
            return {"person": log.user[chosen], "video": item, "tab": log.tab[chosen].astype(np.int32),
                    "creator": facts.creator[item], "category": facts.category[item], "length": facts.length[item]}

        database.register("past_events", {
            **keys(past), "clock": log.time_ms[past], "long_view": log.long_view[past].astype(np.int32),
            "watched": np.minimum(log.watched[past], 1)})
        database.register("showings", {
            **keys(rows), "clock": snapshot_ms, "position": np.arange(len(snapshot_ms))})
        database.execute(
            "CREATE TEMP TABLE timeline AS SELECT *, true AS known, -1 AS position FROM past_events "
            "UNION ALL BY NAME SELECT *, 0 AS long_view, 0 AS watched, false AS known FROM showings")

    def _counts(self, database: duckdb.DuckDBPyConnection, name: str, keys: list[str],
                code: np.ndarray | None, recent: bool = False) -> dict[str, np.ndarray]:
        """Count earlier showings with the same keys, and the share that became long views.

        `code` marks unknown creators and categories with 0. They are not real groups, so they get no history.
        """
        frames = {"": EARLIER}
        if recent:
            frames["_recent"] = EARLIER.replace("UNBOUNDED", str(self.settings.recent_days * DAY_MS))
        found = _query(
            database,
            [f"count(*) FILTER (known) OVER past{end} AS shown{end}, "
             f"coalesce(sum(long_view) FILTER (known) OVER past{end}, 0) AS long_views{end}" for end in frames],
            [f"past{end} AS (PARTITION BY {', '.join(keys)} ORDER BY clock {frame})" for end, frame in frames.items()])
        columns = {}
        for end in frames:
            shown, long_views = (found[part + end] if code is None else np.where(code > 0, found[part + end], 0)
                                 for part in ("shown", "long_views"))
            columns[f"{name}_shown{end}"] = shown
            columns[f"{name}_rate{end}"] = (long_views + self.settings.smoothing * self.average) / (
                shown + self.settings.smoothing)
        return columns


def day_starts(log: Log, rows: np.ndarray) -> np.ndarray:
    """Return each selected row's daily snapshot: the clock time of the first showing dated that day."""
    days, place = np.unique(log.day, return_inverse=True)
    first = np.full(len(days), np.iinfo(np.int64).max)
    np.minimum.at(first, place, log.time_ms)
    return first[place[rows]]


def one_snapshot(log: Log, rows: np.ndarray) -> np.ndarray:
    """Return the same snapshot for every selected row: the clock time of the first of them."""
    return np.full(int(rows.sum()), log.time_ms[rows].min())


def _query(database: duckdb.DuckDBPyConnection, measures: list[str], windows: list[str]) -> dict[str, np.ndarray]:
    """Return the measures for the showings, in log order. A missing value becomes NaN."""
    found = database.execute(
        f"SELECT * EXCLUDE (position, known) FROM (SELECT position, known, {', '.join(measures)} FROM timeline "
        f"WINDOW {', '.join(windows)}) WHERE NOT known ORDER BY position").fetchnumpy()
    return {name: np.ma.filled(values.astype(np.float64), np.nan) for name, values in found.items()}


def _day_number(days: np.ndarray) -> np.ndarray:
    """Turn YYYYMMDD integers into days since 1970."""
    distinct, place = np.unique(days, return_inverse=True)
    text = [f"{day // 10000:04d}-{day // 100 % 100:02d}-{day % 100:02d}" for day in distinct.tolist()]
    return np.array(text, dtype="datetime64[D]").astype(np.int64)[place]
