"""Top-k search: ties, lists that run out, and leaving seen videos in for the filter to hide."""

import unittest

import numpy as np

from recsys.data.impression_log import long_view_requests
from recsys.data.watch_history import History
from recsys.retrieval.channels.channel_interface import VectorChannel
from recsys.retrieval.channels.popularity import Popularity
from recsys.retrieval.top_k_search import top_k
from tests.helpers import make_log


class Ascending(VectorChannel):
    """Ranks videos by position for users with history."""

    name = "ascending"

    def fit(self, log, rows) -> "Ascending":
        return self

    def nearest(self, requests, history, count) -> np.ndarray:
        return np.where(history.exists_for(requests)[:, None], np.arange(count), -1)


class SearchTest(unittest.TestCase):
    def setUp(self) -> None:
        # Video 3 has two long views and video 2 has one. User 3 was already shown video 3, and user 4 has no history.
        self.log = make_log(
            [(1, 3, 20220410, 1, 1), (2, 3, 20220410, 2, 1), (2, 2, 20220410, 3, 1), (3, 3, 20220410, 4, 0),
             (2, 4, 20220411, 5, 1), (3, 4, 20220411, 5, 1), (4, 4, 20220411, 5, 1)],
            {video: 20220401 for video in (1, 2, 3, 4)})
        self.requests = long_view_requests(self.log, self.log.window(20220411, 20220411))
        self.history = History(self.log, self.log.long_view)

    def test_popularity_breaks_ties_by_id_and_keeps_seen_videos(self) -> None:
        channel = Popularity().fit(self.log, self.log.window(20220410, 20220410))
        found = top_k(channel, self.requests, self.history, channel.rank, 4)
        self.assertEqual(self.log.video_ids[found].tolist(), [[3, 2, 1, 4]] * 3)

    def test_vector_search_pads_requests_it_has_nothing_for(self) -> None:
        found = top_k(Ascending(), self.requests, self.history, np.zeros(4), 2)
        self.assertEqual(found.tolist(), [[0, 1], [-1, -1], [-1, -1]])
