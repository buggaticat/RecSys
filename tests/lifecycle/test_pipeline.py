"""Run the model lifecycle from raw logs to rollback on made-up data."""

import json
import shutil
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from recsys.lifecycle.gate import GateLimits, check_candidate
from recsys.lifecycle.registry import CHAMPION, Registry
from recsys.lifecycle.retrain import promote_version, register, retrain
from recsys.lifecycle.sweep import read_variants, run_sweep
from recsys.ranking.benchmark import RankingConfig, load_ranking_data
from tests.helpers import temporary_folder
from tests.lifecycle.fixtures import make_release

GOOD = RankingConfig(factors=4, learning_rate=0.05, epochs=12, batch_size=256)
BARELY_TRAINED = replace(GOOD, learning_rate=1e-6, epochs=1)


class LifecycleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = temporary_folder(cls)
        cls.splits, cls.catalog = make_release(cls.shared)
        for name in ("standard_test", "randomized_test"):
            (cls.splits / f"{name}.csv").write_text("sealed\n", encoding="utf-8")
        Registry(cls.shared / "empty-registry")  # Creating the database takes seconds, so tests copy this one.

    def setUp(self):
        self.root = temporary_folder(self)
        shutil.copytree(self.shared / "empty-registry", self.root / "registry")
        self.registry = Registry(self.root / "registry")

    def retrain(self, name: str, config: RankingConfig, promote: bool = False) -> dict:
        return retrain(self.splits, self.catalog, self.root / name, self.registry, config, promote)

    def test_versions_gate_promotion_and_rollback(self):
        with self.assertRaisesRegex(ValueError, "no previous version"):
            self.registry.rollback()
        first = self.retrain("first", GOOD, promote=True)
        self.assertEqual((first["version"], first["passed"], first["champion"]), (1, True, 1))

        # The same data, settings, and code do not make another version.
        self.assertEqual(self.retrain("again", GOOD), {"status": "unchanged", "version": 1, "champion": 1})
        self.assertFalse((self.root / "again").exists())

        # A worse model is kept as a version but cannot become champion.
        worse = self.retrain("worse", BARELY_TRAINED, promote=True)
        self.assertEqual((worse["version"], worse["passed"], worse["champion"]), (2, False, 1))
        self.assertFalse(worse["checks"]["better_overall"]["passed"])
        self.assertFalse(promote_version(2, self.splits, self.catalog, self.registry)["passed"])
        self.assertEqual(self.registry.label(CHAMPION), 1)

        self.registry.promote(2)  # Skip the checks to give rollback something to undo.
        self.assertEqual(self.registry.rollback(), (2, 1))
        self.assertEqual([(row["version"], row["label"]) for row in self.registry.describe()],
                         [(2, None), (1, CHAMPION)])
        with self.assertRaisesRegex(ValueError, "no previous version"):
            self.registry.rollback()

        # Registered copies outlive the run folder, and registering one again adds nothing.
        self.assertEqual(register(self.registry.folder(1), self.splits, self.catalog, self.registry)["version"], 1)
        shutil.rmtree(self.root / "first")
        self.assertTrue((self.registry.folder(1) / "factorization_machine.npz").is_file())
        with self.assertRaisesRegex(ValueError, "no version 9"):
            self.registry.folder(9)

    def test_gate_checks_groups_speed_and_files(self):
        self.retrain("run", GOOD)
        run = self.root / "run"
        result = check_candidate(run, self.splits, self.catalog, limits=GateLimits(slice_users=5))
        self.assertTrue(result["passed"])
        self.assertIn("user_history=seen_in_train", result["checks"]["no_group_clearly_worse"]["groups"])
        slow = check_candidate(run, self.splits, self.catalog, limits=GateLimits(request_ms=0))
        self.assertFalse(slow["checks"]["fast_enough"]["passed"])
        self.assertFalse(slow["passed"])

        self.retrain("worse", BARELY_TRAINED)
        result = check_candidate(self.root / "worse", self.splits, self.catalog, run, GateLimits(slice_users=5))
        self.assertIn("tab=1", result["checks"]["no_group_clearly_worse"]["worse"])

        with (run / "factorization_machine.npz").open("ab") as stream:
            stream.write(b"x")
        with self.assertRaisesRegex(ValueError, "has changed since"):
            check_candidate(run, self.splits, self.catalog)

    def test_sweep_uses_training_days_only_and_resumes(self):
        spec = self.root / "small.toml"
        spec.write_text('tuning_days = 3\n[fixed]\nepochs = 3\nbatch_size = 256\nfactors = 4\n'
                        '[grid]\nlearning_rate = [0.05, 0.000001]\nseed = [0, 1]\n', encoding="utf-8")
        messages: list[str] = []
        arguments = (spec, self.splits, self.catalog, self.root / "sweep", self.registry, 2, messages.append)
        result = run_sweep(*arguments)
        self.assertEqual(result["failures"], {})
        self.assertEqual([row["settings"]["learning_rate"] for row in result["ranking"]], [0.05, 0.000001])
        self.assertEqual(result["ranking"][0]["seeds"], [0, 1])
        self.assertEqual(run_sweep(*arguments), result)
        self.assertIn("4 already finished", messages[-1])

        run = self.root / "sweep" / "learning_rate-0.05_seed-0"
        self.assertNotIn("standard_validation", json.loads((run / "metrics.json").read_text())["inputs"])
        with self.assertRaisesRegex(ValueError, "Retrain it on all of training"):
            register(run, self.splits, self.catalog, self.registry)
        spec.write_text(spec.read_text().replace("epochs = 3", "epochs = 4"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "different config"):
            run_sweep(*arguments)

    def test_tuning_days_come_after_the_rows_trained_on(self):
        data = load_ranking_data(self.splits, self.catalog, tuning_days=3)
        self.assertEqual(np.unique(data.evaluation["event_day"]).tolist(), [20220419, 20220420, 20220421])
        self.assertEqual(data.train["event_day"].max(), 20220418)
        self.assertEqual(len(data.evaluation_ids), len(data.evaluation))

    def test_damaged_splits_stop_retraining(self):
        damaged = self.root / "splits"
        shutil.copytree(self.splits, damaged)
        train = damaged / "standard_train.csv"
        train.write_text("".join(train.read_text(encoding="utf-8").splitlines(keepends=True)[:-1]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "manifest records"):
            retrain(damaged, self.catalog, self.root / "run", self.registry, GOOD)
        self.assertFalse((self.root / "run").exists())


class ExperimentFileTest(unittest.TestCase):
    def test_shipped_file_and_mistakes(self):
        shipped = Path(__file__).parents[2] / "experiments" / "ranking.toml"
        days, variants = read_variants(shipped)
        self.assertEqual((days, len(variants)), (3, 12))
        spec = temporary_folder(self) / "bad.toml"
        for text, message in (("[grid]\nfactor = [1]", "unknown settings"), ("[grid]\nfactors = 8", "list of values"),
                              ("tuning_days = 0\n[grid]\nseed = [0]", "not on validation")):
            spec.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, message):
                read_variants(spec)


if __name__ == "__main__":
    unittest.main()
