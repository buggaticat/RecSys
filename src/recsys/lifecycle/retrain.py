"""Train, register, check, and optionally promote a ranker in one repeatable step."""

from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from recsys.artifacts import require_new, source_fingerprints
from recsys.data.splits import check_splits
from recsys.lifecycle.gate import check_candidate
from recsys.lifecycle.registry import CHAMPION, Registry, training_key
from recsys.ranking.benchmark import RankingConfig, load_ranking_data, train_ranker


def retrain(splits_dir: Path, catalog_path: Path, output_dir: Path, registry: Registry,
            config: RankingConfig = RankingConfig(), promote: bool = False,
            say: Callable[[str], None] = lambda message: None) -> dict:
    """Train a new version unless the data, settings, and code already have one."""
    require_new(output_dir)
    say("Checking the prepared data")
    check_splits(splits_dir)
    data = load_ranking_data(splits_dir, catalog_path)
    key = training_key({"inputs": data.inputs.record, "config": asdict(config),
                        "implementation_sha256": source_fingerprints("data", "evaluation", "models", "ranking")})
    if (existing := registry.find(key)) is not None:
        return {"status": "unchanged", "version": existing, "champion": registry.label(CHAMPION)}
    say(f"Training on {len(data.train):,} rows")
    train_ranker(data, output_dir, config)
    say("Checking the new model")
    return {"status": "trained", **register(output_dir, splits_dir, catalog_path, registry, promote)}


def register(run_dir: Path, splits_dir: Path, catalog_path: Path, registry: Registry, promote: bool = False) -> dict:
    """Check a finished run against the champion and add it as a version, whether or not it passes."""
    champion = registry.label(CHAMPION)
    gate = _check(run_dir, splits_dir, catalog_path, registry, champion)
    version = registry.register(run_dir)
    return _finish(version, champion, gate, registry, promote)


def promote_version(version: int, splits_dir: Path, catalog_path: Path, registry: Registry) -> dict:
    """Check a version against today's champion and promote it only if it passes."""
    champion = registry.label(CHAMPION)
    if version == champion:
        raise ValueError(f"Version {version} is already the champion.")
    gate = _check(registry.folder(version), splits_dir, catalog_path, registry, champion)
    return _finish(version, champion, gate, registry, promote=True)


def _check(run_dir: Path, splits_dir: Path, catalog_path: Path, registry: Registry, champion: int | None) -> dict:
    champion_dir = registry.folder(champion) if champion is not None else None
    return check_candidate(run_dir, splits_dir, catalog_path, champion_dir)


def _finish(version: int, champion: int | None, gate: dict, registry: Registry, promote: bool) -> dict:
    if version != champion:
        compared_with = f"version {champion}" if champion is not None else "smoothed popularity"
        registry.record_gate(version, gate["passed"], compared_with)
        if promote and gate["passed"]:
            registry.promote(version)
    return {"version": version, "passed": gate["passed"], "champion": registry.label(CHAMPION),
            "checks": gate["checks"]}
