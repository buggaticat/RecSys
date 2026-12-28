"""A settings file with a mistake must stop the run instead of being guessed at."""

import unittest
from pathlib import Path

from recsys.config import load_config
from recsys.retrieval.popularity_baseline import PopularityConfig
from tests.helpers import temporary_folder

SHIPPED = Path(__file__).parents[1] / "configs" / "popularity.yaml"


class ConfigTest(unittest.TestCase):
    def load(self, text: str) -> PopularityConfig:
        path = temporary_folder(self) / "popularity.yaml"
        path.write_text(text, encoding="utf-8")
        return load_config(path, PopularityConfig)

    def test_reads_the_shipped_file_and_an_empty_window(self) -> None:
        self.assertEqual(load_config(SHIPPED, PopularityConfig), PopularityConfig(2, 100, True))
        self.assertIsNone(self.load("window_days: null\npool_size: 5\nhide_seen: false").window_days)

    def test_rejects_mistakes(self) -> None:
        for text, message in (
            ("window_day: 2\npool_size: 5\nhide_seen: true", "unknown settings: window_day"),
            ("window_days: 2\npool_size: 5", "missing settings: hide_seen"),
            ("window_days: 3e-3\npool_size: 5\nhide_seen: true", "window_days cannot be '3e-3'"),
            ("window_days: 2\npool_size: true\nhide_seen: true", "pool_size cannot be True"),
            ("window_days: 0\npool_size: 5\nhide_seen: true", "window_days must be positive"),
            ("- 2", "must list settings"),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, message):
                self.load(text)


if __name__ == "__main__":
    unittest.main()
