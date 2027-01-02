"""Phrases, confidence, and definitions for the topic list."""

import unittest
from collections import Counter

from recsys.data.interest_topics import TOPICS, resolve, video_topics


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
