"""Command-line entry point for the RecSys project."""

import argparse
import csv
import json
from importlib.metadata import version
from pathlib import Path

from recsys.data import prepare_splits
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
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return
    try:
        if args.command == "prepare-splits":
            result = prepare_splits(args.raw_dir, args.output_dir)["splits"]
        elif args.command == "benchmark-popularity":
            result = benchmark_popularity(args.splits_dir, args.catalog, args.output_dir, args.k)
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
