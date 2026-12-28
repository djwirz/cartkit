"""Headless behaviour tests for the backyard ROM, run in cynes.

Behaviour only, never exact pixels or timing (ADR 0007): the yard draws, the tractor and
dog stand in it, the fire flickers, its smoke drifts past the wooden fence, no line holds
more sprites than the PPU can draw, and the controller does nothing.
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
FIRE, SMOKE = 2, 3  # sprite palettes
WOODEN_FENCE = 50  # its left edge, in pixels
TRIP = 600  # a little more than one puff's whole journey, in frames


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


def sprites(nes: NES, palette: int) -> list[tuple[int, int, int]]:
    """(x, y, tile) of each sprite on screen that uses this sprite palette."""
    table = [[nes[OAM + 4 * n + i] for i in range(4)] for n in range(64)]
    return [(x, y, tile) for y, tile, attr, x in table if y < 0xEF and attr & 3 == palette]


def test_the_tractor_and_dog_are_sprites(nes: NES) -> None:
    nes[PPUMASK] = BACKGROUND_OFF
    frame = np.array(nes.step(frames=1))
    solid = (frame != frame[0, 0]).any(axis=2)  # the corner is bare backdrop
    assert solid[90:130, 160:192].any()  # the tractor, by the garage
    assert solid[140:164, 82:98].any()  # the dog


def test_the_fire_flickers(nes: NES) -> None:
    seen = set()
    for _ in range(12):
        nes.step(frames=5)
        seen.add(tuple(tile for _, _, tile in sprites(nes, FIRE)))
    assert len(seen) == 2


def test_smoke_crosses_the_fence_to_the_neighbour(nes: NES) -> None:
    lefts = []
    for _ in range(TRIP // 8):
        nes.step(frames=8)
        lefts += [x for x, _, _ in sprites(nes, SMOKE)]
    assert min(lefts) < WOODEN_FENCE < max(lefts)


def test_no_line_has_more_than_eight_sprites(nes: NES) -> None:
    for _ in range(TRIP):
        nes.step(frames=1)
        tops = [nes[OAM + 4 * n] for n in range(64)]
        on_screen = [y for y in tops if y < 0xEF]
        assert on_screen
        assert max(sum(y <= line < y + 8 for y in on_screen) for line in range(240)) <= 8


def test_the_controller_does_nothing(nes: NES) -> None:
    other = NES(str(ROM))
    other.step(frames=SETTLE)
    other.controller = NES_INPUT_LEFT | NES_INPUT_UP | NES_INPUT_A | NES_INPUT_START
    assert np.array_equal(np.array(nes.step(frames=90)), np.array(other.step(frames=90)))
