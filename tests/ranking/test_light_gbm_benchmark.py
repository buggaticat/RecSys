"""LightGBM must learn a planted taste under both objectives, and the benchmark must leave the test files alone."""

import unittest
from dataclasses import replace

import numpy as np

from recsys.data.captions_and_categories import FIELDS
from recsys.evaluation.ranking_metrics import summarize, user_contributions
from recsys.ranking.factorization_machine_benchmark import RankingConfig, benchmark_ranking
from recsys.ranking.light_gbm import Showings, LightGBMConfig, TuningRanges, training_data
from recsys.ranking.light_gbm_benchmark import benchmark_light_gbm
from recsys.ranking.light_gbm_inputs import InputSettings
from tests.helpers import temporary_folder, write_csv

CONFIG = LightGBMConfig(
    inputs=InputSettings(recent_days=2, smoothing=5, memory="200MB"),
    tune=TuningRanges(num_leaves=[4, 8], min_data_in_leaf=[5], feature_fraction=[1.0], lambda_l2=[0]),
    tries=2, objectives=["binary", "lambdarank"], learning_rate=0.1, max_trees=30, patience=10, check_every=5,
    seeds=[0, 1], threads=1)
HEADER = ("impression_id", "user_id", "video_id", "date", "hourmin", "time_ms", "is_hate", "long_view", "play_time_ms",
          "duration_ms", "is_rand", "tab")


class LightGBMBenchmarkTest(unittest.TestCase):
    def test_lists_hold_one_person_tab_and_day(self) -> None:
        rows = Showings(np.arange(6.0)[:, None], ["seconds"], np.array([1, 0, 1, 0, 1, 0], dtype=bool),
                        user=np.array([2, 1, 1, 1, 1, 2]), tab=np.array([0, 0, 0, 1, 0, 0]),
                        day=np.array([1, 1, 1, 1, 2, 1]))
        self.assertEqual(training_data(rows, 1).get_group().tolist(), [2, 1, 1, 2])

    def test_tries_are_distinct_and_repeatable(self) -> None:
        combinations = CONFIG.combinations()
        self.assertEqual(combinations, CONFIG.combinations())
        self.assertEqual({each["num_leaves"] for each in combinations}, {4, 8})
        with self.assertRaisesRegex(ValueError, "Unknown objectives"):
            replace(CONFIG, objectives=["regression"])

    def test_both_objectives_learn_a_planted_taste(self) -> None:
        root = temporary_folder(self)
        rng = np.random.default_rng(0)
        start = 1_649_433_600_000  # 2022-04-09 00:00 in China.
        rows = {"standard_train": [], "standard_validation": []}
        for day in range(20):
            split = "standard_train" if day < 13 else "standard_validation"
            for person in range(12):
                for video in rng.permutation(10)[:5].tolist():
                    # Each person long-views one of the two categories, whichever video it is.
                    likes = int(video % 2 == person % 2)
                    clock = start + day * 86_400_000 + int(rng.integers(20 * 3_600_000))
                    rows[split].append((f"{split}:{len(rows[split])}", person, video, 20220409 + day, 0, clock, 0,
                                        likes, 9000 * likes, 10_000, 0, 1))
        for split, lines in rows.items():
            write_csv(root / f"{split}.csv", HEADER, lines)
        for split in ("standard_test", "randomized_test"):
            (root / f"{split}.csv").write_text("invalid and sealed\n", encoding="utf-8")
        write_csv(root / "catalog.csv", ("video_id", "author_id", "upload_dt", "upload_type", "video_duration", "tag"),
                  [(video, 50 + video, "2022-04-01", "ShortImport", 10_000, "") for video in range(10)])
        write_csv(root / "video_text.csv", FIELDS,
                  [(video, "", "", 10_000, "food" if video % 2 else "music", "", "", "", 0.9, "", "", "")
                   for video in range(10)])
        benchmark_ranking(root, root / "catalog.csv", root / "baseline", RankingConfig(epochs=1))

        report = benchmark_light_gbm(root, root / "catalog.csv", root, root / "baseline", root / "trees", CONFIG)
        frozen = report["validation"]["frozen"]
        for objective in CONFIG.objectives:
            self.assertGreater(frozen["mean_over_seeds"][objective]["GAUC"], 0.95)
            self.assertTrue((root / "trees" / f"{objective}-seed1.txt").is_file())
        # Without personal history, the videos look alike to everybody.
        self.assertLess(report["left_out"]["all_personal_history"]["GAUC"], 0.8)

        # The baseline keeps the score that its own run reported.
        saved = np.genfromtxt(root / "baseline" / "validation_predictions.csv", delimiter=",", names=True, dtype=None,
                              encoding="utf-8")
        expected = summarize(user_contributions(saved["user_id"], saved["long_view"], saved["fm_logit"], saved["tab"]),
                             len(saved))
        self.assertEqual(frozen["baselines"]["factorization_machine"], expected)
        with self.assertRaises(FileExistsError):
            benchmark_light_gbm(root, root / "catalog.csv", root, root / "baseline", root / "trees", CONFIG)
