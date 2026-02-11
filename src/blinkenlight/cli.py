"""CLI entry point for blinkenlight."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="blinkenlight",
        description="Drive a Blink(1) mk3 LED with real-time GPU/CPU load.",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("run", help="Start the monitoring loop (default)")
    sub.add_parser("install", help="Install and load the macOS launch agent")
    sub.add_parser("uninstall", help="Unload and remove the macOS launch agent")
    sub.add_parser("status", help="Show whether the launch agent is loaded")

    args = parser.parse_args(argv)
    command = args.command or "run"

    if command == "run":
        from blinkenlight.monitor import run

        run()

    elif command == "install":
        from blinkenlight.launchd import install

        install()

    elif command == "uninstall":
        from blinkenlight.launchd import uninstall

        uninstall()

    elif command == "status":
        from blinkenlight.launchd import status

        status()

    else:
        parser.print_help()
        sys.exit(1)
