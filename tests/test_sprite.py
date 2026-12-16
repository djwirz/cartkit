"""Headless behaviour tests: run the built ROM in cynes and press buttons.

They assert what a player would see change (a sprite exists, it moves the way the
d-pad says, it stays on screen), with ranges and signs, never exact pixels or timing
(ADR 0007). Colours are not hard-coded: the sprite's colours are taken from the 8x8
box where the ROM says it starts.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest
from cynes import (
    NES,
    NES_INPUT_DOWN,
    NES_INPUT_LEFT,
    NES_INPUT_RIGHT,
    NES_INPUT_UP,
)

# The shadow sprite table sits at $0200 (cfg/nrom.cfg, ADR 0009): Y first, X fourth.
OAM_Y = 0x0200
OAM_X = 0x0203

FRAME_W, FRAME_H = 256, 240
FLOOR_TOP = 208  # the brick floor covers y = 208-223
HOLD = 20  # frames a button is held in the movement tests
LONG_HOLD = 400  # enough frames to cross the whole screen at about a pixel per frame


@dataclass(frozen=True)
class Box:
    left: int
    top: int
    right: int
    bottom: int


@dataclass
class Game:
    nes: NES
    backdrop: np.ndarray
    sprite_colours: list[np.ndarray]

    def hold(self, buttons: int, frames: int) -> np.ndarray:
        self.nes.controller = buttons
        return self.nes.step(frames=frames)

    def sprite_box(self, frame: np.ndarray) -> Box | None:
        mask = np.zeros((FRAME_H, FRAME_W), dtype=bool)
        for colour in self.sprite_colours:
            mask |= (frame == colour).all(axis=2)
        ys, xs = np.nonzero(mask)
        if len(xs) == 0:
            return None
        return Box(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))

    def look(self) -> np.ndarray:
        return self.nes.step(frames=1)


@pytest.fixture
def game(rom_path: Path) -> Game:
    nes = NES(str(rom_path))
    frame = nes.step(frames=5)  # let reset finish and a few frames draw
    backdrop = frame[0, 0].copy()
    # The ROM says where sprite 0 starts; its pixels are drawn one line below Y.
    x, y = nes[OAM_X], nes[OAM_Y] + 1
    box = frame[y : y + 8, x : x + 8].reshape(-1, 3)
    colours = [c for c in np.unique(box, axis=0) if not (c == backdrop).all()]
    return Game(nes, backdrop, colours)


def test_sprite_is_on_screen_at_the_start(game: Game) -> None:
    assert game.sprite_colours, "no non-backdrop colours where the sprite should be"
    box = game.sprite_box(game.look())
    assert box is not None
    assert 0 <= box.left <= box.right < FRAME_W
    assert 0 <= box.top <= box.bottom < FLOOR_TOP


def test_background_floor_is_drawn_below_the_sprite(game: Game) -> None:
    frame = game.look()
    not_backdrop = (frame != game.backdrop).any(axis=2)
    sprite = np.zeros_like(not_backdrop)
    for colour in game.sprite_colours:
        sprite |= (frame == colour).all(axis=2)
    floor = not_backdrop & ~sprite
    ys, _ = np.nonzero(floor)
    assert len(ys) > 0, "no background pixels besides the backdrop"
    assert ys.min() >= FLOOR_TOP, "background tiles appear above the floor rows"
    assert floor[FLOOR_TOP:].any()


def test_nothing_moves_when_no_button_is_held(game: Game) -> None:
    before = game.sprite_box(game.look())
    after = game.sprite_box(game.hold(0, HOLD))
    assert before == after


@pytest.mark.parametrize(
    ("button", "dx", "dy"),
    [
        (NES_INPUT_RIGHT, 1, 0),
        (NES_INPUT_LEFT, -1, 0),
        (NES_INPUT_DOWN, 0, 1),
        (NES_INPUT_UP, 0, -1),
    ],
    ids=["right", "left", "down", "up"],
)
def test_dpad_moves_the_sprite_that_way(game: Game, button: int, dx: int, dy: int) -> None:
    before = game.sprite_box(game.look())
    after = game.sprite_box(game.hold(button, HOLD))
    assert before is not None and after is not None
    moved_x, moved_y = after.left - before.left, after.top - before.top
    along, across = (moved_x, moved_y) if dx else (moved_y, moved_x)
    sign = dx or dy
    assert along * sign > 0, "moved the wrong way"
    assert 10 <= abs(along) <= 30, f"moved {abs(along)} pixels in {HOLD} frames"
    assert across == 0, "moved sideways"


def test_sprite_stops_when_the_button_is_released(game: Game) -> None:
    game.hold(NES_INPUT_RIGHT, 10)
    settled = game.sprite_box(game.hold(0, 5))
    later = game.sprite_box(game.hold(0, HOLD))
    assert settled == later


@pytest.mark.parametrize(
    "button",
    [NES_INPUT_RIGHT, NES_INPUT_LEFT, NES_INPUT_DOWN, NES_INPUT_UP],
    ids=["right", "left", "down", "up"],
)
def test_sprite_stays_on_screen_and_above_the_floor(game: Game, button: int) -> None:
    start = game.sprite_box(game.look())
    box = game.sprite_box(game.hold(button, LONG_HOLD))
    assert start is not None and box is not None, "the sprite left the screen"
    # Fully visible: a sprite that wrapped round the edge would show as a thin sliver.
    assert (box.right - box.left, box.bottom - box.top) == (
        start.right - start.left,
        start.bottom - start.top,
    )
    assert 0 <= box.left <= box.right < FRAME_W
    assert 0 < box.top <= box.bottom < FLOOR_TOP
    # ...and it did get to the edge it was pushed towards (it is not stuck at the start).
    reached = {
        NES_INPUT_RIGHT: box.right >= FRAME_W - 16,
        NES_INPUT_LEFT: box.left <= 15,
        NES_INPUT_DOWN: box.bottom >= FLOOR_TOP - 16,
        NES_INPUT_UP: box.top <= 31,
    }
    assert reached[button]
