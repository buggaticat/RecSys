"""Hand-worked cases for the empty-profile feed."""

import unittest
from datetime import date

from recsys.retrieval.popularity_benchmark import PopularityConfig, benchmark_popularity
from recsys.serving.popularity_feed import empty_profile_feed
from tests.helpers import temporary_folder, write_csv

ALL_DAYS = PopularityConfig(window_days=None, pool_size=100, hide_seen=False, skipped_return_hours=None)


class EmptyProfileFeedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = temporary_folder(self)
        self.catalog, self.output = self.root / "catalog.csv", self.root / "run"
        write_csv(self.catalog, ("video_id", "upload_dt"),
                  [(1, "2022-04-20"), (2, ""), (3, "2022-04-22"), (4, "2022-04-20")])
        self.write_split("standard_train", [(1, 20220421, 1, 1, 0), (2, 20220421, 2, 1, 0)])
        self.write_split("standard_validation", [(3, 20220422, 11, 1, 0), (1, 20220422, 9, 1, 0)])

    def write_split(self, split: str, rows: list) -> None:
        write_csv(
            self.root / f"{split}.csv",
            ("impression_id", "user_id", "video_id", "date", "time_ms", "long_view", "is_rand", "is_hate"),
            [(f"{split}:{i}", 1, *row, 0) for i, row in enumerate(rows, 1)],
        )

    def test_empty_feed_filters_dates_and_returns_stable_unique_results(self) -> None:
        write_csv(
            self.catalog, ("video_id", "upload_dt"),
            [(1, "2022-04-20"), (2, ""), (3, "2022-04-23"), (4, "2022-04-20"),
             (5, "2022-04-22"), (6, "")],
        )
        self.write_split("standard_train", [
            (1, 20220421, 1, 1, 0), (2, 20220421, 2, 0, 0),
            (3, 20220421, 3, 1, 0), (3, 20220421, 4, 1, 0),
        ])
        self.write_split("standard_validation", [(5, 20220422, 1, 1, 0), (1, 20220422, 2, 1, 0)])
        benchmark_popularity(self.root, self.catalog, self.output, ALL_DAYS)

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
        benchmark_popularity(self.root, self.catalog, self.output, ALL_DAYS)
        with self.assertRaisesRegex(ValueError, "after the popularity training"):
            empty_profile_feed(self.root, self.catalog, self.output, date(2022, 4, 21))
        write_csv(self.output / "popularity.csv", ("video_id", "training_long_views"), [(1, 1), (1, 1)])
        with self.assertRaisesRegex(ValueError, "duplicate video ID"):
            empty_profile_feed(self.root, self.catalog, self.output, date(2022, 4, 22))
        write_csv(self.catalog, ("video_id", "upload_dt"), [(1, "2022-04-19")])
        with self.assertRaisesRegex(ValueError, "differs from the popularity run"):
            empty_profile_feed(self.root, self.catalog, self.output, date(2022, 4, 22))
