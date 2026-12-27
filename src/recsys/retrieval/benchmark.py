"""Add retrieval channels one at a time at a fixed pool size and measure each one's worth."""

import csv
import hashlib
import json
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from recsys.data import WINDOWS
from recsys.retrieval.channels import Channel, Popularity, retrieve
from recsys.retrieval.content import Content, read_topics, topic_vectors
from recsys.retrieval.itemcf import ItemCF
from recsys.retrieval.log import (
    TRAIN, VALIDATION, History, Log, Requests, day_before, long_view_requests, read_log,
)
from recsys.retrieval.merge import merge, tune_quotas
from recsys.retrieval.metrics import UserBootstrap, paired_report, recall_report
from recsys.retrieval.two_tower import TwoTower, training_requests

CHANNELS = ("popularity", "itemcf", "content", "two_tower")
MAX_EPOCHS = 8
HISTORY_BINS = ((0, 0), (1, 4), (5, 19), (20, None))
EXPOSURE_BINS = ((0, 100), (101, 1000), (1001, None))
Say = Callable[[str], None]


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    k: int = 100
    tuning_days: int = 3
    quota_step: int = 10
    seed: int = 0
    replicates: int = 2000


@dataclass(frozen=True)
class ChannelSpec:
    """How to fit a channel, and the fitted settings to choose between on the tuning days.

    `trials` yields channels one at a time and may reuse the previous one, so score each before the next.
    """

    fit: Callable[..., Channel]
    trials: Callable[[Log, np.ndarray], Iterator[tuple[dict, Channel]]]


class Period:
    """A fitting window, the requests it is scored on, and the rules every channel shares."""

    def __init__(self, log: Log, fit_rows: np.ndarray, request_rows: np.ndarray, k: int) -> None:
        self.log, self.fit_rows, self.k = log, fit_rows, k
        self.requests = long_view_requests(log, request_rows)
        if not fit_rows.any() or not len(self.requests):
            raise ValueError("Tuning and validation each need fitting rows and long-view requests.")
        self.tie_rank = Popularity(log, fit_rows).rank

    def retrieve(self, channel: Channel, history: History, shown: History | None) -> np.ndarray:
        return retrieve(channel, self.requests, self.log, history, self.tie_rank, self.k, shown)

    def hits(self, found: np.ndarray) -> np.ndarray:
        target = self.requests.target[:, None]
        return ((found == target) & (target >= 0)).any(axis=1)


def periods(log: Log, config: RetrievalConfig) -> tuple[Period, Period]:
    """Return tuning, which holds out the last training days, and validation."""
    train_end = WINDOWS[TRAIN][2]
    cut = day_before(train_end, config.tuning_days)
    return (
        Period(log, log.window(0, cut), log.window(cut + 1, train_end), config.k),
        Period(log, log.window(0, train_end), log.window(*WINDOWS[VALIDATION][1:]), config.k),
    )


def channel_sets(ladder: Sequence[str]) -> dict[str, tuple[str, ...]]:
    """Name each distinct set: every step of the ladder, each channel alone, and each left out."""
    sets = [tuple(ladder[:n]) for n in range(1, len(ladder) + 1)]
    sets += [(name,) for name in ladder]
    sets += [tuple(other for other in ladder if other != name) for name in ladder]
    return {" + ".join(names): names for names in sets if names}


