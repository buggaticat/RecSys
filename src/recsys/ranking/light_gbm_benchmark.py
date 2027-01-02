"""Tune and train LightGBM rankers on watch-history inputs, and compare them with the saved baselines."""

import csv
import math
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import duckdb
import lightgbm as lgb
import numpy as np

from recsys.data.catalog import load_catalog
from recsys.data.impression_log import Log, read_log
from recsys.data.splits import ROW_ID, TRAIN, VALIDATION, WINDOWS
from recsys.data.video_categories import read_topics
from recsys.data.video_inputs import read_video_inputs
from recsys.evaluation.ranking_metrics import paired_intervals, summarize
from recsys.ranking.light_gbm import Showings, LightGBMConfig, best_tree_count, held_out_data, train, training_data
from recsys.ranking.light_gbm_inputs import (
    GROUPS, NAMES, HistoryInputs, VideoFacts, day_starts, one_snapshot,
)
from recsys.run_folders import InputFiles, fingerprint, publish_directory, require_new, source_fingerprints, write_json

TUNING_DAYS = (20220419, 20220421)
BASELINES = {"fm_logit": "factorization_machine", "smoothed_popularity": "smoothed_popularity",
             "tab_aware_popularity": "tab_aware_popularity"}
LEFT_OUT = {
    "person_with_kind": ("person_with_kind",),
    "all_personal_history": ("person_so_far", "person_with_kind"),
    "all_history": ("video_so_far", "person_so_far", "person_with_kind"),
}
ABOUT = (
    "`frozen` counts history once, before the first validation showing, and ranks what one person saw on one tab. "
    "The baselines also learned nothing after training, so this is the main comparison. `daily` refreshes the "
    "counts at the start of each day and ranks one person, tab and day, so that no showing in a list can reveal "
    "the answer to another. Values from different kinds of list are not comparable. `per_user` uses the frozen "
    "counts and ranks everything one person saw, to compare with TechJam."
)


