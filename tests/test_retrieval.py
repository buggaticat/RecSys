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
from recsys.retrieval.benchmark import RetrievalConfig, benchmark_retrieval, channel_sets
from recsys.retrieval.channels import Popularity, retrieve
from recsys.retrieval.log import History, build_log, long_view_requests
from recsys.retrieval.merge import count_hits, merge, quota_grid, tune_quotas
from recsys.retrieval.metrics import UserBootstrap, paired_report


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
        self.write(self.catalog, ("video_id", "upload_dt"), [(video, "2022-04-01") for video in range(12)])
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

    def test_first_run_reproduces_the_popularity_benchmark(self) -> None:
        config = RetrievalConfig(k=4, quota_step=1, replicates=50)
        report = benchmark_retrieval(self.root, self.catalog, self.root / "run", ("popularity",), config)
        baseline = benchmark_popularity(self.root, self.catalog, self.root / "baseline", k=4)
        self.assertEqual(report["runs"]["popularity, repeats allowed"]["hits"], baseline["hits"])
        self.assertEqual(report["validation_requests"], baseline["positive_queries"])
        self.assertEqual(json.loads((self.root / "run" / "metrics.json").read_text(encoding="utf-8")), report)
        with self.assertRaises(FileExistsError):
            benchmark_retrieval(self.root, self.catalog, self.root / "run", ("popularity",), config)

    def test_sets_cover_each_step_each_channel_alone_and_each_left_out(self) -> None:
        self.assertEqual(list(channel_sets(("a", "b", "c"))), ["a", "a + b", "a + b + c", "b", "c", "b + c", "a + c"])
        with self.assertRaisesRegex(ValueError, "Choose distinct channels"):
            benchmark_retrieval(self.root, self.catalog, self.root / "run", ("popularity", "missing"))
        self.assertFalse((self.root / "run").exists())


if __name__ == "__main__":
    unittest.main()
