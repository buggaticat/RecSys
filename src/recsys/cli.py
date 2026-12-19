"""Command-line entry point for the RecSys project."""

import argparse
from importlib.metadata import version


def main() -> None:
    """Print help or report the installed version."""
    parser = argparse.ArgumentParser(
        prog="recsys",
        description="Run short-video recommendation experiments on KuaiRand.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('recsys')}")
    parser.parse_args()
    parser.print_help()
