"""The two-tower must score as documented and serve both retrieval and pre-ranking."""

import unittest

import numpy as np
import torch

from recsys.data.history import History
from recsys.data.log import impression_requests, long_view_requests
from recsys.models.objectives import CatalogSoftmax, LabelLogLoss
from recsys.models.two_tower import TwoTower, TwoTowerConfig
from tests.helpers import make_log

VIDEOS = 6


class TwoTowerTest(unittest.TestCase):
    def setUp(self) -> None:
        # Even users long-view even videos and skip odd ones. Odd users do the reverse.
        rng = np.random.default_rng(0)
        rows = []
        for i in range(240):
            user, video = int(rng.integers(8)), int(rng.integers(VIDEOS))
            rows.append((user, video, 20220410, 1 + i // 2, int(user % 2 == video % 2)))
        self.log = make_log(rows, {video: 20220401 for video in range(VIDEOS)})
        self.impressions = impression_requests(self.log, np.ones(len(rows), dtype=bool))
        self.history = History(self.log, self.log.long_view)
        self.softmax = CatalogSoftmax(self.impressions.target)
        self.log_loss = LabelLogLoss(self.impressions.target, self.log.long_view)

    def model(self, seed: int = 0) -> TwoTower:
        config = TwoTowerConfig(size=4, batch=32, rate=0.03, decay=0.01, recent_views=50, half_life=1.0)
        return TwoTower(np.random.default_rng(1).random((VIDEOS, 3)).astype(np.float32), np.zeros(VIDEOS), config, seed)

    def test_scores_match_a_hand_worked_history(self) -> None:
        # User 1 watched video 0, then 2, then 4. User 2 has no earlier long view.
        log = make_log([(1, 0, 20220410, 1, 1), (1, 2, 20220410, 2, 1), (1, 4, 20220410, 3, 1), (2, 5, 20220410, 4, 1)],
                       {video: 20220401 for video in range(VIDEOS)})
        requests = long_view_requests(log, np.ones(4, dtype=bool))[np.array([2, 3])]
        model = self.model()
        with torch.no_grad():
            for weights in model.parameters():
                weights.add_(torch.randn(weights.shape, generator=torch.Generator().manual_seed(1)))
        weights = {name: value.detach().numpy() for name, value in model.named_parameters()}
        # With a half-life of one view, video 2 weighs 1 and video 0 weighs 0.5, scaled to length 1.
        pooled = (weights["watched.weight"][2] + 0.5 * weights["watched.weight"][0]) / np.sqrt(1.25)
        videos = weights["video.weight"] + model.video_features.numpy() @ weights["features.weight"].T
        expected = [videos @ (weights["layer.weight"] @ pooled) + weights["bias"], weights["bias"]]
        scores = model.user_vectors(requests, History(log, log.long_view)) @ model.video_vectors().T
        np.testing.assert_allclose(scores, expected, rtol=1e-4, atol=1e-6)

    def test_losses_match_their_formulas(self) -> None:
        users, videos = torch.tensor([[1.0, 0.0], [0.0, 2.0]]), torch.tensor([[1.0, 1.0], [0.0, 1.0], [2.0, 0.0]])
        bias, rows = torch.tensor([0.0, 0.5, -0.5]), np.array([1, 0])  # Training row 1 comes first.
        scores = np.array([[1.0, 0.5, 1.5], [2.0, 2.5, -0.5]])
        shown = np.array([1, 2])
        picked = scores[[0, 1], [2, 1]]
        softmax = np.mean(np.log(np.exp(scores).sum(axis=1)) - picked)
        self.assertAlmostEqual(CatalogSoftmax(shown).loss(rows, users, videos, bias).item(), softmax, places=5)
        labels = np.array([True, False])  # Row 1 was skipped and row 0 was long-viewed.
        log_loss = np.mean([np.log1p(np.exp(picked[0])), np.log1p(np.exp(-picked[1]))])
        self.assertAlmostEqual(LabelLogLoss(shown, labels).loss(rows, users, videos, bias).item(), log_loss, places=5)

    def test_pre_ranking_can_train_on_labels_and_score_a_shortlist(self) -> None:
        model = self.model()
        losses = list(model.train_epochs(self.impressions, self.history, self.log_loss, epochs=30))
        self.assertLess(losses[-1], 0.5 * losses[0])
        late = self.impressions[slice(200, 240)]
        shortlist = np.tile([0, 1, 2, 3, -1], (len(late), 1))
        scores = model.score_candidates(late, self.history, shortlist)
        every = model.user_vectors(late, self.history) @ model.video_vectors().T
        np.testing.assert_allclose(
            scores[:, :4], every[:, :4], rtol=1e-5, atol=1e-6)
        self.assertTrue(np.isneginf(scores[:, 4]).all())
        favourite = scores.argmax(axis=1)
        self.assertEqual((favourite % 2).tolist(), (late.user % 2).tolist())

    def test_the_same_seed_repeats_a_run(self) -> None:
        scores = []
        for _ in range(2):
            model = self.model(seed=5)
            list(model.train_epochs(self.impressions, self.history, self.softmax, epochs=2))
            scores.append(model.user_vectors(self.impressions, self.history) @ model.video_vectors().T)
        np.testing.assert_array_equal(*scores)


if __name__ == "__main__":
    unittest.main()
