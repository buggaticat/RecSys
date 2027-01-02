"""The two-tower must never see the future, train as documented, and serve retrieval and pre-ranking."""

import unittest

import numpy as np
import torch

from recsys.data.impression_log import impression_requests, long_view_requests
from recsys.data.watch_history import History
from recsys.models import watch_history_windows
from recsys.models.two_tower import TwoTower, TwoTowerConfig
from recsys.models.two_tower_objectives import LabelLogLoss, SampledSoftmax
from tests.helpers import make_log, make_videos, tower_config

VIDEOS = 6


class TwoTowerTest(unittest.TestCase):
    def setUp(self) -> None:
        # Even users long-view even videos and skip odd ones. Odd users do the reverse.
        rng = np.random.default_rng(0)
        rows = []
        for i in range(240):
            user, video = int(rng.integers(8)), int(rng.integers(VIDEOS))
            liked = int(user % 2 == video % 2)
            rows.append((user, video, 20220410, 1000 * (1 + i // 2), liked, 0, 900 * i, 60_000, i % 3))
        self.log = make_log(rows, {video: 20220401 for video in range(VIDEOS)})
        self.history = History(self.log, self.log.long_view)

    def model(self, seed: int = 0, **changes) -> TwoTower:
        return TwoTower(make_videos([0, 1] * 3), np.ones(VIDEOS), tower_config(TwoTowerConfig, **changes), seed)

    def known(self, requests):
        return requests[self.history.exists_for(requests)]

    def test_training_and_serving_agree_and_ignore_everything_later(self) -> None:
        # Training reads many requests from one pass over a window. Serving reads one request at a time.
        requests, model = self.known(long_view_requests(self.log, np.ones(240, dtype=bool))), self.model(history=64)
        start, place, _ = watch_history_windows.plan(requests, self.history, 64)
        model.eval()
        with torch.inference_mode():
            windows = watch_history_windows.load(requests, self.history, start, place, model.device)
            together = model.encode_users(windows).numpy()
        for row in range(0, len(requests), 7):
            one = requests[np.array([row])]
            earlier = History(self.log, self.log.long_view & (self.log.time < one.time[0]))
            np.testing.assert_allclose(model.user_vectors(one, earlier)[0], together[row], atol=1e-5)

    def test_vectors_have_length_one_and_no_history_gives_zeros(self) -> None:
        requests, model = impression_requests(self.log, np.ones(240, dtype=bool)), self.model()
        length = np.linalg.norm(model.user_vectors(requests, self.history), axis=1)
        np.testing.assert_allclose(length, self.history.exists_for(requests), atol=1e-5)
        np.testing.assert_allclose(np.linalg.norm(model.video_vectors(), axis=1), 1, atol=1e-5)

    def test_softmax_over_every_video_matches_the_formula(self) -> None:
        users = np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]], dtype=np.float32)
        videos = np.array([[1.0, 0.0], [0.0, 1.0], [0.8, 0.6], [0.6, -0.8]], dtype=np.float32)
        # Person 5 has two targets here, so each is left out when scoring the other.
        targets, people, rows = np.array([0, 1, 2]), np.array([5, 5, 9]), np.array([2, 0, 1])
        scores = users @ videos.T / 0.5
        scores[1, 1] = scores[2, 0] = -np.inf
        expected = np.mean(np.log(np.exp(scores).sum(axis=1)) - scores[[0, 1, 2], targets[rows]])
        objective = SampledSoftmax(targets, people, catalog=4, random_videos=100, seed=0)
        loss = objective.loss(rows, torch.from_numpy(users), lambda item: torch.from_numpy(videos)[item], 0.5)
        self.assertAlmostEqual(loss.item(), expected, places=5)

    def test_sampled_softmax_corrects_for_popular_videos(self) -> None:
        # Nothing tells these users apart, so the best scores follow each video's share of the targets.
        rng = np.random.default_rng(0)
        share = np.array([0.6, 0.2, 0.1, 0.05, 0.05])
        targets = rng.choice(5, 20_000, p=share)
        objective = SampledSoftmax(targets, np.arange(len(targets)), catalog=5, random_videos=1, seed=0)
        scores = torch.zeros(5, 1, requires_grad=True)
        optimizer = torch.optim.Adam([scores], lr=0.02)
        for _ in range(1500):
            rows = rng.integers(len(targets), size=4)
            optimizer.zero_grad()
            objective.loss(rows, torch.ones(4, 1), lambda item: scores[item], 1.0).backward()
            optimizer.step()
        learned = torch.softmax(scores[:, 0], dim=0).detach().numpy()
        np.testing.assert_allclose(learned, share, atol=0.08)

    def test_retrieval_learns_each_persons_taste(self) -> None:
        requests, model = self.known(long_view_requests(self.log, np.ones(240, dtype=bool))), self.model()
        objective = SampledSoftmax(requests.target, requests.user, VIDEOS, random_videos=3, seed=0)
        losses = list(model.train_epochs(requests, self.history, objective, epochs=25))
        self.assertLess(losses[-1], losses[0])
        best = (model.user_vectors(requests, self.history) @ model.video_vectors().T).argmax(axis=1)
        self.assertGreater(np.mean(best % 2 == requests.user % 2), 0.95)

    def test_pre_ranking_can_train_on_labels_and_score_a_shortlist(self) -> None:
        shown, model = self.known(impression_requests(self.log, np.ones(240, dtype=bool))), self.model()
        labels = (shown.user % 2 == shown.target % 2).astype(int)
        losses = list(model.train_epochs(shown, self.history, LabelLogLoss(shown.target, labels), epochs=60))
        self.assertLess(losses[-1], 0.5 * losses[0])
        late = shown[slice(-40, None)]
        scores = model.score_candidates(late, self.history, np.tile([0, 1, 2, 3, -1], (len(late), 1)))
        self.assertTrue(np.isneginf(scores[:, 4]).all())
        self.assertEqual((scores.argmax(axis=1) % 2).tolist(), (late.user % 2).tolist())

    def test_the_same_seed_repeats_a_run(self) -> None:
        requests, scores = self.known(long_view_requests(self.log, np.ones(240, dtype=bool))), []
        for _ in range(2):
            model = self.model(seed=5, dropout=0.1)
            objective = SampledSoftmax(requests.target, requests.user, VIDEOS, random_videos=2, seed=5)
            list(model.train_epochs(requests, self.history, objective, epochs=2))
            scores.append(model.user_vectors(requests, self.history) @ model.video_vectors().T)
        np.testing.assert_array_equal(*scores)


if __name__ == "__main__":
    unittest.main()
