"""Recall with user-level uncertainty shared across runs."""

import numpy as np


class UserBootstrap:
    """Resample users once and reuse the draws, so every run is compared on the same users."""

    def __init__(self, users: np.ndarray, seed: int, replicates: int = 2000) -> None:
        self._user = np.unique(users, return_inverse=True)[1]
        self.users = int(self._user.max()) + 1
        rng = np.random.default_rng(seed)
        self._weights = np.empty((replicates, self.users), dtype=np.float32)
        for row in self._weights:
            row[:] = np.bincount(rng.integers(self.users, size=self.users), minlength=self.users)

    def count_users(self, rows: np.ndarray) -> int:
        return len(np.unique(self._user[rows]))

    def interval(self, values: np.ndarray, rows: np.ndarray) -> list[float] | None:
        """Return the 95% interval for the mean of `values` over the selected requests."""
        totals = self._weights @ self._per_user(values * rows)
        counts = self._weights @ self._per_user(rows)
        if not counts.all():
            return None  # Too few users: some resamples contain none of them.
        return np.quantile(totals / counts, [0.025, 0.975]).tolist()

    def _per_user(self, values: np.ndarray) -> np.ndarray:
        return np.bincount(self._user, values, minlength=self.users).astype(np.float32)


def recall_report(hits: np.ndarray, bootstrap: UserBootstrap, rows: np.ndarray | None = None) -> dict:
    rows = np.ones(len(hits), dtype=bool) if rows is None else rows
    return {"hits": int(hits[rows].sum()), "recall": float(hits[rows].mean()), "ci95": bootstrap.interval(hits, rows)}


def paired_report(hits: np.ndarray, reference: np.ndarray, bootstrap: UserBootstrap,
                  rows: np.ndarray | None = None) -> dict:
    """Describe hits minus reference on the same requests and the same resampled users."""
    rows = np.ones(len(hits), dtype=bool) if rows is None else rows
    difference = hits.astype(np.int64) - reference
    return {
        "difference": float(difference[rows].mean()), "ci95": bootstrap.interval(difference, rows),
        "gained": int((difference[rows] > 0).sum()), "lost": int((difference[rows] < 0).sum()),
    }
