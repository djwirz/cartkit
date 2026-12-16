"""Checks on the built ROM file (slice 1). Behaviour tests that run it come in slice 3."""

import tomllib
from pathlib import Path

import pytest

import mkpalette
import png2chr

ROOT = Path(__file__).resolve().parent.parent
ROM_PATH = ROOT / "build" / "cartkit.nes"

HEADER_SIZE = 16
PRG_SIZE = 32 * 1024
CHR_SIZE = 8 * 1024


@pytest.fixture(scope="module")
def rom() -> bytes:
    if not ROM_PATH.exists():
        pytest.fail(f"{ROM_PATH} not found: run `make` first (or use `make test`)")
    return ROM_PATH.read_bytes()


def test_header_magic(rom: bytes) -> None:
    assert rom[:4] == b"NES\x1a"


def test_rom_sizes_in_header_match_adr_0003(rom: bytes) -> None:
    prg_banks, chr_banks = rom[4], rom[5]
    assert prg_banks * 16 * 1024 == PRG_SIZE
    assert chr_banks * 8 * 1024 == CHR_SIZE


def test_mapper_is_nrom(rom: bytes) -> None:
    mapper = (rom[6] >> 4) | (rom[7] & 0xF0)
    assert mapper == 0


def test_file_size_is_header_plus_prg_plus_chr(rom: bytes) -> None:
    assert len(rom) == HEADER_SIZE + PRG_SIZE + CHR_SIZE


def test_vectors_point_into_prg(rom: bytes) -> None:
    vectors = rom[HEADER_SIZE + PRG_SIZE - 6 : HEADER_SIZE + PRG_SIZE]
    nmi, reset, irq = (int.from_bytes(vectors[i : i + 2], "little") for i in (0, 2, 4))
    for name, address in (("nmi", nmi), ("reset", reset), ("irq", irq)):
        assert 0x8000 <= address <= 0xFFF9, f"{name} vector {address:#06x} is outside PRG code"


def test_chr_area_holds_background_then_sprite_tiles(rom: bytes) -> None:
    chr_start = HEADER_SIZE + PRG_SIZE
    background = png2chr.convert(ROOT / "assets" / "background.png", size=4096)
    sprites = png2chr.convert(ROOT / "assets" / "sprites.png", size=4096)
    assert rom[chr_start : chr_start + 4096] == background
    assert rom[chr_start + 4096 : chr_start + 8192] == sprites
    assert any(background) and any(sprites), "the sheets should not be empty"


def test_palette_block_is_in_prg_and_backdrop_is_first_colour(rom: bytes) -> None:
    palette = mkpalette.build(ROOT / "assets" / "palettes.toml")
    prg = rom[HEADER_SIZE : HEADER_SIZE + PRG_SIZE]
    assert prg.count(palette) == 1
    with (ROOT / "assets" / "palettes.toml").open("rb") as handle:
        backdrop = tomllib.load(handle)["background"][0][0]
    assert palette[0] == backdrop
