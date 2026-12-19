"""Run the Bintu API command-line interface."""

from __future__ import annotations

import sys

from bintu.api.cli import main

if __name__ == "__main__":
    import asyncio

    sys.exit(asyncio.run(main()))
