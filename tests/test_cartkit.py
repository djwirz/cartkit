"""Headless behaviour tests: run the built ROM in cynes and press buttons.

They assert what a player would see change (the ship exists, it moves the way the
d-pad says, it stays on screen), with ranges and signs, never exact pixels or timing
(ADR 0007). Colours are not hard-coded. What is sprite and what is background is found
by switching one of them off for a frame: the ship shares white with the clouds and the
flame shares the bricks' colours, so neither can be found by colour.
"""

import itertools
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

# PPUMASK: bit 1 and 3 show the background, bit 2 and 4 the sprites (checked in cynes:
# writing it from here turns the sprites off and on, and the ROM does not write it again).
PPUMASK = 0x2001
SPRITES_ON = 0b00011110
SPRITES_OFF = 0b00001010
BACKGROUND_OFF = 0b00010100

# The shadow sprite table sits at $0200 (cfg/nrom.cfg, ADR 0009), four bytes a sprite:
# Y first, X fourth. Sprite 0 is the hidden dot that splits the screen (ADR 0020);
# sprite 1 is the top left of the ship.
OAM_Y = 0x0204
OAM_X = 0x0207

FRAME_W, FRAME_H = 256, 240
FLOOR_TOP = 208  # the brick floor covers y = 208-223
# Rows of background the ship never reaches in these tests, one in each part of it.
SKY = slice(0, 100)  # clouds
HILLS = slice(170, FLOOR_TOP)
FLOOR = slice(FLOOR_TOP, 224)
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

    def hold(self, buttons: int, frames: int) -> np.ndarray:
        self.nes.controller = buttons
        return np.array(self.nes.step(frames=frames))

    def look(self) -> np.ndarray:
        return self.hold(0, 1)

    def only(self, mask: int) -> np.ndarray:
        """One frame drawn with only the sprites or only the background (a PPUMASK value)."""
        self.nes[PPUMASK] = mask
        frame = np.array(self.nes.step(frames=1))
        self.nes[PPUMASK] = SPRITES_ON
        return frame

    def background(self) -> np.ndarray:
        return self.only(SPRITES_OFF)

    def sprite_box(self) -> Box | None:
        """The box around every sprite pixel. Steps one frame.

        With the background off, everything that is not the backdrop colour is a sprite.
        That shows sprite 0, the hidden dot on the line above the floor, so that line and
        those below are left out.
        """
        frame = self.only(BACKGROUND_OFF)
        backdrop = frame[FRAME_H - 1, 0]  # no sprite ever reaches the bottom line
        ys, xs = np.nonzero((frame[: FLOOR_TOP - 1] != backdrop).any(axis=2))
        if len(xs) == 0:
            return None
        return Box(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))

    def ship_corner(self) -> tuple[int, int]:
        """Where the ROM says the ship's 16x16 box is drawn (one line below its Y byte)."""
        return self.nes[OAM_X], self.nes[OAM_Y] + 1


@pytest.fixture
def game(rom_path: Path) -> Game:
    nes = NES(str(rom_path))
    nes.step(frames=5)  # let reset finish and a few frames draw
    return Game(nes)


def test_ship_is_on_screen_at_the_start(game: Game) -> None:
    box = game.sprite_box()
    assert box is not None
    assert 0 <= box.left <= box.right < FRAME_W
    assert 0 <= box.top <= box.bottom < FLOOR_TOP


def test_ship_and_flame_are_bigger_than_one_tile(game: Game) -> None:
    box = game.sprite_box()
    assert box is not None
    assert box.right - box.left >= 16, "expected a 16-pixel ship with a flame behind it"
    assert box.bottom - box.top >= 8


