"""The tab-aware comparator, and an end-to-end check of the ranking benchmark on a small fixture."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from recsys.models.factorization_machine import FactorizationMachine
from recsys.ranking.factorization_machine_benchmark import RankingConfig, _fit, _popularity, benchmark_ranking
from recsys.ranking.factorization_machine_inputs import FIELDS, ROW_DTYPE, FeatureEncoder


class PopularityTest(unittest.TestCase):
    def test_tab_shift_moves_videos_between_tabs_but_not_within_one(self):
        # Tab 1 is long-viewed 3 times in 4 and tab 0 once in 4, over the same two videos. The overall rate is 1/2.
        rows = [(1, video, 0, tab, 1000, label) for video, tab, labels in (
            (11, 0, [1] * 20 + [0] * 20), (12, 0, [0] * 40), (11, 1, [1] * 40), (12, 1, [1] * 20 + [0] * 20),
        ) for label in labels]
        train = np.array(rows, dtype=ROW_DTYPE)
        shown = np.array([(1, 11, 0, 0, 1000, 0), (1, 12, 0, 0, 1000, 0), (1, 11, 0, 1, 1000, 0),
                          (1, 12, 0, 1, 1000, 0), (1, 11, 0, 9, 1000, 0)], dtype=ROW_DTYPE)
        scores = _popularity(train, shown)
        video = [0.7, 0.3, 0.7, 0.3, 0.7]  # (60 + 10) / (80 + 20), and (20 + 10) / (80 + 20).
        np.testing.assert_allclose(scores["smoothed_popularity"], video)
        # The tabs smooth to 0.3 and 0.7, so the shift is odds of 3/7 or 7/3. The unseen tab 9 has no shift.
        np.testing.assert_allclose(scores["tab_aware_popularity"], [0.5, 9 / 58, 49 / 58, 0.5, 0.7])


class EpochChoiceTest(unittest.TestCase):
    def test_the_epoch_is_chosen_within_tabs(self):
        # Tab 0 is mostly long views and tab 1 mostly not. Epoch 1 only knows that. Epoch 2 orders each tab correctly.
        labels = (1, 1, 1, 0, 0, 0, 0, 1)
        val = np.array([(1, video, 0, video // 4, 1000, label) for video, label in enumerate(labels)], dtype=ROW_DTYPE)
        epochs = [np.array([5, 6, 7, 8, 3, 2, 1, 0.0]), np.array([3, 2.5, 2, 1, 7, 8, 9, 10.0])]
        features = np.zeros((len(val), 1), dtype=np.int64)
        with patch.object(FactorizationMachine, "predict", side_effect=epochs):
            _, history, best = _fit(features, val["long_view"], features, val, RankingConfig(epochs=2), 1)
        self.assertGreater(history[0]["primary"], history[1]["primary"])  # Per-user lists would choose epoch 1.
        self.assertEqual(best, 2)


class RankingBenchmarkTest(unittest.TestCase):
    def test_checkpoint_round_trip_and_protected_splits(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalog = root / "catalog.csv"
            catalog.write_text("video_id,author_id\n11,21\n12,22\n13,23\n", encoding="utf-8")
            train = [(1, 11, 0, 1000, 1), (1, 12, 1, 2000, 0),
                     (2, 11, 0, 1000, 1), (2, 12, 1, 2000, 0)]
            valid = [(1, 12, 1, 2000, 0), (1, 11, 0, 1000, 1),
                     (1, 11, 0, 1000, 1), (3, 13, 2, 6000, 0)]
            for name, day, rows in (("standard_train", 20220420, train), ("standard_validation", 20220422, valid)):
                with (root / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(("impression_id", "user_id", "video_id", "tab", "duration_ms", "long_view",
                                     "date", "time_ms", "is_rand", "play_time_ms", "is_like", "is_hate"))
                    writer.writerows((f"{name}:{i}", *row, day, 1234, 0, "unused", "unused", 0)
                                     for i, row in enumerate(rows))
            for name in ("standard_test", "randomized_test"):
                (root / f"{name}.csv").write_text("invalid and sealed\n", encoding="utf-8")

            output = root / "result"
            report = benchmark_ranking(root, catalog, output, RankingConfig(epochs=2, batch_size=2))
            self.assertEqual(report["validation"]["factorization_machine"]["rows"], len(valid))
            self.assertEqual(report["validation"]["positives"], 2)
            self.assertEqual(report["validation"]["factorization_machine"]["lists"], 2)
            by_tab = report["by_user_tab"]["validation"]
            self.assertEqual(by_tab["factorization_machine"]["lists"], 3)  # User 1 saw two tabs.
            self.assertEqual(by_tab["tab_aware_popularity"], by_tab["smoothed_popularity"])
            self.assertEqual(report["validation_unknown_categories"]["user_id"], 1)
            self.assertEqual(report["validation_unknown_categories"]["video_id"], 1)
            self.assertEqual(report["validation_unknown_categories"]["tab"], 1)

            with np.load(output / "factorization_machine.npz") as saved:
                encoder = FeatureEncoder(
                    saved["duration_edges"], tuple(saved[f"{field}_keys"] for field in FIELDS),
                    tuple(saved[f"{field}_codes"] for field in FIELDS)
                )
                self.assertEqual(encoder.duration_edges[-1], 2000)
                fm = FactorizationMachine(encoder.size, 16, 0.001, 0)
                fm.weights, fm.factors, fm.bias = saved["weights"], saved["factors"], saved["bias"]
                values = np.array([(user, video, video + 10, tab, duration) for user, video, tab, duration, _ in valid],
                                  dtype=[(field, "i8") for field in (*FIELDS[:-1], "duration_ms")])
                features, _ = encoder.transform(values)

            with (output / "validation_predictions.csv").open(encoding="utf-8", newline="") as stream:
                predictions = list(csv.DictReader(stream))
            self.assertEqual([row["impression_id"] for row in predictions],
                             [f"standard_validation:{i}" for i in range(len(valid))])
            np.testing.assert_array_equal(fm.predict(features), [float(row["fm_logit"]) for row in predictions])
            self.assertAlmostEqual(float(predictions[-1]["smoothed_popularity"]), 0.5)
            self.assertEqual([int(row["tab"]) for row in predictions], [row[2] for row in valid])
            # Video 12 was never long-viewed: (0 + 10) / (2 + 20). Tab 1 has the same rate, so its odds count twice.
            self.assertAlmostEqual(float(predictions[0]["smoothed_popularity"]), 10 / 22)
            self.assertAlmostEqual(float(predictions[0]["tab_aware_popularity"]), 100 / 244)
            with self.assertRaises(FileExistsError):
                benchmark_ranking(root, catalog, output)
