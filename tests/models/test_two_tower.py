"""The two-tower must have exact gradients and serve both retrieval and pre-ranking."""

import unittest

import numpy as np

from recsys.data.history import History
from recsys.data.log import impression_requests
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

    def model(self, **settings) -> TwoTower:
        config = TwoTowerConfig(size=4, batch=32, rate=0.03, **settings)
        return TwoTower(np.random.default_rng(1).random((VIDEOS, 3)).astype(np.float32), np.zeros(VIDEOS), config)

    def test_gradients_match_finite_differences_for_both_objectives(self) -> None:
        rows = np.arange(0, 240, 5)
        for objective in (self.softmax, self.log_loss):
            model, rng = self.model(), np.random.default_rng(2)
            for name, value in model.weights.items():
                model.weights[name] = value + rng.normal(0, 0.3, value.shape)
            gradients = model.gradients(self.impressions, self.history, objective, rows)[1]
            for name, weights in model.weights.items():
                for index in np.ndindex(weights.shape):
                    with self.subTest(objective=type(objective).__name__, name=name, index=index):
                        original, losses = weights[index], []
                        for shift in (1e-5, -1e-5):
                            weights[index] = original + shift
                            losses.append(model.gradients(self.impressions, self.history, objective, rows)[0])
                        weights[index] = original
                        self.assertAlmostEqual((losses[0] - losses[1]) / 2e-5, gradients[name][index], places=6)

    def test_pre_ranking_can_train_on_labels_and_score_a_shortlist(self) -> None:
        model = self.model()
        losses = list(model.train(self.impressions, self.history, self.log_loss, epochs=30))
        self.assertLess(losses[-1], 0.5 * losses[0])
        late = self.impressions[slice(200, 240)]
        shortlist = np.tile([0, 1, 2, 3, -1], (len(late), 1))
        scores = model.score_candidates(late, self.history, shortlist)
        np.testing.assert_allclose(
            scores[:, :4], model.score_catalog(late, self.history)[:, :4], rtol=1e-5, atol=1e-6)
        self.assertTrue(np.isneginf(scores[:, 4]).all())
        favourite = scores.argmax(axis=1)
        self.assertEqual((favourite % 2).tolist(), (late.user % 2).tolist())

    def test_the_same_seed_repeats_a_run(self) -> None:
        scores = []
        for _ in range(2):
            model = self.model(seed=5)
            list(model.train(self.impressions, self.history, self.softmax, epochs=2))
            scores.append(model.score_catalog(self.impressions, self.history))
        np.testing.assert_array_equal(*scores)


if __name__ == "__main__":
    unittest.main()
