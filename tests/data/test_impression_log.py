"""History must be strictly earlier, and availability must match the shared rule."""

import unittest

import numpy as np

from recsys.data.catalog import eligible_video
from recsys.data.impression_log import long_view_requests
from recsys.data.watch_history import History
from tests.helpers import make_log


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
