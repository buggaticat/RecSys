"""Hand-worked cases for the popularity baseline."""

import csv
import unittest

from recsys.retrieval.popularity_benchmark import PopularityConfig, benchmark_popularity
from tests.helpers import temporary_folder, write_csv


def settings(window_days: float | None = None, pool_size: int = 100, hide_seen: bool = False,
             skipped_return_hours: float | None = 24) -> PopularityConfig:
    return PopularityConfig(window_days, pool_size, hide_seen, skipped_return_hours)


class PopularityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = temporary_folder(self)
        self.catalog = self.root / "catalog.csv"
        self.output = self.root / "run"
        write_csv(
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

    def write_split(self, split: str, rows: list, not_interested: tuple[int, ...] = ()) -> None:
        """Write rows for user 1. `not_interested` lists the row numbers, from 1, that the user rejected."""
        write_csv(
            self.root / f"{split}.csv",
            ("impression_id", "user_id", "video_id", "date", "time_ms", "long_view", "is_rand", "is_hate"),
            [(f"{split}:{i}", 1, *row, int(i in not_interested)) for i, row in enumerate(rows, 1)],
        )

    def test_scores_every_earlier_long_view_with_point_in_time_eligibility(self) -> None:
        result = benchmark_popularity(self.root, self.catalog, self.output, settings(pool_size=2))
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
        result = benchmark_popularity(self.root, self.catalog, self.output, settings(pool_size=2, hide_seen=True))
        # Videos 1 and 3 were shown before their queries. Video 4 is first shown
        # by its own query, so it stays and moves up into the freed slots.
        self.assertEqual(result["targets_hidden_as_seen"], 2)
        self.assertEqual(result["hits"], 1)
        self.assertEqual(result["mean_removed_by_rule"], {"unavailable": 2 / 5, "not_interested": 0, "seen": 14 / 5})

    def test_a_skipped_video_returns_after_the_wait_but_a_long_viewed_one_does_not(self) -> None:
        day = 24 * 60 * 60 * 1000
        self.write_split("standard_train", [(1, 20220421, 1, 1, 0), (2, 20220421, 1, 0, 0)])
        # Both come back 24 hours later. Video 2 was skipped, so only video 2 may be recommended.
        self.write_split("standard_validation", [(1, 20220422, 1 + day, 1, 0), (2, 20220422, 1 + day, 1, 0)])
        for hours, hits in ((24, 1), (25, 0), (None, 0)):
            with self.subTest(hours=hours):
                result = benchmark_popularity(self.root, self.catalog, self.root / f"run-{hours}",
                                              settings(hide_seen=True, skipped_return_hours=hours))
                self.assertEqual((result["hits"], result["targets_hidden_as_seen"]), (hits, 2 - hits))

    def test_a_rejected_video_never_returns_even_when_repeats_are_allowed(self) -> None:
        day = 24 * 60 * 60 * 1000
        self.write_split("standard_train", [(1, 20220421, 1, 0, 0), (2, 20220421, 1, 0, 0)], not_interested=(1,))
        self.write_split("standard_validation", [(1, 20220422, 1 + day, 1, 0), (2, 20220422, 1 + day, 1, 0)])
        for hide_seen in (True, False):
            with self.subTest(hide_seen=hide_seen):
                result = benchmark_popularity(self.root, self.catalog, self.root / f"run-{hide_seen}",
                                              settings(hide_seen=hide_seen))
                # Both were skipped a day ago. Only video 2 was not rejected, so only it comes back.
                self.assertEqual((result["hits"], result["mean_removed_by_rule"]["not_interested"]), (1, 1.0))

    def test_rejects_randomized_validation_without_output(self) -> None:
        self.write_split("standard_validation", [(1, 20220422, 1, 1, 1)])
        with self.assertRaisesRegex(ValueError, "is_rand"):
            benchmark_popularity(self.root, self.catalog, self.output, settings())
        self.assertFalse(self.output.exists())

    def test_reports_undefined_eligible_recall(self) -> None:
        self.write_split("standard_validation", [(99, 20220422, 1, 1, 0)])
        result = benchmark_popularity(self.root, self.catalog, self.output, settings())
        self.assertEqual(result["recall_at_k"], 0.0)
        self.assertIsNone(result["eligible_recall_at_k"])
