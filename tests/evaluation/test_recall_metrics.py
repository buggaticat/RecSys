"""Paired comparisons must resample the same users for both runs."""

import unittest

import numpy as np

from recsys.evaluation.recall_metrics import UserBootstrap, paired_report


class BootstrapTest(unittest.TestCase):
    def test_pairs_runs_on_the_same_users(self) -> None:
        users = np.repeat(np.arange(200), 3)
        reference = np.random.default_rng(1).integers(2, size=600).astype(bool)
        bootstrap = UserBootstrap(users, seed=0, replicates=200)
        same = paired_report(reference, reference, bootstrap)
        self.assertEqual((same["difference"], same["ci95"]), (0.0, [0.0, 0.0]))
        better = paired_report(np.ones(600, dtype=bool), np.zeros(600, dtype=bool), bootstrap)
        self.assertEqual((better["difference"], better["ci95"], better["gained"]), (1.0, [1.0, 1.0], 600))