def run_ladder(
    log: Log, specs: dict[str, ChannelSpec], config: RetrievalConfig, say: Say = lambda message: None
) -> tuple[dict, dict[str, np.ndarray], tuple[np.ndarray, np.ndarray], Requests]:
    """Choose settings and quotas on the last training days, refit, then score validation.

    Returns the report, each run's validation hits, the full set's pool, and the requests.
    """
    ladder = tuple(specs)
    if config.k > log.items:
        raise ValueError("k is larger than the catalog.")
    tuning, validation = periods(log, config)
    everyone = np.ones(len(log.user), dtype=bool)
    long_views, shown = History(log, log.long_view), History(log, everyone)
    training_long_views = History(log, log.long_view & validation.fit_rows)

    channels, tuned, final, frozen = {}, {}, {}, {}
    for name, spec in specs.items():
        trials = []
        best = -1.0
        for settings, channel in spec.trials(log, tuning.fit_rows):
            found = tuning.retrieve(channel, long_views, shown)
            del channel  # Free it before the next one is fitted.
            recall = float(tuning.hits(found).mean())
            trials.append({"settings": settings, "tuning_recall": recall})
            say(f"{name} {settings}: tuning recall {recall:.4f}")
            if recall > best:
                best, chosen, tuned[name] = recall, settings, found
        channel = spec.fit(log, validation.fit_rows, **chosen)
        final[name] = validation.retrieve(channel, long_views, shown)
        frozen[name] = validation.retrieve(channel, training_long_views, shown)
        del channel
        channels[name] = {"chosen": chosen, "trials": trials}

    requests = validation.requests
    bootstrap = UserBootstrap(requests.user, config.seed, config.replicates)
    hits = {"popularity, repeats allowed":
            validation.hits(validation.retrieve(Popularity(log, validation.fit_rows), long_views, None))}
    runs = {"popularity, repeats allowed": recall_report(hits["popularity, repeats allowed"], bootstrap)}
    full = " + ".join(ladder)
    for label, names in channel_sets(ladder).items():
        # Popularity claims last because it can always fill the slots other channels leave.
        order = sorted(names, key=lambda name: name == "popularity")
        quotas, tuning_recall = tune_quotas(
            [tuned[name] for name in order], tuning.requests.target, config.k, log.items, config.quota_step)
        pool, source = merge([final[name] for name in order], quotas, config.k, log.items)
        hits[label] = validation.hits(pool)
        runs[label] = {
            "quotas": dict(zip(order, quotas)), "tuning_recall": tuning_recall,
            **recall_report(hits[label], bootstrap),
            "mean_pool_size": float((pool >= 0).sum(axis=1).mean()),
            "distinct_videos": len(np.unique(pool[pool >= 0])),
        }
        say(f"{label} {runs[label]['quotas']}: validation recall {runs[label]['recall']:.4f}")
        if label == full:
            full_pool = pool, np.where(source >= 0, np.array([ladder.index(name) for name in order])[source], -1)
            late, _ = merge([frozen[name] for name in order], quotas, config.k, log.items)
            frozen_report = {
                "about": "The full set when requests see only long views from the training period.",
                **recall_report(validation.hits(late), bootstrap),
                "versus_popularity": paired_report(validation.hits(late), hits["popularity"], bootstrap),
            }

    steps = [" + ".join(ladder[:n]) for n in range(1, len(ladder) + 1)]
    start, stop = long_views.before(requests)
    exposure = np.bincount(log.item[validation.fit_rows & (log.item >= 0)], minlength=log.items)
    target_exposure = np.where(requests.target >= 0, exposure[requests.target], 0)
    report = {
        "tuning_requests": len(tuning.requests), "validation_requests": len(requests),
        "validation_users": bootstrap.users,
        "targets_missing_from_catalog": int((requests.target < 0).sum()),
        "channels": channels, "runs": runs,
        "each_step": {after: paired_report(hits[after], hits[before], bootstrap)
                      for before, after in zip(steps, steps[1:])},
        "versus_popularity": {step: paired_report(hits[step], hits["popularity"], bootstrap) for step in steps[1:]},
        "lost_without": {name: paired_report(hits[full], hits[" + ".join(n for n in ladder if n != name)], bootstrap)
                         for name in ladder if len(ladder) > 1},
        "frozen_history": frozen_report,
        "slices": {
            "earlier_long_views": _slices(stop - start, HISTORY_BINS, steps, hits, bootstrap),
            "target_training_impressions": _slices(target_exposure, EXPOSURE_BINS, steps, hits, bootstrap),
        },
    }
    return report, hits, full_pool, requests


def _slices(values: np.ndarray, bins: tuple, steps: list[str], hits: dict, bootstrap: UserBootstrap) -> dict:
    report = {}
    for low, high in bins:
        rows = (values >= low) & (values <= (np.inf if high is None else high))
        if not rows.any():
            continue
        label = f"{low}+" if high is None else str(low) if low == high else f"{low}-{high}"
        report[label] = {
            "requests": int(rows.sum()), "users": bootstrap.count_users(rows),
            "runs": {step: recall_report(hits[step], bootstrap, rows) for step in steps},
            "versus_popularity": {step: paired_report(hits[step], hits["popularity"], bootstrap, rows)
                                  for step in steps[1:]},
        }
    return report


def _grid(fit: Callable[..., Channel], *choices: dict) -> ChannelSpec:
    def trials(log: Log, fit_rows: np.ndarray) -> Iterator[tuple[dict, Channel]]:
        for settings in choices:
            yield settings, fit(log, fit_rows, **settings)

    return ChannelSpec(fit, trials)


