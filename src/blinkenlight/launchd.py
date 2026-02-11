"""Generate, install, and uninstall the macOS launchd agent."""

from __future__ import annotations

import getpass
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

LABEL = "com.user.blinkenlight"


def _plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def _resolve_entry_point() -> str:
    """Return the absolute path to the installed ``blinkenlight`` command."""
    ep = shutil.which("blinkenlight")
    if ep:
        return str(Path(ep).resolve())
    # Fallback: run via the current Python interpreter + module
    return str(Path(sys.executable).resolve())


def _build_plist() -> dict:
    """Build the plist dict, dynamically resolving all paths."""
    entry = _resolve_entry_point()

    if entry == str(Path(sys.executable).resolve()):
        # No console-script on $PATH — run as ``python -m blinkenlight run``
        program_args = [entry, "-m", "blinkenlight", "run"]
    else:
        program_args = [entry, "run"]

    return {
        "Label": LABEL,
        "ProgramArguments": program_args,
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": "/tmp/blinkenlight.log",
        "StandardErrorPath": "/tmp/blinkenlight.err",
        "EnvironmentVariables": {
            # Ensure Homebrew tools (blink1-tool) are visible
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        },
    }


def install() -> None:
    """Write the plist and load the agent."""
    dest = _plist_path()
    dest.parent.mkdir(parents=True, exist_ok=True)

    plist = _build_plist()

    with open(dest, "wb") as f:
        plistlib.dump(plist, f)

    print(f"[info] wrote {dest}")
    print(f"[info] entry point: {plist['ProgramArguments']}")

    # Unload first (ignore errors if not loaded)
    subprocess.run(
        ["launchctl", "unload", str(dest)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(["launchctl", "load", str(dest)], check=True)
    print("[info] agent loaded — blinkenlight is now running in the background")


def uninstall() -> None:
    """Unload the agent and remove the plist."""
    dest = _plist_path()

    if dest.exists():
        subprocess.run(
            ["launchctl", "unload", str(dest)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        dest.unlink()
        print(f"[info] removed {dest}")
    else:
        print(f"[info] {dest} does not exist — nothing to do")

    print("[info] agent uninstalled")


def status() -> None:
    """Print whether the agent is loaded."""
    result = subprocess.run(
        ["launchctl", "list"],
        capture_output=True,
        text=True,
    )
    for line in result.stdout.splitlines():
        if LABEL in line:
            print(f"[info] agent is loaded: {line.strip()}")
            return
    print("[info] agent is not loaded")

    dest = _plist_path()
    if dest.exists():
        print(f"[info] plist exists at {dest} (load with: blinkenlight install)")
    else:
        print(f"[info] no plist at {dest}")
