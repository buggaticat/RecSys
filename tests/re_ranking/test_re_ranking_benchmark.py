"""End-to-end checks: score a retrieval pool, then compare the re-rankers on it."""

import json
import unittest

import numpy as np

from recsys.re_ranking.re_ranking_benchmark import (
    MethodWeights,
    PageMeasures,
    ReRankingConfig,
    at_equal_variety,
    benchmark_re_ranking,
    measure,
)
from recsys.re_ranking.scored_candidates import Candidates
from recsys.re_ranking.stand_in_ranker import score_candidates
from recsys.re_ranking.video_similarity import SimilarityWeights, VideoTraits
from recsys.retrieval.channel_benchmark import ChannelConfigs, benchmark_retrieval
from recsys.retrieval.channel_comparison import CandidateConfig, RetrievalConfig
from recsys.retrieval.channels.itemcf import ItemCFConfig
from recsys.retrieval.channels.two_tower import TwoTowerChannelConfig
from recsys.yaml_settings import load_config
from tests.helpers import temporary_folder, tower_config, write_csv

VIDEOS = 12
CONFIG = ReRankingConfig(4, SimilarityWeights(0.4, 0.2, 0.4), 8,
                         MethodWeights([0.2, 0.5, 0.9], [0.1, 0.5, 0.9], [0.1, 0.5, 0.9]), [0.5, 1.0])


class ReRankingBenchmarkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = temporary_folder(self)
        self.catalog = self.root / "catalog.csv"
        write_csv(self.catalog, ("video_id", "upload_dt", "tag", "author_id", "upload_type", "video_duration"),
                  [(video, "2022-04-01", video % 3, video // 2, "Web", 30_000) for video in range(VIDEOS)])
        levels = [f"category_{level}{suffix}" for suffix in ("", "_prob") for level in range(1, 5)]
        write_csv(self.root / "video_text.csv", ("video_id", *levels),
                  [(video, ("even", "odd")[video % 2], "", "", "", 0.9, "", "", "") for video in range(VIDEOS)])
        rng = np.random.default_rng(3)
        for split, first_day, days in (("standard_train", 20220409, 13), ("standard_validation", 20220422, 3)):
            write_csv(self.root / f"{split}.csv",
                      ("impression_id", "user_id", "video_id", "date", "time_ms", "long_view", "is_rand", "is_hate",
                       "play_time_ms", "duration_ms", "tab"),
                      [(f"{split}:{day}:{user}", user, int(rng.integers(6)) * 2 + user % 2, first_day + day,
                        first_day * 1000 + day * 100 + user, 1, 0, 0, 20_000, 30_000, 1)
                       for day in range(days) for user in range(20)])
        channels = ChannelConfigs(
            CandidateConfig(per_channel=VIDEOS, skipped_return_hours=24), ItemCFConfig(0.5, [0.5], 50, 20.0),
            tower_config(TwoTowerChannelConfig, random_videos=12, max_epochs=2, index="Flat", index_search=""))
        benchmark_retrieval(self.root, self.catalog, self.root, self.root / "retrieval", channels,
                            ("popularity", "two_tower"), RetrievalConfig(k=4, quota_step=1, replicates=20))

    def score(self, output: str = "candidates") -> dict:
        return score_candidates(self.root, self.catalog, self.root, self.root / "retrieval", self.root / output, keep=8)

    def compare(self) -> dict:
        return benchmark_re_ranking(self.root, self.catalog, self.root, self.root / "candidates", self.root / "run",
                                    CONFIG, replicates=50)

    def test_pool_to_pages(self) -> None:
        scored = self.score()
        candidates = Candidates.load(self.root / "candidates" / "candidates.npz")
        self.assertEqual(candidates.video_id.shape, (60, 8))
        self.assertLessEqual(scored["kept_recall"], scored["pool_recall"])
        report = self.compare()
        runs = report["runs"]
        self.assertEqual(len(runs), 10)
        self.assertEqual(runs["score order"]["recall_change"]["difference"], 0)
        for method in ("mmr", "dpp", "ssd"):
            self.assertGreater(runs[f"{method} 0.9"]["variety"], runs["score order"]["variety"], method)
        self.assertEqual(set(report["at_equal_variety"]["levels"]), {"0.5", "1.0"})
        with np.load(self.root / "run" / "validation_pages.npz") as pages:
            np.testing.assert_array_equal(pages["score order"][0], np.arange(4))
        self.assertEqual(json.loads((self.root / "run" / "metrics.json").read_text(encoding="utf-8")), report)

    def test_refuses_mismatched_files(self) -> None:
        self.score()
        path = self.root / "candidates" / "candidates.npz"
        saved = Candidates.load(path)
        Candidates(saved.impression_id[::-1], saved.video_id, saved.score).save(path)
        with self.assertRaisesRegex(ValueError, "different requests"):
            self.compare()
        with (self.root / "standard_validation.csv").open("a", encoding="utf-8") as stream:
            stream.write("standard_validation:x,1,1,20220424,20220424999,1,0,0,20000,30000,1\n")
        for run in (self.compare, lambda: self.score("again")):
            with self.assertRaisesRegex(ValueError, "different files"):
                run()
        self.assertFalse((self.root / "run").exists())


class MeasureTest(unittest.TestCase):
    TRAITS = VideoTraits(np.array([1, 1, 2, 0]), np.array([5, 0, 5, 0]), np.eye(4, dtype=np.float32))

    def test_similarity_ignores_unknown_traits_and_padding(self) -> None:
        alike = self.TRAITS.similarity(np.array([[0, 1, 2, 3, -1]]), SimilarityWeights(0.5, 0.3, 0.2))[0]
        expected = np.eye(5)
        expected[0, 1] = expected[1, 0] = 0.5  # The same category.
        expected[0, 2] = expected[2, 0] = 0.3  # The same creator.
        np.testing.assert_allclose(alike, expected)

    def test_measures_on_a_page_by_hand(self) -> None:
        videos = np.array([[0, 1, 2, 3], [3, 0, -1, -1]])
        similarity = self.TRAITS.similarity(videos, SimilarityWeights(0.5, 0.3, 0.2))
        found = measure(np.array([[0, 1, 2], [0, 1, -1]]), videos, np.array([2, 1]), similarity, self.TRAITS)
        np.testing.assert_allclose(found.recall, [1, 0])
        np.testing.assert_allclose(found.ndcg, [0.5, 0])
        np.testing.assert_allclose(found.variety, [(0.5 + 0.7 + 1) / 3, 1])
        self.assertEqual([found.topics.tolist(), found.creators.tolist()], [[2, 1], [1, 1]])
        self.assertEqual(found.same_topic_next.tolist(), [1, 0])

    def test_blend_lands_on_the_same_variety(self) -> None:
        from recsys.evaluation.recall_metrics import UserBootstrap

        def run(recall: float, variety: float) -> PageMeasures:
            return PageMeasures(*(np.full(4, value) for value in (recall, 0.0, variety, 0.0, 0.0, 0.0)))

        config = ReRankingConfig(2, SimilarityWeights(1, 0, 0), 1, MethodWeights([0.5], [0.5], [0.5]), [0.5])
        runs = {"score order": run(1.0, 0.2), "mmr 0.5": run(0.8, 0.6), "dpp 0.5": run(0.6, 1.0),
                "ssd 0.5": run(0.4, 0.6)}
        level = at_equal_variety(runs, config, UserBootstrap(np.arange(4), 0, 20))["levels"]["0.5"]
        self.assertAlmostEqual(level["variety"], 0.4)
        recall = {method: blend["recall"] for method, blend in level["methods"].items()}
        for method, expected in (("mmr", 0.9), ("dpp", 0.9), ("ssd", 0.7)):
            self.assertAlmostEqual(recall[method], expected)
        self.assertAlmostEqual(level["recall_differences"]["ssd - mmr"]["difference"], -0.2)

    def test_project_settings_load(self) -> None:
        from recsys.run_folders import PACKAGE

        config = load_config(PACKAGE.parents[1] / "configs" / "re_ranking.yaml", ReRankingConfig)
        self.assertEqual(config.slots, 10)
        with self.assertRaisesRegex(ValueError, "add up to 1"):
            SimilarityWeights(0.5, 0.5, 0.5)


if __name__ == "__main__":
    unittest.main()
