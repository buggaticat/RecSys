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

from recsys.data.captions_and_categories import fetch_metadata
from recsys.data.splits import prepare_splits
from recsys.retrieval.popularity_benchmark import PopularityConfig, benchmark_popularity
from recsys.serving.popularity_feed import empty_profile_feed
from recsys.yaml_settings import load_config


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
        _add_benchmark_lightgbm, _add_score_candidates, _add_benchmark_re_ranking, _add_feed, _add_fetch_metadata,
        _add_build_demo, _add_demo,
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
        "benchmark-popularity", help="Score recent popularity on standard validation.")
    _add_benchmark_paths(command)
    command.add_argument("--config", type=Path, required=True, help="Settings file, such as configs/popularity.yaml.")
    command.set_defaults(run=lambda args: benchmark_popularity(
        args.splits_dir, args.catalog, args.output_dir, load_config(args.config, PopularityConfig)))


def _add_benchmark_retrieval(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser(
        "benchmark-retrieval", help="Add retrieval channels one at a time and score standard validation.")
    _add_benchmark_paths(command)
    _add_metadata_dir(command)
    command.add_argument("--config", type=Path, required=True, help="Settings file, such as configs/retrieval.yaml.")
    command.add_argument("--channels", nargs="+", metavar="NAME",
                         help="Channels in the order to add them, popularity first (default: all).")
    command.add_argument("--seed", type=int, default=0, help="Training and resampling seed (default: 0).")
    command.set_defaults(run=_run_benchmark_retrieval)


def _run_benchmark_retrieval(args: argparse.Namespace) -> dict:
    with _needs_extra("ranking", {"numpy", "scipy", "torch", "faiss"}):
        from recsys.retrieval.channel_benchmark import CHANNELS, ChannelConfigs, benchmark_retrieval
        from recsys.retrieval.channel_comparison import RetrievalConfig
    report = benchmark_retrieval(
        args.splits_dir, args.catalog, args.metadata_dir, args.output_dir,
        load_config(args.config, ChannelConfigs), args.channels or CHANNELS, RetrievalConfig(seed=args.seed),
        say=lambda message: print(message, file=sys.stderr, flush=True),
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
        from recsys.ranking.factorization_machine_benchmark import RankingConfig, benchmark_ranking
    report = benchmark_ranking(args.splits_dir, args.catalog, args.output_dir,
                               RankingConfig(epochs=args.epochs, seed=args.seed))
    by_tab = report["by_user_tab"]
    return {
        "best_epoch": report["best_epoch"],
        "by_user_tab": {key: by_tab[key] for key in ("validation", "paired_user_bootstrap")},
        **{key: report[key] for key in ("validation", "paired_user_bootstrap", "elapsed_seconds")},
    }


def _add_benchmark_lightgbm(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser(
        "benchmark-lightgbm", help="Tune LightGBM rankers on watch history and score standard validation.")
    _add_benchmark_paths(command)
    _add_metadata_dir(command)
    command.add_argument("--baseline-run", type=Path, required=True, help="Output directory of benchmark-ranking.")
    command.add_argument("--config", type=Path, required=True, help="Settings file, such as configs/light_gbm.yaml.")
    command.set_defaults(run=_run_benchmark_lightgbm)


def _run_benchmark_lightgbm(args: argparse.Namespace) -> dict:
    with _needs_extra("ranking", {"numpy", "lightgbm", "duckdb"}):
        from recsys.ranking.light_gbm_benchmark import benchmark_light_gbm
        from recsys.ranking.light_gbm import LightGBMConfig
    report = benchmark_light_gbm(
        args.splits_dir, args.catalog, args.metadata_dir, args.baseline_run, args.output_dir,
        load_config(args.config, LightGBMConfig), say=lambda message: print(message, file=sys.stderr, flush=True),
    )
    return {"chosen": report["chosen"], "elapsed_seconds": report["elapsed_seconds"],
            **{view: {key: result[key] for key in ("mean_over_seeds", "baselines")}
               for view, result in report["validation"].items()}}


def _add_score_candidates(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser(
        "score-candidates", help="Score a saved retrieval pool with the two-tower and keep the best videos.")
    _add_benchmark_paths(command)
    _add_metadata_dir(command)
    command.add_argument("--retrieval-run", type=Path, required=True, help="Existing retrieval benchmark directory.")
    command.add_argument("--keep", type=int, default=30, help="Videos to keep per request (default: 30).")
    command.set_defaults(run=_run_score_candidates)


def _run_score_candidates(args: argparse.Namespace) -> dict:
    with _needs_extra("ranking", {"numpy", "scipy", "torch", "faiss"}):
        from recsys.re_ranking.stand_in_ranker import score_candidates
    report = score_candidates(
        args.splits_dir, args.catalog, args.metadata_dir, args.retrieval_run, args.output_dir, args.keep,
        say=lambda message: print(message, file=sys.stderr, flush=True),
    )
    return {key: report[key] for key in ("requests", "pool_recall", "kept_recall", "elapsed_seconds")}


def _add_benchmark_re_ranking(commands: argparse._SubParsersAction) -> None:
    command = commands.add_parser(
        "benchmark-re-ranking", help="Compare MMR, DPP, and SSD on the same scored candidates.")
    _add_benchmark_paths(command)
    _add_metadata_dir(command)
    command.add_argument("--candidates-run", type=Path, required=True, help="Output directory of score-candidates.")
    command.add_argument("--config", type=Path, required=True, help="Settings file, such as configs/re_ranking.yaml.")
    command.add_argument("--seed", type=int, default=0, help="Resampling seed (default: 0).")
    command.set_defaults(run=_run_benchmark_re_ranking)


def _run_benchmark_re_ranking(args: argparse.Namespace) -> dict:
    with _needs_extra("ranking", {"numpy", "scipy", "torch", "faiss"}):
        from recsys.re_ranking.re_ranking_benchmark import ReRankingConfig, benchmark_re_ranking
    report = benchmark_re_ranking(
        args.splits_dir, args.catalog, args.metadata_dir, args.candidates_run, args.output_dir,
        load_config(args.config, ReRankingConfig), args.seed,
        say=lambda message: print(message, file=sys.stderr, flush=True),
    )
    return {key: report[key] for key in ("at_equal_variety", "milliseconds_per_request", "elapsed_seconds")}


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
    from recsys.demo.video_cards import build_bundle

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
    from recsys.demo.video_cards import load_bundle
    from recsys.demo.session_store import Store

    app = create_app(load_bundle(args.bundle), Store(args.database))
    print(f"RecSys demo: http://127.0.0.1:{args.port}  (Ctrl+C to stop)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


def _add_catalog(command: argparse.ArgumentParser) -> None:
    command.add_argument("--catalog", type=Path, required=True, help="Pure video basic metadata CSV.")


def _add_split_inputs(command: argparse.ArgumentParser) -> None:
    command.add_argument("--splits-dir", type=Path, required=True, help="Prepared split directory.")
    _add_catalog(command)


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
