"""Training objectives for the two-tower model.

The model turns requests and videos into vectors. An objective holds the labels, chooses which videos
to score, and returns a loss, so each stage can train the same model on its own labels.
"""

from collections.abc import Callable
from typing import Protocol

import numpy as np
import torch
from torch import Tensor
from torch.nn import functional

EncodeVideos = Callable[[Tensor], Tensor]


class Objective(Protocol):
    def loss(self, rows: np.ndarray, users: Tensor, encode_videos: EncodeVideos, temperature: float) -> Tensor:
        """Return the mean loss of `users`, one vector per training request in `rows`."""
        ...


class SampledSoftmax:
    """Retrieval: pick the long-viewed video out of the batch's other targets and some random videos.

    Popular videos turn up in batches more often, so without a correction the model would learn to
    avoid them. Each score is lowered by the log of how likely its video was to be a candidate (logQ).
    Once `random_videos` covers the catalog, every video is a candidate and this is a full softmax.
    """

    def __init__(self, targets: np.ndarray, users: np.ndarray, catalog: int, random_videos: int, seed: int) -> None:
        self.targets, self.users, self.catalog = targets, users, catalog
        self.random_videos = min(random_videos, catalog)
        self.share = np.bincount(targets, minlength=catalog) / len(targets)
        self._rng = np.random.default_rng(seed)

    def loss(self, rows: np.ndarray, users: Tensor, encode_videos: EncodeVideos, temperature: float) -> Tensor:
        target = self.targets[rows]
        drawn = self._rng.choice(self.catalog, self.random_videos, replace=False, shuffle=False)
        candidates = np.union1d(target, drawn)
        column = np.searchsorted(candidates, target)
        missed_by_batch = np.exp(-len(rows) * self.share[candidates])
        chance = 1 - missed_by_batch * (1 - self.random_videos / self.catalog)
        # A person's other long views in this batch are not wrong answers.
        _, person = np.unique(self.users[rows], return_inverse=True)
        liked = np.zeros((person.max() + 1, len(candidates)), dtype=bool)
        liked[person, column] = True
        device = users.device
        column, person = torch.from_numpy(column).to(device), torch.from_numpy(person).to(device)
        hidden = torch.from_numpy(liked).to(device)[person]
        hidden[torch.arange(len(rows), device=device), column] = False
        videos = encode_videos(torch.from_numpy(candidates).to(device))
        with torch.autocast(device.type, enabled=False):
            scores = users @ videos.T / temperature - torch.from_numpy(np.log(chance)).float().to(device)
            return functional.cross_entropy(scores.masked_fill(hidden, -torch.inf), column)


class LabelLogLoss:
    """Pre-ranking: predict the observed 0 or 1 label of the one video each request was shown."""

    def __init__(self, shown: np.ndarray, labels: np.ndarray) -> None:
        self.shown = torch.from_numpy(shown.astype(np.int64))
        self.labels = torch.from_numpy(labels.astype(np.float32))

    def loss(self, rows: np.ndarray, users: Tensor, encode_videos: EncodeVideos, temperature: float) -> Tensor:
        videos = encode_videos(self.shown[rows].to(users.device))
        with torch.autocast(users.device.type, enabled=False):
            scores = (users * videos).sum(dim=1) / temperature
            return functional.binary_cross_entropy_with_logits(scores, self.labels[rows].to(users.device))
