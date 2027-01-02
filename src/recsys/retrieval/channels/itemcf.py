"""Item-to-item collaborative filtering over long views."""

import numpy as np

from recsys.data.history import History, RecentViews, expand
from recsys.data.log import Log, Requests
from recsys.retrieval.channels.base import Channel, only_positive

ITEM_BLOCK = 512


class ItemCF(Channel):
    """Score a video by how often the user's earlier long views were also long-viewed with it.

    similarity(i, j) = shared viewers / (viewers of i ** 0.5 * viewers of j ** target_power).
    A smaller `target_power` lets widely watched videos score higher. Heavy viewers link many
    unrelated videos, so each viewer counts for 1 / log2(1 + videos they long-viewed).
    """

    name = "itemcf"

    def __init__(self, target_power: float = 0.5, recent_views: RecentViews = RecentViews()) -> None:
        self.target_power, self.recent_views = target_power, recent_views

    def fit(self, log: Log, rows: np.ndarray) -> "ItemCF":
        rows = rows & log.long_view & (log.item >= 0)
        # Repeat long views of one video by one user count once.
        pairs = np.unique(log.user[rows].astype(np.int64) * log.items + log.item[rows])
        users, items = np.divmod(pairs, log.items)
        first = np.searchsorted(users, users, side="left")
        last = np.searchsorted(users, users, side="right")
        viewer_weight = 1 / np.log2(1 + (last - first))
        viewers = np.bincount(items, minlength=log.items)
        scale = np.maximum(viewers, 1.0) ** -self.target_power
        by_item = np.argsort(items, kind="stable")
        item_start = np.r_[0, np.cumsum(viewers)]

        # Pure has about 7,600 videos, so every pair fits in 230 MB. A larger catalog needs top neighbours only.
        self.similarity = np.zeros((log.items, log.items), dtype=np.float32)
        for start in range(0, log.items, ITEM_BLOCK):
            stop = min(start + ITEM_BLOCK, log.items)
            chosen = by_item[item_start[start]:item_start[stop]]
            owner, offset = expand(first[chosen], last[chosen])
            cell = (items[chosen][owner] - start) * log.items + items[offset]
            shared = np.bincount(cell, viewer_weight[chosen][owner], minlength=(stop - start) * log.items)
            shared = shared.reshape(stop - start, log.items)
            shared[np.arange(stop - start), np.arange(start, stop)] = 0
            self.similarity[start:stop] = shared * scale / np.sqrt(np.maximum(viewers[start:stop, None], 1))
        return self

    def score(self, requests: Requests, history: History) -> np.ndarray:
        watched, weights = self.recent_views.matrix(requests, history)
        return only_positive(weights @ self.similarity[watched])
