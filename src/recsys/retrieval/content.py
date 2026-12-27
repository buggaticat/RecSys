"""Match videos to the topics of a user's earlier long views."""

import csv
import math
from collections import Counter
from pathlib import Path

import numpy as np

from recsys.retrieval.channels import NOT_OFFERED, Popularity, recent_long_views
from recsys.retrieval.log import History, Log, Requests

LEVELS = range(1, 5)


def read_topics(catalog_path: Path, metadata_dir: Path) -> dict[int, dict[str, float]]:
    """Return each video's category names and catalog tags, weighted by category confidence."""
    topics: dict[int, dict[str, float]] = {}
    with catalog_path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, strict=True):
            tags = (tag.strip() for tag in row["tag"].split(","))
            topics[int(row["video_id"])] = {f"tag:{tag}": 1.0 for tag in tags if tag}
    matched = 0
    with (metadata_dir / "video_text.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, strict=True):
            video = topics.get(int(row["video_id"]))
            if video is None:
                continue
            matched += 1
            for level in LEVELS:
                if name := row[f"category_{level}"]:
                    video[f"category_{level}:{name}"] = float(row[f"category_{level}_prob"] or 0)
    if matched != len(topics):
        raise ValueError(f"Category metadata covers {matched} of {len(topics)} catalog videos.")
    return topics


def topic_vectors(video_ids: np.ndarray, topics: dict[int, dict[str, float]]) -> np.ndarray:
    """Return unit vectors in which rarer topics weigh more. A video with no topic is all zeros."""
    used = [topics.get(video, {}) for video in video_ids.tolist()]
    videos_with = Counter(topic for video in used for topic in video)
    column = {topic: index for index, topic in enumerate(sorted(videos_with))}
    vectors = np.zeros((len(used), len(column)), dtype=np.float32)
    for row, video in enumerate(used):
        for topic, weight in video.items():
            vectors[row, column[topic]] = weight * math.log(len(used) / videos_with[topic])
    length = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.divide(vectors, length, out=np.zeros_like(vectors), where=length > 0)


class Content:
    """Score = topic similarity to recent long views * (1 + long views) ** popularity_power.

    Many videos share the same few topics, so topic similarity alone cannot order them.
    """

    name = "content"

    def __init__(self, log: Log, fit_rows: np.ndarray, topics: dict[int, dict[str, float]],
                 popularity_power: float = 0.5, recent: int = 50, half_life: float = 20.0) -> None:
        self.recent, self.half_life = recent, half_life
        self.vectors = topic_vectors(log.video_ids, topics)
        self.prior = (1.0 + Popularity(log, fit_rows).long_views) ** popularity_power

    def score(self, requests: Requests, history: History) -> np.ndarray:
        watched, weights = recent_long_views(requests, history, self.recent, self.half_life)
        scores = (weights @ self.vectors[watched] @ self.vectors.T) * self.prior
        scores[scores <= 0] = NOT_OFFERED
        return scores
