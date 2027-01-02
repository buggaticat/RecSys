"""Turn category names and catalog tags into one vector per video."""

import csv
import math
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

import numpy as np

from recsys.data.interest_topics import MIN_PROBABILITY

LEVELS = range(1, 5)
MAIN_CATEGORY = "category_1:"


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


def main_categories(video_ids: np.ndarray, topics: Mapping[int, Mapping[str, float]]) -> np.ndarray:
    """Number each video's broadest category from 1. 0 means there is none that the classifier was sure about."""
    main = [next((name for name, sure in topics[video].items()
                  if name.startswith(MAIN_CATEGORY) and sure >= MIN_PROBABILITY), "") for video in video_ids.tolist()]
    codes = {name: code for code, name in enumerate(sorted(set(main) - {""}), start=1)} | {"": 0}
    return np.array([codes[name] for name in main])
