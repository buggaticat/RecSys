"""Training objectives for the two-tower model.

The model turns requests and videos into vectors. An objective holds the supervision, scores
those vectors, and returns gradients, so each stage can train the same model on its own labels.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from recsys.parallel import WORKERS, in_threads

SCORE_ROWS = 256


@dataclass(frozen=True)
class ScoreGradients:
    """The mean loss over a batch and its gradient for each input."""

    loss: float
    users: np.ndarray
    videos: np.ndarray
    bias: np.ndarray


class Objective(Protocol):
    def gradients(self, rows: np.ndarray, users: np.ndarray, videos: np.ndarray, bias: np.ndarray) -> ScoreGradients:
        """Score `users` (one per training row in `rows`) against every video in `videos`."""
        ...


class CatalogSoftmax:
    """Retrieval: pick the long-viewed video out of the whole catalog, with no sampled negatives."""

    def __init__(self, targets: np.ndarray) -> None:
        self.targets = targets

    def gradients(self, rows: np.ndarray, users: np.ndarray, videos: np.ndarray, bias: np.ndarray) -> ScoreGradients:
        to_users, to_videos, to_bias = np.empty_like(users), np.zeros_like(videos), np.zeros_like(bias)
        loss = 0.0
        # Reuse one small buffer: scores for a whole batch would take about 60 MB.
        buffer = np.empty((min(SCORE_ROWS, len(users)), len(videos)), dtype=users.dtype)
        for start in range(0, len(users), SCORE_ROWS):
            block = slice(start, min(start + SCORE_ROWS, len(users)))
            error = np.matmul(users[block], videos.T, out=buffer[:block.stop - start])
            _softmax_in_place(error, bias)
            target = np.arange(len(error)), self.targets[rows[block]]
            loss -= float(np.log(np.maximum(error[target], 1e-30)).sum())
            error[target] -= 1  # The gradient of the summed loss with respect to each score.
            to_users[block] = error @ videos
            to_videos += error.T @ users[block]
            to_bias += error.sum(axis=0)
        for total in (to_users, to_videos, to_bias):
            total /= len(users)
        return ScoreGradients(loss / len(users), to_users, to_videos, to_bias)


class LabelLogLoss:
    """Pre-ranking: predict the observed 0 or 1 label of the one video each request was shown."""

    def __init__(self, shown: np.ndarray, labels: np.ndarray) -> None:
        self.shown, self.labels = shown, labels

    def gradients(self, rows: np.ndarray, users: np.ndarray, videos: np.ndarray, bias: np.ndarray) -> ScoreGradients:
        shown, labels = self.shown[rows], self.labels[rows].astype(users.dtype)
        scores = (users * videos[shown]).sum(axis=1) + bias[shown]
        loss = float((np.logaddexp(0, scores) - labels * scores).mean())
        error = (1 / (1 + np.exp(-scores)) - labels) / len(rows)
        to_videos, to_bias = np.zeros_like(videos), np.zeros_like(bias)
        np.add.at(to_videos, shown, error[:, None] * users)
        np.add.at(to_bias, shown, error)
        return ScoreGradients(loss, error[:, None] * videos[shown], to_videos, to_bias)


def _softmax_in_place(scores: np.ndarray, bias: np.ndarray) -> None:
    """Add the bias, then normalize each row. Threads share no rows, so they cannot change the result."""

    def normalize(rows: np.ndarray) -> None:
        rows += bias
        rows -= rows.max(axis=1, keepdims=True)
        np.exp(rows, out=rows)
        rows /= rows.sum(axis=1, keepdims=True)

    in_threads(normalize, np.array_split(scores, min(len(scores), WORKERS)))