def _two_tower(topics: dict[int, dict[str, float]], seed: int, max_epochs: int) -> ChannelSpec:
    def trials(log: Log, fit_rows: np.ndarray, count: int = max_epochs) -> Iterator[tuple[dict, Channel]]:
        model = TwoTower(log, fit_rows, topic_vectors(log.video_ids, topics), seed=seed)
        requests, history = training_requests(log, fit_rows)
        for epoch, _ in enumerate(model.train(requests, history, count), start=1):
            yield {"epochs": epoch}, model

    def fit(log: Log, fit_rows: np.ndarray, epochs: int) -> Channel:
        *_, (_, model) = trials(log, fit_rows, epochs)
        return model

    return ChannelSpec(fit, trials)


def channel_specs(
    names: Sequence[str], topics: dict[int, dict[str, float]], seed: int, max_epochs: int = MAX_EPOCHS
) -> dict[str, ChannelSpec]:
    """Return the requested channels in the order they will be added."""
    available = {
        "popularity": _grid(Popularity, {}),
        "itemcf": _grid(ItemCF, *({"target_power": power} for power in (0.4, 0.5, 0.6))),
        "content": _grid(partial(Content, topics=topics), *({"popularity_power": power} for power in (0.0, 0.5, 1.0))),
        "two_tower": _two_tower(topics, seed, max_epochs),
    }
    return {name: available[name] for name in names}


def benchmark_retrieval(
    splits_dir: Path, catalog_path: Path, metadata_dir: Path, output_dir: Path, names: Sequence[str] = CHANNELS,
    config: RetrievalConfig = RetrievalConfig(), say: Say = lambda message: None,
) -> dict:
    """Run the channel comparison on standard validation and publish a replayable report."""
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    if min(config.k, config.tuning_days, config.quota_step, config.replicates) < 1 or config.seed < 0:
        raise ValueError("Invalid retrieval configuration.")
    if config.k % config.quota_step:
        raise ValueError("The quota step must divide k.")
    if not names or len(set(names)) != len(names) or not set(names) <= set(CHANNELS) or names[0] != "popularity":
        raise ValueError(f"Choose distinct channels, popularity first, from: {', '.join(CHANNELS)}.")
    started = perf_counter()
    paths = {TRAIN: splits_dir / f"{TRAIN}.csv", VALIDATION: splits_dir / f"{VALIDATION}.csv",
             "video_catalog": catalog_path, "video_topics": metadata_dir / "video_text.csv"}
    inputs = {name: {"file": path.name, "sha256": _fingerprint(path)} for name, path in paths.items()}
    specs = channel_specs(names, read_topics(catalog_path, metadata_dir), config.seed)
    log = read_log(splits_dir, catalog_path)
    say(f"Read {len(log.user):,} standard impressions")
    result, hits, (pool, source), requests = run_ladder(log, specs, config, say)
    for name, path in paths.items():
        if _fingerprint(path) != inputs[name]["sha256"]:
            raise ValueError(f"{path.name} changed during the benchmark.")
    report = {
        "schema_version": 1, "dataset": "KuaiRand-Pure", "label": "long_view", "inputs": inputs,
        "training_split": TRAIN, "evaluation_split": VALIDATION,
        "rules": "Same pool size for every run. Videos already shown to the user are left out unless the run "
                 "says repeats are allowed. History is strictly earlier than the request. Settings and quotas "
                 "are chosen on the last training days, then models are refitted on all of training.",
        "config": asdict(config), "impressions_outside_catalog": int((log.item < 0).sum()), **result,
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "device": "cpu"},
        "implementation_sha256": {path.name: _fingerprint(path) for path in sorted(Path(__file__).parent.glob("*.py"))},
    }

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".retrieval-", dir=output_dir.parent) as temporary:
        pending = Path(temporary) / "ready"
        pending.mkdir()
        videos = np.append(log.video_ids, -1)
        with (pending / "validation_hits.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("impression_id", "target_video_id", *hits))
            writer.writerows(zip(requests.impression_id, videos[requests.target],
                                 *(run.astype(int) for run in hits.values()), strict=True))
        np.savez_compressed(pending / "validation_pool.npz", impression_id=requests.impression_id.astype("S"),
                            video_id=videos[pool], source=source, source_names=np.array(names))
        report["artifacts"] = {path.name: _fingerprint(path) for path in sorted(pending.iterdir())}
        report["elapsed_seconds"] = round(perf_counter() - started, 1)
        (pending / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        pending.rename(output_dir)
    return report


def _fingerprint(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
