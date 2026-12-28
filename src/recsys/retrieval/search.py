"""Exact top-k search for each kind of channel, under the rules every channel shares."""

import numpy as np

from recsys.data.history import History, expand
from recsys.data.log import Log, Requests
from recsys.parallel import in_threads
from recsys.retrieval.channels.base import NOT_OFFERED, Channel, ScoreChannel, VectorChannel

BLOCK = 256
VECTOR_BLOCK = 2048  # FAISS uses its own threads, so it gets larger blocks, one at a time.


def top_k(channel: Channel, requests: Requests, log: Log, history: History, tie_rank: np.ndarray,
          k: int, shown: History | None = None) -> np.ndarray:
    """Return each request's top k eligible catalog positions, best first, padded with -1.

    Equal scores follow `tie_rank`, except in a vector channel, where exact ties are rare and
    their order is up to the index. Pass `shown` to leave out videos the user was already shown.
    """
    if isinstance(channel, VectorChannel):
        starts = range(0, len(requests), VECTOR_BLOCK)
        found = [_nearest(channel, requests[slice(start, start + VECTOR_BLOCK)], log, history, k, shown)
                 for start in starts]
        return np.concatenate(found) if found else np.empty((0, k), dtype=np.int32)
    if not isinstance(channel, ScoreChannel):
        raise TypeError(f"{type(channel).__name__} must be a ScoreChannel or a VectorChannel.")
    return _highest_scores(channel, requests, log, history, tie_rank, k, shown)


def _nearest(channel: VectorChannel, requests: Requests, log: Log, history: History, k: int,
             shown: History | None) -> np.ndarray:
    """Fetch more videos than needed, drop the hidden ones, and fetch further where that leaves too few."""
    hidden = _hidden(requests, log, shown)
    found = np.full((len(requests), k), -1, dtype=np.int32)
    short, count = np.arange(len(requests)), min(2 * k, log.items)
    while True:
        near = channel.nearest(requests[short], history, count)
        kept = (near >= 0) & ~np.take_along_axis(hidden[short], np.maximum(near, 0), axis=1)
        order = np.argsort(~kept, axis=1, kind="stable")[:, :k]  # Kept videos first, still best first.
        found[short] = np.where(np.take_along_axis(kept, order, axis=1), np.take_along_axis(near, order, axis=1), -1)
        # A row that is short but full of candidates may find more further down the ranking.
        short = short[(kept.sum(axis=1) < k) & (near[:, -1] >= 0)]
        if not len(short) or count == log.items:
            return found
        count = min(2 * count, log.items)


def _highest_scores(channel: ScoreChannel, requests: Requests, log: Log, history: History, tie_rank: np.ndarray,
                    k: int, shown: History | None) -> np.ndarray:
    found = np.full((len(requests), k), -1, dtype=np.int32)

    def fill(start: int) -> None:
        block = requests[slice(start, start + BLOCK)]
        scores = channel.score(block, history) - tie_rank * 1e-10
        scores[_hidden(block, log, shown)] = NOT_OFFERED
        top = np.argpartition(scores, -k, axis=1)[:, -k:]
        values = np.take_along_axis(scores, top, axis=1)
        order = np.argsort(-values, axis=1, kind="stable")
        offered = np.take_along_axis(values, order, axis=1) > NOT_OFFERED
        found[start:start + BLOCK] = np.where(offered, np.take_along_axis(top, order, axis=1), -1)

    in_threads(fill, range(0, len(requests), BLOCK))
    return found


def _hidden(requests: Requests, log: Log, shown: History | None) -> np.ndarray:
    """Mark the videos each request may not get: not available yet, or already shown."""
    hidden = log.available_from > requests.time[:, None]
    if shown is not None:
        owner, offset = expand(*shown.before(requests))
        hidden[owner, shown.item[offset]] = True
    return hidden
