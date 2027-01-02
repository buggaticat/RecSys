"""Hand-worked cases for the demo's feed mix, API, and bundle."""

import json
import tempfile
import unittest
from collections import Counter
from importlib.util import find_spec
from pathlib import Path

from recsys.data.interest_topics import TOPIC_VERSION
from recsys.demo.feed_page import recommend
from recsys.demo.session_store import Store
from recsys.demo.video_cards import Bundle, Video, load_bundle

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
