"""Within-user metrics for logged-impression ranking.

Impressions are ranked in lists. A list is everything one user saw, or, when a tab is given, what they saw on
one tab. Long-view rates differ so much between tabs that a per-user list rewards a model just for knowing the tab.
"""

import numpy as np


def user_contributions(users: np.ndarray, labels: np.ndarray, scores: np.ndarray,
                       tabs: np.ndarray | None = None) -> np.ndarray:
    """Return one row per user, in user-ID order, summed over that user's lists.

    The columns are GAUC numerator, GAUC weight, nDCG@5, lists, and lists with both labels.
    """
    tabs = np.zeros_like(users) if tabs is None else tabs
    if users.ndim != 1 or not (users.shape == labels.shape == scores.shape == tabs.shape):
        raise ValueError("Ranking inputs must be aligned one-dimensional arrays.")
    if not np.isfinite(scores).all() or not np.isin(labels, (0, 1)).all():
        raise ValueError("Ranking metrics require finite scores and binary labels.")
    if not len(users):
        return np.empty((0, 5))

    # Stable: equal scores retain source order.
    order = np.lexsort((-scores.astype(np.float64, copy=False), tabs, users))
    ranked_users, ranked_tabs, ranked_scores, ranked_labels = users[order], tabs[order], scores[order], labels[order]
    new_list = (ranked_users[1:] != ranked_users[:-1]) | (ranked_tabs[1:] != ranked_tabs[:-1])
    starts = np.r_[0, np.flatnonzero(new_list) + 1]
    ends = np.r_[starts[1:], len(users)]
    positives = np.add.reduceat(ranked_labels, starts).astype(np.int64)
    negatives = ends - starts - positives

    # Pairwise AUC can be summed by blocks of equal scores within each list.
    # A positive beats all lower-scoring negatives and half the tied negatives.
    tie_starts = np.r_[0, np.flatnonzero(new_list | (ranked_scores[1:] != ranked_scores[:-1])) + 1]
    tie_ends = np.r_[tie_starts[1:], len(users)]
    tie_positives = np.add.reduceat(ranked_labels, tie_starts)
    tie_negatives = tie_ends - tie_starts - tie_positives
    group_for_tie = np.searchsorted(starts, tie_starts, side="right") - 1
    negative_prefix = np.r_[0, np.cumsum(1 - ranked_labels, dtype=np.int64)]
    below = negative_prefix[ends[group_for_tie]] - negative_prefix[tie_ends]
    wins = np.bincount(group_for_tie, tie_positives * (below + 0.5 * tie_negatives))
    mixed = (positives > 0) & (negatives > 0)
    auc_weighted = np.divide(wins, negatives, out=np.zeros(len(starts)), where=mixed)

    discount = 1 / np.log2(np.arange(2, 7))
    dcg = np.zeros(len(starts))
    for rank, weight in enumerate(discount):
        has_rank = starts + rank < ends
        dcg[has_rank] += weight * ranked_labels[starts[has_rank] + rank]
    ideal = np.r_[0, discount.cumsum()][np.minimum(positives, 5)]
    ndcg = np.divide(dcg, ideal, out=np.zeros(len(starts)), where=ideal > 0)
    lists = np.column_stack((auc_weighted, positives * mixed, ndcg, np.ones(len(starts)), mixed))
    list_users = ranked_users[starts]
    return np.add.reduceat(lists, np.r_[0, np.flatnonzero(list_users[1:] != list_users[:-1]) + 1])


def summarize(contributions: np.ndarray, rows: int) -> dict:
    auc_sum, auc_weight, ndcg_sum, lists, mixed_lists = contributions.sum(axis=0)
    gauc = float(auc_sum / auc_weight) if auc_weight else 0.5
    ndcg = float(ndcg_sum / lists) if lists else 0.0
    return {
        "GAUC": gauc, "nDCG@5": ndcg, "primary": (gauc + ndcg) / 2,
        "rows": rows, "users": len(contributions), "lists": int(lists), "mixed_label_lists": int(mixed_lists),
        "mixed_label_users": int(np.count_nonzero(contributions[:, 1])),
        "mixed_label_positives": int(auc_weight),
    }


def paired_intervals(fm: np.ndarray, popularity: np.ndarray, seed: int, replicates: int = 2000) -> dict:
    """Resample validation users jointly for the FM-minus-popularity differences. A user keeps all their lists."""
    rng = np.random.default_rng(seed)
    deltas = fm - popularity
    draws = np.empty((replicates, 2))
    for start in range(0, replicates, 32):
        batch = draws[start:start + 32]
        sample = rng.integers(len(fm), size=(len(batch), len(fm)))
        weights = fm[sample, 1].sum(axis=1)
        batch[:, 0] = np.divide(deltas[sample, 0].sum(axis=1), weights,
                                out=np.zeros(len(batch)), where=weights > 0)
        batch[:, 1] = deltas[sample, 2].sum(axis=1) / fm[sample, 3].sum(axis=1)
    measures = np.column_stack((draws, draws.mean(axis=1)))
    return {
        key: np.quantile(measures[:, col], [0.025, 0.975]).tolist()
        for col, key in enumerate(("GAUC", "nDCG@5", "primary"))
    }
