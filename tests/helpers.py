"""Small builders shared by the test modules."""

import csv
import tempfile
import unittest
from collections.abc import Iterable, Sequence
from pathlib import Path


def temporary_folder(test: unittest.TestCase) -> Path:
    """Return a folder that is removed when the test ends."""
    temporary = tempfile.TemporaryDirectory()
    test.addCleanup(temporary.cleanup)
    return Path(temporary.name)


def write_csv(path: Path, header: Sequence[str], rows: Iterable[Sequence]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def make_log(rows: list[tuple[int, ...]], catalog: dict[int, int | None]):
    """Build a log from (user, video, day, time_ms, long_view) rows.

    A row may go on with not_interested, play_ms, duration_ms and tab.
    """
    from recsys.data.impression_log import build_log
    from recsys.data.splits import Impression

    return build_log(((f"row:{i}", Impression(*row)) for i, row in enumerate(rows)), catalog)


def make_videos(topics: Sequence[int]):
    """Describe videos that differ only in their label. Each gets its own creator."""
    import numpy as np

    from recsys.data.video_inputs import VideoInputs

    count = len(topics)
    one = np.ones(count, dtype=np.int32)
    return VideoInputs(np.arange(1, count + 1), np.array(topics)[:, None] + 1, one, one, count + 1, max(topics) + 2, 2)


def tower_config(kind: type, **changes):
    """A two-tower small enough for a test. `changes` replace or add settings."""
    settings = dict(  # noqa: C408
        size=8, id_size=8, label_size=4, video_layers=[16], user_layers=[16], history=8, width=16, blocks=1, heads=2,
        dropout=0.0, temperature=0.1, own_vector_views=1, shared_video_slots=4, shared_creator_slots=4, batch=64,
        per_window=64, rate=0.01, embedding_rate=0.01, decay=0.0, device="cpu")
    return kind(**(settings | changes))
