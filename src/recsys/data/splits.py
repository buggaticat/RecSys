"""Prepare reproducible chronological splits of the KuaiRand-Pure logs."""

import csv
import hashlib
import io
import os
from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

from recsys.run_folders import publish_directory, require_new, write_json

RELEASE_URL = "https://zenodo.org/records/10439422"
SOURCES = (
    ("log_standard_4_08_to_4_21_pure.csv", 0, 20220408, 20220421),
    ("log_standard_4_22_to_5_08_pure.csv", 0, 20220422, 20220508),
    ("log_random_4_22_to_5_08_pure.csv", 1, 20220422, 20220508),
)
TRAIN = "standard_train"
VALIDATION = "standard_validation"
WINDOWS = {
    TRAIN: (0, 20220408, 20220421),
    VALIDATION: (0, 20220422, 20220428),
    "standard_test": (0, 20220429, 20220508),
    "randomized_test": (1, 20220429, 20220508),
}
REQUIRED = {"user_id", "video_id", "date", "time_ms", "long_view", "is_hate", "is_rand"}
VIEW_DETAILS = ("play_time_ms", "duration_ms", "tab")  # Read only for models that use them.
ROW_ID = "impression_id"


@dataclass(frozen=True, slots=True)
class Impression:
    user_id: int
    video_id: int
    event_day: int
    time_ms: int
    long_view: int
    not_interested: int = 0  # The person tapped "not interested", which the logs call is_hate.
    play_ms: int = 0
    duration_ms: int = 0
    tab: int = 0


@dataclass
class SplitCounts:
    rows: int = 0
    long_views: int = 0
    users: set[int] = field(default_factory=set)
    items: set[int] = field(default_factory=set)

    def add(self, user_id: int, video_id: int, long_view: int) -> None:
        self.rows += 1
        self.long_views += long_view
        self.users.add(user_id)
        self.items.add(video_id)

    def report(self) -> dict[str, int]:
        return {
            "rows": self.rows,
            "users": len(self.users),
            "items": len(self.items),
            "long_views": self.long_views,
        }


def prepare_splits(raw_dir: Path, output_dir: Path) -> dict:
    """Validate the three release logs and publish a complete split directory."""
    require_new(output_dir)
    for name, *_ in SOURCES:
        if not (raw_dir / name).is_file():
            raise FileNotFoundError(f"Missing KuaiRand-Pure log: {raw_dir / name}")

    with publish_directory(output_dir) as pending:
        manifest = _write_splits(raw_dir, pending)
        write_json(pending / "manifest.json", manifest)
    return manifest


def _write_splits(raw_dir: Path, pending: Path) -> dict:
    counts = {name: SplitCounts() for name in WINDOWS}
    source_stats = {}
    fields: list[str] = []
    skipped = 0

    with ExitStack() as files:
        outputs = {
            name: files.enter_context(
                (pending / f"{name}.csv").open("w", encoding="utf-8", newline="")
            )
            for name in WINDOWS
        }
        writers: dict[str, csv.DictWriter] = {}
        for filename, exposure, first_day, last_day in SOURCES:
            with (raw_dir / filename).open("rb") as binary:
                original = os.fstat(binary.fileno())
                digest = hashlib.file_digest(binary, "sha256").hexdigest()
                binary.seek(0)
                with io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream:
                    reader = csv.DictReader(stream, strict=True)
                    header = reader.fieldnames or []
                    _validate_header(filename, header, fields)
                    if not fields:
                        fields = header
                        writers = {
                            name: csv.DictWriter(output, [ROW_ID, *fields])
                            for name, output in outputs.items()
                        }
                        for writer in writers.values():
                            writer.writeheader()

                    rows = 0
                    for rows, row in enumerate(reader, start=1):
                        location = f"{filename}, line {reader.line_num}"
                        event = parse_impression(
                            row, location, exposure, first_day, last_day
                        )
                        split = next(
                            (
                                name
                                for name, (policy, start, end) in WINDOWS.items()
                                if policy == exposure and start <= event.event_day <= end
                            ),
                            None,
                        )
                        if split is None:
                            skipped += 1
                            continue
                        row[ROW_ID] = f"{filename}:{rows}"
                        writers[split].writerow(row)
                        counts[split].add(event.user_id, event.video_id, event.long_view)

                    current = os.fstat(binary.fileno())
                    if (current.st_size, current.st_mtime_ns) != (
                        original.st_size, original.st_mtime_ns
                    ):
                        raise ValueError(f"{filename} changed while preparing splits.")
                    source_stats[filename] = {"sha256": digest, "rows": rows}

    return {
        "schema_version": 1,
        "dataset": "KuaiRand-Pure",
        "reference_release": RELEASE_URL,
        "sources": source_stats,
        "randomized_rows_before_test": skipped,
        "splits": {
            name: {
                "file": f"{name}.csv",
                "is_rand": exposure,
                "date_start": first_day,
                "date_end": last_day,
                **counts[name].report(),
            }
            for name, (exposure, first_day, last_day) in WINDOWS.items()
        },
    }


