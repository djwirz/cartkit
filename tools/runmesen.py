"""Open the ROM in a fresh Mesen, replacing the one this tool started last time.

Mesen's own single-instance hand-off does not work on this Mac (a second launch stays a
separate instance, checked 2026-12-16), so reloading means stopping the old process and
starting a new one (ADR 0010). The old one is found through a pid file, and only killed
if that pid is still a process running the same Mesen executable, so a Mesen you started
by hand, or a pid reused by something else, is left alone.

Usage: python tools/runmesen.py MESEN_EXECUTABLE ROM PIDFILE
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def _is_our_mesen(pid: int, mesen: str) -> bool:
    """True if `pid` is alive and its command line mentions the Mesen executable."""
    result = subprocess.run(
        ["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True, check=False
    )
    return result.returncode == 0 and mesen in result.stdout


def _alive(pid: int) -> bool:
    """True if `pid` exists and is not a zombie (a dead child nobody has waited for)."""
    state = subprocess.run(
        ["ps", "-p", str(pid), "-o", "stat="], capture_output=True, text=True, check=False
    ).stdout.strip()
    return bool(state) and not state.startswith("Z")


def stop_previous(mesen: str, pidfile: Path, grace: float = 0.5) -> bool:
    """Stop the Mesen recorded in `pidfile`. Returns True if one was stopped."""
    try:
        pid = int(pidfile.read_text().strip())
    except (FileNotFoundError, ValueError):
        return False
    if not _is_our_mesen(pid, mesen):
        return False
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + grace
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    if _alive(pid):  # Mesen ignored SIGTERM when tried by hand (2026-12-16)
        os.kill(pid, signal.SIGKILL)
        time.sleep(0.1)
    return True


def start(mesen: str, rom: str, pidfile: Path) -> int:
    process = subprocess.Popen(
        [mesen, rom],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,  # survives this tool, make and the terminal
    )
    pidfile.parent.mkdir(parents=True, exist_ok=True)
    pidfile.write_text(f"{process.pid}\n")
    return process.pid


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    mesen, rom, pidfile = args[0], args[1], Path(args[2])
    if not (os.path.isfile(mesen) and os.access(mesen, os.X_OK)):
        print(f"Mesen not found at {mesen}.", file=sys.stderr)
        print(
            "Set MESEN in the environment or in local.mk (see docs/dev-loop.md).", file=sys.stderr
        )
        return 1
    if not Path(rom).is_file():
        print(f"ROM not found: {rom} (run `make` first)", file=sys.stderr)
        return 1
    stop_previous(mesen, pidfile)
    start(mesen, rom, pidfile)
    print(f"Opened {rom} in Mesen")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