def test_sky_hills_and_floor_are_drawn(game: Game) -> None:
    frame = game.background()
    backdrop = frame[0, 0]
    drawn = (frame != backdrop).any(axis=2)
    assert drawn[: FRAME_H // 2].any(), "no clouds in the upper sky"
    assert not drawn[: FRAME_H // 2].all(axis=1).any(), "clouds should leave sky between them"
    hills = drawn[FLOOR_TOP - 16 : FLOOR_TOP]
    assert hills[-1].all(), "the hills should meet the floor all the way across"
    assert drawn[FLOOR_TOP : FLOOR_TOP + 16].mean() > 0.5, "no floor"


def drift(before: np.ndarray, after: np.ndarray) -> int | None:
    """How far left `before` was moved, wrapping round, to give `after`. None if it wasn't."""
    for shift in range(FRAME_W):
        if (np.roll(before, -shift, axis=1) == after).all():
            return shift
    return None


# These look at ordinary frames: with sprites off there is no split (ADR 0020).


def test_the_floor_drifts_twice_as_far_as_the_sky_and_hills(game: Game) -> None:
    # The bricks repeat every 8 pixels, so a long move looks like a short one. Look every
    # 8 frames, in which nothing moves as far as that, and add up the steps.
    ship = game.ship_corner()
    previous = game.look()
    travelled = [0, 0, 0]
    for _ in range(25):
        frame = game.hold(0, 8)
        for part, rows in enumerate((SKY, HILLS, FLOOR)):
            step = drift(previous[rows], frame[rows])
            assert step is not None, "a picture was not the last one shifted"
            travelled[part] += step
        previous = frame
    sky, hills, floor = travelled
    assert 40 <= sky <= 60, f"the sky drifted {sky} pixels in 200 frames"
    assert hills == sky, "the hills are part of the far layer"
    assert 90 <= floor <= 110, f"the floor drifted {floor} pixels in 200 frames"
    assert game.ship_corner() == ship


@pytest.mark.parametrize("rows", [SKY, HILLS, FLOOR], ids=["sky", "hills", "floor"])
def test_the_drift_wraps_round_without_a_seam(game: Game, rows: slice) -> None:
    before = game.look()[rows]
    # Look at every stretch of the way, past the 1024 frames the sky takes to come round.
    # Each picture must be the first one shifted sideways, so nothing torn comes in.
    moved = []
    for _ in range(12):
        moved.append(drift(before, game.hold(0, 100)[rows]))
    assert None not in moved, f"a picture was not the first one shifted: {moved}"
    assert any(b < a for a, b in itertools.pairwise(moved)), "never wrapped"


def test_flame_flickers_and_the_ship_holds_still(game: Game) -> None:
    corner = game.ship_corner()
    x, y = corner
    frames = [game.only(BACKGROUND_OFF) for _ in range(32)]
    ships = [f[y : y + 16, x : x + 16] for f in frames]
    flames = [f[y : y + 16, x - 8 : x] for f in frames]
    assert game.ship_corner() == corner
    assert all((ship == ships[0]).all() for ship in ships)
    assert any((flame != flames[0]).any() for flame in flames)


def test_nothing_moves_when_no_button_is_held(game: Game) -> None:
    before = game.sprite_box()
    game.hold(0, HOLD)
    after = game.sprite_box()
    assert before is not None and after is not None
    # The nose and the height: the flame behind the ship changes length.
    assert (before.right, before.top, before.bottom) == (after.right, after.top, after.bottom)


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
def test_dpad_moves_the_ship_that_way(game: Game, button: int, dx: int, dy: int) -> None:
    before = game.sprite_box()
    game.hold(button, HOLD)
    game.nes.controller = 0
    after = game.sprite_box()
    assert before is not None and after is not None
    moved_x, moved_y = after.right - before.right, after.top - before.top
    along, across = (moved_x, moved_y) if dx else (moved_y, moved_x)
    sign = dx or dy
    assert along * sign > 0, "moved the wrong way"
    assert 10 <= abs(along) <= 30, f"moved {abs(along)} pixels in {HOLD} frames"
    assert across == 0, "moved sideways"


def test_ship_stops_when_the_button_is_released(game: Game) -> None:
    game.hold(NES_INPUT_RIGHT, 10)
    game.hold(0, 5)
    settled = game.ship_corner()
    game.hold(0, HOLD)
    assert game.ship_corner() == settled


@pytest.mark.parametrize(
    "button",
    [NES_INPUT_RIGHT, NES_INPUT_LEFT, NES_INPUT_DOWN, NES_INPUT_UP],
    ids=["right", "left", "down", "up"],
)
def test_ship_stays_on_screen_and_above_the_floor(game: Game, button: int) -> None:
    start = game.sprite_box()
    game.hold(button, LONG_HOLD)
    box = game.sprite_box()
    assert start is not None and box is not None, "the ship left the screen"
    # Fully visible: a sprite that wrapped round an edge would show as a sliver, or
    # stretch the box across the screen.
    assert box.bottom - box.top == start.bottom - start.top
    assert 16 <= box.right - box.left < 32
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
