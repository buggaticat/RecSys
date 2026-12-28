"""Retrieve with a two-tower model trained to pick the next long view from the catalog."""

from collections.abc import Iterator
from dataclasses import dataclass

import faiss
import numpy as np

from recsys.data.history import History
from recsys.data.log import Log, Requests, long_view_requests
from recsys.models.objectives import CatalogSoftmax
from recsys.models.two_tower import TwoTower, TwoTowerConfig
from recsys.retrieval.channels.base import VectorChannel
from recsys.retrieval.channels.popularity import long_view_counts


@dataclass(frozen=True)
class TwoTowerChannelConfig(TwoTowerConfig):
    max_epochs: int  # Every epoch up to this one is tried on the tuning days, and the best is kept.

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.max_epochs < 1:
            raise ValueError("Two-tower max_epochs must be positive.")


class TwoTowerChannel(VectorChannel):
    """Offer nothing to a request without history, so popularity serves it instead."""

    name = "two_tower"

    def __init__(self, topics: np.ndarray, config: TwoTowerConfig, seed: int, epochs: int) -> None:
        self.topics, self.config, self.seed, self.epochs = topics, config, seed, epochs

    def fit(self, log: Log, rows: np.ndarray) -> "TwoTowerChannel":
        for _ in self.fit_by_epoch(log, rows):
            pass
        return self

    def fit_by_epoch(self, log: Log, rows: np.ndarray) -> Iterator["TwoTowerChannel"]:
        """Yield this channel after each epoch, so a caller can choose when to stop."""
        views = (1.0 + long_view_counts(log, rows)).astype(np.float32)
        self.model = TwoTower(self.topics, np.log(views / views.sum()), self.config, self.seed)
        # Each training long view is a request that sees only strictly earlier long views.
        requests, history = long_view_requests(log, rows & (log.item >= 0)), History(log, log.long_view & rows)
        requests = requests[history.exists_for(requests)]
        for _ in self.model.train_epochs(requests, history, CatalogSoftmax(requests.target), self.epochs):
            vectors = self.model.video_vectors()
            self.index = faiss.IndexFlatIP(vectors.shape[1])  # Exact: compares the user with every video.
            self.index.add(vectors)
            yield self

    def nearest(self, requests: Requests, history: History, count: int) -> np.ndarray:
        near = self.index.search(self.model.user_vectors(requests, history), count)[1]
        near[~history.exists_for(requests)] = -1
        return near
