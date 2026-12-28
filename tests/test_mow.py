"""The mow ROM, run headless (mow-spec section 6). Behaviour only: it drives itself,
ignores the controller, changes the grass behind it, lets it grow back, does it all
again and keeps its tile queue bounded."""

import itertools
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

COURSE_TXT = ROOT / "roms" / "mow" / "assets" / "course.txt"
COURSE = mkcourse.build(COURSE_TXT)
LINES = mkcourse.parse(COURSE_TXT.read_text())
# Screen tiles (row, column) that hold grass, of either height, and so can be mowed.
UNCUT = range(mkcourse.UNCUT, mkcourse.LIGHT)
GRASS = [divmod(n, 32) for n, tile in enumerate(COURSE.tiles) if tile in UNCUT]
WATER = {(r, c) for r in range(30) for c in range(32) if LINES[r][c] == "w"}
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
    seen["wet"], seen["highest"] = set(), 240
    nes[symbols["pace"]] = 1
    nes[symbols["tick"]] = 1
    state = MOWING
    for _ in range(12_000):
        frame = nes.step()
        previous, state = state, nes[symbols["state"]]
        if state == MOWING:
            x, y = position(nes, symbols)
            seen["highest"] = min(seen["highest"], y)
            # The mower's picture: 16 wide, from 8 above its position to 15 below.
            seen["wet"] |= WATER & {
                (row, column)
                for row in range((y - 8) // 8, (y + 15) // 8 + 1)
                for column in range((x - 8) // 8, (x + 7) // 8 + 1)
            }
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
    near_shore = [(row, column) for row, column in GRASS if LINES[row][column] == "g"]
    first_lane = {(row, column) for row, column in near_shore if lane_of(column) == 0}
    mower_free = {cell for cell in changed(before, after) if lane_of(cell[1]) != 1}
    assert mower_free == first_lane


def test_a_whole_mow_changes_every_grass_tile_and_nothing_else(two_cycles: dict) -> None:
    assert changed(two_cycles["boot"], two_cycles["holds"][0]) == set(GRASS)


def test_neighbouring_lanes_are_mowed_in_alternating_tones(two_cycles: dict) -> None:
    mowed = two_cycles["holds"][0]
    flag = (COURSE.flag_y // 8, COURSE.flag_x // 8)
    seen = []
    for full_tile in (mkcourse.UNCUT, mkcourse.UNCUT_GREEN):
        tones: dict[int, set[tuple[int, ...]]] = {}
        for n, number in enumerate(COURSE.tiles):
            row, column = divmod(n, 32)
            near_flag = column == flag[1] and abs(row - flag[0]) <= 1
            if number == full_tile and not near_flag:
                pixels = tile(mowed, row, column).reshape(-1, 3)
                tones.setdefault(lane_of(column), set()).update(tuple(map(int, p)) for p in pixels)
        assert all(len(colours) == 1 for colours in tones.values()), "one flat tone per lane"
        lanes = sorted(tones)
        assert tones[lanes[0]] != tones[lanes[1]]
        assert all(tones[a] != tones[b] for a, b in itertools.pairwise(lanes))
        seen.append(set().union(*tones.values()))
    brightness = [sum(sum(colour) for colour in s) / len(s) for s in seen]
    assert brightness[1] > brightness[0], "the shorter grass of the green is lighter"


def test_the_mower_reaches_the_green_without_crossing_water(two_cycles: dict) -> None:
    assert two_cycles["highest"] < 8 * 8, "it mows up on the island"
    assert two_cycles["wet"] == set()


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
