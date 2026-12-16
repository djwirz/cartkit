"""Checks on the built ROM file (slice 1). Behaviour tests that run it come in slice 3."""

from pathlib import Path

import pytest

ROM_PATH = Path(__file__).resolve().parent.parent / "build" / "cartkit.nes"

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
