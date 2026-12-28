"""A two-tower model in PyTorch that any stage can train and score with.

Score = user vector . video vector + video bias.

Retrieval trains it with `CatalogSoftmax` and puts `video_vectors` in a search index. Pre-ranking can train a
separate copy with `LabelLogLoss` and call `score_candidates`.
"""

import math
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import torch
from torch import Tensor, nn

from recsys.data.history import History, RecentViews
from recsys.data.log import Requests
from recsys.models.objectives import Objective


@dataclass(frozen=True)
class TwoTowerConfig:
    size: int
    batch: int
    rate: float
    decay: float
    recent_views: int
    half_life: float

    def __post_init__(self) -> None:
        if min(self.size, self.batch, self.recent_views) < 1 or min(self.rate, self.half_life) <= 0 or self.decay < 0:
            raise ValueError("Two-tower settings must be positive. Only decay can be 0.")


class TwoTower(nn.Module):
    """User tower: a weighted sum of learned vectors for recent long views, then a linear layer.

    Video tower: a learned vector per video plus a projection of its fixed features. A request
    with no history has a zero user vector, so only the video bias separates its scores.
    """

    def __init__(self, video_features: np.ndarray, video_bias: np.ndarray, config: TwoTowerConfig, seed: int) -> None:
        super().__init__()
        self.config = config
        self._recent_views = RecentViews(config.recent_views, config.half_life)
        self._rng = np.random.default_rng(seed)
        videos, features = video_features.shape
        self.watched = nn.EmbeddingBag(videos, config.size, mode="sum")
        self.layer = nn.Linear(config.size, config.size, bias=False)
        self.video = nn.Embedding(videos, config.size)
        self.features = nn.Linear(features, config.size, bias=False)
        self.bias = nn.Parameter(torch.tensor(video_bias, dtype=torch.float32))
        self.register_buffer("video_features", torch.tensor(video_features, dtype=torch.float32))
        with torch.no_grad():
            self.watched.weight.copy_(self._small_random(videos))
            self.video.weight.copy_(self._small_random(videos))
        nn.init.eye_(self.layer.weight)
        nn.init.zeros_(self.features.weight)

    def _small_random(self, videos: int) -> Tensor:
        return torch.from_numpy(self._rng.normal(0, 0.1 / math.sqrt(self.config.size), (videos, self.config.size)))

    def encode_users(self, requests: Requests, history: History) -> Tensor:
        owner, viewed, weight = self._recent_views.rows(requests, history)
        length = np.sqrt(np.bincount(owner, weight ** 2, minlength=len(requests)))
        first = np.searchsorted(owner, np.arange(len(requests)))  # Where each request's views start.
        pooled = self.watched(
            torch.from_numpy(viewed.astype(np.int64)), torch.from_numpy(first.astype(np.int64)),
            per_sample_weights=torch.from_numpy((weight / length[owner]).astype(np.float32)))
        return self.layer(pooled)

    def encode_videos(self) -> Tensor:
        return self.video.weight + self.features(self.video_features)

    @torch.inference_mode()
    def user_vectors(self, requests: Requests, history: History) -> np.ndarray:
        """Return vectors whose dot product with `video_vectors` is the whole score, bias included."""
        users = self.encode_users(requests, history)
        return torch.cat([users, torch.ones(len(users), 1)], dim=1).numpy()  # The 1 picks up the video bias.

    @torch.inference_mode()
    def video_vectors(self) -> np.ndarray:
        """Return one vector per catalog video, with its bias as the last number."""
        return torch.cat([self.encode_videos(), self.bias[:, None]], dim=1).numpy()

    @torch.inference_mode()
    def score_candidates(self, requests: Requests, history: History, candidates: np.ndarray) -> np.ndarray:
        """Score one row of candidate videos per request. Padding (-1) scores -inf."""
        chosen = torch.from_numpy(np.maximum(candidates, 0).astype(np.int64))
        users, videos = self.encode_users(requests, history), self.encode_videos()
        scores = torch.einsum("rd,rcd->rc", users, videos[chosen]) + self.bias[chosen]
        return np.where(candidates >= 0, scores.numpy(), -np.inf)

    def train_epochs(self, requests: Requests, history: History, objective: Objective, epochs: int) -> Iterator[float]:
        """Yield the mean loss after each epoch. The model is usable between epochs."""
        optimizer = torch.optim.AdamW([
            {"params": [self.watched.weight, self.video.weight, self.features.weight]},
            {"params": [self.layer.weight, self.bias], "weight_decay": 0.0},
        ], lr=self.config.rate, weight_decay=self.config.decay)
        for _ in range(epochs):
            order = self._rng.permutation(len(requests))
            total = 0.0
            for start in range(0, len(order), self.config.batch):
                rows = order[start:start + self.config.batch]
                loss = objective.loss(rows, self.encode_users(requests[rows], history), self.encode_videos(), self.bias)
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                total += loss.item() * len(rows)
            if not math.isfinite(total):
                raise ValueError("Two-tower training produced a non-finite loss.")
            yield total / len(order)
