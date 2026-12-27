"""Exact top-k search over a channel's scores, under the rules every channel shares."""

import numpy as np

from recsys.data.history import History, expand
from recsys.data.log import Log, Requests
from recsys.parallel import in_threads
from recsys.retrieval.channels.base import NOT_OFFERED, Channel

BLOCK = 256


def top_k(channel: Channel, requests: Requests, log: Log, history: History, tie_rank: np.ndarray,
          k: int, shown: History | None = None) -> np.ndarray:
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

    in_threads(fill, range(0, len(requests), BLOCK))
    return found
