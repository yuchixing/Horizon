"""Write data/heat.json and data/github-board.json."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from .collect import publish


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish Horizon dashboard files for mymybot")
    parser.add_argument("-d", "--data-dir", default="data", metavar="PATH")
    args = parser.parse_args()
    statuses = asyncio.run(publish(Path(args.data_dir)))
    rendered = ", ".join(f"{name}={status}" for name, status in statuses.items())
    print(f"dashboard updated ({rendered})")


if __name__ == "__main__":
    main()
