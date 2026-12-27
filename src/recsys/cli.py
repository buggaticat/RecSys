"""Command-line entry point for the RecSys project."""

import argparse
import csv
import json
import sys
from datetime import date
from importlib.metadata import version
from pathlib import Path

from recsys.data import prepare_splits
from recsys.feed import empty_profile_feed
from recsys.metadata import fetch_metadata
from recsys.popularity import benchmark_popularity


def main() -> None:
    """Parse command-line options and run the selected command."""
    parser = argparse.ArgumentParser(
        prog="recsys",
        description="Run short-video recommendation experiments on KuaiRand.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('recsys')}")
    commands = parser.add_subparsers(dest="command")
    split = commands.add_parser("prepare-splits", help="Validate and split the KuaiRand-Pure logs.")
    split.add_argument("--raw-dir", type=Path, required=True, help="Directory with the three log CSVs.")
    split.add_argument("--output-dir", type=Path, required=True, help="New directory for the splits.")
    popularity = commands.add_parser(
        "benchmark-popularity", help="Score training-only popularity on standard validation."
    )
    popularity.add_argument("--splits-dir", type=Path, required=True, help="Prepared split directory.")
    popularity.add_argument("--catalog", type=Path, required=True, help="Pure video basic metadata CSV.")
    popularity.add_argument("--output-dir", type=Path, required=True, help="New directory for results.")
    popularity.add_argument("--k", type=int, default=100, help="Number of candidates (default: 100).")
    ranking = commands.add_parser(
        "benchmark-ranking", help="Train the CPU ranking baseline and score standard validation."
    )
    ranking.add_argument("--splits-dir", type=Path, required=True, help="Prepared split directory.")
    ranking.add_argument("--catalog", type=Path, required=True, help="Pure video basic metadata CSV.")
    ranking.add_argument("--output-dir", type=Path, required=True, help="New directory for results.")
    ranking.add_argument("--epochs", type=int, default=40, help="Maximum training epochs (default: 40).")
    ranking.add_argument("--seed", type=int, default=0, help="Training seed (default: 0).")
    retrieval = commands.add_parser(
        "benchmark-retrieval", help="Add retrieval channels one at a time and score standard validation."
    )
    retrieval.add_argument("--splits-dir", type=Path, required=True, help="Prepared split directory.")
    retrieval.add_argument("--catalog", type=Path, required=True, help="Pure video basic metadata CSV.")
    retrieval.add_argument("--metadata-dir", type=Path, required=True, help="Output directory of fetch-metadata.")
    retrieval.add_argument("--output-dir", type=Path, required=True, help="New directory for results.")
    retrieval.add_argument("--channels", nargs="+", metavar="NAME",
                           help="Channels in the order to add them, popularity first (default: all).")
    retrieval.add_argument("--seed", type=int, default=0, help="Training and resampling seed (default: 0).")
    feed = commands.add_parser("feed", help="Return an eligible popularity feed for an empty profile.")
    feed.add_argument("--splits-dir", type=Path, required=True, help="Prepared split directory.")
    feed.add_argument("--catalog", type=Path, required=True, help="Pure video basic metadata CSV.")
    feed.add_argument("--popularity-run", type=Path, required=True, help="Existing popularity benchmark directory.")
    feed.add_argument("--as-of", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD",
                      help="Availability at the start of the supplied event date, after training.")
    feed.add_argument("--limit", type=int, default=10, help="Maximum videos to return (default: 10).")
    metadata = commands.add_parser("fetch-metadata", help="Download captions and category names for the Pure videos.")
    metadata.add_argument("--catalog", type=Path, required=True, help="Pure video basic metadata CSV.")
    metadata.add_argument("--output-dir", type=Path, required=True, help="New directory for the joined text.")
    bundle = commands.add_parser("build-demo", help="Precompute the browser demo's video cards.")
    bundle.add_argument("--splits-dir", type=Path, required=True, help="Prepared split directory.")
    bundle.add_argument("--catalog", type=Path, required=True, help="Pure video basic metadata CSV.")
    bundle.add_argument("--popularity-run", type=Path, required=True, help="Existing popularity benchmark directory.")
    bundle.add_argument("--metadata-dir", type=Path, required=True, help="Output directory of fetch-metadata.")
    bundle.add_argument("--as-of", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD",
                        help="Availability at the start of the supplied event date, after training.")
    bundle.add_argument("--output", type=Path, required=True, help="New JSON file for the bundle.")
    demo = commands.add_parser("demo", help="Serve the browser demo on this computer.")
    demo.add_argument("--bundle", type=Path, required=True, help="File written by build-demo.")
    demo.add_argument("--database", type=Path, required=True, help="SQLite file for demo sessions.")
    demo.add_argument("--port", type=int, default=8000, help="Local port (default: 8000).")
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return
    try:
        if args.command == "prepare-splits":
            result = prepare_splits(args.raw_dir, args.output_dir)["splits"]
        elif args.command == "benchmark-popularity":
            result = benchmark_popularity(args.splits_dir, args.catalog, args.output_dir, args.k)
        elif args.command == "benchmark-retrieval":
            result = _benchmark_retrieval(args)
        elif args.command == "feed":
            result = empty_profile_feed(args.splits_dir, args.catalog, args.popularity_run, args.as_of, args.limit)
        elif args.command == "fetch-metadata":
            result = fetch_metadata(args.catalog, args.output_dir)
        elif args.command == "build-demo":
            from recsys.demo.bundle import build_bundle

            result = build_bundle(args.splits_dir, args.catalog, args.popularity_run,
                                  args.metadata_dir, args.as_of, args.output)
        elif args.command == "demo":
            _serve_demo(args.bundle, args.database, args.port)
            return
        else:
            try:
                from recsys.ranking import RankingConfig, benchmark_ranking
            except ModuleNotFoundError as exc:
                if exc.name != "numpy":
                    raise
                raise ValueError("Install the ranking extra with python -m pip install -e .[ranking].") from exc
            report = benchmark_ranking(
                args.splits_dir, args.catalog, args.output_dir,
                RankingConfig(epochs=args.epochs, seed=args.seed),
            )
            result = {
                "best_epoch": report["best_epoch"], "validation": report["validation"],
                "paired_user_bootstrap": report["paired_user_bootstrap"],
                "elapsed_seconds": report["elapsed_seconds"],
            }
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"recsys: {exc}\n")

    print(json.dumps(result, indent=2))


