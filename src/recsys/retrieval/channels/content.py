"""Recommend popular videos on the topics a user has been watching."""

import numpy as np

from recsys.data.impression_log import Log, Requests
from recsys.data.watch_history import History, RecentViews
from recsys.retrieval.channels.channel_interface import ScoreChannel, only_positive
from recsys.retrieval.channels.popularity import long_view_counts


class Content(ScoreChannel):
    """Score = topic similarity to recent long views * (1 + long views) ** popularity_power.

    Many videos share the same few topics, so topic similarity alone cannot order them.
    """

    name = "content"

    def __init__(self, topics: np.ndarray, popularity_power: float = 0.5,
                 recent_views: RecentViews = RecentViews()) -> None:
        self.topics, self.popularity_power, self.recent_views = topics, popularity_power, recent_views

    def fit(self, log: Log, rows: np.ndarray) -> "Content":
        self.prior = (1.0 + long_view_counts(log, rows)) ** self.popularity_power
        return self

    def score(self, requests: Requests, history: History) -> np.ndarray:
        watched, weights = self.recent_views.matrix(requests, history)
        return only_positive((weights @ self.topics[watched] @ self.topics.T) * self.prior)
