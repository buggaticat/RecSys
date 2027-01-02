"""Hand-worked cases for the demo's metadata join, topics, feed mix, and API."""

import csv
import io
import json
import tempfile
import unittest
from collections import Counter
from importlib.util import find_spec
from pathlib import Path

from recsys.demo.bundle import Bundle, Video, load_bundle
from recsys.demo.recommend import recommend
from recsys.demo.store import Store
from recsys.metadata import CATEGORY_COLUMNS, SOURCES, fetch_metadata, read_video_text
from recsys.topics import TOPIC_VERSION, TOPICS, resolve, video_topics

HAS_API = all(find_spec(name) for name in ("fastapi", "httpx"))


def video(video_id: int, score: int, *topics: str) -> Video:
    return Video(video_id, score, f"caption {video_id}", "", 20_000, 1, topics)


def bundle(*videos: Video) -> Bundle:
    return Bundle("test", "2022-04-22", videos, {v.video_id: v for v in videos},
                  Counter(topic for v in videos for topic in v.topics))


CATALOG = bundle(
    video(1, 100, "pets", "dogs"), video(2, 90, "comedy"), video(3, 80, "sports", "football"),
    video(4, 70, "food"), video(5, 60, "sports", "basketball"), video(6, 50, "pets", "dogs"),
    video(7, 40, "sports", "basketball"), video(8, 0, "sports", "basketball"), video(9, 0),
)


