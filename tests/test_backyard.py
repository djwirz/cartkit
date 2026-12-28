"""Headless behaviour tests for the backyard ROM, run in cynes.

Behaviour only, never exact pixels or timing (ADR 0007): the yard draws, the tractor and
dog stand in it as sprites, no line holds more sprites than the PPU can draw, and the
controller does nothing.
"""

from pathlib import Path

import numpy as np
import pytest
from cynes import NES, NES_INPUT_A, NES_INPUT_LEFT, NES_INPUT_START, NES_INPUT_UP

ROM = Path(__file__).resolve().parent.parent / "build" / "backyard.nes"
PPUMASK = 0x2001
BACKGROUND_OFF = 0b00010100
OAM = 0x0200  # the shadow sprite table (cfg/nrom.cfg): 64 sprites of Y, tile, attributes, X
SETTLE = 30  # frames for the ROM to boot


@pytest.fixture
def nes() -> NES:
    if not ROM.exists():
        pytest.fail(f"{ROM} not found: run `make` first (or use `make test`)")
    console = NES(str(ROM))
    console.step(frames=SETTLE)
    return console


def colours(frame: np.ndarray) -> int:
    return len(np.unique(frame.reshape(-1, 3), axis=0))


def test_the_yard_is_drawn(nes: NES) -> None:
    assert colours(np.array(nes.step(frames=1))) > 6


def test_the_tractor_and_dog_are_sprites(nes: NES) -> None:
    nes[PPUMASK] = BACKGROUND_OFF
    frame = np.array(nes.step(frames=1))
    solid = (frame != frame[0, 0]).any(axis=2)  # the corner is bare backdrop
    tractor_side, dog_side = solid[:, 128:], solid[:, :128]
    assert tractor_side.sum() > dog_side.sum() > 0


def test_no_line_has_more_than_eight_sprites(nes: NES) -> None:
    tops = [nes[OAM + 4 * n] for n in range(64)]
    on_screen = [y for y in tops if y < 0xEF]
    assert on_screen
    assert max(sum(y <= line < y + 8 for y in on_screen) for line in range(240)) <= 8


def test_the_controller_does_nothing(nes: NES) -> None:
    before = np.array(nes.step(frames=1))
    nes.controller = NES_INPUT_LEFT | NES_INPUT_UP | NES_INPUT_A | NES_INPUT_START
    after = np.array(nes.step(frames=60))
    assert np.array_equal(before, after)
