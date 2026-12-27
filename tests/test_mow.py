"""The mow ROM, run headless (mow-spec section 6). Behaviour only: it drives itself,
ignores the controller, changes the grass behind it, lets it grow back, does it all
again and keeps its tile queue bounded."""

import re
from pathlib import Path

import numpy as np
import pytest
from cynes import NES

import mkcourse

ROOT = Path(__file__).resolve().parent.parent
MOW_ROM = ROOT / "build" / "mow.nes"

SYM_LINE = re.compile(
    r'^sym\s+.*?name="(?P<name>[^"]+)".*?val=(?P<val>0x[0-9A-Fa-f]+)', re.MULTILINE
)

COURSE = mkcourse.build(ROOT / "roms" / "mow" / "assets" / "course.txt")
# Screen tiles (row, column) that hold grass, and so can be mowed.
GRASS = [divmod(n, 32) for n, tile in enumerate(COURSE.tiles) if 1 <= tile < 6]
FIRST_LANE = (COURSE.start_x - 8) // 8  # left tile column of the first lane
QUEUE_MAX_BYTES = 16 * 3
MOWING, HOLDING, GROWING = 0, 1, 2
OFF_SCREEN_Y = 0xEF  # a sprite with this Y byte or more is not drawn
MOWER_SPRITES = 6

# Two whole cycles are run frame by frame, which takes longer than the usual limit.
pytestmark = pytest.mark.timeout(120)


@pytest.fixture(scope="module")
def symbols() -> dict[str, int]:
    dbg = MOW_ROM.with_suffix(".dbg")
    if not MOW_ROM.exists() or not dbg.exists():
        pytest.fail(f"{MOW_ROM} not found: run `make` first (or use `make test`)")
    return {m["name"]: int(m["val"], 16) for m in SYM_LINE.finditer(dbg.read_text())}


def boot() -> NES:
    nes = NES(str(MOW_ROM))
    nes.step(frames=10)
    return nes


def position(nes: NES, symbols: dict[str, int]) -> tuple[int, int]:
    return nes[symbols["mower_x"]], nes[symbols["mower_y"]]


def tile(frame: np.ndarray, row: int, column: int) -> np.ndarray:
    return frame[row * 8 : row * 8 + 8, column * 8 : column * 8 + 8]


def changed(a: np.ndarray, b: np.ndarray) -> set[tuple[int, int]]:
    """The screen tiles (row, column) that look different in two frames."""
    return {
        (row, column)
        for row in range(30)
        for column in range(32)
        if not np.array_equal(tile(a, row, column), tile(b, row, column))
    }


def lane_of(column: int) -> int:
    return (column - FIRST_LANE) // 2


def sprite_ys(nes: NES, symbols: dict[str, int]) -> list[int]:
    return [nes[symbols["oam"] + 4 * n] for n in range(MOWER_SPRITES)]


@pytest.fixture(scope="module")
def two_cycles(symbols: dict[str, int]) -> dict:
    """Two whole mows and regrowths with the speed byte raised, watched every frame."""
    nes = boot()
    seen: dict = {"boot": nes.step().copy(), "holds": [], "regrown": [], "wrapped": 0}
    nes[symbols["pace"]] = 1
    nes[symbols["tick"]] = 1
    state = MOWING
    for _ in range(12_000):
        frame = nes.step()
        previous, state = state, nes[symbols["state"]]
        if nes[symbols["mower_y"]] >= 128:
            # Near the bottom edge, no sprite may come out at the top of the screen.
            seen["wrapped"] += sum(y < 128 for y in sprite_ys(nes, symbols))
        if previous == MOWING and state == HOLDING:
            frame = nes.step(frames=5)  # let the last queued tiles be written
            seen["holds"].append(frame.copy())
            seen["hold_sprites"] = sprite_ys(nes, symbols)
        if previous == GROWING and state == MOWING:
            seen["regrown"].append(nes.step(frames=2).copy())
            if len(seen["regrown"]) == 2:
                break
    seen["queue_peak"] = nes[symbols["queue_peak"]]
    return seen


def test_shadow_sprite_table_is_at_0200(symbols: dict[str, int]) -> None:
    assert symbols["oam"] == 0x0200  # ADR 0009


def test_the_mower_drives_with_no_input(symbols: dict[str, int]) -> None:
    nes = boot()
    x, y = position(nes, symbols)
    nes.step(frames=120)
    new_x, new_y = position(nes, symbols)
    assert new_x == x
    assert new_y < y, "the first lane is driven up the screen"


def test_the_controller_changes_nothing(symbols: dict[str, int]) -> None:
    idle, pressed = boot(), boot()
    pressed.controller = 0xFF  # every button held
    a = idle.step(frames=300)
    b = pressed.step(frames=300)
    assert position(idle, symbols) == position(pressed, symbols)
    assert np.array_equal(a, b)


def test_the_grass_behind_the_mower_changes(symbols: dict[str, int]) -> None:
    nes = boot()
    nes[symbols["pace"]] = 1
    nes[symbols["tick"]] = 1
    before = nes.step().copy()
    while nes[symbols["mower_x"]] < COURSE.start_x + 16:  # until it is in the next lane
        nes.step()
    after = nes.step(frames=2)
    first_lane = {(row, column) for row, column in GRASS if lane_of(column) == 0}
    mower_free = {cell for cell in changed(before, after) if lane_of(cell[1]) != 1}
    assert mower_free == first_lane


def test_a_whole_mow_changes_every_grass_tile_and_nothing_else(two_cycles: dict) -> None:
    assert changed(two_cycles["boot"], two_cycles["holds"][0]) == set(GRASS)


def test_neighbouring_lanes_are_mowed_in_alternating_tones(two_cycles: dict) -> None:
    mowed = two_cycles["holds"][0]
    tones: dict[int, set[tuple[int, ...]]] = {}
    for (row, column), number in zip(
        (divmod(n, 32) for n in range(960)), COURSE.tiles, strict=True
    ):
        if number == 1 and not (row in (5, 6) and column == COURSE.flag_x // 8):
            colours = {tuple(int(v) for v in p) for p in tile(mowed, row, column).reshape(-1, 3)}
            tones.setdefault(lane_of(column), set()).update(colours)
    assert all(len(colours) == 1 for colours in tones.values()), "one flat tone per lane"
    lanes = sorted(tones)
    assert tones[lanes[0]] != tones[lanes[1]]
    assert [tones[n] for n in lanes] == [tones[lanes[n % 2]] for n in range(len(lanes))]


def test_the_mower_is_off_screen_while_the_stripes_hold(two_cycles: dict) -> None:
    assert all(y >= OFF_SCREEN_Y for y in two_cycles["hold_sprites"])


def test_leaving_the_bottom_never_wraps_to_the_top(two_cycles: dict) -> None:
    assert two_cycles["wrapped"] == 0


def test_the_grass_grows_back_to_how_it_was(two_cycles: dict) -> None:
    assert len(two_cycles["regrown"]) == 2
    for frame in two_cycles["regrown"]:
        assert np.array_equal(frame, two_cycles["boot"])


def test_the_second_cycle_is_the_same_as_the_first(two_cycles: dict) -> None:
    first, second = two_cycles["holds"]
    assert np.array_equal(first, second)


def test_the_tile_queue_stays_within_its_limit(two_cycles: dict) -> None:
    assert 0 < two_cycles["queue_peak"] <= QUEUE_MAX_BYTES
