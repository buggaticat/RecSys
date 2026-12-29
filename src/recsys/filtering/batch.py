"""The same hard rules as `hard_filter`, applied to many requests at once for offline runs."""

from collections.abc import Mapping

import numpy as np

from recsys.data.history import History, expand
from recsys.data.log import Log, Requests
from recsys.filtering.hard_filter import HOUR_MS

BLOCK = 2048


class BatchFilter:
    """Finds the candidates to hide: videos not out yet, and videos the person has already seen."""

    def __init__(self, log: Log, skipped_return_hours: float | None) -> None:
        self.log = log
        self.window_ms = np.inf if skipped_return_hours is None else skipped_return_hours * HOUR_MS
        self.shown = History(log, np.ones(len(log.user), dtype=bool))

    def hidden(self, candidates: np.ndarray, requests: Requests, hide_seen: bool = True) -> dict[str, np.ndarray]:
        """Mark the candidates each rule hides, giving a video to the first rule that matches.

        `candidates` holds one row of catalog positions per request, padded with -1.
        """
        unavailable, seen = (np.zeros(candidates.shape, dtype=bool) for _ in range(2))
        for start in range(0, len(requests), BLOCK):
            rows = slice(start, start + BLOCK)
            videos, block = candidates[rows], requests[rows]
            unavailable[rows] = (videos >= 0) & (self.log.available_from[videos] > block.time[:, None])
            if hide_seen:
                seen[rows] = self._seen(videos, block) & ~unavailable[rows]
        return {"unavailable": unavailable, "seen": seen}

    def _seen(self, candidates: np.ndarray, requests: Requests) -> np.ndarray:
        log = self.log
        owner, offset = expand(*self.shown.before(requests))
        row = self.shown.row[offset]
        # Any one long view, or any one showing inside the window, is enough to hide the video.
        hides = log.long_view[row] | (log.time_ms_at(requests.time)[owner] - log.time_ms[row] < self.window_ms)
        hiding = owner[hides] * log.items + log.item[row[hides]]
        wanted = np.arange(len(requests))[:, None] * log.items + candidates
        return (candidates >= 0) & np.isin(wanted, hiding)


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
