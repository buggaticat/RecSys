"""Hand-worked ranking metrics, including ties and one-class users."""

import math
import unittest

import numpy as np

from recsys.evaluation.ranking_metrics import summarize, user_contributions


class RankingMetricsTest(unittest.TestCase):
    def test_tied_scores_and_single_class_groups(self):
        # The mixed users have one and two positives respectively. Their AUCs are
        # 0.5 (tie) and 0 (negative ranked first). The next two users have one class.
        users = np.array([1, 2, 1, 2, 2, 3, 4])
        labels = np.array([0, 0, 1, 1, 1, 1, 0])
        scores = np.array([5, 9, 5, 3, 2, 0, 1], dtype=float)
        report = summarize(user_contributions(users, labels, scores), len(users))
        self.assertAlmostEqual(report["GAUC"], 0.5 / 3)
        discount2 = 1 / math.log2(3)
        self.assertAlmostEqual(report["nDCG@5"], (discount2 + (discount2 + 0.5) / (1 + discount2) + 1) / 4)
        self.assertEqual(report["mixed_label_users"], 2)
        self.assertEqual(report["mixed_label_positives"], 3)

    def test_oracle_and_all_negative_auc_default(self):
        users = np.array([1, 1, 2])
        labels = np.array([0, 1, 0])
        mixed = summarize(user_contributions(users, labels, labels), len(labels))
        self.assertEqual((mixed["GAUC"], mixed["nDCG@5"]), (1, 0.5))
        negative = summarize(user_contributions(users, labels * 0, labels), len(labels))
        self.assertEqual((negative["GAUC"], negative["nDCG@5"]), (0.5, 0))
