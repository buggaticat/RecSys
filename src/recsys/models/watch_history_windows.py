"""Cut watch histories into windows that a transformer can read, and turn them into tensors."""

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import torch
from torch import Tensor

from recsys.data.impression_log import Requests
from recsys.data.watch_history import History, expand

HOUR_MS = 60 * 60 * 1000
CHINA_OFFSET_HOURS = 8
GAPS = 32  # Time-gap groups. Each one is about 2 times longer than the one before, and 0 means no earlier view.
WATCHED_EDGES = np.array([0.1, 0.25, 0.5, 0.75, 0.95, 1.05, 1.5, 2.0, 3.0])
TABS = 32
NO_EARLIER_VIEW = np.iinfo(np.int64).min


@dataclass(frozen=True)
class Windows:
    """Histories as right-padded rows, and where each request reads its answer."""

    item: Tensor  # (windows, length) catalog positions. Padding is 0 and is never read.
    watched: Tensor
    gap: Tensor  # Time since the long view before it.
    window: Tensor  # Each request's row.
    place: Tensor  # The last long view strictly before the request.
    since: Tensor  # Time from that view to the request.
    hour: Tensor
    tab: Tensor


def plan(requests: Requests, history: History, length: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return each request's window start, its place in the window, and whether it has any history.

    Windows overlap by half, so a request deep in a long history still sees at least half a window.
    """
    start, stop = history.before(requests)
    place, half = stop - 1 - start, length // 2
    skipped = np.where(place >= length, (place // half - 1) * half, 0)
    return start + skipped, place - skipped, stop > start


def latest(requests: Requests, history: History, length: int) -> tuple[np.ndarray, np.ndarray]:
    """Return a window ending at each request's latest long view, for serving."""
    start, stop = history.before(requests, last=length)
    return start, stop - 1 - start


def batches(window: np.ndarray, size: int, per_window: int, rng: np.random.Generator) -> Iterator[np.ndarray]:
    """Yield about `size` shuffled requests at a time, keeping up to `per_window` from each window together."""
    order = rng.permutation(len(window))
    _, group = np.unique(window, return_inverse=True)
    group = rng.permutation(group.max() + 1)[group]  # Visit windows in a random order.
    order = order[np.argsort(group[order], kind="stable")]
    first = np.r_[True, np.diff(group[order]) != 0]
    rank = np.arange(len(order)) - np.maximum.accumulate(np.where(first, np.arange(len(order)), 0))
    order, first = order[rank < per_window], first[rank < per_window]
    starts = np.flatnonzero(first)
    # Cut at the first window that begins at or after each multiple of `size`.
    cuts = np.unique(starts[np.searchsorted(starts, np.arange(size, len(order), size)).clip(max=len(starts) - 1)])
    yield from (rows for rows in np.split(order, cuts) if len(rows))


def load(requests: Requests, history: History, start: np.ndarray, place: np.ndarray, device: torch.device) -> Windows:
    """Read the windows behind `requests`, one row for each distinct start."""
    starts, window = np.unique(start, return_inverse=True)
    size = np.zeros(len(starts), dtype=np.int64)
    np.maximum.at(size, window, place + 1)
    owner, event = expand(starts, starts + size)
    column = event - starts[owner]
    # Windows can start in the middle of a history, so look one event back but never at another person's.
    previous = np.maximum(event - 1, 0)
    same = history.user[previous] == history.user[event]
    since_previous = np.where(same & (event > 0), history.time_ms[event] - history.time_ms[previous],
                              NO_EARLIER_VIEW)
    watched = np.searchsorted(WATCHED_EDGES, history.watched[event], side="right")

    def rows(values: np.ndarray) -> Tensor:
        table = np.zeros((len(starts), size.max()), dtype=np.int64)
        table[owner, column] = values
        return torch.from_numpy(table).to(device)

    def each(values: np.ndarray) -> Tensor:
        return torch.from_numpy(values.astype(np.int64)).to(device)

    since = requests.time_ms - history.time_ms[start + place]
    hour = (requests.time_ms // HOUR_MS + CHINA_OFFSET_HOURS) % 24
    return Windows(rows(history.item[event]), rows(watched), rows(_gap_group(since_previous)), each(window),
                   each(place), each(_gap_group(since)), each(hour), each(requests.tab.clip(max=TABS - 1)))


def _gap_group(gap_ms: np.ndarray) -> np.ndarray:
    # The clock can run slightly backwards between events, so a small negative gap counts as zero.
    seconds = np.maximum(gap_ms, 0) / 1000
    return np.where(gap_ms == NO_EARLIER_VIEW, 0, 1 + np.floor(np.log2(1 + seconds))).clip(max=GAPS - 1)
