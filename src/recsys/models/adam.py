"""Adam with decoupled weight decay for a dictionary of NumPy arrays."""

from collections.abc import Collection

import numpy as np

from recsys.parallel import in_threads


class Adam:
    """Update `weights` in place. Only the names in `decayed` shrink toward zero."""

    def __init__(self, weights: dict[str, np.ndarray], rate: float, decay: float = 0.0,
                 decayed: Collection[str] = ()) -> None:
        self.weights, self.rate, self.decay, self.decayed = weights, rate, decay, decayed
        self._moments = {name: (np.zeros_like(value), np.zeros_like(value)) for name, value in weights.items()}
        self._steps = 0

    def step(self, gradients: dict[str, np.ndarray]) -> None:
        """Apply one update. The gradient arrays are overwritten."""
        self._steps += 1
        in_threads(lambda name: self._update(name, gradients[name]), gradients)

    def _update(self, name: str, gradient: np.ndarray) -> None:
        mean, square = self._moments[name]
        mean *= 0.9
        mean += 0.1 * gradient
        square *= 0.999
        gradient *= gradient
        gradient *= 0.001
        square += gradient
        step = np.sqrt(square / (1 - 0.999 ** self._steps))
        step += 1e-8
        np.divide(mean, step, out=step)
        step *= self.rate / (1 - 0.9 ** self._steps)
        if name in self.decayed:
            self.weights[name] *= 1 - self.rate * self.decay
        self.weights[name] -= step
