"""Hand-worked cases for the moving popularity count."""

import unittest

from recsys.retrieval.recent_popularity import DAY_MS, RecentPopularity


def at(day: float, extra_ms: int = 0) -> tuple[int, int]:
    """A moment `day` days into April 2022."""
    return 20220400 + int(day), int(day * DAY_MS) + extra_ms


class RecentPopularityTest(unittest.TestCase):
    # Video 1 was popular on day 1. Video 2 became popular on day 4.
    views = [(at(4), 2), (at(1), 1), (at(1.5), 1), (at(1.6), 1), (at(4.5), 2), (at(4.6), 99)]

    def test_a_window_forgets_old_favourites_and_all_days_does_not(self) -> None:
        for window, expected in ((2, [2, 1, 3]), (None, [1, 2, 3])):
            with self.subTest(window=window):
                popularity = RecentPopularity([3, 2, 1], self.views, window)
                popularity.move_to(at(5))
                self.assertEqual(list(popularity.ranked()), expected)

    def test_counts_only_strictly_earlier_views_up_to_the_window_edge(self) -> None:
        popularity = RecentPopularity([1, 2], self.views, 2)
        popularity.move_to(at(1))
        self.assertEqual(popularity.counts, {1: 0, 2: 0})  # A view at this exact moment is not earlier.
        popularity.move_to(at(1, 1))
        self.assertEqual(popularity.counts, {1: 1, 2: 0})
        popularity.move_to(at(3))
        self.assertEqual(popularity.counts[1], 3)  # Exactly two days old still counts.
        popularity.move_to(at(3, 1))
        self.assertEqual(popularity.counts[1], 2)

    def test_equal_counts_rank_the_lower_id_and_time_cannot_go_back(self) -> None:
        popularity = RecentPopularity([7, 5, 6], [], 2)
        popularity.move_to(at(2))
        self.assertEqual(list(popularity.ranked()), [5, 6, 7])
        with self.assertRaisesRegex(ValueError, "forward"):
            popularity.move_to(at(1))


if __name__ == "__main__":
    unittest.main()
