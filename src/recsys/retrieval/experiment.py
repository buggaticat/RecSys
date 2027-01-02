"""Compare retrieval channels at one fixed pool size: added in order, alone, and left out."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import numpy as np

from recsys.data.history import History
from recsys.data.log import Log, Requests, day_before, long_view_requests
from recsys.data.splits import TRAIN, VALIDATION, WINDOWS
from recsys.evaluation.bootstrap import UserBootstrap, paired_report, recall_report
from recsys.retrieval.channels.base import Channel
from recsys.retrieval.channels.popularity import Popularity
from recsys.retrieval.merge import merge, tune_quotas
from recsys.retrieval.search import top_k
from recsys.retrieval.tuning import Search

REFERENCE = "popularity, repeats allowed"
HISTORY_BINS = ((0, 0), (1, 4), (5, 19), (20, None))
EXPOSURE_BINS = ((0, 100), (101, 1000), (1001, None))


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    k: int = 100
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
    """A fitting window, the requests it is scored on, and the rules every channel shares."""

    def __init__(self, log: Log, fit_rows: np.ndarray, request_rows: np.ndarray, k: int) -> None:
        self.log, self.fit_rows, self.k = log, fit_rows, k
        self.requests = long_view_requests(log, request_rows)
        if not fit_rows.any() or not len(self.requests):
            raise ValueError("Tuning and validation each need fitting rows and long-view requests.")
        self.popularity = Popularity().fit(log, fit_rows)

    def top_k(self, channel: Channel, history: History, shown: History | None) -> np.ndarray:
        return top_k(channel, self.requests, self.log, history, self.popularity.rank, self.k, shown)

    def hits(self, found: np.ndarray) -> np.ndarray:
        target = self.requests.target[:, None]
        return ((found == target) & (target >= 0)).any(axis=1)


@dataclass
class ChannelLists:
    """One channel's candidates for the tuning days and for validation."""

    tuning: np.ndarray
    validation: np.ndarray
    frozen: np.ndarray  # Validation, seeing only long views from the training period.


@dataclass
class ExperimentResult:
    report: dict
    requests: Requests
    hits: dict[str, np.ndarray]  # Whether each validation request was a hit, for each run.
    pool: np.ndarray  # The full set's candidates, as catalog positions.
    source: np.ndarray  # The channel behind each candidate, as a position in the ladder.


@dataclass
class RetrievalExperiment:
    """Choose settings and quotas on the last training days, refit, then score validation.

    Call `add_channel` in ladder order, popularity first, then `evaluate`.
    """

    log: Log
    config: RetrievalConfig = RetrievalConfig()
    say: Callable[[str], None] = lambda message: None
    lists: dict[str, ChannelLists] = field(default_factory=dict, init=False)
    choices: dict[str, dict] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        log, k = self.log, self.config.k
        if k > log.items:
            raise ValueError("k is larger than the catalog.")
        train_end = WINDOWS[TRAIN][2]
        cut = day_before(train_end, self.config.tuning_days)
        self.tuning = Period(log, log.window(0, cut), log.window(cut + 1, train_end), k)
        self.validation = Period(log, log.window(0, train_end), log.window(*WINDOWS[VALIDATION][1:]), k)
        self.long_views = History(log, log.long_view)
        self.shown = History(log, np.ones(len(log.user), dtype=bool))

    def add_channel(self, name: str, search: Search) -> None:
        """Tune one channel on its own recall, refit it on all of training, and keep its candidates."""
        trials, best = [], -1.0
        for settings, channel in search.trials(self.log, self.tuning.fit_rows):
            found = self.tuning.top_k(channel, self.long_views, self.shown)
            del channel  # Free it before the next one is fitted.
            recall = float(self.tuning.hits(found).mean())
            trials.append({"settings": settings, "tuning_recall": recall})
            self.say(f"{name} {settings}: tuning recall {recall:.4f}")
            if recall > best:
                best, chosen, tuned = recall, settings, found
        channel = search.refit(self.log, self.validation.fit_rows, chosen)
        training_views = History(self.log, self.log.long_view & self.validation.fit_rows)
        self.lists[name] = ChannelLists(
            tuned, self.validation.top_k(channel, self.long_views, self.shown),
            self.validation.top_k(channel, training_views, self.shown))
        self.choices[name] = {"chosen": chosen, "trials": trials}

    def evaluate(self) -> ExperimentResult:
        """Score every set of channels on the same validation requests and resampled users."""
        ladder, validation = tuple(self.lists), self.validation
        self.bootstrap = UserBootstrap(validation.requests.user, self.config.seed, self.config.replicates)
        repeats_allowed = validation.top_k(validation.popularity, self.long_views, None)
        self.hits = {REFERENCE: validation.hits(repeats_allowed)}
        runs = {REFERENCE: recall_report(self.hits[REFERENCE], self.bootstrap)}
        for label, names in channel_sets(ladder).items():
            runs[label], pool, source = self._run(label, names)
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

    def _run(self, label: str, names: Sequence[str]) -> tuple[dict, np.ndarray, np.ndarray]:
        config, items = self.config, self.log.items
        # Popularity claims last because it can always fill the slots other channels leave.
        order = sorted(names, key=lambda name: name == "popularity")
        quotas, tuning_recall = tune_quotas(
            [self.lists[name].tuning for name in order], self.tuning.requests.target,
            config.k, items, config.quota_step)
        pool, source = merge([self.lists[name].validation for name in order], quotas, config.k, items)
        self.hits[label] = self.validation.hits(pool)
        run = {
            "quotas": dict(zip(order, quotas)), "tuning_recall": tuning_recall,
            **recall_report(self.hits[label], self.bootstrap),
            "mean_pool_size": float((pool >= 0).sum(axis=1).mean()),
            "distinct_videos": len(np.unique(pool[pool >= 0])),
        }
        self.say(f"{label} {run['quotas']}: validation recall {run['recall']:.4f}")
        in_ladder_order = np.array([list(names).index(name) for name in order])
        return run, pool, np.where(source >= 0, in_ladder_order[source], -1)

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


def _label(names: Sequence[str]) -> str:
    return " + ".join(names)


def _without(ladder: Sequence[str], name: str) -> tuple[str, ...]:
    return tuple(other for other in ladder if other != name)
