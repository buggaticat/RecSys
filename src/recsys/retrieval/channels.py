"""The interface every retrieval channel shares, and the popularity channel."""

import os
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

import numpy as np

from recsys.retrieval.log import History, Log, Requests, expand

BLOCK = 256  # Small enough for one block per thread to stay within about 300 MB.
THREADS = min(6, max(1, (os.cpu_count() or 2) // 2))
NOT_OFFERED = -np.inf


class Channel(Protocol):
    name: str

    def score(self, requests: Requests, history: History) -> np.ndarray:
        """Score every catalog video for each request. Use -inf for videos not offered."""
        ...


class Popularity:
    """Rank videos by long views in the fitting window, then by ascending video ID."""

    name = "popularity"

    def __init__(self, log: Log, fit_rows: np.ndarray) -> None:
        rows = fit_rows & log.long_view & (log.item >= 0)
        self.long_views = np.bincount(log.item[rows], minlength=log.items)
        self.rank = np.empty(log.items, dtype=np.int64)
        self.rank[np.argsort(-self.long_views, kind="stable")] = np.arange(log.items)

    def score(self, requests: Requests, history: History) -> np.ndarray:
        return np.broadcast_to(-self.rank.astype(np.float64), (len(requests), len(self.rank)))


def recent_long_views(
    requests: Requests, history: History, recent: int, half_life: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return the distinct videos in the requests' histories and a (request, video) weight matrix.

    The latest long view weighs 1, and the weight halves every `half_life` views further back.
    """
    start, stop = history.before(requests, last=recent)
    owner, offset = expand(start, stop)
    viewed = history.item[offset]
    present = np.bincount(viewed) > 0
    watched = np.flatnonzero(present)
    column = (np.cumsum(present) - 1)[viewed]
    weights = np.zeros((len(requests), len(watched)), dtype=np.float32)
    np.add.at(weights, (owner, column), 0.5 ** ((stop[owner] - 1 - offset) / half_life))
    return watched, weights


def retrieve(
    channel: Channel, requests: Requests, log: Log, history: History, tie_rank: np.ndarray,
    k: int, shown: History | None = None,
) -> np.ndarray:
    """Return each request's top k eligible catalog positions, best first, padded with -1.

    Equal scores follow `tie_rank`. Pass `shown` to leave out videos the user was already shown.
    """
    found = np.full((len(requests), k), -1, dtype=np.int32)

    def fill(start: int) -> None:
        block = requests[slice(start, start + BLOCK)]
        scores = channel.score(block, history) - tie_rank * 1e-10
        scores[log.available_from > block.time[:, None]] = NOT_OFFERED
        if shown is not None:
            owner, offset = expand(*shown.before(block))
            scores[owner, shown.item[offset]] = NOT_OFFERED
        top = np.argpartition(scores, -k, axis=1)[:, -k:]
        values = np.take_along_axis(scores, top, axis=1)
        order = np.argsort(-values, axis=1, kind="stable")
        offered = np.take_along_axis(values, order, axis=1) > NOT_OFFERED
        found[start:start + BLOCK] = np.where(offered, np.take_along_axis(top, order, axis=1), -1)

    with ThreadPoolExecutor(THREADS) as pool:
        list(pool.map(fill, range(0, len(requests), BLOCK)))
    return found
