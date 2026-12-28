"""Training objectives for the two-tower model.

The model turns requests and videos into vectors. An objective holds the labels and turns those
vectors into a loss, so each stage can train the same model on its own labels.
"""

from typing import Protocol

import numpy as np
import torch
from torch import Tensor
from torch.nn import functional


class Objective(Protocol):
    def loss(self, rows: np.ndarray, users: Tensor, videos: Tensor, bias: Tensor) -> Tensor:
        """Return the mean loss of `users` (one per training row in `rows`) against `videos`."""
        ...


class CatalogSoftmax:
    """Retrieval: pick the long-viewed video out of the whole catalog, with no sampled negatives."""

    def __init__(self, targets: np.ndarray) -> None:
        self.targets = torch.from_numpy(targets.astype(np.int64))

    def loss(self, rows: np.ndarray, users: Tensor, videos: Tensor, bias: Tensor) -> Tensor:
        return functional.cross_entropy(users @ videos.T + bias, self.targets[rows])


class LabelLogLoss:
    """Pre-ranking: predict the observed 0 or 1 label of the one video each request was shown."""

    def __init__(self, shown: np.ndarray, labels: np.ndarray) -> None:
        self.shown = torch.from_numpy(shown.astype(np.int64))
        self.labels = torch.from_numpy(labels.astype(np.float32))

    def loss(self, rows: np.ndarray, users: Tensor, videos: Tensor, bias: Tensor) -> Tensor:
        shown = self.shown[rows]
        scores = (users * videos[shown]).sum(dim=1) + bias[shown]
        return functional.binary_cross_entropy_with_logits(scores, self.labels[rows])
