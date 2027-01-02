"""Recommend what the most people long-viewed."""

import numpy as np

from recsys.data.impression_log import Log, Requests
from recsys.data.watch_history import History
from recsys.retrieval.channels.channel_interface import ScoreChannel


def long_view_counts(log: Log, rows: np.ndarray) -> np.ndarray:
    """Count long views per catalog video."""
    return np.bincount(log.item[rows & log.long_view & (log.item >= 0)], minlength=log.items)


class Popularity(ScoreChannel):
    """Rank videos by long views in the fitting window, then by ascending video ID."""

    name = "popularity"

    def fit(self, log: Log, rows: np.ndarray) -> "Popularity":
        self.rank = np.empty(log.items, dtype=np.int64)
        self.rank[np.argsort(-long_view_counts(log, rows), kind="stable")] = np.arange(log.items)
        return self

    def score(self, requests: Requests, history: History) -> np.ndarray:
        return np.broadcast_to(-self.rank.astype(np.float64), (len(requests), len(self.rank)))
