"""A two-tower retriever trained on the CPU to predict the next long view."""

import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from recsys.retrieval.channels import NOT_OFFERED, Popularity
from recsys.retrieval.log import History, Log, Requests, expand, long_view_requests

SCORE_ROWS = 256
THREADS = max(1, (os.cpu_count() or 2) // 2)
_POOL = ThreadPoolExecutor(THREADS)


def _softmax_in_place(logits: np.ndarray, bias: np.ndarray) -> None:
    """Add the bias, then normalize each row. Threads share no rows, so they cannot change the result."""

    def normalize(rows: np.ndarray) -> None:
        rows += bias
        rows -= rows.max(axis=1, keepdims=True)
        np.exp(rows, out=rows)
        rows /= rows.sum(axis=1, keepdims=True)

    list(_POOL.map(normalize, np.array_split(logits, min(len(logits), THREADS))))


def _sum_by(group: np.ndarray, rows: np.ndarray, groups: int) -> np.ndarray:
    """Sum rows that share a group number. `group` must be sorted."""
    total = np.zeros((groups, rows.shape[1]), dtype=rows.dtype)
    if len(group):
        first = np.r_[0, np.flatnonzero(np.diff(group)) + 1]
        total[group[first]] = np.add.reduceat(rows, first, axis=0)
    return total


class TwoTower:
    """Score = user vector . video vector + video bias.

    User tower: a decayed, length-normalized sum of learned vectors for recent long views,
    then a learned linear layer. It offers nothing without history, so popularity serves those requests.
    Video tower: a learned vector per video plus a projection of its topics.
    The loss is a softmax over the whole catalog, so no negatives are sampled.
    """

    name = "two_tower"

    def __init__(self, log: Log, fit_rows: np.ndarray, vectors: np.ndarray, size: int = 64, seed: int = 0,
                 recent: int = 50, half_life: float = 20.0) -> None:
        self.recent, self.half_life, self.vectors = recent, half_life, vectors
        rng = np.random.default_rng(seed)
        small = 0.1 / np.sqrt(size)
        popularity = (1.0 + Popularity(log, fit_rows).long_views).astype(np.float32)
        self.weights = {
            "watched": rng.normal(0, small, (log.items, size)).astype(np.float32),
            "layer": np.eye(size, dtype=np.float32),
            "video": rng.normal(0, small, (log.items, size)).astype(np.float32),
            "topic": np.zeros((vectors.shape[1], size), dtype=np.float32),
            "bias": np.log(popularity / popularity.sum()),
        }
        self._moments = {name: (np.zeros_like(value), np.zeros_like(value)) for name, value in self.weights.items()}
        self._steps = 0
        self._rng = rng

    def _pool(self, requests: Requests, history: History) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return pooled history vectors, plus the (request, video, weight) rows they came from."""
        start, stop = history.before(requests, last=self.recent)
        owner, offset = expand(start, stop)
        weight = 0.5 ** ((stop[owner] - 1 - offset) / self.half_life)
        length = np.sqrt(np.bincount(owner, weight ** 2, minlength=len(requests)))
        watched = self.weights["watched"]
        weight = (weight / length[owner]).astype(watched.dtype)[:, None]
        viewed = history.item[offset]
        return _sum_by(owner, watched[viewed] * weight, len(requests)), owner, viewed, weight

    def _videos(self) -> np.ndarray:
        return self.weights["video"] + self.vectors @ self.weights["topic"]

    def score(self, requests: Requests, history: History) -> np.ndarray:
        pooled, owner, *_ = self._pool(requests, history)
        scores = (pooled @ self.weights["layer"] @ self._videos().T + self.weights["bias"]).astype(np.float64)
        scores[np.bincount(owner, minlength=len(requests)) == 0] = NOT_OFFERED
        return scores

    def gradients(self, requests: Requests, history: History) -> tuple[float, dict[str, np.ndarray]]:
        """Return the mean softmax loss and its gradient for every weight."""
        pooled, owner, viewed, weight = self._pool(requests, history)
        user = pooled @ self.weights["layer"]
        videos, bias = self._videos(), self.weights["bias"]
        to_user, to_video, to_bias = np.empty_like(user), np.zeros_like(videos), np.zeros_like(bias)
        loss = 0.0
        # Reuse one small buffer: scores for a whole batch would take about 60 MB.
        buffer = np.empty((min(SCORE_ROWS, len(user)), len(videos)), dtype=user.dtype)
        for start in range(0, len(user), SCORE_ROWS):
            rows = slice(start, min(start + SCORE_ROWS, len(user)))
            error = np.matmul(user[rows], videos.T, out=buffer[:rows.stop - start])
            _softmax_in_place(error, bias)
            target = np.arange(len(error)), requests.target[rows]
            loss -= float(np.log(np.maximum(error[target], 1e-30)).sum())
            error[target] -= 1  # The gradient of the summed loss with respect to each score.
            to_user[rows] = error @ videos
            to_video += error.T @ user[rows]
            to_bias += error.sum(axis=0)
        for total in (to_user, to_video, to_bias):
            total /= len(user)
        to_pooled = to_user @ self.weights["layer"].T
        by_video = np.argsort(viewed, kind="stable")
        to_watched = _sum_by(viewed[by_video], (to_pooled[owner] * weight)[by_video], len(videos))
        return loss / len(user), {
            "watched": to_watched, "layer": pooled.T @ to_user,
            "video": to_video, "topic": self.vectors.T @ to_video, "bias": to_bias,
        }

    def train(self, requests: Requests, history: History, epochs: int, batch: int = 2048,
              rate: float = 3e-3, decay: float = 1e-2) -> Iterator[float]:
        """Run Adam with decoupled weight decay, yielding the mean loss after each epoch."""
        for _ in range(epochs):
            order = self._rng.permutation(len(requests))
            total = 0.0
            for start in range(0, len(order), batch):
                rows = order[start:start + batch]
                loss, gradients = self.gradients(requests[rows], history)
                total += loss * len(rows)
                self._steps += 1
                list(_POOL.map(lambda name: self._update(name, gradients[name], rate, decay), gradients))
            if not np.isfinite(total):
                raise ValueError("Two-tower training produced a non-finite loss.")
            yield total / len(order)

    def _update(self, name: str, gradient: np.ndarray, rate: float, decay: float) -> None:
        mean, square = self._moments[name]
        mean *= 0.9
        mean += 0.1 * gradient
        square *= 0.999
        gradient *= gradient
        gradient *= 0.001
        square += gradient
        step = np.sqrt(square / (1 - 0.999 ** self._steps))
        step += 1e-8
        np.divide(mean, step, out=step)
        step *= rate / (1 - 0.9 ** self._steps)
        if name in ("watched", "video", "topic"):
            self.weights[name] *= 1 - rate * decay
        self.weights[name] -= step


def training_requests(log: Log, fit_rows: np.ndarray) -> tuple[Requests, History]:
    """Treat each training long view with an earlier one as a request that sees only those earlier views."""
    requests, history = long_view_requests(log, fit_rows & (log.item >= 0)), History(log, log.long_view & fit_rows)
    start, stop = history.before(requests)
    return requests[stop > start], history
