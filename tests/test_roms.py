"""What every ROM must have (docs/roms-spec.md section 3), checked once for each manifest.

A new ROM is covered without editing this file. What one ROM does is tested in
tests/test_<name>.py.
"""

import tomllib
from pathlib import Path

import numpy as np
import pytest
from cynes import NES

ROOT = Path(__file__).resolve().parent.parent
NAMES = sorted(path.parent.name for path in ROOT.glob("roms/*/rom.toml"))


def built(name: str, suffix: str) -> Path:
    path = ROOT / "build" / f"{name}{suffix}"
    if not path.exists():
        pytest.fail(f"{path} not found: run `make` first (or use `make test`)")
    return path


def test_roms_are_found() -> None:
    # An empty list would make every test below pass by not running.
    assert {"cartkit", "mow"} <= set(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_folder_has_what_a_rom_needs(name: str) -> None:
    with (ROOT / "roms" / name / "rom.toml").open("rb") as handle:
        manifest = tomllib.load(handle)
    assert manifest["description"].strip()
    assert (ROOT / "roms" / name / "src" / "main.s").is_file()
    assert (ROOT / "tests" / f"test_{name}.py").is_file()


@pytest.mark.parametrize("name", NAMES)
def test_file_has_an_ines_header(name: str) -> None:
    assert built(name, ".nes").read_bytes()[:4] == b"NES\x1a"


@pytest.mark.parametrize("name", NAMES)
def test_symbol_file_exists(name: str) -> None:
    assert built(name, ".dbg").stat().st_size > 0


@pytest.mark.parametrize("name", NAMES)
def test_runs_and_draws_something(name: str) -> None:
    nes = NES(str(built(name, ".nes")))
    frame = np.array(nes.step(frames=60))
    assert len(np.unique(frame.reshape(-1, 3), axis=0)) > 1
