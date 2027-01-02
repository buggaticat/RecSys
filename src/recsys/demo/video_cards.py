"""Precompute the ranked, eligible video cards that the demo serves."""

import csv
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from recsys.data.captions_and_categories import read_video_text
from recsys.data.interest_topics import BY_ID, TOPIC_VERSION, video_topics
from recsys.serving.popularity_feed import eligible_popularity

# Official account mentions carry a platform ID, for example "@快手热点(O40300129)".
_ACCOUNT_ID = re.compile(r"\(O\d+\)")


@dataclass(frozen=True, slots=True)
class Video:
    video_id: int
    training_long_views: int
    caption: str
    cover_text: str
    duration_ms: int | None
    creator_id: int
    topics: tuple[str, ...]


@dataclass(frozen=True)
class Bundle:
    id: str
    as_of: str
    videos: tuple[Video, ...]  # Most popular first.
    by_id: dict[int, Video]
    topic_counts: Counter[str]


def build_bundle(splits_dir: Path, catalog_path: Path, popularity_run: Path,
                 metadata_dir: Path, as_of: date, output: Path) -> dict:
    if output.exists():
        raise FileExistsError(f"Output file already exists: {output}")
    manifest = json.loads((metadata_dir / "manifest.json").read_text(encoding="utf-8"))
    text_path = metadata_dir / "video_text.csv"
    for path, expected in ((catalog_path, manifest.get("catalog_sha256")),
                           (text_path, manifest.get("video_text_sha256"))):
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"{path.name} differs from the fetched metadata record.")

    ranked = eligible_popularity(splits_dir, catalog_path, popularity_run, as_of)
    if not ranked:
        raise ValueError("No eligible videos for this date.")
    with catalog_path.open(encoding="utf-8-sig", newline="") as stream:
        creators = {int(row["video_id"]): int(row["author_id"]) for row in csv.DictReader(stream)}
    text = {int(row["video_id"]): row for row in read_video_text(text_path)}

    videos = []
    for video_id, score in ranked:
        row = text[video_id]
        videos.append({
            "video_id": video_id, "training_long_views": score,
            "caption": _ACCOUNT_ID.sub("", row["caption"]).strip(), "cover_text": row["cover_text"],
            "duration_ms": int(row["duration_ms"]) if row["duration_ms"] else None,
            "creator_id": creators[video_id], "topics": video_topics(row),
        })
    content = {
        "schema_version": 1, "dataset": "KuaiRand-Pure", "as_of": as_of.isoformat(),
        "ranking": "training_long_view_count", "topic_version": TOPIC_VERSION,
        "metadata_sha256": manifest["video_text_sha256"], "videos": videos,
    }
    payload = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
    output.parent.mkdir(parents=True, exist_ok=True)
    pending = output.with_name(f".{output.name}.pending")
    pending.write_text(payload, encoding="utf-8", newline="\n")
    pending.rename(output)
    return {
        "bundle": load_bundle(output).id, "as_of": content["as_of"], "eligible_videos": len(videos),
        "without_caption": sum(not video["caption"] for video in videos),
        "without_topic": sum(not video["topics"] for video in videos),
        "topics": len({topic for video in videos for topic in video["topics"]}),
    }


def load_bundle(path: Path) -> Bundle:
    raw = path.read_bytes()
    content = json.loads(raw)
    if content.get("schema_version") != 1 or content.get("topic_version") != TOPIC_VERSION:
        raise ValueError(f"{path.name} was built by a different version. Run build-demo again.")
    videos = tuple(Video(**{**video, "topics": tuple(video["topics"])}) for video in content["videos"])
    counts = Counter(topic for video in videos for topic in video.topics)
    if unknown := counts.keys() - BY_ID.keys():
        raise ValueError(f"{path.name} contains unknown topics: {sorted(unknown)}")
    return Bundle(hashlib.sha256(raw).hexdigest()[:12], content["as_of"], videos,
                  {video.video_id: video for video in videos}, counts)
