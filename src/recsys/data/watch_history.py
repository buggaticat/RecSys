"""What a user had already done strictly before each request."""

from dataclasses import dataclass

import numpy as np

from recsys.data.impression_log import Log, Requests


class History:
    """Each user's events in time order, for lookups strictly before a request."""

    def __init__(self, log: Log, rows: np.ndarray) -> None:
        rows = rows & (log.item >= 0)
        self._span = int(log.time[-1]) + 2
        key = log.user[rows].astype(np.int64) * self._span + log.time[rows]
        order = np.argsort(key, kind="stable")
        self._key = key[order]
        self.row = np.flatnonzero(rows)[order]  # Each event's row in the log.
        self.user = log.user[self.row]
        self.item, self.watched, self.time_ms = log.item[self.row], log.watched[self.row], log.time_ms[self.row]

    def before(self, requests: Requests, last: int | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Return start and stop offsets into the event arrays, optionally only the `last` events."""
        user = requests.user.astype(np.int64) * self._span
        start = np.searchsorted(self._key, user)
        stop = np.searchsorted(self._key, user + requests.time)
        if last is not None:
            start = np.maximum(start, stop - last)
        return start, stop

    def exists_for(self, requests: Requests) -> np.ndarray:
        """Say which requests have at least one earlier event."""
        start, stop = self.before(requests)
        return stop > start


def expand(start: np.ndarray, stop: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Flatten [start, stop) ranges into (range index, offset) pairs."""
    lengths = stop - start
    owner = np.repeat(np.arange(len(start)), lengths)
    offset = np.arange(len(owner)) - np.repeat(np.cumsum(lengths) - lengths, lengths)
    return owner, offset + start[owner]


@dataclass(frozen=True)
class RecentViews:
    """How much each earlier long view counts.

    The latest one weighs 1, and the weight halves every `half_life` views further back.
    """

    count: int = 50
    half_life: float = 20.0

    def rows(self, requests: Requests, history: History) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return aligned (request row, video, weight) arrays, sorted by request row."""
        start, stop = history.before(requests, last=self.count)
        owner, offset = expand(start, stop)
        return owner, history.item[offset], 0.5 ** ((stop[owner] - 1 - offset) / self.half_life)

    def matrix(self, requests: Requests, history: History) -> tuple[np.ndarray, np.ndarray]:
        """Return the distinct videos watched and a (request, video) weight matrix."""
        owner, viewed, weight = self.rows(requests, history)
        present = np.bincount(viewed) > 0
        weights = np.zeros((len(requests), int(present.sum())), dtype=np.float32)
        np.add.at(weights, (owner, (np.cumsum(present) - 1)[viewed]), weight)
        return np.flatnonzero(present), weights
