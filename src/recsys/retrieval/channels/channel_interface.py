"""The interfaces that retrieval channels implement."""

from abc import ABC, abstractmethod
from typing import ClassVar, Self

import numpy as np

from recsys.data.impression_log import Log, Requests
from recsys.data.watch_history import History

NOT_OFFERED = -np.inf


class Channel(ABC):
    """One source of candidates: fit it on part of the log, then search it per request."""

    name: ClassVar[str]

    @abstractmethod
    def fit(self, log: Log, rows: np.ndarray) -> Self:
        """Learn from the log rows selected by the `rows` mask, and return this channel."""


class ScoreChannel(Channel):
    """A channel that gives every catalog video a score."""

    @abstractmethod
    def score(self, requests: Requests, history: History) -> np.ndarray:
        """Score every catalog video for each request. Use NOT_OFFERED for videos to leave out."""


class VectorChannel(Channel):
    """A channel that finds the videos whose vectors best match the user's, through a vector index."""

    @abstractmethod
    def nearest(self, requests: Requests, history: History, count: int) -> np.ndarray:
        """Return `count` catalog positions per request, best first, or -1s if there is nothing to offer."""


def only_positive(scores: np.ndarray) -> np.ndarray:
    """Offer only the videos with some evidence behind them."""
    return np.where(scores > 0, scores.astype(np.float64), NOT_OFFERED)
