"""Compare retrieval channels: added in order, alone, and left out.

Each channel hands over its top videos, and the filter hides some. Recall is reported two ways: for a
list of one fixed size, which is the fair way to compare sets of channels, and for everything the
channels found together, which is the pool that pre-ranking receives and grows with every channel.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import numpy as np

from recsys.data.impression_log import Log, Requests, day_before, long_view_requests
from recsys.data.splits import TRAIN, VALIDATION, WINDOWS
from recsys.data.watch_history import History
from recsys.evaluation.recall_metrics import UserBootstrap, paired_report, recall_report
from recsys.filtering.filter_many_requests import BatchFilter, drop_hidden
from recsys.retrieval.channel_tuning import Search
from recsys.retrieval.channels.channel_interface import Channel
from recsys.retrieval.channels.popularity import Popularity
from recsys.retrieval.merge_channels import merge, tune_quotas
from recsys.retrieval.top_k_search import top_k

REFERENCE = "popularity, repeats allowed"
HISTORY_BINS = ((0, 0), (1, 4), (5, 19), (20, None))
EXPOSURE_BINS = ((0, 100), (101, 1000), (1001, None))


@dataclass(frozen=True)
class CandidateConfig:
    """What reaches pre-ranking. `configs/retrieval.yaml` explains each setting."""

    per_channel: int
    skipped_return_hours: float | None

    def __post_init__(self) -> None:
        if self.per_channel < 1:
            raise ValueError("per_channel must be positive.")
        if self.skipped_return_hours is not None and self.skipped_return_hours < 0:
            raise ValueError("skipped_return_hours cannot be negative.")


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    k: int = 100  # The fixed list size for comparing sets of channels.
    tuning_days: int = 3
    quota_step: int = 10
    seed: int = 0
    replicates: int = 2000

    def __post_init__(self) -> None:
        if min(self.k, self.tuning_days, self.quota_step, self.replicates) < 1 or self.seed < 0:
            raise ValueError("Invalid retrieval configuration.")
        if self.k % self.quota_step:
            raise ValueError("The quota step must divide k.")


class Period:
    """A fitting window and the requests it is scored on."""

    def __init__(self, log: Log, fit_rows: np.ndarray, request_rows: np.ndarray) -> None:
        self.fit_rows = fit_rows
        self.requests = long_view_requests(log, request_rows)
        if not fit_rows.any() or not len(self.requests):
            raise ValueError("Tuning and validation each need fitting rows and long-view requests.")
        self.popularity = Popularity().fit(log, fit_rows)

    def top_k(self, channel: Channel, history: History, k: int) -> np.ndarray:
        return top_k(channel, self.requests, history, self.popularity.rank, k)

    def hits(self, found: np.ndarray) -> np.ndarray:
        target = self.requests.target[:, None]
        return ((found == target) & (target >= 0)).any(axis=1)


@dataclass
class ChannelLists:
    """One channel's candidates for the tuning days and for validation, after the filter unless noted."""

    tuning: np.ndarray
    validation: np.ndarray
    frozen: np.ndarray  # Validation, seeing only long views from the training period.
    handed_over: np.ndarray  # Validation, before the filter.


@dataclass
class ExperimentResult:
    report: dict
    requests: Requests
    hits: dict[str, np.ndarray]  # Whether each validation request was a hit, for each run.
    pool: np.ndarray  # What the full set sends to pre-ranking, as catalog positions.
    source: np.ndarray  # The channel behind each candidate, as a position in the ladder.


