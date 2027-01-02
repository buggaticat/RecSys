"""Hand-worked ranking metrics, including ties and one-class users."""

import math
import unittest

import numpy as np

from recsys.evaluation.ranking_metrics import paired_intervals, summarize, user_contributions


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

    def test_grouping_by_tab_gives_no_credit_for_knowing_the_tab(self):
        # User 1 long-views one of two videos on tab 0 and both videos on tab 1. These scores know only the tab.
        users, tabs = np.array([1, 1, 1, 1, 2, 2]), np.array([0, 0, 1, 1, 0, 0])
        labels = np.array([0, 1, 1, 1, 0, 1])
        scores = tabs.astype(float)
        per_user = summarize(user_contributions(users, labels, scores), len(users))
        # User 1: two positives beat the negative and one ties it, so AUC is 2.5/3. User 2 is a tie.
        self.assertAlmostEqual(per_user["GAUC"], (2.5 + 0.5) / 4)
        contributions = user_contributions(users, labels, scores, tabs)
        by_tab = summarize(contributions, len(users))
        self.assertAlmostEqual(by_tab["GAUC"], 0.5)
        # The lists (1, tab 0) and (2, tab 0) put the positive second. The list (1, tab 1) is perfect.
        self.assertAlmostEqual(by_tab["nDCG@5"], (2 / math.log2(3) + 1) / 3)
        self.assertEqual((by_tab["users"], by_tab["lists"], by_tab["mixed_label_lists"]), (2, 3, 2))
        self.assertEqual(contributions.shape, (2, 5))

    def test_intervals_weight_every_list_equally(self):
        # Every user gains 1 nDCG on one list, but half of them have three lists, so the mean gain is 1/2, not 2/3.
        lists = np.tile([1.0, 3.0], 2000)
        reference = np.column_stack((lists * 0, lists * 0, lists * 0, lists, lists * 0))
        better = reference.copy()
        better[:, 2] = 1
        low, high = paired_intervals(better, reference, seed=0, replicates=200)["nDCG@5"]
        self.assertTrue(0.48 < low < 0.5 < high < 0.52)
