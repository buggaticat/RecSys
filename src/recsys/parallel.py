"""One shared thread pool for NumPy work, which releases the interpreter lock."""

import os
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import TypeVar

Item = TypeVar("Item")
Result = TypeVar("Result")

# Each retrieval block needs about 50 MB, so six workers stay near 300 MB.
WORKERS = min(6, max(1, (os.cpu_count() or 2) // 2))
_POOL = ThreadPoolExecutor(WORKERS)


def in_threads(work: Callable[[Item], Result], items: Iterable[Item]) -> list[Result]:
    """Run `work` on each item and return the results in order. Do not nest calls."""
    return list(_POOL.map(work, items))
