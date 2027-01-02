"""Counts must match a slow hand count, and must not reveal the answers inside a list."""

import unittest

import numpy as np

from recsys.ranking.light_gbm_inputs import (
    DAY_MS,
    NAMES,
    HistoryInputs,
    InputSettings,
    VideoFacts,
    day_starts,
    one_snapshot,
)
from tests.helpers import make_log

SETTINGS = InputSettings(recent_days=2, smoothing=20, memory="200MB")
START = 1_649_520_000_000  # 2022-04-10 00:00 in China.


def random_log(rows: int = 400):
    rng = np.random.default_rng(3)
    showings = []
    for _ in range(rows):
        day, clock = int(rng.integers(5)), int(rng.integers(0, 24)) * 3_600_000  # Whole hours, so that some tie.
        # Like the real logs, some showings late in the evening are dated the next day.
        dated = day + (clock >= 22 * 3_600_000 and bool(rng.integers(2)))
        showings.append((int(rng.integers(6)), int(rng.integers(8)), 20220410 + dated, START + day * DAY_MS + clock,
                         int(rng.integers(2)), 0, int(rng.integers(20_000)), 10_000, int(rng.integers(3))))
    return make_log(showings, dict.fromkeys(range(8), 20220409))


FACTS = VideoFacts(creator=np.array([1, 1, 2, 2, 3, 3, 0, 0]), category=np.array([1, 2, 1, 2, 0, 0, 1, 2]),
                   upload_type=np.ones(8), length=np.array([1, 1, 2, 2, 3, 3, 4, 4]), upload_day=np.full(8, 19091.0))


def column(table: np.ndarray, name: str) -> np.ndarray:
    return table[:, NAMES.index(name)]


class HistoryInputsTest(unittest.TestCase):
    def test_counts_match_a_slow_hand_count(self) -> None:
        log = random_log()
        rows = log.day >= 20220412
        snapshot = day_starts(log, rows)
        built = HistoryInputs(log, FACTS, 0.3, SETTINGS).build(rows, snapshot)
        codes = {"video": log.item, "creator": FACTS.creator[log.item], "category": FACTS.category[log.item],
                 "length": FACTS.length[log.item], "tab": log.tab}
        for line, (row, as_of) in enumerate(zip(np.flatnonzero(rows), snapshot)):
            past = log.time_ms < as_of
            mine = past & (log.user == log.user[row])
            groups = {key: past & (codes[key] == codes[key][row]) for key in ("video", "creator")}
            groups |= {"person": mine} | {f"person_{kind}": mine & (codes[kind] == codes[kind][row])
                                          for kind in ("creator", "category", "length", "tab")}
            for unknown in ("creator", "person_creator", "person_category"):
                if codes[unknown.removeprefix("person_")][row] == 0:
                    groups[unknown] = np.zeros(len(past), dtype=bool)
            for name, group in groups.items():
                ends = {"": group}
                if name in ("video", "creator", "person"):
                    ends["_recent"] = group & (log.time_ms >= as_of - 2 * DAY_MS)
                for end, counted in ends.items():
                    shown, long_views = counted.sum(), log.long_view[counted].sum()
                    with self.subTest(row=row, name=name + end):
                        self.assertEqual(column(built, f"{name}_shown{end}")[line], shown)
                        self.assertAlmostEqual(column(built, f"{name}_rate{end}")[line],
                                               (long_views + 20 * 0.3) / (shown + 20), places=6)
            if mine.any():
                self.assertAlmostEqual(column(built, "person_share_watched")[line],
                                       np.minimum(log.watched[mine], 1).mean(), places=5)
                self.assertAlmostEqual(column(built, "hours_since_last")[line],
                                       (log.time_ms[row] - log.time_ms[mine].max()) / 3_600_000, places=4)
            else:
                self.assertTrue(np.isnan(column(built, "person_share_watched")[line]))

    def test_changing_the_answers_in_a_list_does_not_change_its_inputs(self) -> None:
        log = random_log()
        for rows, snapshot in ((log.day == 20220413, day_starts), (log.day >= 20220412, one_snapshot)):
            before = HistoryInputs(log, FACTS, 0.3, SETTINGS).build(rows, snapshot(log, rows))
            log.long_view[rows] = ~log.long_view[rows]
            log.watched[rows] = 0
            after = HistoryInputs(log, FACTS, 0.3, SETTINGS).build(rows, snapshot(log, rows))
            np.testing.assert_array_equal(before, after)

    def test_a_snapshot_after_the_showing_is_refused(self) -> None:
        log = random_log()
        rows = log.day == 20220412
        with self.assertRaisesRegex(ValueError, "no later than"):
            HistoryInputs(log, FACTS, 0.3, SETTINGS).build(rows, log.time_ms[rows] + 1)
