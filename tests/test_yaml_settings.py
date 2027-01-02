"""A settings file with a mistake must stop the run instead of being guessed at."""

import unittest
from dataclasses import asdict
from pathlib import Path

import yaml

from recsys.retrieval.channel_benchmark import ChannelConfigs
from recsys.retrieval.channel_comparison import CandidateConfig
from recsys.retrieval.channels.itemcf import ItemCFConfig
from recsys.retrieval.channels.two_tower import TwoTowerChannelConfig
from recsys.retrieval.popularity_benchmark import PopularityConfig
from recsys.yaml_settings import load_config
from tests.helpers import temporary_folder, tower_config

CONFIGS = Path(__file__).parents[1] / "configs"


class ConfigTest(unittest.TestCase):
    def load(self, text: str, kind: type = PopularityConfig):
        path = temporary_folder(self) / "settings.yaml"
        path.write_text(text, encoding="utf-8")
        return load_config(path, kind)

    def test_reads_the_shipped_file_and_an_empty_window(self) -> None:
        self.assertEqual(load_config(CONFIGS / "popularity.yaml", PopularityConfig), PopularityConfig(2, 100, True, 24))
        empty = self.load("window_days: null\npool_size: 5\nhide_seen: false\nskipped_return_hours: null")
        self.assertEqual((empty.window_days, empty.skipped_return_hours), (None, None))

    def test_rejects_mistakes(self) -> None:
        for text, message in (
            ("window_day: 2\npool_size: 5\nhide_seen: true\nskipped_return_hours: 24", "unknown settings: window_day"),
            ("window_days: 2\npool_size: 5\nskipped_return_hours: 24", "missing settings: hide_seen"),
            ("window_days: 3e-3\npool_size: 5\nhide_seen: true\nskipped_return_hours: 24",
             "window_days cannot be '3e-3'"),
            ("window_days: 2\npool_size: true\nhide_seen: true\nskipped_return_hours: 24", "pool_size cannot be True"),
            ("window_days: 0\npool_size: 5\nhide_seen: true\nskipped_return_hours: 24", "window_days must be positive"),
            ("window_days: 2\npool_size: 5\nhide_seen: true\nskipped_return_hours: -1", "cannot be negative"),
            ("- 2", "must list settings"),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, message):
                self.load(text)

    def test_reads_a_section_and_a_list_of_values_to_try(self) -> None:
        shipped = load_config(CONFIGS / "retrieval.yaml", ChannelConfigs)
        self.assertEqual(shipped, ChannelConfigs(
            CandidateConfig(150, 24), ItemCFConfig(0.5, [0.4, 0.5, 0.6], 50, 20), shipped.two_tower))
        self.assertEqual((shipped.two_tower.blocks, shipped.two_tower.video_layers), (4, [256, 128]))
        # Both benchmarks must hide seen videos by the same rule.
        self.assertEqual(shipped.candidates.skipped_return_hours,
                         load_config(CONFIGS / "popularity.yaml", PopularityConfig).skipped_return_hours)
        itemcf = "itemcf: {watched_power: 0.5, target_powers: [0.6], recent_views: 50, half_life: 20}"
        tower = tower_config(TwoTowerChannelConfig, random_videos=3, max_epochs=8, index="Flat", index_search="")
        good = f"candidates: {{per_channel: 150, skipped_return_hours: 24}}\n{itemcf}\n" + yaml.safe_dump(
            {"two_tower": asdict(tower)}, sort_keys=False)
        self.assertEqual(self.load(good, ChannelConfigs).itemcf.target_powers, [0.6])
        for old, new, message in (
            ("per_channel: 150", "per_channel: 0", "per_channel must be positive"),
            ("hours: 24", "hours: -1", "skipped_return_hours cannot be negative"),
            ("[0.6]", "0.6", "itemcf: target_powers cannot be 0.6"),
            ("[0.6]", "[]", r"itemcf: target_powers cannot be \[\]"),
            ("[0.6]", "[0.6, high]", "itemcf: target_powers cannot be"),
            ("[0.6]", "[-1]", "powers cannot be negative"),
            ("half_life: 20", "half_life: 0", "half_life must be positive"),
            ("  rate: 0.01", "  rate: 0", "sizes, rates and temperature must be positive"),
            ("heads: 2", "heads: 3", "heads must divide width"),
            ("dropout: 0.0", "dropout: 1.0", "dropout must be in"),
            ("device: cpu", "device: gpu", "device must be auto, cpu or cuda"),
            ("max_epochs: 8", "max_epochs: 0", "max_epochs must be positive"),
            ("  rate: 0.01", "  rate: 3e-3", "two_tower: rate cannot be '3e-3'"),
            ("half_life: 20", "halflife: 20", "itemcf has unknown settings: halflife"),
            (itemcf, "itemcf: 3", "itemcf must list settings"),
        ):
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, message):
                self.load(good.replace(old, new), ChannelConfigs)


if __name__ == "__main__":
    unittest.main()
