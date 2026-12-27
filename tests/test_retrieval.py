"""Hand-worked cases for the retrieval channels, the quota merge, and the paired comparison."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from recsys.catalog import eligible_video
from recsys.data import Impression
from recsys.popularity import benchmark_popularity
from recsys.retrieval.benchmark import CHANNELS, RetrievalConfig, benchmark_retrieval, channel_sets
from recsys.retrieval.channels import Popularity, retrieve
from recsys.retrieval.content import Content, read_topics
from recsys.retrieval.itemcf import ItemCF
from recsys.retrieval.log import History, build_log, long_view_requests
from recsys.retrieval.merge import count_hits, merge, quota_grid, tune_quotas
from recsys.retrieval.metrics import UserBootstrap, paired_report
from recsys.retrieval.two_tower import TwoTower, training_requests


def make_log(rows: list[tuple[int, int, int, int, int]], catalog: dict[int, int | None]):
    """Build a log from (user, video, day, time_ms, long_view) rows."""
    return build_log(((f"row:{i}", Impression(*row)) for i, row in enumerate(rows)), catalog)


class LogTest(unittest.TestCase):
    def test_history_is_strictly_earlier_and_stays_with_its_user(self) -> None:
        log = make_log(
            [(7, 10, 20220410, 100, 1), (7, 11, 20220410, 200, 1), (7, 12, 20220410, 200, 1),
             (7, 13, 20220411, 50, 1), (8, 10, 20220410, 150, 1)],
            {video: 20220401 for video in range(10, 14)},
        )
        requests = long_view_requests(log, np.ones(5, dtype=bool))
        history = History(log, log.long_view)
        seen = {}
        for row, (start, stop) in enumerate(zip(*history.before(requests))):
            seen[requests.impression_id[row]] = log.video_ids[history.item[start:stop]].tolist()
        # Videos 11 and 12 share a millisecond, so neither is history for the other.
        self.assertEqual(seen, {"row:0": [], "row:1": [10], "row:2": [10], "row:3": [10, 11, 12], "row:4": []})
        start, stop = history.before(requests, last=2)
        self.assertEqual((stop - start).max(), 2)

    def test_availability_matches_the_shared_eligibility_rule(self) -> None:
        catalog = {1: 20220409, 2: 20220410, 3: None, 4: 20220501, 5: None}
        rows = [(1, 1, 20220409, 5, 0), (1, 3, 20220410, 10, 0), (1, 4, 20220410, 20, 1),
                (2, 99, 20220411, 1, 1), (2, 2, 20220411, 2, 0)]
        log = make_log(rows, catalog)
        first_seen: dict[int, tuple[int, int]] = {}
        for _, video, day, time_ms, _ in rows:
            first_seen[video] = min(first_seen.get(video, (day, time_ms)), (day, time_ms))
        for row, (_, _, day, time_ms, _) in enumerate(rows):
            for position, video in enumerate(log.video_ids.tolist()):
                with self.subTest(row=row, video=video):
                    self.assertEqual(
                        bool(log.available_from[position] <= log.time[row]),
                        eligible_video(video, (day, time_ms), catalog, first_seen),
                    )
        self.assertEqual(log.item.tolist(), [0, 2, 3, -1, 1])


class RetrieveTest(unittest.TestCase):
    def test_popularity_breaks_ties_by_id_and_can_leave_out_shown_videos(self) -> None:
        catalog = {video: 20220401 for video in (1, 2, 3, 4)}
        log = make_log(
            [(1, 3, 20220410, 1, 1), (2, 3, 20220410, 2, 1), (2, 2, 20220410, 3, 1),
             (3, 3, 20220410, 4, 0), (3, 4, 20220411, 5, 1)], catalog)
        fit = log.window(20220410, 20220410)
        requests = long_view_requests(log, log.window(20220411, 20220411))
        channel, history = Popularity(log, fit), History(log, log.long_view)
        shown = History(log, np.ones(5, dtype=bool))
        for expected, exclude in (([3, 2, 1, 4], None), ([2, 1, 4], shown)):
            found = retrieve(channel, requests, log, history, channel.rank, 4, exclude)[0]
            self.assertEqual(log.video_ids[found[found >= 0]].tolist(), expected)
            self.assertEqual((found >= 0).sum(), len(expected))


class ChannelTest(unittest.TestCase):
    def setUp(self) -> None:
        # Users 1-3 link videos 0 and 1. User 4 links 2 and 3. User 5 has watched only video 0.
        rows = [(1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1), (4, 2), (4, 3), (5, 0)]
        self.catalog = {video: 20220401 for video in range(6)}
        self.log = make_log(
            [(user, video, 20220410, 1 + i, 1) for i, (user, video) in enumerate(rows)]
            + [(5, 1, 20220411, 1, 1), (6, 1, 20220411, 2, 1)], self.catalog)
        self.fit = self.log.window(0, 20220410)
        self.requests = long_view_requests(self.log, self.log.window(20220411, 20220411))
        self.history = History(self.log, self.log.long_view)

    def test_itemcf_matches_a_hand_worked_similarity_and_needs_history(self) -> None:
        channel = ItemCF(self.log, self.fit, target_power=0.5)
        # Three shared viewers, each with two videos, over sqrt(4 viewers * 3 viewers).
        expected = 3 / np.log2(3) / np.sqrt(4 * 3)
        self.assertAlmostEqual(float(channel.similarity[0, 1]), expected, places=6)
        self.assertEqual(float(channel.similarity[0, 0]), 0.0)
        self.assertEqual(float(channel.similarity[0, 2]), 0.0)
        scores = channel.score(self.requests, self.history)
        self.assertAlmostEqual(scores[0, 1], expected, places=6)
        self.assertEqual(np.isfinite(scores).sum(axis=1).tolist(), [1, 0])

    def test_content_recommends_the_watched_topic_only(self) -> None:
        topics = {0: {"a": 1.0}, 1: {"a": 1.0}, 2: {"b": 1.0}, 3: {"b": 1.0}, 4: {"a": 0.5, "b": 0.5}, 5: {}}
        channel = Content(self.log, self.fit, topics, popularity_power=0.0)
        scores = channel.score(self.requests, self.history)
        self.assertAlmostEqual(scores[0, 0], 1.0, places=6)
        self.assertAlmostEqual(scores[0, 4], 1 / np.sqrt(2), places=6)
        self.assertFalse(np.isfinite(scores[0, [2, 3, 5]]).any())
        self.assertFalse(np.isfinite(scores[1]).any())

    def test_two_tower_gradients_match_finite_differences(self) -> None:
        rng = np.random.default_rng(0)
        model = TwoTower(self.log, self.fit, rng.random((6, 3)).astype(np.float32), size=4)
        model.weights = {name: value + rng.normal(0, 0.3, value.shape) for name, value in model.weights.items()}
        requests, history = training_requests(self.log, self.fit)
        gradients = model.gradients(requests, history)[1]
        for name, weights in model.weights.items():
            for index in np.ndindex(weights.shape):
                with self.subTest(name=name, index=index):
                    original, losses = weights[index], []
                    for shift in (1e-5, -1e-5):
                        weights[index] = original + shift
                        losses.append(model.gradients(requests, history)[0])
                    weights[index] = original
                    self.assertAlmostEqual((losses[0] - losses[1]) / 2e-5, gradients[name][index], places=6)

    def test_two_tower_starts_at_popularity_needs_history_and_repeats_from_its_seed(self) -> None:
        vectors = np.zeros((6, 1), dtype=np.float32)
        requests, history = training_requests(self.log, self.fit)
        runs = []
        for _ in range(2):
            model = TwoTower(self.log, self.fit, vectors, size=4, seed=1)
            before = model.score(self.requests, self.history)
            losses = list(model.train(requests, history, epochs=20, batch=4, rate=0.05))
            self.assertLess(losses[-1], losses[0])
            runs.append(model.score(self.requests, self.history))
        # The untrained vectors are tiny, so the starting order is the share of long views.
        self.assertEqual(np.argsort(-before[0], kind="stable")[:2].tolist(), [0, 1])
        # User 6 has no history and is left to popularity.
        self.assertFalse(np.isfinite(before[1]).any())
        np.testing.assert_array_equal(runs[0], runs[1])


class MergeTest(unittest.TestCase):
    def test_duplicates_do_not_use_quota_and_popularity_fills_short_lists(self) -> None:
        personal = np.array([[5, 6, 7, 8], [9, -1, -1, -1]])
        popular = np.array([[5, 0, 1, 2], [0, 1, 2, 3]])
        pool, source = merge([personal, popular], (2, 2), 4, 10)
        # Popularity's first pick, 5, is already in the pool, so it adds 0 and 1 instead.
        self.assertEqual(pool.tolist(), [[5, 6, 0, 1], [9, 0, 1, 2]])
        self.assertEqual(source.tolist(), [[0, 0, 1, 1], [0, 1, 1, 1]])

    def test_pool_size_never_depends_on_the_quota(self) -> None:
        rng = np.random.default_rng(0)
        lists = [np.stack([rng.permutation(30)[:10] for _ in range(50)]) for _ in range(3)]
        targets = rng.integers(30, size=50)
        for quotas in quota_grid(3, 10, 5):
            pool, _ = merge(lists, quotas, 10, 30)
            self.assertTrue(all(len(set(row)) == 10 and min(row) >= 0 for row in pool.tolist()))
            self.assertEqual(count_hits(lists, quotas, targets, 10, 30), (pool == targets[:, None]).sum())
        with self.assertRaisesRegex(ValueError, "sum to 10"):
            merge(lists, (5, 5, 5), 10, 30)

    def test_tuning_finds_the_best_split_and_prefers_popularity_on_ties(self) -> None:
        personal, popular = np.array([[1, 2], [1, 2]]), np.array([[3, 4], [3, 4]])
        self.assertEqual(tune_quotas([personal, popular], np.array([1, 3]), 2, 5, 1), ((1, 1), 1.0))
        self.assertEqual(tune_quotas([personal, popular], np.array([0, 0]), 2, 5, 1), ((0, 2), 0.0))


class BootstrapTest(unittest.TestCase):
    def test_pairs_runs_on_the_same_users(self) -> None:
        users = np.repeat(np.arange(200), 3)
        reference = np.random.default_rng(1).integers(2, size=600).astype(bool)
        bootstrap = UserBootstrap(users, seed=0, replicates=200)
        same = paired_report(reference, reference, bootstrap)
        self.assertEqual((same["difference"], same["ci95"]), (0.0, [0.0, 0.0]))
        better = paired_report(np.ones(600, dtype=bool), np.zeros(600, dtype=bool), bootstrap)
        self.assertEqual((better["difference"], better["ci95"], better["gained"]), (1.0, [1.0, 1.0], 600))


class BenchmarkTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.catalog = self.root / "catalog.csv"
        self.write(self.catalog, ("video_id", "upload_dt", "tag"),
                   [(video, "2022-04-01", "1,2" if video else "") for video in range(12)])
        self.write_topics(range(12))
        rng = np.random.default_rng(3)
        # Even users watch even videos, so earlier long views predict later ones.
        self.write_split("standard_train", [
            (user, int(rng.integers(6)) * 2 + user % 2, 20220409 + day, 1 + day * 100 + user, 1, 0)
            for day in range(13) for user in range(20)])
        self.write_split("standard_validation", [
            (user, int(rng.integers(6)) * 2 + user % 2, 20220422 + day, 5000 + day * 100 + user, 1, 0)
            for day in range(3) for user in range(22)])

    def write(self, path: Path, header: tuple, rows: list) -> None:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)

    def write_split(self, split: str, rows: list) -> None:
        self.write(self.root / f"{split}.csv",
                   ("impression_id", "user_id", "video_id", "date", "time_ms", "long_view", "is_rand"),
                   [(f"{split}:{i}", *row) for i, row in enumerate(rows)])

    def write_topics(self, videos: range) -> None:
        levels = [f"category_{level}{suffix}" for suffix in ("", "_prob") for level in range(1, 5)]
        self.write(self.root / "video_text.csv", ("video_id", *levels),
                   [(video, ("even", "odd")[video % 2], "", "", "", 0.9, "", "", "") for video in videos])

    def run_benchmark(self, names: tuple[str, ...], output: str = "run") -> dict:
        config = RetrievalConfig(k=4, quota_step=1, replicates=50)
        return benchmark_retrieval(self.root, self.catalog, self.root, self.root / output, names, config)

    def test_all_channels_beat_popularity_when_taste_is_learnable(self) -> None:
        report = self.run_benchmark(CHANNELS)
        runs = report["runs"]
        for name in ("itemcf", "content", "two_tower"):
            self.assertGreater(runs[name]["recall"], runs["popularity"]["recall"], name)
        full = runs[" + ".join(CHANNELS)]
        self.assertEqual((sum(full["quotas"].values()), full["mean_pool_size"]), (4, 4.0))
        self.assertEqual(set(report["lost_without"]), set(CHANNELS))
        self.assertEqual(report["slices"]["earlier_long_views"]["0"]["requests"], 2)
        with (self.root / "run" / "validation_hits.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(sum(int(row["itemcf"]) for row in rows), runs["itemcf"]["hits"])
        with np.load(self.root / "run" / "validation_pool.npz") as saved:
            self.assertEqual(saved["impression_id"].astype(str).tolist(), [row["impression_id"] for row in rows])
            targets = np.array([int(row["target_video_id"]) for row in rows])
            self.assertEqual(int((saved["video_id"] == targets[:, None]).sum()), full["hits"])

    def test_rejects_metadata_that_misses_catalog_videos(self) -> None:
        self.assertEqual(read_topics(self.catalog, self.root)[1], {"tag:1": 1.0, "tag:2": 1.0, "category_1:odd": 0.9})
        self.write_topics(range(11))
        with self.assertRaisesRegex(ValueError, "covers 11 of 12"):
            self.run_benchmark(CHANNELS)
        self.assertFalse((self.root / "run").exists())

    def test_first_run_reproduces_the_popularity_benchmark(self) -> None:
        report = self.run_benchmark(("popularity",))
        baseline = benchmark_popularity(self.root, self.catalog, self.root / "baseline", k=4)
        self.assertEqual(report["runs"]["popularity, repeats allowed"]["hits"], baseline["hits"])
        self.assertEqual(report["validation_requests"], baseline["positive_queries"])
        self.assertEqual(json.loads((self.root / "run" / "metrics.json").read_text(encoding="utf-8")), report)
        with self.assertRaises(FileExistsError):
            self.run_benchmark(("popularity",))

    def test_sets_cover_each_step_each_channel_alone_and_each_left_out(self) -> None:
        self.assertEqual(list(channel_sets(("a", "b", "c"))), ["a", "a + b", "a + b + c", "b", "c", "b + c", "a + c"])
        with self.assertRaisesRegex(ValueError, "Choose distinct channels"):
            self.run_benchmark(("popularity", "missing"))
        self.assertFalse((self.root / "run").exists())


if __name__ == "__main__":
    unittest.main()
