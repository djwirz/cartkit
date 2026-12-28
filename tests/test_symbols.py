"""Checks on the debug symbol file Mesen loads (ADR 0010), and on the addresses the
other tests rely on."""

import re
from pathlib import Path

import pytest

SYM_LINE = re.compile(
    r'^sym\s+.*?name="(?P<name>[^"]+)".*?val=(?P<val>0x[0-9A-Fa-f]+)', re.MULTILINE
)
FILE_LINE = re.compile(r'^file\s+id=\d+,name="(?P<name>[^"]+)"', re.MULTILINE)


@pytest.fixture(scope="module")
def dbg_text(rom_path: Path) -> str:
    dbg = rom_path.with_suffix(".dbg")  # Mesen looks for <rom name>.dbg beside the ROM
    if not dbg.exists():
        pytest.fail(f"{dbg} not found: run `make` first (or use `make test`)")
    return dbg.read_text()


@pytest.fixture(scope="module")
def symbols(dbg_text: str) -> dict[str, int]:
    return {m["name"]: int(m["val"], 16) for m in SYM_LINE.finditer(dbg_text)}


@pytest.mark.parametrize("name", ["reset", "nmi", "read_controller", "update_sprite", "oam"])
def test_main_labels_are_in_the_symbol_file(symbols: dict[str, int], name: str) -> None:
    assert name in symbols


def test_code_labels_are_inside_program_rom(symbols: dict[str, int]) -> None:
    for name in ("reset", "nmi", "read_controller", "update_sprite"):
        assert 0x8000 <= symbols[name] <= 0xFFF9, name


def test_shadow_sprite_table_is_at_0200(symbols: dict[str, int]) -> None:
    # tests/test_cartkit.py reads sprite 0 at $0200 and $0203 (ADR 0009).
    assert symbols["oam"] == 0x0200


def test_source_files_are_listed_relative_to_the_repo(dbg_text: str) -> None:
    # Mesen finds the source by walking up from the .dbg file's folder (build/).
    names = {m["name"] for m in FILE_LINE.finditer(dbg_text)}
    assert {"roms/cartkit/src/main.s", "shared/header.s"} <= names
