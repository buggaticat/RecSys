"""Fixture checks for the KuaiRand-Pure Phase 1 split."""

import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

from recsys.data.splits import prepare_splits

FIELDS = ["user_id", "video_id", "date", "time_ms", "long_view", "is_hate", "is_rand", "tab"]
EARLY = "log_standard_4_08_to_4_21_pure.csv"
LATE = "log_standard_4_22_to_5_08_pure.csv"
RANDOM = "log_random_4_22_to_5_08_pure.csv"


class PrepareSplitsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.raw = self.root / "raw"
        self.raw.mkdir()
        self.output = self.root / "splits"
        self.write_log(EARLY, [(1, 2, 20220408, 1, 0), (1, 2, 20220421, 0, 0)])
        self.write_log(
            LATE,
            [(4, 2, 20220422, 1, 0), (4, 3, 20220428, 0, 0),
             (4, 3, 20220429, 1, 0), (4, 3, 20220508, 1, 0)],
        )
        self.write_log(RANDOM, [(1, 2, 20220428, 1, 1), (1, 2, 20220429, 0, 1)])

    def write_log(self, filename: str, rows: list[tuple[int, int, int, int, int]]) -> None:
        with (self.raw / filename).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(FIELDS)
            writer.writerows(
                (user, video, day, 1650000000000, label, 0, exposure, 7)
                for user, video, day, label, exposure in rows
            )

    def read_split(self, name: str) -> list[dict[str, str]]:
        with (self.output / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_preserves_repeats_and_routes_cutoff_rows(self) -> None:
        manifest = prepare_splits(self.raw, self.output)
        expected = {
            "standard_train": ["20220408", "20220421"],
            "standard_validation": ["20220422", "20220428"],
            "standard_test": ["20220429", "20220508"],
            "randomized_test": ["20220429"],
        }
        for name, dates in expected.items():
            with self.subTest(name=name):
                self.assertEqual([row["date"] for row in self.read_split(name)], dates)
                self.assertEqual(manifest["splits"][name]["rows"], len(dates))
        train = self.read_split("standard_train")
        self.assertEqual([row["tab"] for row in train], ["7", "7"])
        self.assertEqual(len({row["impression_id"] for row in train}), 2)
        self.assertEqual(manifest["splits"]["standard_train"]["users"], 1)
        self.assertEqual(manifest["splits"]["standard_train"]["items"], 1)
        self.assertEqual(manifest["splits"]["standard_train"]["long_views"], 1)
        self.assertEqual(manifest["randomized_rows_before_test"], 1)
        self.assertEqual(
            manifest["sources"][EARLY]["sha256"],
            hashlib.sha256((self.raw / EARLY).read_bytes()).hexdigest(),
        )

    def test_rejects_a_log_without_the_not_interested_column(self) -> None:
        path = self.raw / EARLY
        path.write_text(path.read_text(encoding="utf-8").replace("is_hate", "other"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing required columns: is_hate"):
            prepare_splits(self.raw, self.output)

    def test_invalid_row_leaves_no_published_output(self) -> None:
        for row, error in (
            ((1, 2, 20220429, 1, 0), "is_rand"),
            ((1, 2, 20220431, 1, 1), "YYYYMMDD"),
            ((1, 2, 20220429, 2, 1), "long_view"),
        ):
            with self.subTest(row=row):
                self.write_log(RANDOM, [row])
                with self.assertRaisesRegex(ValueError, error):
                    prepare_splits(self.raw, self.output)
                self.assertFalse(self.output.exists())

    def test_outputs_are_reproducible_and_existing_run_is_preserved(self) -> None:
        prepare_splits(self.raw, self.output)
        second = self.root / "second"
        prepare_splits(self.raw, second)
        for file in self.output.iterdir():
            self.assertEqual(file.read_bytes(), (second / file.name).read_bytes())
        with self.assertRaises(FileExistsError):
            prepare_splits(self.raw, self.output)