def _validate_header(filename: str, header: list[str], fields: list[str]) -> None:
    missing = REQUIRED - set(header)
    if missing:
        raise ValueError(f"{filename} is missing required columns: {', '.join(sorted(missing))}")
    if len(header) != len(set(header)) or ROW_ID in header:
        raise ValueError(f"{filename} has duplicate columns or a reserved column ({ROW_ID}).")
    if fields and set(header) != set(fields):
        raise ValueError(f"{filename} has a different set of columns from the first log.")


def parse_impression(
    row: dict[str, str], location: str, exposure: int, first_day: int, last_day: int
) -> Impression:
    """Parse a row and enforce the source file's dates and exposure policy."""
    if None in row or None in row.values():
        raise ValueError(f"{location}: row does not match its CSV header.")
    try:
        user_id = int(row["user_id"])
        video_id = int(row["video_id"])
        time_ms = int(row["time_ms"])
        date.fromisoformat(row["date"])
        event_day = int(row["date"])
        is_rand = int(row["is_rand"])
        long_view = int(row["long_view"])
        not_interested = int(row["is_hate"])
    except ValueError as exc:
        raise ValueError(f"{location}: invalid numeric or YYYYMMDD date value.") from exc
    if not first_day <= event_day <= last_day:
        raise ValueError(f"{location}: date is outside the release file's window.")
    if min(user_id, video_id) < 0 or time_ms <= 0:
        raise ValueError(f"{location}: IDs must be nonnegative and time_ms must be positive.")
    if is_rand != exposure:
        raise ValueError(f"{location}: is_rand must be {exposure} for this file.")
    if long_view not in (0, 1) or not_interested not in (0, 1):
        raise ValueError(f"{location}: long_view and is_hate must be 0 or 1.")
    return Impression(user_id, video_id, event_day, time_ms, long_view, not_interested)


def _with_details(event: Impression, row: dict[str, str], location: str) -> Impression:
    try:
        play_ms, duration_ms, tab = (int(row[name]) for name in VIEW_DETAILS)
    except ValueError as exc:
        raise ValueError(f"{location}: {', '.join(VIEW_DETAILS)} must be whole numbers.") from exc
    if min(play_ms, duration_ms, tab) < 0:
        raise ValueError(f"{location}: {', '.join(VIEW_DETAILS)} cannot be negative.")
    return replace(event, play_ms=play_ms, duration_ms=duration_ms, tab=tab)


def read_prepared_split(path: Path, split: str, details: bool = False) -> Iterator[tuple[str, Impression]]:
    """Read prepared impressions with their stable IDs and verify their split.

    `details` also reads play time, video length and tab, and requires those columns.
    """
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        header = reader.fieldnames or []
        missing = (REQUIRED | {ROW_ID} | set(VIEW_DETAILS if details else ())) - set(header)
        if missing or len(set(header)) != len(header):
            raise ValueError(f"{path.name}: invalid split header. Missing columns: {sorted(missing)}")
        for row in reader:
            location = f"{path.name}, line {reader.line_num}"
            event = parse_impression(row, location, *WINDOWS[split])
            if not row[ROW_ID].strip():
                raise ValueError(f"{location}: missing impression_id.")
            yield row[ROW_ID], _with_details(event, row, location) if details else event
