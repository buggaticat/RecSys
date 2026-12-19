"""Command-line entry point for the RecSys project."""

import argparse
import csv
import json
from importlib.metadata import version
from pathlib import Path

from recsys.data import prepare_splits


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
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return
    try:
        manifest = prepare_splits(args.raw_dir, args.output_dir)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"recsys: {exc}\n")

    print(json.dumps(manifest["splits"], indent=2))
