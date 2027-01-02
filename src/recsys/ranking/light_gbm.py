"""Train LightGBM rankers and choose their settings on held-out days."""

import itertools
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from typing import NamedTuple

import lightgbm as lgb
import numpy as np

from recsys.evaluation.ranking_metrics import summarize, user_contributions
from recsys.ranking.light_gbm_inputs import CATEGORICAL, InputSettings

OBJECTIVES = ("binary", "lambdarank")


@dataclass(frozen=True)
class TuningRanges:
    num_leaves: list[int]
    min_data_in_leaf: list[int]
    feature_fraction: list[float]
    lambda_l2: list[float]


@dataclass(frozen=True)
class LightGBMConfig:
    """`configs/light_gbm.yaml` explains each setting."""

    inputs: InputSettings
    tune: TuningRanges
    tries: int
    objectives: list[str]
    learning_rate: float
    max_trees: int
    patience: int
    check_every: int
    seeds: list[int]
    threads: int

    def __post_init__(self) -> None:
        if min(self.tries, self.max_trees, self.patience, self.check_every, self.threads, self.learning_rate) <= 0:
            raise ValueError("The LightGBM settings must be positive.")
        if unknown := set(self.objectives) - set(OBJECTIVES):
            raise ValueError(f"Unknown objectives: {', '.join(sorted(unknown))}. Use {' or '.join(OBJECTIVES)}.")
        if len(set(self.objectives)) != len(self.objectives) or len(set(self.seeds)) != len(self.seeds):
            raise ValueError("List each objective and seed once.")

    def combinations(self) -> list[dict]:
        """Return `tries` different combinations, drawn at random but the same way every time."""
        ranges = asdict(self.tune)
        every = [dict(zip(ranges, values)) for values in itertools.product(*ranges.values())]
        picked = np.random.default_rng(0).permutation(len(every))[:self.tries]
        return [every[index] for index in picked]


class Showings(NamedTuple):
    """Rows to learn from or score, with the columns that say which rows compete in a list."""

    inputs: np.ndarray
    names: Sequence[str]
    long_view: np.ndarray
    user: np.ndarray
    tab: np.ndarray
    day: np.ndarray

    def select(self, names: Sequence[str]) -> "Showings":
        """Keep only the named inputs."""
        return self._replace(inputs=self.inputs[:, [self.names.index(name) for name in names]], names=names)

    def take(self, chosen: np.ndarray) -> "Showings":
        """Keep the rows in a mask, or put them in the order of an index array."""
        return Showings(self.inputs[chosen], self.names, *(column[chosen] for column in self[2:]))

    def contributions(self, scores: np.ndarray, lists: str = "user_tab") -> np.ndarray:
        """Measure each person's lists. A list is one person's showings, by tab, or by tab and day."""
        tabs = {"user": None, "user_tab": self.tab, "user_tab_day": self.day * 1000 + self.tab}[lists]
        return user_contributions(self.user, self.long_view.astype(np.int64), scores, tabs)

    def quality(self, scores: np.ndarray, lists: str = "user_tab") -> dict:
        return summarize(self.contributions(scores, lists), len(scores))


def training_data(rows: Showings, threads: int) -> lgb.Dataset:
    """Group the rows into lists for lambdarank: what one person saw on one tab in one day.

    The binary objective ignores the lists. The logs do not say which showings came from one request.
    """
    order = np.lexsort((rows.day, rows.tab, rows.user))
    keys = np.column_stack((rows.user, rows.tab, rows.day))[order]
    starts = np.r_[0, np.flatnonzero((keys[1:] != keys[:-1]).any(axis=1)) + 1, len(keys)]
    return _dataset(rows, rows.inputs[order], threads, label=rows.long_view[order].astype(np.int32),
                    group=np.diff(starts))


def held_out_data(rows: Showings, data: lgb.Dataset, threads: int) -> lgb.Dataset:
    """Prepare rows that are only scored, in their own order."""
    return _dataset(rows, rows.inputs, threads, reference=data)


def _dataset(rows: Showings, inputs: np.ndarray, threads: int, **options) -> lgb.Dataset:
    return lgb.Dataset(
        inputs, feature_name=list(rows.names),
        categorical_feature=[name for name in rows.names if name in CATEGORICAL],
        # Without this, LightGBM drops inputs based on the first min_data_in_leaf it sees.
        params={"feature_pre_filter": False, "num_threads": threads, "verbose": -1}, **options,
    ).construct()


def parameters(config: LightGBMConfig, objective: str, settings: dict, seed: int) -> dict:
    return {
        "objective": objective, "learning_rate": config.learning_rate, **settings, "seed": seed, "metric": "None",
        "deterministic": True, "force_row_wise": True, "num_threads": config.threads, "feature_pre_filter": False,
        "verbose": -1,
    }


def best_tree_count(config: LightGBMConfig, objective: str, settings: dict, data: lgb.Dataset, tuning: Showings,
                    held_out: lgb.Dataset, seed: int = 0) -> dict:
    """Add trees until the tuning score stops improving. Return the best score and how many trees it took."""
    booster = lgb.Booster(parameters(config, objective, settings, seed), data).add_valid(held_out, "tuning")
    best = {"trees": 0, "tuning": -np.inf}
    for trees in _grow(booster, config):
        # Scoring through the booster reuses the scores of the earlier trees.
        (_, _, score, _), = booster.eval_valid(
            lambda scores, _: ("primary", tuning.quality(scores)["primary"], True))
        if score > best["tuning"]:
            best = {"trees": trees, "tuning": float(score)}
        if trees - best["trees"] >= config.patience:
            break
    return {"settings": settings, **best}


def _grow(booster: lgb.Booster, config: LightGBMConfig) -> Iterator[int]:
    for trees in range(1, config.max_trees + 1):
        finished = booster.update()
        if trees % config.check_every == 0 or finished or trees == config.max_trees:
            yield trees
        if finished:  # No split helps any more.
            return


def train(config: LightGBMConfig, objective: str, choice: dict, data: lgb.Dataset, seed: int) -> lgb.Booster:
    """Fit the chosen settings with the chosen number of trees."""
    return lgb.train(parameters(config, objective, choice["settings"], seed), data, num_boost_round=choice["trees"],
                     keep_training_booster=False)
