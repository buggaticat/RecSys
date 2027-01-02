"""Check each re-ranker against small worked examples and direct calculations."""

import unittest

import numpy as np

from recsys.re_ranking.mmr_dpp_ssd import METHODS, rerank, unit_scale


def random_requests(requests: int, candidates: int, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    vectors = rng.random((requests, candidates, 12))
    vectors /= np.linalg.norm(vectors, axis=2, keepdims=True)
    return -np.sort(-rng.random((requests, candidates)), axis=1), vectors @ vectors.transpose(0, 2, 1)


def by_hand(scores: np.ndarray, weight: float, slots: int, variety) -> list[int]:
    """Greedy search that recalculates `variety(page, candidate)` from scratch for every choice."""
    relevance, page = unit_scale(scores[None])[0], []
    for _ in range(slots):
        value = {c: (1 - weight) * relevance[c] + weight * variety(page, c)
                 for c in range(len(scores)) if c not in page}
        page.append(max(value, key=value.get))
    return page


class MethodsTest(unittest.TestCase):
    def test_football_football_cooking(self) -> None:
        # Football A and B are near-copies. Cooking C scores lowest but adds something new.
        scores, similarity = np.array([[0.9, 0.88, 0.8]]), np.array([[[1, 0.95, 0], [0.95, 1, 0], [0, 0, 1.0]]])
        for method in METHODS:
            self.assertEqual(rerank(method, scores, similarity, 0.0, 3, 8).tolist(), [[0, 1, 2]], method)
            self.assertEqual(rerank(method, scores, similarity, 0.7, 3, 8).tolist(), [[0, 2, 1]], method)

    def test_mmr_uses_the_closest_picked_video(self) -> None:
        scores, similarity = random_requests(20, 9)
        expected = [by_hand(s, 0.5, 5, lambda page, c: -max((a[c, p] for p in page), default=0))  # noqa: B023
                    for s, a in zip(scores, similarity)]
        self.assertEqual(rerank("mmr", scores, similarity, 0.5, 5, 8).tolist(), expected)

    def test_dpp_gain_is_the_change_in_log_det(self) -> None:
        def log_det(a: np.ndarray, page: list[int]) -> float:
            return np.linalg.slogdet(a[np.ix_(page, page)])[1] if page else 0.0

        scores, similarity = random_requests(20, 9)
        expected = [by_hand(s, 0.3, 5, lambda page, c: log_det(a, [*page, c]) - log_det(a, page))  # noqa: B023
                    for s, a in zip(scores, similarity)]
        self.assertEqual(rerank("dpp", scores, similarity, 0.3, 5, 8).tolist(), expected)

    def test_ssd_volume_without_sliding(self) -> None:
        def volume(a: np.ndarray, page: list[int]) -> float:
            return np.sqrt(np.linalg.det(a[np.ix_(page, page)] + 1))

        scores, similarity = random_requests(20, 9)
        expected = [by_hand(s, 0.4, 5, lambda page, c: volume(a, [*page, c]))  # noqa: B023
                    for s, a in zip(scores, similarity)]
        self.assertEqual(rerank("ssd", scores, similarity, 0.4, 5, 8).tolist(), expected)

    def test_ssd_forgets_videos_that_left_the_window(self) -> None:
        # Only variety counts. Video 3 copies video 0, which has left a window of 1 by the third slot.
        similarity = np.eye(4)[None].copy()
        similarity[0, 0, 3] = similarity[0, 3, 0] = 1
        scores = np.array([[4.0, 3.0, 1.0, 2.0]])
        self.assertEqual(rerank("ssd", scores, similarity, 0.5, 3, 1).tolist(), [[0, 1, 3]])
        self.assertEqual(rerank("ssd", scores, similarity, 0.9, 3, 8).tolist(), [[0, 1, 2]])

    def test_short_lists_ties_and_identical_videos(self) -> None:
        scores = np.array([[2.0, 1.0, -np.inf, -np.inf], [1.0, 1.0, 1.0, 1.0], [-np.inf] * 4])
        similarity = np.stack([np.eye(4), np.ones((4, 4)), np.eye(4)])
        for method in METHODS:
            page = rerank(method, scores, similarity, 0.5, 3, 2)
            self.assertEqual(page[0].tolist(), [0, 1, -1], method)
            self.assertEqual(len(set(page[1].tolist())), 3, method)
            self.assertEqual(page[2].tolist(), [-1, -1, -1], method)

    def test_one_request_gives_the_same_page_as_a_batch(self) -> None:
        scores, similarity = random_requests(12, 9, seed=4)
        for method in METHODS:
            batch = rerank(method, scores, similarity, 0.3, 6, 3)
            single = [rerank(method, scores[i:i + 1], similarity[i:i + 1], 0.3, 6, 3)[0].tolist() for i in range(12)]
            self.assertEqual(batch.tolist(), single, method)

    def test_rejects_bad_settings(self) -> None:
        scores, similarity = random_requests(1, 3)
        for method, weight, window in (("mmr", 1.1, 8), ("other", 0.5, 8), ("ssd", 0.5, 0)):
            with self.assertRaises(ValueError):
                rerank(method, scores, similarity, weight, 2, window)


if __name__ == "__main__":
    unittest.main()
