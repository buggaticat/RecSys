"""Hand-worked cases for the popularity baseline and request-time eligibility."""

import csv
import tempfile
import unittest
from pathlib import Path

from recsys.popularity import benchmark_popularity


class PopularityTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.catalog = self.root / "catalog.csv"
        self.output = self.root / "run"
        self.write(
            self.catalog, ("video_id", "upload_dt"),
            [(1, "2022-04-20"), (2, ""), (3, "2022-04-22"), (4, "2022-04-20")],
        )
        self.write_split("standard_train", [(1, 20220421, 1, 1, 0), (2, 20220421, 2, 1, 0)])
        self.write_split(
            "standard_validation",
            [(3, 20220422, 11, 1, 0), (1, 20220422, 9, 1, 0),
             (3, 20220422, 10, 1, 0), (3, 20220422, 10, 0, 0),
             (4, 20220422, 12, 1, 0), (99, 20220422, 20, 1, 0)],
        )

    def write(self, path: Path, header: tuple, rows: list) -> None:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)

    def write_split(self, split: str, rows: list) -> None:
        self.write(
            self.root / f"{split}.csv",
            ("impression_id", "user_id", "video_id", "date", "time_ms", "long_view", "is_rand"),
            [(f"{split}:{i}", 1, *row) for i, row in enumerate(rows, 1)],
        )

    def test_scores_fixed_training_counts_with_point_in_time_eligibility(self) -> None:
        result = benchmark_popularity(self.root, self.catalog, self.output, k=2)
        self.assertEqual(result["positive_queries"], 5)
        self.assertEqual(result["training_long_views"], 2)
        self.assertEqual(result["eligible_targets"], 3)
        self.assertEqual(result["targets_missing_from_catalog"], 1)
        self.assertEqual(result["targets_without_training_impressions"], 4)
        self.assertEqual(result["hits"], 1)
        self.assertEqual(result["recall_at_k"], 1 / 5)
        self.assertEqual(result["eligible_recall_at_k"], 1 / 3)
        self.assertEqual(result["target_coverage"], 3 / 5)
        self.assertEqual(result["full_candidate_list_rate"], 1.0)

        with (self.output / "validation_predictions.csv").open(newline="") as stream:
            predictions = list(csv.DictReader(stream))
        self.assertEqual([row["target_eligible"] for row in predictions], ["1", "1", "0", "1", "0"])
        self.assertEqual([row["target_rank"] for row in predictions], ["", "1", "", "", ""])
        with (self.output / "popularity.csv").open(newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(rows[1:], [["1", "1"], ["2", "1"], ["3", "0"], ["4", "0"]])

    def test_rejects_randomized_validation_without_output(self) -> None:
        self.write_split("standard_validation", [(1, 20220422, 1, 1, 1)])
        with self.assertRaisesRegex(ValueError, "is_rand"):
            benchmark_popularity(self.root, self.catalog, self.output)
        self.assertFalse(self.output.exists())

    def test_reports_undefined_eligible_recall(self) -> None:
        self.write_split("standard_validation", [(99, 20220422, 1, 1, 0)])
        result = benchmark_popularity(self.root, self.catalog, self.output)
        self.assertEqual(result["recall_at_k"], 0.0)
        self.assertIsNone(result["eligible_recall_at_k"])
