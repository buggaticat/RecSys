"""Run the retrieval channel comparison on standard validation and publish the result."""

import csv
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path
from time import perf_counter

import faiss
import numpy as np
import scipy
import torch

from recsys.data.impression_log import read_log
from recsys.data.splits import TRAIN, VALIDATION
from recsys.data.video_categories import read_topics, topic_vectors
from recsys.data.video_inputs import VideoInputs, read_video_inputs
from recsys.data.watch_history import RecentViews
from recsys.retrieval.channel_comparison import CandidateConfig, ExperimentResult, RetrievalConfig, RetrievalExperiment
from recsys.retrieval.channel_tuning import EpochSearch, GridSearch, Search
from recsys.retrieval.channels.content import Content
from recsys.retrieval.channels.itemcf import ItemCF, ItemCFConfig
from recsys.retrieval.channels.popularity import Popularity
from recsys.retrieval.channels.two_tower import TwoTowerChannel, TwoTowerChannelConfig
from recsys.run_folders import InputFiles, fingerprint, publish_directory, require_new, source_fingerprints, write_json

CHANNELS = ("popularity", "itemcf", "content", "two_tower")
RULES = (
    "`recall` compares every run at one fixed list size, k. `pool` is everything the channels hand over, "
    "merged and then filtered, so it grows with each channel. The filter hides videos that are not out yet or "
    "were marked not interested. It also hides videos that were long-viewed before or shown within "
    "skipped_return_hours, unless the run says repeats are allowed. History is strictly earlier than the request. Settings and quotas are chosen "
    "on the last training days, then models are refitted on all of training."
)


@dataclass(frozen=True)
class ChannelConfigs:
    """The sections of configs/retrieval.yaml. Content still keeps its settings in Python."""

    candidates: CandidateConfig
    itemcf: ItemCFConfig
    two_tower: TwoTowerChannelConfig


def channel_searches(topics: np.ndarray, videos: VideoInputs, configs: ChannelConfigs, seed: int) -> dict[str, Search]:
    """Say how to tune each channel. Add a new channel here and to CHANNELS."""
    itemcf = partial(ItemCF, watched_power=configs.itemcf.watched_power,
                     recent_views=RecentViews(configs.itemcf.recent_views, configs.itemcf.half_life))
    two_tower = partial(TwoTowerChannel, videos, configs.two_tower, seed)
    return {
        "popularity": GridSearch(Popularity),
        "itemcf": GridSearch(itemcf, "target_power", configs.itemcf.target_powers),
        "content": GridSearch(partial(Content, topics), "popularity_power", (0.0, 0.5, 1.0)),
        "two_tower": EpochSearch(two_tower, configs.two_tower.max_epochs),
    }


def benchmark_retrieval(
    splits_dir: Path, catalog_path: Path, metadata_dir: Path, output_dir: Path, channel_configs: ChannelConfigs,
    names: Sequence[str] = CHANNELS, config: RetrievalConfig = RetrievalConfig(),
    say: Callable[[str], None] = lambda message: None,
) -> dict:
    """Add the named channels in order and publish a replayable report."""
    require_new(output_dir)
    if not names or len(set(names)) != len(names) or not set(names) <= set(CHANNELS) or names[0] != "popularity":
        raise ValueError(f"Choose distinct channels, popularity first, from: {', '.join(CHANNELS)}.")
    started = perf_counter()
    inputs = InputFiles({
        TRAIN: splits_dir / f"{TRAIN}.csv", VALIDATION: splits_dir / f"{VALIDATION}.csv",
        "video_catalog": catalog_path, "video_topics": metadata_dir / "video_text.csv",
    })
    source = source_fingerprints("data", "evaluation", "filtering", "models", "retrieval")
    topics = read_topics(catalog_path, metadata_dir)
    log = read_log(splits_dir, catalog_path)
    say(f"Read {len(log.user):,} standard impressions")

    experiment = RetrievalExperiment(log, channel_configs.candidates, config, say)
    videos = read_video_inputs(catalog_path, topics)
    searches = channel_searches(topic_vectors(log.video_ids, topics), videos, channel_configs, config.seed)
    for name in names:
        experiment.add_channel(name, searches[name])
    result = experiment.evaluate()
    inputs.check_unchanged()
    report = {
        "schema_version": 1, "dataset": "KuaiRand-Pure", "label": "long_view", "inputs": inputs.record,
        "training_split": TRAIN, "evaluation_split": VALIDATION, "rules": RULES, "config": asdict(config),
        "channel_configs": asdict(channel_configs),
        "impressions_outside_catalog": int((log.item < 0).sum()), **result.report,
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
                        "torch": torch.__version__, "faiss": faiss.__version__,
                        "gpu": torch.cuda.get_device_name() if torch.cuda.is_available() else None},
        "implementation_sha256": source,
    }
    with publish_directory(output_dir) as pending:
        _write_candidates(pending, result, log.video_ids, names)
        report["artifacts"] = {path.name: fingerprint(path) for path in sorted(pending.iterdir())}
        report["elapsed_seconds"] = round(perf_counter() - started, 1)
        write_json(pending / "metrics.json", report)
    return report


def _write_candidates(folder: Path, result: ExperimentResult, video_ids: np.ndarray, names: Sequence[str]) -> None:
    videos = np.append(video_ids, -1)  # Position -1 is padding or a video outside the catalog.
    requests = result.requests
    with (folder / "validation_hits.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("impression_id", "target_video_id", *result.hits))
        writer.writerows(zip(requests.impression_id, videos[requests.target],
                             *(hits.astype(int) for hits in result.hits.values()), strict=True))
    np.savez_compressed(folder / "validation_pool.npz", impression_id=requests.impression_id.astype("S"),
                        video_id=videos[result.pool], source=result.source, source_names=np.array(names))