class RecommendTest(unittest.TestCase):
    def ids(self, interests=(), history=(), exclude=(), limit=10):
        return [item["video"].video_id
                for item in recommend(CATALOG, dict(interests), history, exclude, limit)]

    def test_empty_profile_is_plain_popularity(self) -> None:
        self.assertEqual(self.ids(), [1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.assertEqual(self.ids(exclude=[1, 3], limit=2), [2, 4])

    def test_more_topic_leads_then_popularity_fills(self) -> None:
        page = recommend(CATALOG, {"basketball": "more"}, [], [], 10)
        self.assertEqual([(i["video"].video_id, i["source"]) for i in page][:5],
                         [(5, "interest"), (7, "interest"), (1, "popularity"), (8, "interest"), (2, "popularity")])
        self.assertEqual(page[0]["reason"], "Matches Basketball")
        self.assertEqual(sorted(i["video"].video_id for i in page), list(range(1, 10)))

    def test_topics_take_turns(self) -> None:
        self.assertEqual(self.ids({"basketball": "more", "dogs": "more"})[:2], [5, 1])

    def test_less_moves_down_and_specific_choice_wins(self) -> None:
        self.assertEqual(self.ids({"pets": "less"})[:6], [2, 3, 4, 5, 7, 1])
        self.assertEqual(self.ids({"sports": "less", "basketball": "more"})[:3], [5, 7, 1])

    def test_history_adds_topic_and_dislike_lowers_it(self) -> None:
        page = recommend(CATALOG, {}, [(1, "like")], [1], 3)
        self.assertEqual([(i["video"].video_id, i["source"]) for i in page],
                         [(2, "popularity"), (6, "history"), (3, "popularity")])
        self.assertEqual(page[1]["reason"], "Because you liked or watched Dogs")
        self.assertEqual(self.ids(history=[(1, "not_interested")], exclude=[1])[:5], [2, 3, 4, 5, 7])


class TopicTest(unittest.TestCase):
    counts = Counter({topic.id: 5 for topic in TOPICS})

    def labels(self, phrase: str) -> list[str]:
        return [match["label"] for match in resolve(phrase, self.counts)]

    def test_resolves_supported_phrases(self) -> None:
        for phrase, expected in (("Basketball drills!", "Basketball"), ("篮球", "Basketball"), ("basket", "Basketball"),
                                 ("我想看猫", "Cats"), ("baskeball", "Basketball"), ("recipes", "Cooking")):
            with self.subTest(phrase):
                self.assertEqual(self.labels(phrase)[0], expected)
        self.assertCountEqual(self.labels("cats and dogs"), ["Cats", "Dogs"])
        self.assertEqual(self.labels("car"), ["Cars"])

    def test_leaves_unsupported_or_empty_topics_unmatched(self) -> None:
        for phrase in ("underwater welding", "asdf", "", "!!!", "a"):
            with self.subTest(phrase):
                self.assertEqual(self.labels(phrase), [])
        self.assertEqual(resolve("basketball", {}), [])

    def test_definitions_are_unique_and_low_confidence_is_dropped(self) -> None:
        self.assertEqual(len({t.id for t in TOPICS}), len(TOPICS))
        names = [(t.level, name) for t in TOPICS for name in t.names]
        self.assertEqual(len(set(names)), len(names))
        row = {f"category_{i}": "" for i in range(1, 5)} | {f"category_{i}_prob": "" for i in range(1, 5)}
        row |= {"category_1": "运动", "category_1_prob": "0.9", "category_3": "篮球", "category_3_prob": "0.4"}
        self.assertEqual(video_topics(row), ("sports",))


class MetadataTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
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
        self.assertEqual([(r["video_id"], r["caption"], r["cover_text"], r["category_1"], r["category_2"]) for r in rows],
                         [("0", "one, two", "", "运动", ""), ("1", "", "", "运动", ""), ("2", "", "cover", "运动", "")])
        self.assertEqual((report["missing_caption_rows"], report["empty_captions"], report["durations_compared"]), (1, 2, 2))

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


@unittest.skipUnless(HAS_API, "needs the demo and test extras")
class ApiTest(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from recsys.demo.app import create_app

        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database = Path(temporary.name) / "demo.sqlite"
        self.app = create_app(CATALOG, Store(self.database))
        self.client = TestClient(self.app, base_url="http://localhost")
        self.client.headers["X-Session"] = self.client.post("/api/sessions").json()["session"]

    def feed(self, **params) -> list[int]:
        return [item["video_id"] for item in self.client.get("/api/feed", params=params).json()["items"]]

    def event(self, event_id: str, video_id: int, kind: str) -> dict:
        return self.client.post("/api/events", json={"event_id": event_id, "video_id": video_id, "type": kind}).json()

    def test_skip_then_give_feedback(self) -> None:
        self.assertEqual(self.feed(limit=3), [1, 2, 3])
        self.assertEqual(self.event("a", 1, "shown"), {"recorded": True})
        self.assertEqual(self.event("a", 1, "shown"), {"recorded": False})
        self.assertEqual(self.feed(limit=2, exclude=[2]), [3, 4])
        self.event("b", 1, "like")
        self.assertEqual(self.feed(limit=2), [2, 6])
        self.event("c", 1, "unlike")
        self.assertEqual(self.feed(limit=2), [2, 3])

    def test_add_edit_and_clear_interests(self) -> None:
        def save(*interests):
            return self.client.put("/api/interests", json={"interests": [
                {"id": topic, "direction": direction} for topic, direction in interests]})

        self.assertEqual(save(("basketball", "more")).json()["revision"], 1)
        self.assertEqual(self.feed(limit=3), [5, 7, 1])
        cards = self.client.get("/api/feed", params={"limit": 3}).json()["items"]
        self.assertEqual([card["topic"] for card in cards], [{"id": "basketball", "label": "Basketball"}] * 2 + [None])
        save(("pets", "less"))
        self.assertEqual(self.feed(limit=3), [2, 3, 4])
        self.assertEqual(save().json()["interests"], [])
        self.assertEqual(self.feed(limit=3), [1, 2, 3])
        self.assertEqual(save(("nope", "more")).status_code, 422)

    def test_page_and_boundaries(self) -> None:
        self.assertIn("RecSys: Your feed", self.client.get("/").text)
        short = self.client.get("/api/feed", params={"limit": 30}).json()
        self.assertEqual(short["shortfall"], 21)
        self.assertEqual(self.client.get("/api/feed", headers={"X-Session": "missing"}).status_code, 404)
        self.assertEqual(self.client.get("/", headers={"Host": "evil.example"}).status_code, 400)
        self.assertEqual(self.client.post(
            "/api/events", json={"event_id": "x", "video_id": 999, "type": "like"}).status_code, 422)


class BundleTest(unittest.TestCase):
    def test_rejects_another_topic_version(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bundle.json"
            content = {"schema_version": 1, "topic_version": TOPIC_VERSION, "as_of": "2022-04-22", "videos": []}
            path.write_text(json.dumps(content), encoding="utf-8")
            self.assertEqual(load_bundle(path).videos, ())
            path.write_text(json.dumps(content | {"topic_version": "old"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "build-demo"):
                load_bundle(path)


if __name__ == "__main__":
    unittest.main()
