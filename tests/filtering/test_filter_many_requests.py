"""The batch filter must agree with the one-request rules, and keep lists in order."""

import unittest

import numpy as np

from recsys.data.catalog import eligible_video
from recsys.data.impression_log import impression_requests
from recsys.filtering.filter_many_requests import BatchFilter, drop_hidden
from recsys.filtering.filter_one_request import HOUR_MS, filter_candidates, hidden_as_not_interested, hidden_as_seen
from tests.helpers import make_log


class BatchFilterTest(unittest.TestCase):
    def test_matches_the_one_request_rules_on_random_logs(self) -> None:
        rng = np.random.default_rng(0)
        catalog = {video: (20220409, 20220411, None)[video % 3] for video in range(9)}
        rows = [(int(rng.integers(3)), int(rng.integers(10)), 20220410 + hour // 24, hour * HOUR_MS,
                 int(rng.integers(2)), int(rng.random() < 0.2))
                for hour in sorted(rng.integers(0, 72, size=80).tolist())]  # Video 9 is not in the catalog.
        log = make_log(rows, catalog)
        requests = impression_requests(log, np.ones(len(rows), dtype=bool))
        candidates = np.array([[*rng.permutation(9)[:7], -1] for _ in rows])
        first_seen: dict[int, tuple[int, int]] = {}
        rejected: dict[tuple[int, int], tuple[int, int]] = {}
        for user, video, day, ms, _, not_interested in rows:
            first_seen.setdefault(video, (day, ms))
            if not_interested:
                rejected.setdefault((user, video), (day, ms))
        total = {"unavailable": 0, "not_interested": 0, "seen": 0}
        for hours in (24, 0, None):
            hidden = BatchFilter(log, hours).hidden(candidates, requests)
            kept, = drop_hidden(hidden, candidates)
            for index, (user, _, day, ms, *_) in enumerate(rows):
                now = (day, ms)

                def seen(video: int) -> bool:
                    return hidden_as_seen([((d, t), bool(long_view)) for u, v, d, t, long_view, _ in rows
                                           if (u, v) == (user, video)], now, hours)  # noqa: B023

                expected = filter_candidates(candidates[index, :-1].tolist(), {
                    "unavailable": lambda video: not eligible_video(video, now, catalog, first_seen),  # noqa: B023
                    "not_interested": lambda video: hidden_as_not_interested(
                        rejected.get((user, video)), now),  # noqa: B023
                    "seen": seen})
                with self.subTest(hours=hours, index=index):
                    self.assertEqual(kept[index][kept[index] >= 0].tolist(), expected.kept)
                    self.assertEqual({rule: int(mask[index].sum()) for rule, mask in hidden.items()}, expected.removed)
                for rule, count in expected.removed.items():
                    total[rule] += count
        self.assertGreater(min(total.values()), 50)  # Every rule was really exercised.

    def test_can_allow_repeats_but_never_unavailable_or_rejected_videos(self) -> None:
        # Video 0 was watched, video 1 is not out yet, and video 2 was marked "not interested".
        log = make_log([(1, 0, 20220410, 1, 1), (1, 2, 20220410, 2, 0, 1), (1, 0, 20220410, 3, 1)],
                       {0: 20220401, 1: 20220501, 2: 20220401})
        requests = impression_requests(log, np.array([False, False, True]))
        candidates = np.array([[0, 1, 2]])
        for hide_seen, expected in ((True, [-1, -1, -1]), (False, [0, -1, -1])):
            hidden = BatchFilter(log, 24).hidden(candidates, requests, hide_seen)
            self.assertEqual(drop_hidden(hidden, candidates)[0].tolist(), [expected])

    def test_dropping_closes_gaps_in_every_aligned_array(self) -> None:
        hidden = {"a": np.array([[True, False, False, False]]), "b": np.array([[False, False, True, False]])}
        videos, source = drop_hidden(hidden, np.array([[5, 6, 7, 8]]), np.array([[0, 1, 1, 2]]))
        self.assertEqual((videos.tolist(), source.tolist()), ([[6, 8, -1, -1]], [[1, 2, -1, -1]]))


if __name__ == "__main__":
    unittest.main()
