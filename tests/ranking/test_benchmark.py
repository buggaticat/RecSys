"""End-to-end check of the ranking benchmark on a small fixture."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from recsys.models.factorization_machine import FactorizationMachine
from recsys.ranking.benchmark import RankingConfig, benchmark_ranking
from recsys.ranking.features import FIELDS, FeatureEncoder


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
