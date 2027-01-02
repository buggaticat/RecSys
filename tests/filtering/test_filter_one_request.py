"""Hand-worked cases for the hard filter between retrieval and pre-ranking."""

import unittest

from recsys.filtering.filter_one_request import HOUR_MS, filter_candidates, hidden_as_not_interested, hidden_as_seen


class FilteringTest(unittest.TestCase):
    rules = {"rejected": {2, 3}.__contains__, "seen": {3, 4}.__contains__}

    def test_keeps_order_and_counts_the_first_matching_rule(self) -> None:
        result = filter_candidates([5, 3, 1, 2, 4], self.rules)
        self.assertEqual(result.kept, [5, 1])
        self.assertEqual(result.removed, {"rejected": 2, "seen": 1})

    def test_reads_past_hidden_videos_to_fill_the_limit(self) -> None:
        result = filter_candidates([2, 1, 4, 5, 6, 3], self.rules, limit=2)
        self.assertEqual(result.kept, [1, 5])
        self.assertEqual(result.removed, {"rejected": 1, "seen": 1})

    def test_returns_a_short_list_when_candidates_run_out(self) -> None:
        self.assertEqual(filter_candidates([2, 1], self.rules, limit=5).kept, [1])
        self.assertEqual(filter_candidates([], self.rules, limit=5).kept, [])

    def test_a_skipped_video_returns_a_day_after_its_last_showing(self) -> None:
        skipped_twice = [((20220410, 0), False), ((20220410, 5 * HOUR_MS), False)]
        for hour, hidden in ((0, False), (1, True), (28, True), (29, False)):  # The last showing was at hour 5.
            with self.subTest(hour=hour):
                self.assertEqual(hidden_as_seen(skipped_twice, (20220410 + hour // 24, hour * HOUR_MS), 24), hidden)
        self.assertTrue(hidden_as_seen(skipped_twice, (20220430, 480 * HOUR_MS), None))

    def test_a_rejected_video_never_returns(self) -> None:
        rejected_at = (20220410, 5)
        for now, hidden in (((20220410, 4), False), ((20220410, 5), False), ((20220410, 6), True),
                            ((20220430, 0), True)):
            with self.subTest(now=now):
                self.assertEqual(hidden_as_not_interested(rejected_at, now), hidden)
        self.assertFalse(hidden_as_not_interested(None, (20220430, 0)))

    def test_a_long_viewed_video_never_returns(self) -> None:
        watched_then_skipped = [((20220410, 0), True), ((20220410, 1), False)]
        self.assertTrue(hidden_as_seen(watched_then_skipped, (20220430, 480 * HOUR_MS), 24))
        self.assertFalse(hidden_as_seen([], (20220430, 480 * HOUR_MS), 24))


if __name__ == "__main__":
    unittest.main()
