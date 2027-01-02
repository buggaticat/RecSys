"""Item-to-item collaborative filtering over long views."""

from dataclasses import dataclass

import numpy as np
from scipy import sparse

from recsys.data.impression_log import Log, Requests
from recsys.data.watch_history import History, RecentViews
from recsys.retrieval.channels.channel_interface import ScoreChannel, only_positive


@dataclass(frozen=True)
class ItemCFConfig:
    watched_power: float
    target_powers: list[float]  # Each is tried on the tuning days, and the best is kept.
    recent_views: int
    half_life: float

    def __post_init__(self) -> None:
        if min([self.watched_power, *self.target_powers]) < 0:
            raise ValueError("ItemCF powers cannot be negative.")
        if self.recent_views < 1 or self.half_life <= 0:
            raise ValueError("ItemCF recent_views and half_life must be positive.")


class ItemCF(ScoreChannel):
    """Score a video by how often the user's earlier long views were also long-viewed with it.

    similarity(watched, target) = shared viewers / (viewers of watched ** watched_power
    * viewers of target ** target_power). A smaller `target_power` lets widely watched videos
    score higher. Heavy viewers link many unrelated videos, so each viewer counts for
    1 / log2(1 + videos they long-viewed).
    """

    name = "itemcf"

    def __init__(self, target_power: float, watched_power: float, recent_views: RecentViews) -> None:
        self.target_power, self.watched_power, self.recent_views = target_power, watched_power, recent_views

    def fit(self, log: Log, rows: np.ndarray) -> "ItemCF":
        rows = rows & log.long_view & (log.item >= 0)
        views = (np.ones(np.count_nonzero(rows)), (log.user[rows], log.item[rows]))
        seen = sparse.csr_array(views, shape=(int(log.user.max()) + 1, log.items))
        seen.data[:] = 1  # Repeat long views of one video by one user count once.
        viewer_weight = 1 / np.log2(1 + np.maximum(seen.sum(axis=1), 1))
        viewers = np.maximum(seen.sum(axis=0), 1)

        # Row i, column j adds up the weights of everyone who long-viewed both i and j.
        shared = seen.T @ sparse.diags_array(viewer_weight) @ seen
        shared.setdiag(0)
        shared.eliminate_zeros()
        similarity = (sparse.diags_array(viewers ** -self.watched_power) @ shared
                      @ sparse.diags_array(viewers ** -self.target_power))
        # Only pairs with a shared viewer are stored: about 5% of the table for Pure.
        self.similarity = similarity.astype(np.float32).tocsr()
        return self

    def score(self, requests: Requests, history: History) -> np.ndarray:
        watched, weights = self.recent_views.matrix(requests, history)
        return only_positive(weights @ self.similarity[watched])
