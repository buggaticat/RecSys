"""Hand-worked cases for the popularity baseline and request-time eligibility."""

import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from recsys.feed import empty_profile_feed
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

    def test_hide_seen_skips_only_strictly_earlier_impressions(self) -> None:
        result = benchmark_popularity(self.root, self.catalog, self.output, k=2, hide_seen=True)
        # Videos 1 and 3 were shown before their queries. Video 4 is first shown
        # by its own query, so it stays and moves up into the freed slots.
        self.assertEqual(result["targets_hidden_as_seen"], 2)
        self.assertEqual(result["hits"], 1)
        self.assertEqual(result["mean_removed_by_rule"], {"unavailable": 2 / 5, "seen": 14 / 5})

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

    def test_empty_feed_filters_dates_and_returns_stable_unique_results(self) -> None:
        self.write(
            self.catalog, ("video_id", "upload_dt"),
            [(1, "2022-04-20"), (2, ""), (3, "2022-04-23"), (4, "2022-04-20"),
             (5, "2022-04-22"), (6, "")],
        )
        self.write_split("standard_train", [
            (1, 20220421, 1, 1, 0), (2, 20220421, 2, 0, 0),
            (3, 20220421, 3, 1, 0), (3, 20220421, 4, 1, 0),
        ])
        self.write_split("standard_validation", [(5, 20220422, 1, 1, 0), (1, 20220422, 2, 1, 0)])
        benchmark_popularity(self.root, self.catalog, self.output)

        day = date(2022, 4, 22)
        result = empty_profile_feed(self.root, self.catalog, self.output, day)
        self.assertEqual([item["video_id"] for item in result["items"]], [1, 2, 4])
        self.assertEqual(result["returned"], 3)
        self.assertEqual(result["shortfall"], 7)
        self.assertEqual(result, empty_profile_feed(self.root, self.catalog, self.output, day))
        limited = empty_profile_feed(self.root, self.catalog, self.output, day, limit=2)
        self.assertEqual(limited["items"], result["items"][:2])
        self.assertEqual(limited["shortfall"], 0)
        next_day = empty_profile_feed(self.root, self.catalog, self.output, date(2022, 4, 23))
        self.assertEqual([item["video_id"] for item in next_day["items"]], [3, 1, 2, 4, 5])

    def test_empty_feed_rejects_stale_catalog_early_date_and_duplicate_scores(self) -> None:
        benchmark_popularity(self.root, self.catalog, self.output)
        with self.assertRaisesRegex(ValueError, "after the popularity training"):
            empty_profile_feed(self.root, self.catalog, self.output, date(2022, 4, 21))
        self.write(self.output / "popularity.csv", ("video_id", "training_long_views"), [(1, 1), (1, 1)])
        with self.assertRaisesRegex(ValueError, "duplicate video ID"):
            empty_profile_feed(self.root, self.catalog, self.output, date(2022, 4, 22))
        self.write(self.catalog, ("video_id", "upload_dt"), [(1, "2022-04-19")])
        with self.assertRaisesRegex(ValueError, "differs from the popularity run"):
            empty_profile_feed(self.root, self.catalog, self.output, date(2022, 4, 22))