def _benchmark_retrieval(args: argparse.Namespace) -> dict:
    try:
        from recsys.retrieval.benchmark import CHANNELS, RetrievalConfig, benchmark_retrieval
    except ModuleNotFoundError as exc:
        if exc.name != "numpy":
            raise
        raise ValueError("Install the ranking extra with python -m pip install -e .[ranking].") from exc
    report = benchmark_retrieval(
        args.splits_dir, args.catalog, args.metadata_dir, args.output_dir, args.channels or CHANNELS,
        RetrievalConfig(seed=args.seed), say=lambda message: print(message, file=sys.stderr, flush=True),
    )
    return {key: report[key] for key in ("runs", "each_step", "lost_without", "elapsed_seconds")}


def _serve_demo(bundle_path: Path, database: Path, port: int) -> None:
    try:
        import uvicorn

        from recsys.demo.app import create_app
    except ModuleNotFoundError as exc:
        if exc.name not in {"fastapi", "uvicorn"}:
            raise
        raise ValueError("Install the demo extra with python -m pip install -e .[demo].") from exc
    from recsys.demo.bundle import load_bundle
    from recsys.demo.store import Store

    app = create_app(load_bundle(bundle_path), Store(database))
    print(f"RecSys demo: http://127.0.0.1:{port}  (Ctrl+C to stop)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
