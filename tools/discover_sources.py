"""Print the public source inventory without contacting providers."""

import argparse
import json
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.source_registry import discover


def add_arguments(parser):
    parser.add_argument("--mcp-config", type=Path, help="explicit JSON configuration to inspect")


def show(args):
    print(json.dumps(discover(args.mcp_config), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    args = parser.parse_args()
    try:
        show(args)
    except (OSError, ValueError):
        parser.exit(2, "discover_sources: could not read the supplied MCP configuration\n")


if __name__ == "__main__":
    main()
