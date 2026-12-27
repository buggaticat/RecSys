"""A small made-up KuaiRand release in which users really do prefer different videos."""

from pathlib import Path

import numpy as np

from recsys.data.splits import SOURCES, prepare_splits
from tests.helpers import write_csv

HEADER = ("user_id", "video_id", "date", "time_ms", "tab", "duration_ms", "long_view", "is_rand")
USERS, VIDEOS = 60, 12


def make_release(root: Path) -> tuple[Path, Path]:
    """Write raw logs and a catalog, split them, and return the split folder and the catalog.

    Even users like even videos, which popularity cannot see and a personal model can.
    """
    rng = np.random.default_rng(0)
    raw = root / "raw"
    raw.mkdir()
    for name, exposure, first_day, _ in SOURCES:
        days = range(first_day, first_day + 14) if first_day == 20220408 else range(20220422, 20220431)
        write_csv(raw / name, HEADER, [
            (user, video, day, 1_649_376_000_000 + day * 1000 + user, 1, 20_000,
             int(rng.random() < (0.9 if user % 2 == video % 2 else 0.1)), exposure)
            for day in days for user in range(USERS) for video in rng.choice(VIDEOS, 6, replace=False)
        ])
    catalog = root / "catalog.csv"
    write_csv(catalog, ("video_id", "author_id"), [(video, 100 + video) for video in range(VIDEOS)])
    prepare_splits(raw, root / "splits")
    return root / "splits", catalog
