"""Fetch the published captions and category names for the Pure catalog."""

import csv
import hashlib
import io
import json
import math
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO
from urllib.request import Request, urlopen

RECORD_URL = "https://zenodo.org/records/18159199"
SOURCES = {
    "captions": f"{RECORD_URL}/files/kuairand_video_captions.csv?download=1",
    "categories": f"{RECORD_URL}/files/kuairand_video_categories.csv?download=1",
}
LEVELS = ("first", "second", "third", "fourth")
FIELDS = ("video_id", "caption", "cover_text", "duration_ms",
          *(f"category_{i}" for i in range(1, 5)), *(f"category_{i}_prob" for i in range(1, 5)))
CAPTION_COLUMNS = {"final_video_id", "caption", "show_cover_text", "duration"}
CATEGORY_COLUMNS = {"final_video_id", *(f"{level}_level_category_{part}"
                                        for level in LEVELS for part in ("name", "prob"))}


def open_source(url: str) -> TextIO:
    request = Request(url, headers={"User-Agent": "python-urllib"})
    return io.TextIOWrapper(urlopen(request, timeout=60), encoding="utf-8-sig", newline="")


def fetch_metadata(catalog_path: Path, output_dir: Path,
                   opener: Callable[[str], TextIO] = open_source) -> dict:
    """Stream each ID-sorted release file up to the last catalog video and join it.

    The release covers 32 million videos in 6.9 GB. Pure uses the lowest IDs, so
    reading stops early. The published whole-file checksums are therefore not
    checked; durations are compared with the catalog to confirm the ID mapping.
    Captions that an unquoted comma split are rejoined and counted.
    """
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    durations = _catalog_durations(catalog_path)
    with opener(SOURCES["captions"]) as stream:
        captions = _read_prefix(stream, CAPTION_COLUMNS, durations.keys(), "captions")
    with opener(SOURCES["categories"]) as stream:
        categories = _read_prefix(stream, CATEGORY_COLUMNS, durations.keys(), "categories")
    rejoined, truncated = _rejoin_split_captions(captions, durations)

    compared = mismatched = 0
    for video_id, expected in durations.items():
        actual = _number(captions[video_id]["duration"]) if video_id in captions else None
        if expected is not None and actual is not None:
            compared += 1
            mismatched += abs(actual - expected) >= 1
    if not compared or mismatched / compared > 0.01:
        raise ValueError(f"Caption durations disagree with the catalog on {mismatched} of "
                         f"{compared} videos, so the ID mapping is not trustworthy.")

    rows = []
    for video_id in sorted(durations):
        text, labels = captions.get(video_id, {}), categories.get(video_id, {})
        names = [_known(labels.get(f"{level}_level_category_name", "")) for level in LEVELS]
        probs = [labels.get(f"{level}_level_category_prob", "") if name else ""
                 for level, name in zip(LEVELS, names)]
        duration = durations[video_id]
        rows.append((video_id, _known(text.get("caption", "")), _known(text.get("show_cover_text", "")),
                     "" if duration is None else round(duration), *names, *probs))

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".metadata-", dir=output_dir.parent) as temporary:
        pending = Path(temporary) / "ready"
        pending.mkdir()
        output = pending / "video_text.csv"
        with output.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(FIELDS)
            writer.writerows(rows)
        manifest = {
            "schema_version": 1, "dataset": "KuaiRand-Pure", "reference_release": RECORD_URL,
            "license": "CC BY 4.0", "sources": SOURCES, "source_checksums_verified": False,
            "catalog_sha256": _sha256(catalog_path), "video_text_sha256": _sha256(output),
            "catalog_videos": len(durations),
            "missing_caption_rows": len(durations.keys() - captions.keys()),
            "missing_category_rows": len(durations.keys() - categories.keys()),
            "empty_captions": sum(not row[1] for row in rows),
            "without_category": sum(not row[4] for row in rows),
            "comma_split_captions_rejoined": rejoined,
            "rejoined_captions_possibly_truncated": truncated,
            "durations_compared": compared, "duration_mismatches": mismatched,
        }
        (pending / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        pending.rename(output_dir)
    return manifest


def read_video_text(path: Path) -> Iterator[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError(f"{path.name}: unexpected video text header.")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name}:{reader.line_num}: row does not match its CSV header.")
            yield row


def _catalog_durations(path: Path) -> dict[int, float | None]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if not {"video_id", "video_duration"} <= set(reader.fieldnames or []):
            raise ValueError(f"{path.name}: catalog needs video_id and video_duration columns.")
        durations = {int(row["video_id"]): _number(row["video_duration"]) for row in reader}
    if not durations:
        raise ValueError("The video catalog is empty.")
    return durations


def _read_prefix(stream: Iterable[str], required: set[str], wanted: Iterable[int],
                 name: str) -> dict[int, dict[str, str]]:
    wanted = set(wanted)
    last = max(wanted)
    reader = csv.DictReader(stream)
    if required - set(reader.fieldnames or []):
        raise ValueError(f"{name}: missing columns {sorted(required - set(reader.fieldnames or []))}.")
    found: dict[int, dict[str, str]] = {}
    previous = -1
    for row in reader:
        try:
            video_id = int(row["final_video_id"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name}:{reader.line_num}: invalid final_video_id.") from exc
        # Early stopping is only correct while the release stays sorted.
        if video_id <= previous:
            raise ValueError(f"{name}:{reader.line_num}: IDs are not strictly ascending.")
        previous = video_id
        if video_id > last:
            break
        if None in row or None in row.values():
            raise ValueError(f"{name}:{reader.line_num}: row does not match its CSV header.")
        if video_id in wanted:
            found[video_id] = row
    return found


def _rejoin_split_captions(captions: dict[int, dict[str, str]],
                           durations: dict[int, float | None]) -> tuple[int, int]:
    """Repair caption rows that an unquoted comma split. Return (repaired, possibly cut short).

    The release holds ID, caption, cover text, duration, but it was written
    without quoting from a source ordered ID, caption, duration, cover text.
    A comma inside a caption therefore leaves the caption's second part in the
    duration column and the real duration in the cover-text column. A second
    comma leaves a third part in the cover-text column instead. Such a row has
    lost its real cover text, and anything after a third comma.
    """
    repaired = truncated = 0
    for video_id, row in captions.items():
        second, third = row["duration"], row["show_cover_text"]
        if not second.strip() or _parses_as_number(second):
            continue
        value, expected = _number(third), durations[video_id]
        if value is not None and (expected is None or abs(value - expected) < 1):
            parts, duration = [second], third
        elif _known(third):
            parts, duration = [second, third], ""
            truncated += 1
        else:
            parts, duration = [second], ""
        row["caption"] = ",".join([row["caption"], *parts])
        row["show_cover_text"], row["duration"] = "", duration
        repaired += 1
    return repaired, truncated


def _known(value: str) -> str:
    value = " ".join(value.split())
    return "" if value == "UNKNOWN" else value


def _parses_as_number(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return True


def _number(value: str) -> float | None:
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) and number > 0 else None


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
