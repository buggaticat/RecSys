"""The file of scored candidates that a ranker hands to re-ranking."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from recsys.data.impression_log import Log, Requests, long_view_requests
from recsys.data.splits import VALIDATION, WINDOWS

FILE = "candidates.npz"


@dataclass(frozen=True)
class Candidates:
    """Scored videos for each request, best first. Padding is video -1 with a score of -inf."""

    impression_id: np.ndarray
    video_id: np.ndarray
    score: np.ndarray

    def __post_init__(self) -> None:
        if (self.video_id.ndim != 2 or self.video_id.shape != self.score.shape
                or len(self.impression_id) != len(self.score)):
            raise ValueError("Candidates need one row of videos and scores per request.")
        if not (np.isfinite(self.score) == (self.video_id >= 0)).all() or np.isnan(self.score).any():
            raise ValueError("Every candidate needs a finite score, and padding needs -inf.")
        if (self.score[:, :-1] < self.score[:, 1:]).any():
            raise ValueError("Candidates must be sorted by score, best first.")
        ordered = np.sort(self.video_id, axis=1)
        if ((ordered[:, 1:] == ordered[:, :-1]) & (ordered[:, 1:] >= 0)).any():
            raise ValueError("A request lists the same candidate twice.")

    def save(self, path: Path) -> None:
        np.savez_compressed(path, impression_id=self.impression_id.astype("S"), video_id=self.video_id,
                            score=self.score)

    @classmethod
    def load(cls, path: Path) -> "Candidates":
        with np.load(path) as saved:
            return cls(saved["impression_id"].astype(str), saved["video_id"], saved["score"])


def validation_requests(log: Log) -> Requests:
    return long_view_requests(log, log.window(*WINDOWS[VALIDATION][1:]))


def catalog_positions(catalog: np.ndarray, videos: np.ndarray) -> np.ndarray:
    """Turn video IDs into catalog positions, keeping -1 as padding."""
    place = np.searchsorted(catalog, videos).clip(max=len(catalog) - 1)
    if ((catalog[place] != videos) & (videos >= 0)).any():
        raise ValueError("A candidate is missing from the catalog.")
    return np.where(videos >= 0, place, -1)
