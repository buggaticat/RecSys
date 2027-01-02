"""The same hard rules as `filter_one_request`, applied to many requests at once for offline runs."""

from collections.abc import Mapping

import numpy as np

from recsys.data.impression_log import Log, Requests
from recsys.data.watch_history import History, expand
from recsys.filtering.filter_one_request import HOUR_MS

BLOCK = 2048


class BatchFilter:
    """Finds the candidates to hide: videos not out yet, rejected by the person, or already seen."""

    def __init__(self, log: Log, skipped_return_hours: float | None) -> None:
        self.log = log
        self.window_ms = np.inf if skipped_return_hours is None else skipped_return_hours * HOUR_MS
        self.shown = History(log, np.ones(len(log.user), dtype=bool))
        self.rejected = History(log, log.not_interested)

    def hidden(self, candidates: np.ndarray, requests: Requests, hide_seen: bool = True) -> dict[str, np.ndarray]:
        """Mark the candidates each rule hides, giving a video to the first rule that matches.

        `candidates` holds one row of catalog positions per request, padded with -1. A rejected video
        stays hidden even with `hide_seen` off.
        """
        unavailable, not_interested, seen = (np.zeros(candidates.shape, dtype=bool) for _ in range(3))
        for start in range(0, len(requests), BLOCK):
            rows = slice(start, start + BLOCK)
            videos, block = candidates[rows], requests[rows]
            unavailable[rows] = (videos >= 0) & (self.log.available_from[videos] > block.time[:, None])
            not_interested[rows] = self._not_interested(videos, block) & ~unavailable[rows]
            if hide_seen:
                seen[rows] = self._seen(videos, block) & ~unavailable[rows] & ~not_interested[rows]
        return {"unavailable": unavailable, "not_interested": not_interested, "seen": seen}

    def _not_interested(self, candidates: np.ndarray, requests: Requests) -> np.ndarray:
        owner, offset = expand(*self.rejected.before(requests))
        return self._matches(candidates, owner, self.rejected.item[offset])

    def _seen(self, candidates: np.ndarray, requests: Requests) -> np.ndarray:
        log = self.log
        owner, offset = expand(*self.shown.before(requests))
        row = self.shown.row[offset]
        # Any one long view, or any one showing inside the window, is enough to hide the video.
        hides = log.long_view[row] | (log.time_ms_at(requests.time)[owner] - log.time_ms[row] < self.window_ms)
        return self._matches(candidates, owner[hides], log.item[row[hides]])

    def _matches(self, candidates: np.ndarray, owner: np.ndarray, item: np.ndarray) -> np.ndarray:
        """Mark the candidates in row `owner[i]` that are video `item[i]`, for any i."""
        wanted = np.arange(len(candidates))[:, None] * self.log.items + candidates
        return (candidates >= 0) & np.isin(wanted, owner * self.log.items + item)


def drop_hidden(hidden: Mapping[str, np.ndarray], candidates: np.ndarray, *others: np.ndarray) -> list[np.ndarray]:
    """Close the gaps the hidden candidates leave, keeping the order and padding with -1.

    `others` are arrays aligned with `candidates`, such as each one's channel.
    """
    arrays = (candidates, *others)
    closed = [np.empty_like(values) for values in arrays]
    for start in range(0, len(candidates), BLOCK):
        rows = slice(start, start + BLOCK)
        kept = (candidates[rows] >= 0) & ~np.logical_or.reduce([mask[rows] for mask in hidden.values()])
        order = np.argsort(~kept, axis=1, kind="stable")
        kept = np.take_along_axis(kept, order, axis=1)
        for result, values in zip(closed, arrays):
            result[rows] = np.where(kept, np.take_along_axis(values[rows], order, axis=1), -1)
    return closed
