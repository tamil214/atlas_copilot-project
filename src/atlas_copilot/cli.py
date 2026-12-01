"""Command-line interface for Atlas Copilot."""

import argparse

from atlas_copilot import __version__


def main() -> None:
    """Entry point for the ``atlas`` command."""
    parser = argparse.ArgumentParser(
        prog="atlas",
        description="Atlas Copilot - enterprise support-and-knowledge copilot.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"atlas-copilot {__version__}",
    )
    parser.parse_args()
