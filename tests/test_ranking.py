import csv
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

try:
    import numpy as np
except ModuleNotFoundError:
    raise unittest.SkipTest("Install the ranking extra to run the ranking fixtures.")

from recsys.factorization_machine import FactorizationMachine
from recsys.ranking import FIELDS, FeatureEncoder, RankingConfig, benchmark_ranking
from recsys.ranking_metrics import summarize, user_contributions


class RankingMetricsTest(unittest.TestCase):
    def test_tied_scores_and_single_class_groups(self):
        # The mixed users have one and two positives respectively. Their AUCs are
        # 0.5 (tie) and 0 (negative ranked first). The next two users have one class.
        users = np.array([1, 2, 1, 2, 2, 3, 4])
        labels = np.array([0, 0, 1, 1, 1, 1, 0])
        scores = np.array([5, 9, 5, 3, 2, 0, 1], dtype=float)
        report = summarize(user_contributions(users, labels, scores), len(users))
        self.assertAlmostEqual(report["GAUC"], 0.5 / 3)
        discount2 = 1 / math.log2(3)
        self.assertAlmostEqual(report["nDCG@5"], (discount2 + (discount2 + 0.5) / (1 + discount2) + 1) / 4)
        self.assertEqual(report["mixed_label_users"], 2)
        self.assertEqual(report["mixed_label_positives"], 3)

    def test_oracle_and_all_negative_auc_default(self):
        users = np.array([1, 1, 2])
        labels = np.array([0, 1, 0])
        mixed = summarize(user_contributions(users, labels, labels), len(labels))
        self.assertEqual((mixed["GAUC"], mixed["nDCG@5"]), (1, 0.5))
        negative = summarize(user_contributions(users, labels * 0, labels), len(labels))
        self.assertEqual((negative["GAUC"], negative["nDCG@5"]), (0.5, 0))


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
                                     "date", "time_ms", "is_rand", "play_time_ms", "is_like"))
                    writer.writerows((f"{name}:{i}", *row, day, 1234, 0, "unused", "unused")
                                     for i, row in enumerate(rows))
            for name in ("standard_test", "randomized_test"):
                (root / f"{name}.csv").write_text("invalid and sealed\n", encoding="utf-8")

            output = root / "result"
            report = benchmark_ranking(root, catalog, output, RankingConfig(epochs=2, batch_size=2))
            self.assertEqual(report["validation"]["factorization_machine"]["rows"], len(valid))
            self.assertEqual(report["validation"]["positives"], 2)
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
            with self.assertRaises(FileExistsError):
                benchmark_ranking(root, catalog, output)