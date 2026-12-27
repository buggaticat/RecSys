"""Merge channel lists into one pool of a fixed size, using a quota per channel."""

import os
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor

import numpy as np

BLOCK = 1024
THREADS = min(6, max(1, (os.cpu_count() or 2) // 2))


def merge(lists: Sequence[np.ndarray], quotas: Sequence[int], k: int, items: int) -> tuple[np.ndarray, np.ndarray]:
    """Return each request's pool of up to k distinct videos and the channel each came from.

    Channels claim in order. A quota counts only videos no earlier channel claimed, so
    duplicates never shrink the pool. Unused slots are then filled from the last channel
    backwards, which should therefore be the one that always has enough candidates.
    """
    pool = np.full((len(lists[0]), k), -1, dtype=np.int32)
    source = np.full((len(lists[0]), k), -1, dtype=np.int8)
    for rows, passes in _claims(lists, quotas, k, items):
        channels = np.concatenate([np.full(claimed.shape, channel) for channel, claimed in passes], axis=1)
        videos = np.concatenate([lists[channel][rows] for channel, _ in passes], axis=1)
        claimed = np.concatenate([claimed for _, claimed in passes], axis=1)
        order = np.argsort(~claimed, axis=1, kind="stable")[:, :k]
        kept = np.take_along_axis(claimed, order, axis=1)
        width = order.shape[1]
        pool[rows, :width] = np.where(kept, np.take_along_axis(videos, order, axis=1), -1)
        source[rows, :width] = np.where(kept, np.take_along_axis(channels, order, axis=1), -1)
    return pool, source


def count_hits(lists: Sequence[np.ndarray], quotas: Sequence[int], targets: np.ndarray, k: int, items: int) -> int:
    """Count requests whose target reaches the pool, without building the pool."""
    hits = 0
    for rows, passes in _claims(lists, quotas, k, items):
        wanted = targets[rows, None]
        hits += sum(int((claimed & (lists[channel][rows] == wanted)).sum()) for channel, claimed in passes)
    return hits


def _claims(
    lists: Sequence[np.ndarray], quotas: Sequence[int], k: int, items: int
) -> Iterator[tuple[slice, list[tuple[int, np.ndarray]]]]:
    if len(lists) != len(quotas) or min(quotas) < 0 or sum(quotas) != k:
        raise ValueError(f"Quotas must be nonnegative, one per channel, and sum to {k}.")
    for start in range(0, len(lists[0]), BLOCK):
        rows = slice(start, min(start + BLOCK, len(lists[0])))
        index = np.arange(rows.stop - rows.start)[:, None]
        taken = np.zeros((len(index), items + 1), dtype=bool)
        taken[:, -1] = True  # Padding (-1) is never available.
        room = np.full((len(index), 1), k)
        passes = []
        fill = [(channel, k) for channel in reversed(range(len(lists)))]
        for channel, quota in [*enumerate(quotas), *fill]:
            if not quota or not room.any():
                continue
            videos = lists[channel][rows]
            free = ~taken[index, videos]
            claimed = free & (np.cumsum(free, axis=1) <= np.minimum(quota, room))
            taken[index, videos] |= claimed
            room = room - claimed.sum(axis=1, keepdims=True)
            passes.append((channel, claimed))
        yield rows, passes


def quota_grid(channels: int, k: int, step: int) -> list[tuple[int, ...]]:
    """List every split of k in multiples of `step`, giving the last channel the most first."""
    if k % step:
        raise ValueError("The quota step must divide k.")

    def splits(left: int, parts: int) -> Iterator[tuple[int, ...]]:
        if parts == 1:
            yield (left,)
            return
        for first in range(0, left + 1, step):
            for rest in splits(left - first, parts - 1):
                yield first, *rest

    return list(splits(k, channels))


def tune_quotas(lists: Sequence[np.ndarray], targets: np.ndarray, k: int, items: int, step: int) -> tuple[tuple[int, ...], float]:
    """Pick the split with the best recall. Ties keep the split nearest the last channel alone."""
    # A target that no channel retrieved is a miss under every split.
    reachable = np.logical_or.reduce([(found == targets[:, None]).any(axis=1) for found in lists])
    nearby = [found[reachable] for found in lists]
    grid = quota_grid(len(lists), k, step)
    with ThreadPoolExecutor(THREADS) as pool:
        hits = list(pool.map(lambda quotas: count_hits(nearby, quotas, targets[reachable], k, items), grid))
    best = int(np.argmax(hits))  # The first of any ties.
    return grid[best], hits[best] / len(targets)
