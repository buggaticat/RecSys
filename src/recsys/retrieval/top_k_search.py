"""Exact top-k search for each kind of channel. Hiding videos is the filter's job, not search's."""

import numpy as np

from recsys.data.impression_log import Requests
from recsys.data.watch_history import History
from recsys.retrieval.channels.channel_interface import NOT_OFFERED, Channel, ScoreChannel, VectorChannel
from recsys.thread_pool import in_threads

BLOCK = 256
VECTOR_BLOCK = 2048  # FAISS uses its own threads, so it gets larger blocks, one at a time.


def top_k(channel: Channel, requests: Requests, history: History, tie_rank: np.ndarray, k: int) -> np.ndarray:
    """Return each request's top k catalog positions, best first, padded with -1.

    Equal scores follow `tie_rank`, except in a vector channel, where exact ties are rare and
    their order is up to the index.
    """
    if isinstance(channel, VectorChannel):
        starts = range(0, len(requests), VECTOR_BLOCK)
        found = [channel.nearest(requests[slice(start, start + VECTOR_BLOCK)], history, k) for start in starts]
        return np.concatenate(found).astype(np.int32) if found else np.empty((0, k), dtype=np.int32)
    if not isinstance(channel, ScoreChannel):
        raise TypeError(f"{type(channel).__name__} must be a ScoreChannel or a VectorChannel.")
    return _highest_scores(channel, requests, history, tie_rank, k)


def _highest_scores(channel: ScoreChannel, requests: Requests, history: History, tie_rank: np.ndarray,
                    k: int) -> np.ndarray:
    found = np.full((len(requests), k), -1, dtype=np.int32)

    def fill(start: int) -> None:
        scores = channel.score(requests[slice(start, start + BLOCK)], history) - tie_rank * 1e-10
        top = np.argpartition(scores, -k, axis=1)[:, -k:]
        values = np.take_along_axis(scores, top, axis=1)
        order = np.argsort(-values, axis=1, kind="stable")
        offered = np.take_along_axis(values, order, axis=1) > NOT_OFFERED
        found[start:start + BLOCK] = np.where(offered, np.take_along_axis(top, order, axis=1), -1)

    in_threads(fill, range(0, len(requests), BLOCK))
    return found
