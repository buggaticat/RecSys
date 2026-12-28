"""Top-k search: ties, eligibility, and videos the user was already shown."""

import unittest

import numpy as np

from recsys.data.history import History
from recsys.data.log import long_view_requests
from recsys.retrieval.channels.base import VectorChannel
from recsys.retrieval.channels.popularity import Popularity
from recsys.retrieval.search import top_k
from tests.helpers import make_log


class Ascending(VectorChannel):
    """Ranks videos by position for users with history, and records how many were asked for."""

    name = "ascending"

    def __init__(self) -> None:
        self.asked = []

    def fit(self, log, rows) -> "Ascending":
        return self

    def nearest(self, requests, history, count) -> np.ndarray:
        self.asked.append((len(requests), count))
        return np.where(history.exists_for(requests)[:, None], np.arange(count), -1)


class SearchTest(unittest.TestCase):
    def test_vector_search_looks_further_until_enough_unseen_videos_are_found(self) -> None:
        # User 1 has been shown videos 0-4, user 2 only video 1, and user 3 nothing. Video 5 is not out yet.
        catalog = {video: 20220501 if video == 5 else 20220401 for video in range(12)}
        rows = [(1, video, 20220410, 1 + video, 1) for video in range(5)] + [(2, 1, 20220410, 9, 1)]
        log = make_log(rows + [(user, 11, 20220411, 20, 1) for user in (1, 2, 3)], catalog)
        requests = long_view_requests(log, log.window(20220411, 20220411))
        channel, history = Ascending(), History(log, log.long_view)
        shown = History(log, np.ones(len(log.user), dtype=bool))
        found = top_k(channel, requests, log, history, np.zeros(12), 2, shown)
        self.assertEqual(found.tolist(), [[6, 7], [0, 2], [-1, -1]])
        # Only user 1 needed another look: 4 videos, then 8.
        self.assertEqual(channel.asked, [(3, 4), (1, 8)])

    def test_popularity_breaks_ties_by_id_and_can_leave_out_shown_videos(self) -> None:
        catalog = {video: 20220401 for video in (1, 2, 3, 4)}
        log = make_log(
            [(1, 3, 20220410, 1, 1), (2, 3, 20220410, 2, 1), (2, 2, 20220410, 3, 1),
             (3, 3, 20220410, 4, 0), (3, 4, 20220411, 5, 1)], catalog)
        fit = log.window(20220410, 20220410)
        requests = long_view_requests(log, log.window(20220411, 20220411))
        channel, history = Popularity().fit(log, fit), History(log, log.long_view)
        shown = History(log, np.ones(5, dtype=bool))
        for expected, exclude in (([3, 2, 1, 4], None), ([2, 1, 4], shown)):
            found = top_k(channel, requests, log, history, channel.rank, 4, exclude)[0]
            self.assertEqual(log.video_ids[found[found >= 0]].tolist(), expected)
            self.assertEqual((found >= 0).sum(), len(expected))
