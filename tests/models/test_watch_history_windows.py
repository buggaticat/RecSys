"""Windows over long histories: which views each request reads, and how requests are batched."""

import unittest

import numpy as np
import torch

from recsys.data.impression_log import long_view_requests
from recsys.data.watch_history import History
from recsys.models import watch_history_windows
from tests.helpers import make_log

HOUR = 60 * 60 * 1000


class WatchWindowsTest(unittest.TestCase):
    def setUp(self) -> None:
        # User 1 long-views videos 0-9, one an hour. User 2 long-views videos 3 and 4 in the same millisecond.
        rows = [(1, video, 20220410, HOUR * (1 + video), 1, 0, 30_000, 60_000, 2) for video in range(10)]
        rows += [(2, 3, 20220410, HOUR * 20, 1), (2, 4, 20220410, HOUR * 20, 1), (2, 5, 20220410, HOUR * 21, 1)]
        self.log = make_log(rows, {video: 20220401 for video in range(10)})
        self.history = History(self.log, self.log.long_view)
        self.requests = long_view_requests(self.log, np.ones(13, dtype=bool))

    def test_each_request_ends_at_its_latest_earlier_view(self) -> None:
        start, place, known = watch_history_windows.plan(self.requests, self.history, 4)
        self.assertEqual(known.tolist(), [False] + [True] * 9 + [False, False, True])
        latest = self.history.item[(start + place)[known]]
        # User 2's two simultaneous views do not see each other, and the third view sees both.
        self.assertEqual(latest.tolist(), [*range(9), 4])
        # Windows overlap by half: once a history outgrows one, a request keeps at least 2 of 4 places filled.
        self.assertEqual(place[1:10].tolist(), [0, 1, 2, 3, 2, 3, 2, 3, 2])

    def test_loaded_rows_hold_the_right_details(self) -> None:
        rows = np.array([5, 12])
        some = self.requests[rows]
        start, place = watch_history_windows.latest(some, self.history, 4)
        loaded = watch_history_windows.load(some, self.history, start, place, torch.device("cpu"))
        self.assertEqual(loaded.item.tolist(), [[1, 2, 3, 4], [3, 4, 0, 0]])
        self.assertEqual(loaded.place.tolist(), [3, 1])
        self.assertEqual(loaded.watched[0].tolist(), [3] * 4)  # Half the video was watched.
        hour_group = 1 + int(np.log2(3601))
        self.assertEqual(loaded.gap.tolist(), [[hour_group] * 4, [0, 1, 0, 0]])
        self.assertEqual(loaded.since.tolist(), [hour_group] * 2)
        self.assertEqual((loaded.hour.tolist(), loaded.tab.tolist()), ([14, 5], [2, 0]))  # China is 8 hours ahead.

    def test_batches_cover_requests_once_and_cap_each_window(self) -> None:
        window = np.repeat(np.arange(50), 7)
        rng = np.random.default_rng(0)
        parts = list(watch_history_windows.batches(window, 40, 5, rng))
        rows = np.concatenate(parts)
        self.assertEqual((len(rows), len(np.unique(rows))), (250, 250))
        self.assertTrue((np.bincount(window[rows]) == 5).all())
        self.assertTrue(all(len(set(window[a]) & set(window[b])) == 0 for a, b in zip(parts, parts[1:])))
        self.assertLessEqual(max(map(len, parts)), 45)
        self.assertEqual(len(np.concatenate(list(watch_history_windows.batches(window[:3], 40, 5, rng)))), 3)


if __name__ == "__main__":
    unittest.main()
