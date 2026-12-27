"""Top-k search: ties, eligibility, and videos the user was already shown."""

import unittest

import numpy as np

from recsys.data.history import History
from recsys.data.log import long_view_requests
from recsys.retrieval.channels.popularity import Popularity
from recsys.retrieval.search import top_k
from tests.helpers import make_log


class SearchTest(unittest.TestCase):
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
