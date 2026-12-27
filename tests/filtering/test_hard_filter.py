"""Hand-worked cases for the hard filter between retrieval and pre-ranking."""

import unittest

from recsys.filtering.hard_filter import filter_candidates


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


if __name__ == "__main__":
    unittest.main()