@dataclass
class RetrievalExperiment:
    """Choose settings and quotas on the last training days, refit, then score validation.

    Call `add_channel` in ladder order, popularity first, then `evaluate`.
    """

    log: Log
    candidates: CandidateConfig
    config: RetrievalConfig = RetrievalConfig()
    say: Callable[[str], None] = lambda message: None
    lists: dict[str, ChannelLists] = field(default_factory=dict, init=False)
    choices: dict[str, dict] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        log = self.log
        if not self.config.k <= self.candidates.per_channel <= log.items:
            raise ValueError("per_channel must be at least k and at most the catalog size.")
        train_end = WINDOWS[TRAIN][2]
        cut = day_before(train_end, self.config.tuning_days)
        self.tuning = Period(log, log.window(0, cut), log.window(cut + 1, train_end))
        self.validation = Period(log, log.window(0, train_end), log.window(*WINDOWS[VALIDATION][1:]))
        self.long_views = History(log, log.long_view)
        self.filter = BatchFilter(log, self.candidates.skipped_return_hours)

    def add_channel(self, name: str, search: Search) -> None:
        """Tune one channel on its own recall, refit it on all of training, and keep its candidates."""
        trials, best = [], -1.0
        for settings, channel in search.trials(self.log, self.tuning.fit_rows):
            found = self._kept(self.tuning, self.tuning.top_k(channel, self.long_views, self.candidates.per_channel))
            del channel  # Free it before the next one is fitted.
            recall = float(self.tuning.hits(found[:, :self.config.k]).mean())
            trials.append({"settings": settings, "tuning_recall": recall})
            self.say(f"{name} {settings}: tuning recall {recall:.4f}")
            if recall > best:
                best, chosen, tuned = recall, settings, found
        channel = search.refit(self.log, self.validation.fit_rows, chosen)
        training_views = History(self.log, self.log.long_view & self.validation.fit_rows)
        handed_over, frozen = (self.validation.top_k(channel, history, self.candidates.per_channel)
                               for history in (self.long_views, training_views))
        self.lists[name] = ChannelLists(tuned, self._kept(self.validation, handed_over),
                                        self._kept(self.validation, frozen), handed_over)
        self.choices[name] = {"chosen": chosen, "trials": trials}

    def _kept(self, period: Period, found: np.ndarray, hide_seen: bool = True) -> np.ndarray:
        return drop_hidden(self.filter.hidden(found, period.requests, hide_seen), found)[0]

    def evaluate(self) -> ExperimentResult:
        """Score every set of channels on the same validation requests and resampled users."""
        ladder, validation = tuple(self.lists), self.validation
        self.bootstrap = UserBootstrap(validation.requests.user, self.config.seed, self.config.replicates)
        popular = validation.top_k(validation.popularity, self.long_views, self.candidates.per_channel)
        repeats_allowed = self._kept(validation, popular, hide_seen=False)[:, :self.config.k]
        self.hits = {REFERENCE: validation.hits(repeats_allowed)}
        runs = {REFERENCE: recall_report(self.hits[REFERENCE], self.bootstrap)}
        for label, names in channel_sets(ladder).items():
            runs[label] = self._run(label, names)
            runs[label]["pool"], pool, source = self._pool(names)
            if names == ladder:
                full_pool, full_source = pool, source
        steps = [_label(ladder[:n]) for n in range(1, len(ladder) + 1)]
        full = steps[-1]
        report = {
            "tuning_requests": len(self.tuning.requests), "validation_requests": len(validation.requests),
            "validation_users": self.bootstrap.users,
            "targets_missing_from_catalog": int((validation.requests.target < 0).sum()),
            "channels": self.choices, "runs": runs,
            "each_step": {after: self._compare(after, before) for before, after in zip(steps, steps[1:])},
            "versus_popularity": {step: self._compare(step, "popularity") for step in steps[1:]},
            "lost_without": {name: self._compare(full, _label(_without(ladder, name)))
                             for name in ladder if len(ladder) > 1},
            "frozen_history": self._frozen_history(ladder, runs[full]["quotas"]),
            "slices": self._slices(steps),
        }
        return ExperimentResult(report, validation.requests, self.hits, full_pool, full_source)

    def _run(self, label: str, names: Sequence[str]) -> dict:
        """Score a list of fixed size, sharing its slots between the channels by quota."""
        config, items, order = self.config, self.log.items, _claim_order(names)
        quotas, tuning_recall = tune_quotas(
            [self.lists[name].tuning for name in order], self.tuning.requests.target,
            config.k, items, config.quota_step)
        fixed, _ = merge([self.lists[name].validation for name in order], quotas, config.k, items)
        self.hits[label] = self.validation.hits(fixed)
        run = {
            "quotas": dict(zip(order, quotas)), "tuning_recall": tuning_recall,
            **recall_report(self.hits[label], self.bootstrap),
            "mean_list_size": float((fixed >= 0).sum(axis=1).mean()),
            "distinct_videos": len(np.unique(fixed[fixed >= 0])),
        }
        self.say(f"{label} {run['quotas']}: validation recall {run['recall']:.4f}")
        return run

    def _pool(self, names: Sequence[str]) -> tuple[dict, np.ndarray, np.ndarray]:
        """Merge everything the channels hand over, then filter it. This is the pool pre-ranking receives."""
        order, each = _claim_order(names), self.candidates.per_channel
        merged, source = merge([self.lists[name].handed_over for name in order], [each] * len(order),
                               each * len(order), self.log.items)
        hidden = self.filter.hidden(merged, self.validation.requests)
        pool, source = drop_hidden(hidden, merged, source)
        size = (pool >= 0).sum(axis=1)
        report = {
            "mean_merged": float((merged >= 0).sum(axis=1).mean()),
            "mean_removed_by_rule": {rule: float(mask.sum(axis=1).mean()) for rule, mask in hidden.items()},
            "mean_size": float(size.mean()), "smallest": int(size.min()),
            "size_percentiles": {str(p): float(np.percentile(size, p)) for p in (5, 50, 95)},
            **recall_report(self.validation.hits(pool), self.bootstrap),
        }
        in_ladder_order = np.array([list(names).index(name) for name in order])
        return report, pool, np.where(source >= 0, in_ladder_order[source], -1)

    def _compare(self, run: str, reference: str, rows: np.ndarray | None = None) -> dict:
        return paired_report(self.hits[run], self.hits[reference], self.bootstrap, rows)

    def _frozen_history(self, ladder: Sequence[str], quotas: dict[str, int]) -> dict:
        lists = [self.lists[name].frozen for name in quotas]
        pool, _ = merge(lists, tuple(quotas.values()), self.config.k, self.log.items)
        hits = self.validation.hits(pool)
        return {
            "about": "The full set when requests see only long views from the training period.",
            **recall_report(hits, self.bootstrap),
            "versus_popularity": paired_report(hits, self.hits["popularity"], self.bootstrap),
        }

    def _slices(self, steps: list[str]) -> dict:
        requests, log = self.validation.requests, self.log
        start, stop = self.long_views.before(requests)
        impressions = np.bincount(log.item[self.validation.fit_rows & (log.item >= 0)], minlength=log.items)
        exposure = np.where(requests.target >= 0, impressions[requests.target], 0)
        return {
            "earlier_long_views": self._slice(stop - start, HISTORY_BINS, steps),
            "target_training_impressions": self._slice(exposure, EXPOSURE_BINS, steps),
        }

    def _slice(self, values: np.ndarray, bins: tuple, steps: list[str]) -> dict:
        report = {}
        for low, high in bins:
            rows = (values >= low) & (values <= (np.inf if high is None else high))
            if not rows.any():
                continue
            label = f"{low}+" if high is None else str(low) if low == high else f"{low}-{high}"
            report[label] = {
                "requests": int(rows.sum()), "users": self.bootstrap.count_users(rows),
                "runs": {step: recall_report(self.hits[step], self.bootstrap, rows) for step in steps},
                "versus_popularity": {step: self._compare(step, "popularity", rows) for step in steps[1:]},
            }
        return report


def channel_sets(ladder: Sequence[str]) -> dict[str, tuple[str, ...]]:
    """Name each distinct set: every step of the ladder, each channel alone, and each left out."""
    sets = [tuple(ladder[:n]) for n in range(1, len(ladder) + 1)]
    sets += [(name,) for name in ladder]
    sets += [_without(ladder, name) for name in ladder]
    return {_label(names): names for names in sets if names}


def _claim_order(names: Sequence[str]) -> list[str]:
    """Put popularity last, because it can always fill the slots other channels leave."""
    return sorted(names, key=lambda name: name == "popularity")


def _label(names: Sequence[str]) -> str:
    return " + ".join(names)


def _without(ladder: Sequence[str], name: str) -> tuple[str, ...]:
    return tuple(other for other in ladder if other != name)
