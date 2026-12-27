"""Command-line entry point. Each command parses its arguments and calls one library function."""

import argparse
import csv
import json
import sys
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from datetime import date
from importlib.metadata import version
from pathlib import Path

from recsys.data.metadata import fetch_metadata
from recsys.data.splits import prepare_splits
from recsys.retrieval.popularity_baseline import benchmark_popularity
from recsys.serving.feed import empty_profile_feed


def main() -> None:
    """Parse command-line options and run the selected command."""
    parser = argparse.ArgumentParser(
        prog="recsys",
        description="Run short-video recommendation experiments on KuaiRand.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('recsys')}")
    commands = parser.add_subparsers(dest="command")
    for add_command in (
        _add_prepare_splits, _add_benchmark_popularity, _add_benchmark_retrieval, _add_benchmark_ranking,
        _add_sweep, _add_retrain, _add_register, _add_models, _add_promote, _add_rollback,
        _add_feed, _add_fetch_metadata, _add_build_demo, _add_demo,
    ):
        add_command(commands)
    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        return
    try:
        result = args.run(args)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"recsys: {exc}\n")
    if result is not None:
        print(json.dumps(result, indent=2))


def _add_prepare_splits(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("prepare-splits", help="Validate and split the KuaiRand-Pure logs.")
    command.add_argument("--raw-dir", type=Path, required=True, help="Directory with the three log CSVs.")
    command.add_argument("--output-dir", type=Path, required=True, help="New directory for the splits.")
    command.set_defaults(run=lambda args: prepare_splits(args.raw_dir, args.output_dir)["splits"])


def _add_benchmark_popularity(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser(
        "benchmark-popularity", help="Score training-only popularity on standard validation.")
    _add_benchmark_paths(command)
    command.add_argument("--k", type=int, default=100, help="Number of candidates (default: 100).")
    command.add_argument("--hide-seen", action="store_true",
                         help="Skip videos shown to the same user before the query.")
    command.set_defaults(run=lambda args: benchmark_popularity(
        args.splits_dir, args.catalog, args.output_dir, args.k, args.hide_seen))


def _add_benchmark_retrieval(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser(
        "benchmark-retrieval", help="Add retrieval channels one at a time and score standard validation.")
    _add_benchmark_paths(command)
    _add_metadata_dir(command)
    command.add_argument("--channels", nargs="+", metavar="NAME",
                         help="Channels in the order to add them, popularity first (default: all).")
    command.add_argument("--seed", type=int, default=0, help="Training and resampling seed (default: 0).")
    command.set_defaults(run=_run_benchmark_retrieval)


def _run_benchmark_retrieval(args: argparse.Namespace) -> dict:
    with _needs_extra("ranking", {"numpy"}):
        from recsys.retrieval.benchmark import CHANNELS, benchmark_retrieval
        from recsys.retrieval.experiment import RetrievalConfig
    report = benchmark_retrieval(
        args.splits_dir, args.catalog, args.metadata_dir, args.output_dir, args.channels or CHANNELS,
        RetrievalConfig(seed=args.seed), say=_say,
    )
    return {key: report[key] for key in ("runs", "each_step", "lost_without", "elapsed_seconds")}


def _add_benchmark_ranking(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser(
        "benchmark-ranking", help="Train the CPU ranking baseline and score standard validation.")
    _add_benchmark_paths(command)
    command.add_argument("--epochs", type=int, default=40, help="Maximum training epochs (default: 40).")
    command.add_argument("--seed", type=int, default=0, help="Training seed (default: 0).")
    command.set_defaults(run=_run_benchmark_ranking)


def _run_benchmark_ranking(args: argparse.Namespace) -> dict:
    with _needs_extra("ranking", {"numpy"}):
        from recsys.ranking.benchmark import RankingConfig, benchmark_ranking
    report = benchmark_ranking(args.splits_dir, args.catalog, args.output_dir,
                               RankingConfig(epochs=args.epochs, seed=args.seed))
    return {key: report[key] for key in ("best_epoch", "validation", "paired_user_bootstrap", "elapsed_seconds")}


def _add_sweep(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("sweep", help="Train many ranking settings side by side and compare them.")
    command.add_argument("--spec", type=Path, required=True, help="Experiment file, such as experiments/ranking.toml.")
    _add_benchmark_paths(command)
    command.add_argument("--parallel", type=int, default=3, help="Variants to train at once (default: 3).")
    _add_store(command)
    command.set_defaults(run=_run_sweep)


def _run_sweep(args: argparse.Namespace) -> dict:
    registry = _open_registry(args)
    from recsys.lifecycle.sweep import run_sweep

    result = run_sweep(args.spec, args.splits_dir, args.catalog, args.output_dir, registry, args.parallel, _say)
    if result["failures"]:
        print(json.dumps(result, indent=2))
        raise ValueError(f"{len(result['failures'])} variants failed. Run the same command again to retry them.")
    return result


def _add_retrain(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("retrain", help="Check the data, train a ranker, and register it as a new version.")
    _add_benchmark_paths(command)
    _add_store(command)
    for name, kind in (("factors", int), ("learning-rate", float), ("epochs", int), ("seed", int)):
        command.add_argument(f"--{name}", type=kind, help="Overrides the default setting.")
    command.add_argument("--promote", action="store_true", help="Make it the champion if every check passes.")
    command.set_defaults(run=_run_retrain)


def _run_retrain(args: argparse.Namespace) -> dict:
    registry = _open_registry(args)
    from recsys.lifecycle.retrain import retrain
    from recsys.ranking.benchmark import RankingConfig

    settings = {name: getattr(args, name) for name in ("factors", "learning_rate", "epochs", "seed")}
    config = RankingConfig(**{name: value for name, value in settings.items() if value is not None})
    return retrain(args.splits_dir, args.catalog, args.output_dir, registry, config, args.promote, _say)


def _add_register(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("register", help="Check a finished ranking run and add it as a model version.")
    command.add_argument("--run-dir", type=Path, required=True, help="Folder written by benchmark-ranking or retrain.")
    _add_split_inputs(command)
    _add_store(command)
    command.set_defaults(run=_run_register)


def _run_register(args: argparse.Namespace) -> dict:
    registry = _open_registry(args)
    from recsys.lifecycle.retrain import register

    return register(args.run_dir, args.splits_dir, args.catalog, registry)


def _add_models(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("models", help="List model versions and which one is the champion.")
    _add_store(command)
    command.set_defaults(run=lambda args: {"versions": _open_registry(args).describe()})


def _add_promote(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("promote", help="Check a version against the champion and replace it if it passes.")
    command.add_argument("--model-version", type=int, required=True, help="Number shown by the models command.")
    _add_split_inputs(command)
    _add_store(command)
    command.set_defaults(run=_run_promote)


def _run_promote(args: argparse.Namespace) -> dict:
    registry = _open_registry(args)
    from recsys.lifecycle.retrain import promote_version

    result = promote_version(args.model_version, args.splits_dir, args.catalog, registry)
    if not result["passed"]:
        print(json.dumps(result, indent=2))
        raise ValueError(f"Version {args.model_version} failed a check, so the champion has not changed.")
    return result


def _add_rollback(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("rollback", help="Make the previous version the champion again.")
    _add_store(command)
    command.set_defaults(run=_run_rollback)


def _run_rollback(args: argparse.Namespace) -> dict:
    replaced, restored = _open_registry(args).rollback()
    return {"rolled_back": replaced, "champion": restored}


def _add_feed(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("feed", help="Return an eligible popularity feed for an empty profile.")
    _add_split_inputs(command)
    _add_popularity_run(command)
    command.add_argument("--limit", type=int, default=10, help="Maximum videos to return (default: 10).")
    command.set_defaults(run=lambda args: empty_profile_feed(
        args.splits_dir, args.catalog, args.popularity_run, args.as_of, args.limit))


def _add_fetch_metadata(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("fetch-metadata", help="Download captions and category names for the Pure videos.")
    _add_catalog(command)
    command.add_argument("--output-dir", type=Path, required=True, help="New directory for the joined text.")
    command.set_defaults(run=lambda args: fetch_metadata(args.catalog, args.output_dir))


def _add_build_demo(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("build-demo", help="Precompute the browser demo's video cards.")
    _add_split_inputs(command)
    _add_popularity_run(command)
    _add_metadata_dir(command)
    command.add_argument("--output", type=Path, required=True, help="New JSON file for the bundle.")
    command.set_defaults(run=_run_build_demo)


def _run_build_demo(args: argparse.Namespace) -> dict:
    from recsys.demo.bundle import build_bundle

    return build_bundle(args.splits_dir, args.catalog, args.popularity_run, args.metadata_dir, args.as_of, args.output)


def _add_demo(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser("demo", help="Serve the browser demo on this computer.")
    command.add_argument("--bundle", type=Path, required=True, help="File written by build-demo.")
    command.add_argument("--database", type=Path, required=True, help="SQLite file for demo sessions.")
    command.add_argument("--port", type=int, default=8000, help="Local port (default: 8000).")
    command.set_defaults(run=_run_demo)


def _run_demo(args: argparse.Namespace) -> None:
    with _needs_extra("demo", {"fastapi", "uvicorn"}):
        import uvicorn

        from recsys.demo.app import create_app
    from recsys.demo.bundle import load_bundle
    from recsys.demo.store import Store

    app = create_app(load_bundle(args.bundle), Store(args.database))
    print(f"RecSys demo: http://127.0.0.1:{args.port}  (Ctrl+C to stop)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


def _add_catalog(command: argparse.ArgumentParser) -> None:
    command.add_argument("--catalog", type=Path, required=True, help="Pure video basic metadata CSV.")


def _add_split_inputs(command: argparse.ArgumentParser) -> None:
    command.add_argument("--splits-dir", type=Path, required=True, help="Prepared split directory.")
    _add_catalog(command)


def _add_store(command: argparse.ArgumentParser) -> None:
    command.add_argument("--store", type=Path, default=Path("runs/registry"),
                         help="Folder for the run table and model versions (default: runs/registry).")


def _open_registry(args: argparse.Namespace):
    with _needs_extra("tracking", {"mlflow"}):
        from recsys.lifecycle.registry import Registry
    return Registry(args.store)


def _say(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _add_benchmark_paths(command: argparse.ArgumentParser) -> None:
    _add_split_inputs(command)
    command.add_argument("--output-dir", type=Path, required=True, help="New directory for results.")


def _add_metadata_dir(command: argparse.ArgumentParser) -> None:
    command.add_argument("--metadata-dir", type=Path, required=True, help="Output directory of fetch-metadata.")


def _add_popularity_run(command: argparse.ArgumentParser) -> None:
    command.add_argument("--popularity-run", type=Path, required=True, help="Existing popularity benchmark directory.")
    command.add_argument("--as-of", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD",
                         help="Availability at the start of the supplied event date, after training.")


@contextmanager
def _needs_extra(extra: str, modules: Collection[str]) -> Iterator[None]:
    """Turn a missing optional package into an install instruction."""
    try:
        yield
    except ModuleNotFoundError as exc:
        if exc.name not in modules:
            raise
        raise ValueError(f"Install the {extra} extra with python -m pip install -e .[{extra}].") from exc
