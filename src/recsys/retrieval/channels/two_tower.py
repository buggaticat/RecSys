"""Retrieve with a two-tower model trained to pick the next long view."""

from collections.abc import Iterator
from dataclasses import dataclass

import faiss
import numpy as np

from recsys.data.impression_log import Log, Requests, long_view_requests
from recsys.data.video_inputs import VideoInputs
from recsys.data.watch_history import History
from recsys.models.two_tower import TwoTower, TwoTowerConfig
from recsys.models.two_tower_objectives import SampledSoftmax
from recsys.retrieval.channels.channel_interface import VectorChannel
from recsys.retrieval.channels.popularity import long_view_counts


@dataclass(frozen=True)
class TwoTowerChannelConfig(TwoTowerConfig):
    random_videos: int
    max_epochs: int  # Every epoch up to this one is tried on the tuning days, and the best is kept.
    index: str  # A FAISS index_factory description.
    index_search: str  # FAISS search settings for that index, or empty.

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.max_epochs < 1 or self.random_videos < 0:
            raise ValueError("Two-tower max_epochs must be positive and random_videos cannot be negative.")


class TwoTowerChannel(VectorChannel):
    """Offer nothing to a request without history, so popularity serves it instead."""

    name = "two_tower"

    def __init__(self, videos: VideoInputs, config: TwoTowerChannelConfig, seed: int, epochs: int) -> None:
        self.videos, self.config, self.seed, self.epochs = videos, config, seed, epochs

    def fit(self, log: Log, rows: np.ndarray) -> "TwoTowerChannel":
        for _ in self.fit_by_epoch(log, rows):
            pass
        return self

    def fit_by_epoch(self, log: Log, rows: np.ndarray) -> Iterator["TwoTowerChannel"]:
        """Yield this channel after each epoch, so a caller can choose when to stop."""
        self.model = TwoTower(self.videos, long_view_counts(log, rows), self.config, self.seed)
        # Each training long view is a request that sees only strictly earlier long views.
        requests, history = long_view_requests(log, rows & (log.item >= 0)), History(log, log.long_view & rows)
        requests = requests[history.exists_for(requests)]
        objective = SampledSoftmax(requests.target, requests.user, log.items, self.config.random_videos, self.seed)
        for _ in self.model.train_epochs(requests, history, objective, self.epochs):
            self.index = self._build_index(self.model.video_vectors())
            yield self

    def _build_index(self, vectors: np.ndarray) -> faiss.Index:
        index = faiss.index_factory(vectors.shape[1], self.config.index, faiss.METRIC_INNER_PRODUCT)
        if self.config.index_search:
            faiss.ParameterSpace().set_index_parameters(index, self.config.index_search)
        if not index.is_trained:
            index.train(vectors)
        index.add(vectors)
        return index

    def nearest(self, requests: Requests, history: History, count: int) -> np.ndarray:
        near = self.index.search(self.model.user_vectors(requests, history), count)[1]
        near[~history.exists_for(requests)] = -1
        return near
