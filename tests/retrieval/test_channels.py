"""Hand-worked scores for each channel, including requests with no history."""

import unittest

import numpy as np

from recsys.data.history import History
from recsys.data.log import long_view_requests
from recsys.data.topic_vectors import topic_vectors
from recsys.models.two_tower import TwoTowerConfig
from recsys.retrieval.channels.content import Content
from recsys.retrieval.channels.itemcf import ItemCF
from recsys.retrieval.channels.two_tower import TwoTowerChannel
from tests.helpers import make_log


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
        channel = ItemCF(target_power=0.5).fit(self.log, self.fit)
        # Three shared viewers, each with two videos, over sqrt(4 viewers * 3 viewers).
        expected = 3 / np.log2(3) / np.sqrt(4 * 3)
        self.assertAlmostEqual(float(channel.similarity[0, 1]), expected, places=6)
        self.assertEqual(channel.similarity[0, [0, 2]].tolist(), [0.0, 0.0])
        scores = channel.score(self.requests, self.history)
        self.assertAlmostEqual(scores[0, 1], expected, places=6)
        self.assertEqual(np.isfinite(scores).sum(axis=1).tolist(), [1, 0])

    def test_content_recommends_the_watched_topic_only(self) -> None:
        topics = {0: {"a": 1.0}, 1: {"a": 1.0}, 2: {"b": 1.0}, 3: {"b": 1.0}, 4: {"a": 0.5, "b": 0.5}, 5: {}}
        vectors = topic_vectors(self.log.video_ids, topics)
        scores = Content(vectors, popularity_power=0.0).fit(self.log, self.fit).score(self.requests, self.history)
        self.assertAlmostEqual(scores[0, 0], 1.0, places=6)
        self.assertAlmostEqual(scores[0, 4], 1 / np.sqrt(2), places=6)
        self.assertFalse(np.isfinite(scores[0, [2, 3, 5]]).any())
        self.assertFalse(np.isfinite(scores[1]).any())

    def test_two_tower_learns_the_link_and_leaves_empty_history_to_popularity(self) -> None:
        config = TwoTowerConfig(size=4, batch=4, rate=0.05)
        channel = TwoTowerChannel(np.zeros((6, 1), dtype=np.float32), epochs=20, config=config)
        scores = channel.fit(self.log, self.fit).score(self.requests, self.history)
        self.assertEqual(int(scores[0].argmax()), 1)
        self.assertFalse(np.isfinite(scores[1]).any())


if __name__ == "__main__":
    unittest.main()
