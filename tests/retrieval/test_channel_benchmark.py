"""End-to-end checks of the channel comparison on a small fixture with learnable taste."""

import csv
import json
import unittest

import numpy as np

from recsys.data.video_categories import read_topics
from recsys.retrieval.channel_benchmark import CHANNELS, ChannelConfigs, benchmark_retrieval
from recsys.retrieval.channel_comparison import CandidateConfig, RetrievalConfig, channel_sets
from recsys.retrieval.channels.itemcf import ItemCFConfig
from recsys.retrieval.channels.two_tower import TwoTowerChannelConfig
from recsys.retrieval.popularity_benchmark import PopularityConfig, benchmark_popularity
from tests.helpers import temporary_folder, tower_config, write_csv


class BenchmarkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = temporary_folder(self)
        self.catalog = self.root / "catalog.csv"
        write_csv(self.catalog, ("video_id", "upload_dt", "tag", "author_id", "upload_type", "video_duration"),
                  [(video, "2022-04-01", "1,2" if video else "", video, "Web", 30_000) for video in range(12)])
        self.write_topics(range(12))
        rng = np.random.default_rng(3)
        # Even users watch even videos, so earlier long views predict later ones.
        self.write_split("standard_train", [
            (user, int(rng.integers(6)) * 2 + user % 2, 20220409 + day, 1 + day * 100 + user, 1, 0)
            for day in range(13) for user in range(20)])
        self.write_split("standard_validation", [
            (user, int(rng.integers(6)) * 2 + user % 2, 20220422 + day, 5000 + day * 100 + user, 1, 0)
            for day in range(3) for user in range(22)])

    def write_split(self, split: str, rows: list) -> None:
        write_csv(self.root / f"{split}.csv",
                   ("impression_id", "user_id", "video_id", "date", "time_ms", "long_view", "is_rand", "is_hate",
                   "play_time_ms", "duration_ms", "tab"),
                  [(f"{split}:{i}", *row, 0, 20_000, 30_000, 1) for i, row in enumerate(rows)])

    def write_topics(self, videos: range) -> None:
        levels = [f"category_{level}{suffix}" for suffix in ("", "_prob") for level in range(1, 5)]
        write_csv(self.root / "video_text.csv", ("video_id", *levels),
                   [(video, ("even", "odd")[video % 2], "", "", "", 0.9, "", "", "") for video in videos])

    def run_benchmark(self, names: tuple[str, ...], output: str = "run") -> dict:
        config = RetrievalConfig(k=4, quota_step=1, replicates=50)
        channels = ChannelConfigs(
            CandidateConfig(per_channel=12, skipped_return_hours=24),
            ItemCFConfig(0.5, [0.4, 0.6], recent_views=50, half_life=20.0),
            tower_config(TwoTowerChannelConfig, random_videos=12, max_epochs=8, index="Flat", index_search=""))
        return benchmark_retrieval(self.root, self.catalog, self.root, self.root / output, channels, names, config)

    def test_all_channels_beat_popularity_when_taste_is_learnable(self) -> None:
        report = self.run_benchmark(CHANNELS)
        runs = report["runs"]
        for name in ("itemcf", "content", "two_tower"):
            self.assertGreater(runs[name]["recall"], runs["popularity"]["recall"], name)
        full = runs[" + ".join(CHANNELS)]
        self.assertEqual((sum(full["quotas"].values()), full["mean_list_size"]), (4, 4.0))
        self.assertEqual(set(report["lost_without"]), set(CHANNELS))
        tried = [trial["settings"]["target_power"] for trial in report["channels"]["itemcf"]["trials"]]
        self.assertEqual(tried, report["channel_configs"]["itemcf"]["target_powers"])
        self.assertEqual(len(report["channels"]["two_tower"]["trials"]), 8)
        self.assertEqual(report["slices"]["earlier_long_views"]["0"]["requests"], 2)
        with (self.root / "run" / "validation_hits.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(sum(int(row["itemcf"]) for row in rows), runs["itemcf"]["hits"])
        with np.load(self.root / "run" / "validation_pool.npz") as saved:
            self.assertEqual(saved["impression_id"].astype(str).tolist(), [row["impression_id"] for row in rows])
            targets = np.array([int(row["target_video_id"]) for row in rows])
            self.assertEqual(int((saved["video_id"] == targets[:, None]).sum()), full["pool"]["hits"])
            self.assertEqual((saved["video_id"] >= 0).sum(axis=1).mean(), full["pool"]["mean_size"])
            self.assertTrue(((saved["source"] >= 0) == (saved["video_id"] >= 0)).all())
        # Popularity hands over all 12 videos, so merging adds none and only the filter changes the size.
        self.assertEqual(full["pool"]["mean_merged"], 12)
        self.assertEqual(full["pool"]["mean_size"], 12 - sum(full["pool"]["mean_removed_by_rule"].values()))

    def test_rejects_metadata_that_misses_catalog_videos(self) -> None:
        self.assertEqual(read_topics(self.catalog, self.root)[1], {"tag:1": 1.0, "tag:2": 1.0, "category_1:odd": 0.9})
        self.write_topics(range(11))
        with self.assertRaisesRegex(ValueError, "covers 11 of 12"):
            self.run_benchmark(CHANNELS)
        self.assertFalse((self.root / "run").exists())

    def test_first_run_matches_the_saved_popularity_list(self) -> None:
        report = self.run_benchmark(("popularity",))
        # The channel still counts all of training and then stops, like the list saved with this window.
        all_days = PopularityConfig(window_days=None, pool_size=4, hide_seen=False, skipped_return_hours=None)
        baseline = benchmark_popularity(self.root, self.catalog, self.root / "baseline", all_days)
        with (self.root / "baseline" / "popularity.csv").open(encoding="utf-8", newline="") as stream:
            top = [row["video_id"] for row in csv.DictReader(stream)][:4]
        with (self.root / "standard_validation.csv").open(encoding="utf-8", newline="") as stream:
            hits = sum(row["video_id"] in top for row in csv.DictReader(stream))
        self.assertEqual(report["runs"]["popularity, repeats allowed"]["hits"], hits)
        self.assertEqual(report["validation_requests"], baseline["positive_queries"])
        self.assertEqual(json.loads((self.root / "run" / "metrics.json").read_text(encoding="utf-8")), report)
        with self.assertRaises(FileExistsError):
            self.run_benchmark(("popularity",))

    def test_sets_cover_each_step_each_channel_alone_and_each_left_out(self) -> None:
        self.assertEqual(list(channel_sets(("a", "b", "c"))), ["a", "a + b", "a + b + c", "b", "c", "b + c", "a + c"])
        with self.assertRaisesRegex(ValueError, "Choose distinct channels"):
            self.run_benchmark(("popularity", "missing"))
        self.assertFalse((self.root / "run").exists())
