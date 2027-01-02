"""Quota merging keeps pools full, distinct, and the same size."""

import unittest

import numpy as np

from recsys.retrieval.merge_channels import count_hits, merge, quota_grid, tune_quotas


class MergeTest(unittest.TestCase):
    def test_duplicates_do_not_use_quota_and_popularity_fills_short_lists(self) -> None:
        personal = np.array([[5, 6, 7, 8], [9, -1, -1, -1]])
        popular = np.array([[5, 0, 1, 2], [0, 1, 2, 3]])
        pool, source = merge([personal, popular], (2, 2), 4, 10)
        # Popularity's first pick, 5, is already in the pool, so it adds 0 and 1 instead.
        self.assertEqual(pool.tolist(), [[5, 6, 0, 1], [9, 0, 1, 2]])
        self.assertEqual(source.tolist(), [[0, 0, 1, 1], [0, 1, 1, 1]])

    def test_pool_size_never_depends_on_the_quota(self) -> None:
        rng = np.random.default_rng(0)
        lists = [np.stack([rng.permutation(30)[:10] for _ in range(50)]) for _ in range(3)]
        targets = rng.integers(30, size=50)
        for quotas in quota_grid(3, 10, 5):
            pool, _ = merge(lists, quotas, 10, 30)
            self.assertTrue(all(len(set(row)) == 10 and min(row) >= 0 for row in pool.tolist()))
            self.assertEqual(count_hits(lists, quotas, targets, 10, 30), (pool == targets[:, None]).sum())
        with self.assertRaisesRegex(ValueError, "sum to 10"):
            merge(lists, (5, 5, 5), 10, 30)

    def test_tuning_finds_the_best_split_and_prefers_popularity_on_ties(self) -> None:
        personal, popular = np.array([[1, 2], [1, 2]]), np.array([[3, 4], [3, 4]])
        self.assertEqual(tune_quotas([personal, popular], np.array([1, 3]), 2, 5, 1), ((1, 1), 1.0))
        self.assertEqual(tune_quotas([personal, popular], np.array([0, 0]), 2, 5, 1), ((0, 2), 0.0))
