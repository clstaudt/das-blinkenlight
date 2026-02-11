"""LED helpers and system-load readers — pure stdlib, no dependencies."""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
POWERMETRICS = "/usr/bin/powermetrics"
FADE_MS = "400"  # LED fade time in milliseconds


def _find_blink1_tool() -> str:
    """Resolve blink1-tool on $PATH, fall back to bare name."""
    return shutil.which("blink1-tool") or "blink1-tool"


# ---------------------------------------------------------------------------
# LED helpers
# ---------------------------------------------------------------------------

def set_led(led: int, r: int, g: int, b: int) -> None:
    """Set a single Blink(1) LED to an RGB colour."""
    tool = _find_blink1_tool()
    try:
        subprocess.run(
            [tool, f"--led={led}", f"--rgb={r},{g},{b}", f"--millis={FADE_MS}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        print(f"[warn] blink1-tool LED {led}: {exc}", file=sys.stderr)


def leds_off() -> None:
    """Turn both LEDs off."""
    set_led(1, 0, 0, 0)
    set_led(2, 0, 0, 0)


def pct_to_byte(pct: float) -> int:
    """Map a 0–100 percentage to a 0–255 byte value, clamped."""
    return max(0, min(255, int(pct * 255.0 / 100.0)))


# ---------------------------------------------------------------------------
# GPU utilisation via powermetrics
# ---------------------------------------------------------------------------

_GPU_RE = re.compile(
    r"GPU\s+HW\s+active\s+residency\s*:\s*([\d.]+)\s*%", re.IGNORECASE
)


def read_gpu_load() -> float:
    """
    Run one powermetrics sample and return GPU HW Active Residency %.

    powermetrics blocks for the sampling interval (~2 s), so the caller
    does NOT need an additional sleep.
    """
    try:
        result = subprocess.run(
            ["sudo", POWERMETRICS, "--samplers", "gpu_power", "-i", "2000", "-n", "1"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        for line in result.stdout.splitlines():
            m = _GPU_RE.search(line)
            if m:
                return float(m.group(1))
    except (subprocess.TimeoutExpired, FileNotFoundError, ValueError) as exc:
        print(f"[warn] powermetrics: {exc}", file=sys.stderr)
    return 0.0


# ---------------------------------------------------------------------------
# CPU utilisation via ps + sysctl
# ---------------------------------------------------------------------------

def read_cpu_load() -> float:
    """
    Return total CPU usage as a percentage of available logical cores.

    Uses ``ps -A -o %cpu`` to sum per-process CPU% and divides by the
    number of logical CPUs so the result sits in 0–100 %.
    """
    try:
        ps = subprocess.run(
            ["ps", "-A", "-o", "%cpu"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        total_cpu = 0.0
        for line in ps.stdout.strip().splitlines()[1:]:  # skip header
            line = line.strip()
            if line:
                total_cpu += float(line)

        ncpu = subprocess.run(
            ["sysctl", "-n", "hw.logicalcpu"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        logical_cpus = int(ncpu.stdout.strip())
        return min(100.0, total_cpu / logical_cpus) if logical_cpus else 0.0
    except (subprocess.TimeoutExpired, FileNotFoundError, ValueError) as exc:
        print(f"[warn] cpu load: {exc}", file=sys.stderr)
    return 0.0


# ---------------------------------------------------------------------------
# Signal handling — clean shutdown
# ---------------------------------------------------------------------------

def _shutdown(signum, _frame):
    name = signal.Signals(signum).name
    print(f"\n[info] caught {name}, turning LEDs off …")
    leds_off()
    sys.exit(0)


def install_signal_handlers() -> None:
    """Register SIGINT / SIGTERM handlers that turn LEDs off on exit."""
    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)


# ---------------------------------------------------------------------------
# Main monitoring loop
# ---------------------------------------------------------------------------

def run() -> None:
    """Blocking loop: read GPU/CPU load, update LEDs, print status."""
    install_signal_handlers()
    print("[info] blinkenlight starting (pid %d)" % os.getpid())

    while True:
        # --- GPU (blocks ~2 s) ---
        gpu_pct = read_gpu_load()
        gpu_val = pct_to_byte(gpu_pct)
        set_led(1, gpu_val, 0, gpu_val)  # magenta

        # --- CPU (instant) ---
        cpu_pct = read_cpu_load()
        cpu_val = pct_to_byte(cpu_pct)
        set_led(2, 0, cpu_val, cpu_val)  # cyan

        print(
            f"[load] GPU {gpu_pct:5.1f}% → rgb({gpu_val},0,{gpu_val})  "
            f"| CPU {cpu_pct:5.1f}% → rgb(0,{cpu_val},{cpu_val})"
        )
