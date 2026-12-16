"""Tests for tools/runmesen.py using fake 'Mesen' scripts (no emulator involved)."""

import os
import signal
import stat
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

import runmesen

LOOP_SCRIPT = "#!/bin/sh\nwhile :; do sleep 0.1; done\n"
STUBBORN_SCRIPT = "#!/bin/sh\ntrap '' TERM\nwhile :; do sleep 0.1; done\n"


def make_fake(path: Path, body: str = LOOP_SCRIPT) -> str:
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A zombie still answers signal 0; ps tells us.
    state = subprocess.run(
        ["ps", "-p", str(pid), "-o", "stat="], capture_output=True, text=True, check=False
    ).stdout.strip()
    return bool(state) and not state.startswith("Z")


def wait_gone(pid: int, seconds: float = 3.0) -> bool:
    deadline = time.monotonic() + seconds
    while alive(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    return not alive(pid)


@pytest.fixture
def started() -> Iterator[list[int]]:
    pids: list[int] = []
    yield pids
    for pid in pids:
        if alive(pid):
            os.kill(pid, signal.SIGKILL)


@pytest.fixture
def rom(tmp_path: Path) -> str:
    path = tmp_path / "game.nes"
    path.write_bytes(b"NES\x1a")
    return str(path)


def test_start_writes_pid_of_a_running_process(
    tmp_path: Path, rom: str, started: list[int]
) -> None:
    mesen = make_fake(tmp_path / "mesen")
    pidfile = tmp_path / "build" / "mesen.pid"
    pid = runmesen.start(mesen, rom, pidfile)
    started.append(pid)
    assert int(pidfile.read_text()) == pid
    assert alive(pid)


def test_second_run_replaces_the_first(tmp_path: Path, rom: str, started: list[int]) -> None:
    mesen = make_fake(tmp_path / "mesen")
    pidfile = tmp_path / "mesen.pid"
    first = runmesen.start(mesen, rom, pidfile)
    started.append(first)
    time.sleep(0.2)  # let the shell exec so ps shows the script path
    assert runmesen.stop_previous(mesen, pidfile) is True
    assert wait_gone(first)


def test_force_kills_a_mesen_that_ignores_sigterm(
    tmp_path: Path, rom: str, started: list[int]
) -> None:
    mesen = make_fake(tmp_path / "mesen", STUBBORN_SCRIPT)
    pidfile = tmp_path / "mesen.pid"
    pid = runmesen.start(mesen, rom, pidfile)
    started.append(pid)
    time.sleep(0.3)
    assert runmesen.stop_previous(mesen, pidfile, grace=0.3) is True
    assert wait_gone(pid)


def test_leaves_an_unrelated_process_with_the_same_pid_alone(
    tmp_path: Path, started: list[int]
) -> None:
    mesen = make_fake(tmp_path / "mesen")
    other = subprocess.Popen(["sleep", "30"])
    started.append(other.pid)
    pidfile = tmp_path / "mesen.pid"
    pidfile.write_text(f"{other.pid}\n")
    assert runmesen.stop_previous(mesen, pidfile) is False
    assert alive(other.pid)
    other.terminate()
    other.wait()


@pytest.mark.parametrize("content", [None, "", "not a number\n", "99999999\n"])
def test_missing_or_stale_pid_file_is_fine(tmp_path: Path, content: str | None) -> None:
    mesen = make_fake(tmp_path / "mesen")
    pidfile = tmp_path / "mesen.pid"
    if content is not None:
        pidfile.write_text(content)
    assert runmesen.stop_previous(mesen, pidfile) is False


def test_main_reports_a_missing_mesen(
    tmp_path: Path, rom: str, capsys: pytest.CaptureFixture
) -> None:
    code = runmesen.main([str(tmp_path / "nope"), rom, str(tmp_path / "mesen.pid")])
    assert code == 1
    assert "local.mk" in capsys.readouterr().err


def test_main_reports_a_missing_rom(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    mesen = make_fake(tmp_path / "mesen")
    code = runmesen.main([mesen, str(tmp_path / "missing.nes"), str(tmp_path / "mesen.pid")])
    assert code == 1
    assert "make" in capsys.readouterr().err


def test_main_starts_mesen_and_a_second_call_replaces_it(
    tmp_path: Path, rom: str, started: list[int], capsys: pytest.CaptureFixture
) -> None:
    mesen = make_fake(tmp_path / "mesen")
    pidfile = tmp_path / "mesen.pid"
    assert runmesen.main([mesen, rom, str(pidfile)]) == 0
    first = int(pidfile.read_text())
    started.append(first)
    time.sleep(0.3)
    assert runmesen.main([mesen, rom, str(pidfile)]) == 0
    second = int(pidfile.read_text())
    started.append(second)
    assert second != first
    assert wait_gone(first)
    assert alive(second)
