"""A two-tower model that any stage can train and score with.

Score = user vector . video vector + video bias.

Retrieval trains it with `CatalogSoftmax` and calls `score_catalog`. Pre-ranking can train a
separate copy with `LabelLogLoss` and call `score_candidates`.
"""

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from recsys.data.history import History, RecentViews
from recsys.data.log import Requests
from recsys.models.adam import Adam
from recsys.models.objectives import Objective


@dataclass(frozen=True)
class TwoTowerConfig:
    size: int = 64
    batch: int = 2048
    rate: float = 3e-3
    decay: float = 1e-2
    seed: int = 0
    recent_views: RecentViews = RecentViews()


class TwoTower:
    """User tower: a weighted sum of learned vectors for recent long views, then a linear layer.

    Video tower: a learned vector per video plus a projection of its fixed features. A request
    with no history has a zero user vector, so only the video bias separates its scores.
    """

    def __init__(self, video_features: np.ndarray, video_bias: np.ndarray,
                 config: TwoTowerConfig = TwoTowerConfig()) -> None:
        self.config, self.video_features = config, video_features
        self._rng = np.random.default_rng(config.seed)
        videos, size = len(video_features), config.size
        self.weights = {
            "watched": self._small_random(videos, size),
            "layer": np.eye(size, dtype=np.float32),
            "video": self._small_random(videos, size),
            "features": np.zeros((video_features.shape[1], size), dtype=np.float32),
            "bias": video_bias.astype(np.float32),
        }
        self._optimizer = Adam(self.weights, config.rate, config.decay, decayed=("watched", "video", "features"))

    def _small_random(self, *shape: int) -> np.ndarray:
        return self._rng.normal(0, 0.1 / np.sqrt(self.config.size), shape).astype(np.float32)

    def encode_users(self, requests: Requests, history: History) -> np.ndarray:
        return self._pool(requests, history)[0] @ self.weights["layer"]

    def encode_videos(self) -> np.ndarray:
        return self.weights["video"] + self.video_features @ self.weights["features"]

    def score_catalog(self, requests: Requests, history: History) -> np.ndarray:
        """Score every video for each request."""
        return self.encode_users(requests, history) @ self.encode_videos().T + self.weights["bias"]

    def score_candidates(self, requests: Requests, history: History, candidates: np.ndarray) -> np.ndarray:
        """Score one row of candidate videos per request. Padding (-1) scores -inf."""
        users, videos = self.encode_users(requests, history), self.encode_videos()
        scores = np.einsum("rd,rcd->rc", users, videos[candidates]) + self.weights["bias"][candidates]
        return np.where(candidates >= 0, scores, -np.inf)

    def train(self, requests: Requests, history: History, objective: Objective, epochs: int) -> Iterator[float]:
        """Yield the mean loss after each epoch. The model is usable between epochs."""
        for _ in range(epochs):
            order = self._rng.permutation(len(requests))
            total = 0.0
            for start in range(0, len(order), self.config.batch):
                rows = order[start:start + self.config.batch]
                loss, gradients = self.gradients(requests, history, objective, rows)
                self._optimizer.step(gradients)
                total += loss * len(rows)
            if not np.isfinite(total):
                raise ValueError("Two-tower training produced a non-finite loss.")
            yield total / len(order)

    def gradients(self, requests: Requests, history: History, objective: Objective,
                  rows: np.ndarray) -> tuple[float, dict[str, np.ndarray]]:
        """Return the mean loss over `rows` and its gradient for every weight."""
        pooled, owner, viewed, weight = self._pool(requests[rows], history)
        user, layer = pooled @ self.weights["layer"], self.weights["layer"]
        scored = objective.gradients(rows, user, self.encode_videos(), self.weights["bias"])
        to_pooled = scored.users @ layer.T
        by_video = np.argsort(viewed, kind="stable")
        return scored.loss, {
            "watched": _sum_by(viewed[by_video], (to_pooled[owner] * weight)[by_video], len(self.video_features)),
            "layer": pooled.T @ scored.users,
            "video": scored.videos,
            "features": self.video_features.T @ scored.videos,
            "bias": scored.bias,
        }

    def _pool(self, requests: Requests, history: History) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return length-normalized history vectors, plus the (request, video, weight) rows behind them."""
        owner, viewed, weight = self.config.recent_views.rows(requests, history)
        length = np.sqrt(np.bincount(owner, weight ** 2, minlength=len(requests)))
        watched = self.weights["watched"]
        weight = (weight / length[owner]).astype(watched.dtype)[:, None]
        return _sum_by(owner, watched[viewed] * weight, len(requests)), owner, viewed, weight


def _sum_by(group: np.ndarray, rows: np.ndarray, groups: int) -> np.ndarray:
    """Sum rows that share a group number. `group` must be sorted."""
    total = np.zeros((groups, rows.shape[1]), dtype=rows.dtype)
    if len(group):
        first = np.r_[0, np.flatnonzero(np.diff(group)) + 1]
        total[group[first]] = np.add.reduceat(rows, first, axis=0)
    return total
