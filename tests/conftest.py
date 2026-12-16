"""Shared fixtures: the built ROM's path, failing clearly if `make` has not run."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ROM_PATH = ROOT / "build" / "cartkit.nes"


@pytest.fixture(scope="session")
def rom_path() -> Path:
    if not ROM_PATH.exists():
        pytest.fail(f"{ROM_PATH} not found: run `make` first (or use `make test`)")
    return ROM_PATH
