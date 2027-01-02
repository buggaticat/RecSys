"""Three ways to fill a page one slot at a time: MMR, DPP, and SSD.

Each slot goes to the video with the best (1 - weight) * score + weight * variety. The methods differ
only in how they measure what a video would add to the variety of the page so far.
"""

from typing import Protocol

import numpy as np

SMALLEST = 1e-10  # Keeps the logarithm finite when a video adds nothing new.


class Variety(Protocol):
    """How much each candidate would add to the page. Arrays are (requests, candidates)."""

    def gain(self) -> np.ndarray:
        ...

    def add(self, picked: np.ndarray) -> None:
        """Put one candidate per request on the page."""
        ...


class MMR:
    """Minus the similarity to the most similar video already picked."""

    def __init__(self, similarity: np.ndarray, window: int) -> None:
        self.similarity, self.row = similarity, np.arange(len(similarity))
        self.closest = np.zeros(similarity.shape[:2])

    def gain(self) -> np.ndarray:
        return -self.closest

    def add(self, picked: np.ndarray) -> None:
        self.closest = np.maximum(self.closest, self.similarity[self.row, picked])


class DPP:
    """The rise in log det(similarity of the picked videos), which drops when any mix of them covers a video.

    Greedy search as in Chen et al., 2018 (https://arxiv.org/abs/1709.05135).
    """

    def __init__(self, similarity: np.ndarray, window: int) -> None:
        self.left = Leftover(similarity)

    def gain(self) -> np.ndarray:
        return np.log(np.maximum(self.left.length() ** 2, SMALLEST))

    def add(self, picked: np.ndarray) -> None:
        self.left.remove(picked)


class SSD:
    """The volume spanned with the last `window` picks, times the volume of the picks so far.

    Sliding spectrum decomposition, Huang et al., 2021 (https://arxiv.org/abs/2107.05204). Adding 1 to
    every similarity is the paper's extra vector element. The volume keeps multiplying down the page,
    so variety counts for less in later slots when the picks are alike.
    """

    def __init__(self, similarity: np.ndarray, window: int) -> None:
        self.left, self.window = Leftover(similarity + 1), window
        self.volume = np.ones((len(similarity), 1))

    def gain(self) -> np.ndarray:
        return self.volume * self.left.length()

    def add(self, picked: np.ndarray) -> None:
        self.volume = self.volume * np.take_along_axis(self.left.length(), picked[:, None], axis=1)
        if len(self.left.removed) == self.window:
            self.left.restore_oldest()
        self.left.remove(picked)


class Leftover:
    """The part of each candidate's vector that the picked videos do not already cover."""

    def __init__(self, products: np.ndarray) -> None:
        """`products` holds every pair's dot product. Any vectors with those products will do."""
        values, directions = np.linalg.eigh(products)
        self.vectors = directions * np.sqrt(np.maximum(values, 0))[:, None, :]
        self.removed: list[tuple[np.ndarray, np.ndarray]] = []

    def length(self) -> np.ndarray:
        return np.linalg.norm(self.vectors, axis=2)

    def remove(self, picked: np.ndarray) -> None:
        direction = self.vectors[np.arange(len(picked)), picked]
        size = np.maximum((direction ** 2).sum(axis=1), SMALLEST)
        share = np.einsum("rcd,rd->rc", self.vectors, direction) / size[:, None]
        self.vectors = self.vectors - share[:, :, None] * direction[:, None, :]
        self.removed.append((share, direction))

    def restore_oldest(self) -> None:
        share, direction = self.removed.pop(0)
        self.vectors = self.vectors + share[:, :, None] * direction[:, None, :]


METHODS: dict[str, type[Variety]] = {"mmr": MMR, "dpp": DPP, "ssd": SSD}


def rerank(method: str, scores: np.ndarray, similarity: np.ndarray, weight: float, slots: int,
           window: int) -> np.ndarray:
    """Return the candidate position in each slot, or -1 when a request runs out of candidates.

    `scores` is (requests, candidates), best first, with -inf for padding. `similarity` is
    (requests, candidates, candidates), from 0 to 1. A weight of 0 keeps the order of the scores.
    Ties go to the earlier candidate.
    """
    if method not in METHODS:
        raise ValueError(f"Choose a method from: {', '.join(METHODS)}.")
    if not 0 <= weight <= 1 or slots < 1 or window < 1:
        raise ValueError("The weight must be from 0 to 1, and slots and window must be positive.")
    relevance, variety = unit_scale(scores), METHODS[method](similarity, window)
    free, row = np.isfinite(scores), np.arange(len(scores))
    page = np.full((len(scores), slots), -1, dtype=np.int64)
    for slot in range(slots):
        value = np.where(free, (1 - weight) * relevance + weight * variety.gain(), -np.inf)
        picked = value.argmax(axis=1)
        page[:, slot] = np.where(free.any(axis=1), picked, -1)
        free[row, picked] = False
        variety.add(picked)
    return page


def unit_scale(scores: np.ndarray) -> np.ndarray:
    """Stretch each request's scores to run from 0 to 1, so one weight means the same for every request."""
    real = np.isfinite(scores)
    low = np.where(real, scores, np.inf).min(axis=1, keepdims=True, initial=np.inf)
    high = np.where(real, scores, -np.inf).max(axis=1, keepdims=True, initial=-np.inf)
    spread = np.where(high > low, high - low, 1)
    return np.where(real, np.where(real, scores, 0) - np.where(np.isfinite(low), low, 0), 0) / spread
