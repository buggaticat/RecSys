"""How alike two videos are: the same main category, the same creator, and similar labels."""

from collections.abc import Mapping
from dataclasses import astuple, dataclass

import numpy as np

from recsys.data.video_categories import main_categories, topic_vectors


@dataclass(frozen=True)
class SimilarityWeights:
    """How much each kind of likeness counts. They add up to 1, so similarity runs from 0 to 1."""

    topic: float
    creator: float
    content: float

    def __post_init__(self) -> None:
        if min(astuple(self)) < 0 or abs(sum(astuple(self)) - 1) > 1e-9:
            raise ValueError("Similarity weights cannot be negative and must add up to 1.")


@dataclass(frozen=True)
class VideoTraits:
    """One row per catalog video. In `topic` and `creator`, 0 means unknown."""

    topic: np.ndarray
    creator: np.ndarray
    content: np.ndarray  # Unit vectors of categories and tags, in which rarer labels weigh more.

    @classmethod
    def build(cls, video_ids: np.ndarray, topics: Mapping[int, Mapping[str, float]],
              authors: Mapping[int, int]) -> "VideoTraits":
        """`authors` uses -1 for a missing creator."""
        creators = np.array([authors[video] for video in video_ids.tolist()], dtype=np.int64)
        return cls(main_categories(video_ids, topics), creators + 1, topic_vectors(video_ids, topics))

    def similarity(self, videos: np.ndarray, weights: SimilarityWeights) -> np.ndarray:
        """Compare every pair within each row of catalog positions. Padding (-1) is like nothing but itself."""
        content = np.where(videos[:, :, None] >= 0, self.content[videos], 0)
        alike = weights.content * (content @ content.transpose(0, 2, 1)).astype(np.float64)
        for weight, trait in ((weights.topic, self.topic), (weights.creator, self.creator)):
            alike += weight * same(np.where(videos >= 0, trait[videos], 0))
        diagonal = np.arange(videos.shape[1])
        alike[:, diagonal, diagonal] = 1
        return alike


def same(values: np.ndarray) -> np.ndarray:
    """Mark the pairs in each row that share a known value."""
    return (values[:, :, None] == values[:, None, :]) & (values[:, :, None] > 0)
