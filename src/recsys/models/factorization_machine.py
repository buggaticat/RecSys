"""CPU factorization machine for one active category in each input field."""

import numpy as np


class FactorizationMachine:
    def __init__(self, categories: int, factors: int, learning_rate: float, seed: int) -> None:
        rng = np.random.default_rng(seed)
        self.factors = rng.normal(0, 0.01, (categories, factors)).astype(np.float32)
        self.weights = np.zeros(categories, dtype=np.float32)
        self.bias = np.float32(0)
        self.learning_rate = learning_rate
        self.step = 0
        self.means = [np.zeros_like(p) for p in (self.weights, self.factors)]
        self.variances = [np.zeros_like(p) for p in (self.weights, self.factors)]

    def _forward(self, features: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        active = self.factors[features]
        summed = active.sum(axis=1)
        # Square of a sum minus the sum of squares counts each pair twice.
        interactions = 0.5 * ((summed ** 2).sum(axis=1) - (active ** 2).sum(axis=(1, 2)))
        return self.bias + self.weights[features].sum(axis=1) + interactions, active, summed

    def predict(self, features: np.ndarray) -> np.ndarray:
        scores = np.empty(len(features), dtype=np.float32)
        for start in range(0, len(features), 32_768):
            end = start + 32_768
            scores[start:end] = self._forward(features[start:end])[0]
        return scores

    def update(self, features: np.ndarray, labels: np.ndarray, l2: float) -> float:
        logits, active, summed = self._forward(features)
        probability = 1 / (1 + np.exp(-np.clip(logits, -30, 30)))
        residual = (probability - labels) / len(labels)
        weight_gradient = l2 * self.weights
        factor_gradient = l2 * self.factors
        np.add.at(weight_gradient, features, residual[:, None])
        np.add.at(factor_gradient, features, residual[:, None, None] * (summed[:, None, :] - active))

        self.step += 1
        rate = self.learning_rate
        for param, grad, mean, variance in zip(
            (self.weights, self.factors), (weight_gradient, factor_gradient), self.means, self.variances
        ):
            mean *= 0.9
            mean += 0.1 * grad
            variance *= 0.999
            variance += 0.001 * grad ** 2
            param -= rate * (mean / (1 - 0.9 ** self.step)) / (
                np.sqrt(variance / (1 - 0.999 ** self.step)) + 1e-8
            )
        self.bias = np.float32(self.bias - rate * residual.sum())
        return float(np.mean(np.logaddexp(0, logits) - labels * logits))
