"""Small builders shared by the test modules."""

import csv
import tempfile
import unittest
from collections.abc import Iterable, Sequence
from pathlib import Path


def temporary_folder(test: unittest.TestCase | type[unittest.TestCase]) -> Path:
    """Return a folder that is removed when the test, or the whole test class, ends."""
    temporary = tempfile.TemporaryDirectory()
    (test.addClassCleanup if isinstance(test, type) else test.addCleanup)(temporary.cleanup)
    return Path(temporary.name)


def write_csv(path: Path, header: Sequence[str], rows: Iterable[Sequence]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def make_log(rows: list[tuple[int, int, int, int, int]], catalog: dict[int, int | None]):
    """Build a log from (user, video, day, time_ms, long_view) rows."""
    from recsys.data.log import build_log
    from recsys.data.splits import Impression

    return build_log(((f"row:{i}", Impression(*row)) for i, row in enumerate(rows)), catalog)
