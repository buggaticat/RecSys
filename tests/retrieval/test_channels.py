"""Hand-worked scores for each channel, including requests with no history."""

import unittest

import numpy as np

from recsys.data.impression_log import long_view_requests
from recsys.data.video_categories import topic_vectors
from recsys.data.watch_history import History, RecentViews
from recsys.retrieval.channels.content import Content
from recsys.retrieval.channels.itemcf import ItemCF
from recsys.retrieval.channels.two_tower import TwoTowerChannel, TwoTowerChannelConfig
from tests.helpers import make_log, make_videos, tower_config


class ChannelTest(unittest.TestCase):
    def setUp(self) -> None:
        # Users 1-3 link videos 0 and 1. User 4 links 2 and 3. User 5 has watched only video 0.
        rows = [(1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1), (4, 2), (4, 3), (5, 0)]
        self.log = make_log(
            [(user, video, 20220410, 1 + i, 1) for i, (user, video) in enumerate(rows)]
            + [(5, 1, 20220411, 1, 1), (6, 1, 20220411, 2, 1)], {video: 20220401 for video in range(6)})
        self.fit = self.log.window(0, 20220410)
        # Request 0 is user 5, who has history. Request 1 is user 6, who has none.
        self.requests = long_view_requests(self.log, self.log.window(20220411, 20220411))
        self.history = History(self.log, self.log.long_view)

    def test_itemcf_matches_a_hand_worked_similarity(self) -> None:
        channel = ItemCF(0.5, 0.5, RecentViews()).fit(self.log, self.fit)
        # Three shared viewers, each with two videos, over sqrt(4 viewers * 3 viewers).
        expected = 3 / np.log2(3) / np.sqrt(4 * 3)
        self.assertAlmostEqual(float(channel.similarity[0, 1]), expected, places=6)
        self.assertEqual(channel.similarity.toarray()[0, [0, 2]].tolist(), [0.0, 0.0])
        scores = channel.score(self.requests, self.history)
        self.assertAlmostEqual(scores[0, 1], expected, places=6)
        self.assertEqual(np.isfinite(scores).sum(axis=1).tolist(), [1, 0])

    def test_itemcf_counts_repeats_once_and_applies_each_power_to_its_own_video(self) -> None:
        # User 1 watches video 0 twice and video 1. Users 2 and 3 watch only video 1. Nobody watches video 2.
        rows = [(1, 0), (1, 0), (1, 1), (2, 1), (3, 1)]
        log = make_log([(user, video, 20220410, 1 + i, 1) for i, (user, video) in enumerate(rows)],
                       {video: 20220401 for video in range(3)})
        channel = ItemCF(target_power=1.0, watched_power=0.5, recent_views=RecentViews())
        table = channel.fit(log, log.window(0, 20220410)).similarity.toarray()
        shared = 1 / np.log2(3)  # One shared viewer, who watched two different videos.
        expected = [[0, shared / 3, 0], [shared / np.sqrt(3), 0, 0], [0, 0, 0]]
        np.testing.assert_allclose(table, expected, rtol=1e-6)

    def test_content_recommends_the_watched_topic_only(self) -> None:
        topics = {0: {"a": 1.0}, 1: {"a": 1.0}, 2: {"b": 1.0}, 3: {"b": 1.0}, 4: {"a": 0.5, "b": 0.5}, 5: {}}
        vectors = topic_vectors(self.log.video_ids, topics)
        scores = Content(vectors, popularity_power=0.0).fit(self.log, self.fit).score(self.requests, self.history)
        self.assertAlmostEqual(scores[0, 0], 1.0, places=6)
        self.assertAlmostEqual(scores[0, 4], 1 / np.sqrt(2), places=6)
        self.assertFalse(np.isfinite(scores[0, [2, 3, 5]]).any())
        self.assertFalse(np.isfinite(scores[1]).any())

    def test_two_tower_learns_the_link_and_leaves_empty_history_to_popularity(self) -> None:
        config = tower_config(TwoTowerChannelConfig, random_videos=6, max_epochs=20, index="Flat", index_search="")
        channel = TwoTowerChannel(make_videos([0] * 6), config, seed=0, epochs=20)
        near = channel.fit(self.log, self.fit).nearest(self.requests, self.history, count=6)
        self.assertEqual((int(near[0, 0]), sorted(near[0])), (1, list(range(6))))
        self.assertEqual(near[1].tolist(), [-1] * 6)


if __name__ == "__main__":
    unittest.main()
