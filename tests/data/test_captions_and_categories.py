"""Hand-worked cases for joining captions and categories to the catalog."""

import csv
import io
import unittest

from recsys.data.captions_and_categories import CATEGORY_COLUMNS, SOURCES, fetch_metadata, read_video_text
from tests.helpers import temporary_folder


class MetadataTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = temporary_folder(self)
        self.catalog = self.root / "catalog.csv"
        self.catalog.write_text("video_id,video_duration\n0,1000\n1,\n2,3000\n", encoding="utf-8")

    def fetch(self, captions: list, category_ids=(0, 1, 2, 3)) -> dict:
        def table(header, rows) -> io.StringIO:
            stream = io.StringIO(newline="")
            writer = csv.writer(stream)
            writer.writerows([header, *rows])
            stream.seek(0)
            return stream

        header = sorted(CATEGORY_COLUMNS)
        values = {"first_level_category_name": "运动", "first_level_category_prob": "0.9"}
        sources = {
            SOURCES["captions"]: table(("final_video_id", "caption", "show_cover_text", "duration"), captions),
            SOURCES["categories"]: table(header, [
                [i if column == "final_video_id" else values.get(column, "UNKNOWN") for column in header]
                for i in category_ids]),
        }
        return fetch_metadata(self.catalog, self.root / "out", sources.__getitem__)

    def test_joins_and_stops_after_last_catalog_video(self) -> None:
        # The row after ID 3 is malformed, so reading it would fail.
        report = self.fetch([(0, "one,\ntwo", "UNKNOWN", 1000), (2, "", "cover", 3000), (3, "x", "", 1), ("bad",)])
        rows = list(read_video_text(self.root / "out" / "video_text.csv"))
        fields = ("video_id", "caption", "cover_text", "category_1", "category_2")
        self.assertEqual([tuple(r[field] for field in fields) for r in rows],
                         [("0", "one, two", "", "运动", ""), ("1", "", "", "运动", ""), ("2", "", "cover", "运动", "")])
        self.assertEqual([report[key] for key in ("missing_caption_rows", "empty_captions", "durations_compared")],
                         [1, 2, 2])

    def test_rejoins_captions_split_by_an_unquoted_comma(self) -> None:
        # The release leaves the caption's second part in the duration column, and the
        # duration, or a third part, in the cover-text column. "32" is a real cover text.
        report = self.fetch([(0, "one", "1000.0", " two #tag"), (1, "a", "c", "b"), (2, "plain", "32", 3000)])
        rows = list(read_video_text(self.root / "out" / "video_text.csv"))
        self.assertEqual([(r["caption"], r["cover_text"]) for r in rows],
                         [("one, two #tag", ""), ("a,b,c", ""), ("plain", "32")])
        self.assertEqual((report["comma_split_captions_rejoined"], report["rejoined_captions_possibly_truncated"],
                          report["durations_compared"], report["duration_mismatches"]), (2, 1, 2, 0))

    def test_rejects_wrong_ids_and_unsorted_files(self) -> None:
        for captions, message in (([(0, "a", "", 5), (2, "b", "", 9)], "ID mapping"),
                                  ([(2, "b", "", 3000), (0, "a", "", 1000)], "ascending")):
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                self.fetch(captions)
            self.assertFalse((self.root / "out").exists())