def benchmark_light_gbm(splits_dir: Path, catalog_path: Path, metadata_dir: Path, baseline_run: Path, output_dir: Path,
                    config: LightGBMConfig, say: Callable[[str], None] = lambda message: None) -> dict:
    """Publish tuning, validation scores, and models. `baseline_run` is a finished `benchmark-ranking` folder."""
    require_new(output_dir)
    started = perf_counter()
    predictions = baseline_run / "validation_predictions.csv"
    inputs = InputFiles({
        TRAIN: splits_dir / f"{TRAIN}.csv", VALIDATION: splits_dir / f"{VALIDATION}.csv",
        "video_catalog": catalog_path, "video_text": metadata_dir / "video_text.csv",
        "baseline_predictions": predictions,
    })
    source = source_fingerprints("data", "evaluation", "ranking")
    log = read_log(splits_dir, catalog_path)
    last_training_day, last_day = WINDOWS[TRAIN][2], WINDOWS[VALIDATION][2]
    fitting, tuning = log.window(0, TUNING_DAYS[0] - 1), log.window(*TUNING_DAYS)
    training, validation = log.window(0, last_training_day), log.window(last_training_day + 1, last_day)
    baselines, order = _read_baselines(predictions, log, validation)

    topics = read_topics(catalog_path, metadata_dir)
    facts = VideoFacts.build(log.video_ids, read_video_inputs(catalog_path, topics), topics, load_catalog(catalog_path))
    # The average comes from before the tuning days, so that tuning never sees their answers.
    history = HistoryInputs(log, facts, float(log.long_view[fitting].mean()), config.inputs)
    say("Counting history")
    fit_rows = _showings(log, fitting, history.build(fitting, day_starts(log, fitting)))
    tuning_rows = _showings(log, tuning, history.build(tuning, one_snapshot(log, tuning)))

    tried = _tune(config, fit_rows, tuning_rows, say)
    chosen = {objective: max(tries, key=lambda attempt: attempt["tuning"]) for objective, tries in tried.items()}
    best = max(chosen, key=lambda objective: chosen[objective]["tuning"])
    reduced = {name: [column for group, columns in GROUPS.items() if group not in groups for column in columns]
               for name, groups in LEFT_OUT.items()}
    reduced_choice = {name: _retune(config, best, chosen[best]["settings"], fit_rows.select(columns),
                                    tuning_rows.select(columns)) for name, columns in reduced.items()}
    del fit_rows, tuning_rows

    say("Training the chosen settings on every training day")
    train_rows = _showings(log, training, history.build(training, day_starts(log, training)))
    frozen, daily = (_showings(log, validation, history.build(validation, snapshot(log, validation))).take(order)
                     for snapshot in (one_snapshot, day_starts))
    data = training_data(train_rows, config.threads)
    models = {objective: {seed: train(config, objective, choice, data, seed) for seed in config.seeds}
              for objective, choice in chosen.items()}
    without = {name: _train_reduced(config, best, reduced_choice[name], train_rows.select(columns))
               for name, columns in reduced.items()}

    say("Scoring validation")
    views = {"frozen": (frozen, "user_tab"), "daily": (daily, "user_tab_day"), "per_user": (frozen, "user")}
    result = {}
    for view, (rows, lists) in views.items():
        scores = {objective: [model.predict(rows.inputs) for model in by_seed.values()]
                  for objective, by_seed in models.items()}
        result[view] = _compare(rows, lists, scores, baselines, config.seeds)
    first = {objective: by_seed[config.seeds[0]].predict(frozen.inputs) for objective, by_seed in models.items()}
    full = frozen.contributions(first[best], "user_tab")
    report = {
        "schema_version": 1, "dataset": "KuaiRand-Pure", "label": "long_view", "about": ABOUT, "inputs": inputs.record,
        "training_split": TRAIN, "evaluation_split": VALIDATION, "tuning_days": TUNING_DAYS,
        "training_rows": len(train_rows.long_view), "training_lists": _list_counts(data, train_rows),
        "average_long_view_rate": history.average, "columns": list(NAMES), "config": asdict(config),
        "chosen": chosen, "best_on_tuning": best, "tries": tried, "validation": result,
        "left_out": {"objective": best, "seed": config.seeds[0], **{
            name: _left_out(frozen, full, model, reduced[name], reduced_choice[name])
            for name, model in without.items()}},
        "slices": _slices(frozen, {**first, **baselines}),
        "gain_share": {objective: _gain_share(by_seed[config.seeds[0]]) for objective, by_seed in models.items()},
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "lightgbm": lgb.__version__,
                        "duckdb": duckdb.__version__, "device": "cpu"},
        "implementation_sha256": source,
    }
    inputs.check_unchanged()
    with publish_directory(output_dir) as pending:
        for objective, by_seed in models.items():
            for seed, model in by_seed.items():
                model.save_model(pending / f"{objective}-seed{seed}.txt")
        with (pending / "validation_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow((ROW_ID, "long_view", *first))
            writer.writerows(zip(log.impression_id[validation][order], frozen.long_view.astype(int),
                                 *(scores.tolist() for scores in first.values()), strict=True))
        report["artifacts"] = {path.name: fingerprint(path) for path in sorted(pending.iterdir())}
        report["elapsed_seconds"] = round(perf_counter() - started, 1)
        write_json(pending / "metrics.json", report)
    return report


def _read_baselines(path: Path, log: Log, validation: np.ndarray) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Return the baseline scores, and the order that puts the log's validation rows in the file's order.

    Keeping the file's order breaks ties between equal scores the same way as in the baseline run.
    """
    place = {row_id: index for index, row_id in enumerate(log.impression_id[validation].tolist())}
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    if len(rows) != len(place) or {row[ROW_ID] for row in rows} != place.keys():
        raise ValueError(f"{path} does not describe the same validation impressions as the splits.")
    order = np.array([place[row[ROW_ID]] for row in rows])
    if not np.array_equal(log.long_view[validation][order], [row["long_view"] == "1" for row in rows]):
        raise ValueError(f"{path} disagrees with the splits about which impressions were long views.")
    return {name: np.array([float(row[column]) for row in rows]) for column, name in BASELINES.items()}, order


def _showings(log: Log, rows: np.ndarray, inputs: np.ndarray) -> Showings:
    return Showings(inputs, NAMES, log.long_view[rows], log.user[rows], log.tab[rows], log.day[rows])


def _tune(config: LightGBMConfig, fit_rows: Showings, tuning_rows: Showings, say: Callable[[str], None]) -> dict:
    data = training_data(fit_rows, config.threads)
    held_out = held_out_data(tuning_rows, data, config.threads)
    tried: dict[str, list[dict]] = {}
    for objective in config.objectives:
        tried[objective] = []
        for number, settings in enumerate(config.combinations(), start=1):
            began = perf_counter()
            attempt = best_tree_count(config, objective, settings, data, tuning_rows, held_out)
            tried[objective].append(attempt | {"seconds": round(perf_counter() - began, 1)})
            say(f"{objective} {number}/{config.tries}: {attempt['tuning']:.4f} with {attempt['trees']} trees, "
                f"{settings}")
    return tried


def _retune(config: LightGBMConfig, objective: str, settings: dict, fit_rows: Showings, tuning_rows: Showings) -> dict:
    """Choose only the number of trees again, for a model with fewer inputs."""
    data = training_data(fit_rows, config.threads)
    return best_tree_count(config, objective, settings, data, tuning_rows,
                           held_out_data(tuning_rows, data, config.threads))


def _train_reduced(config: LightGBMConfig, objective: str, choice: dict, rows: Showings) -> lgb.Booster:
    return train(config, objective, choice, training_data(rows, config.threads), config.seeds[0])


def _compare(rows: Showings, lists: str, scores: dict[str, list[np.ndarray]], baselines: dict[str, np.ndarray],
             seeds: list[int]) -> dict:
    """Score every seed, and give a paired interval for each gain. Both sides use the same resampled people."""
    count = len(rows.long_view)
    by_seed = {name: [rows.contributions(values, lists) for values in tries] for name, tries in scores.items()}
    reference = {name: rows.contributions(values, lists) for name, values in baselines.items()}
    summaries = {name: [summarize(each, count) for each in tries] for name, tries in by_seed.items()}
    gains = {f"{name} minus {other}": [_gain(each, against, count) for each in tries]
             for name, tries in by_seed.items() for other, against in reference.items()
             if other != "tab_aware_popularity" or lists == "user"}  # Otherwise it ties with plain popularity.
    if len(by_seed) == 2:
        one, two = by_seed
        gains[f"{two} minus {one}"] = [_gain(b, a, count) for a, b in zip(by_seed[one], by_seed[two], strict=True)]
    return {
        "lists": lists, "seeds": seeds,
        "mean_over_seeds": {name: {metric: float(np.mean([each[metric] for each in tries]))
                                   for metric in ("GAUC", "nDCG@5", "primary")} for name, tries in summaries.items()},
        "by_seed": summaries, "baselines": {name: summarize(each, count) for name, each in reference.items()},
        "gains": gains,
    }


def _gain(ours: np.ndarray, theirs: np.ndarray, rows: int) -> dict:
    left, right = summarize(ours, rows), summarize(theirs, rows)
    intervals = paired_intervals(ours, theirs, seed=0)
    return {metric: {"difference": left[metric] - right[metric], "ci95": intervals[metric]} for metric in intervals}


def _left_out(rows: Showings, full: np.ndarray, model: lgb.Booster, columns: list[str], choice: dict) -> dict:
    ours = rows.contributions(model.predict(rows.select(columns).inputs), "user_tab")
    count = len(rows.long_view)
    return {"trees": choice["trees"], "tuning": choice["tuning"], **summarize(ours, count),
            "lost_without": _gain(full, ours, count)}


def _slices(rows: Showings, scores: dict[str, np.ndarray]) -> dict:
    """Score parts of validation by video length, tab, and how much history the person had."""
    seconds, shown = (rows.inputs[:, NAMES.index(name)] for name in ("seconds", "person_shown"))
    bins = {
        "seconds": (seconds, (0, 7, 18, 30, 60, 120, math.inf)),
        "earlier_showings": (shown, (-1, 0, 4, 19, 99, math.inf)),
    }
    masks = {name: {f"({low},{high}]": (values > low) & (values <= high) for low, high in zip(edges, edges[1:])}
             for name, (values, edges) in bins.items()}
    masks["tab"] = {str(tab): rows.tab == tab for tab, _ in Counter(rows.tab.tolist()).most_common(5)}
    return {name: {label: {model: part.quality(values[mask]) for model, values in scores.items()}
                   for label, mask in group.items() if mask.any() for part in [rows.take(mask)]}
            for name, group in masks.items()}


def _list_counts(data: lgb.Dataset, rows: Showings) -> dict:
    """Say how many training lists there are, and how many have both answers and so can teach an order."""
    keys = np.column_stack((rows.user, rows.tab, rows.day))
    place = np.unique(keys, axis=0, return_inverse=True)[1].ravel()
    positives, size = np.bincount(place, rows.long_view), np.bincount(place)
    return {"lists": len(data.get_group()), "with_both_answers": int(((positives > 0) & (positives < size)).sum())}


def _gain_share(model: lgb.Booster) -> dict[str, float]:
    """Return how much each input's splits reduced the training loss, as a share of the total."""
    gain = model.feature_importance("gain")
    order = np.argsort(-gain)
    return {model.feature_name()[index]: round(float(gain[index] / gain.sum()), 4) for index in order}
