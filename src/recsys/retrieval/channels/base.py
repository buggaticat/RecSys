"""The interface every retrieval channel implements."""

from abc import ABC, abstractmethod
from typing import ClassVar, Self

import numpy as np

from recsys.data.history import History
from recsys.data.log import Log, Requests

NOT_OFFERED = -np.inf


class Channel(ABC):
    """One source of candidates: fit it on part of the log, then score the catalog per request."""

    name: ClassVar[str]

    @abstractmethod
    def fit(self, log: Log, rows: np.ndarray) -> Self:
        """Learn from the log rows selected by the `rows` mask, and return this channel."""

    @abstractmethod
    def score(self, requests: Requests, history: History) -> np.ndarray:
        """Score every catalog video for each request. Use NOT_OFFERED for videos to leave out."""


def only_positive(scores: np.ndarray) -> np.ndarray:
    """Offer only the videos with some evidence behind them."""
    return np.where(scores > 0, scores.astype(np.float64), NOT_OFFERED)
