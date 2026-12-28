"""The mow ROM, run headless (mow-spec section 6). Behaviour only: it drives itself,
ignores the controller, wipes to the tee and back, changes the grass behind it, lets it
grow back, does it all again and keeps its tile queue bounded."""

import itertools
import re
from pathlib import Path

import numpy as np
import pytest
from cynes import NES

import mkcourse
import mkmower

ROOT = Path(__file__).resolve().parent.parent
MOW_ROM = ROOT / "build" / "mow.nes"

SYM_LINE = re.compile(
    r'^sym\s+.*?name="(?P<name>[^"]+)".*?val=(?P<val>0x[0-9A-Fa-f]+)', re.MULTILINE
)

COURSE_TXT = ROOT / "roms" / "mow" / "assets" / "course.txt"
COURSE = mkcourse.build(COURSE_TXT)
LINES = mkcourse.parse(COURSE_TXT.read_text())
TEE_TXT = COURSE_TXT.with_name("tee.txt")
TEE = mkcourse.build_close(TEE_TXT)
TEE_LINES = mkcourse.parse(TEE_TXT.read_text())
# Screen tiles (row, column) that hold grass, of either height, and so can be mowed.
UNCUT = range(mkcourse.UNCUT, mkcourse.LIGHT)
GRASS = [divmod(n, 32) for n, tile in enumerate(COURSE.tiles) if tile in UNCUT]
WATER = {(r, c) for r in range(30) for c in range(32) if LINES[r][c] == "w"}
FIRST_LANE = (COURSE.start_x - 8) // 8  # left tile column of the first lane
TEE_GRASS = [divmod(n, 32) for n, tile in enumerate(TEE.tiles) if tile in UNCUT]
MAP_TEE = {(r, c) for r, c in GRASS if LINES[r][c] == "T"}  # mowed in the close view
OVERVIEW_VIEW, TEE_VIEW = 0, 1
QUEUE_MAX_BYTES = 16 * 3
MOWING, HOLDING, GROWING, PAUSED, WIPING = 0, 1, 2, 3, 4
OFF_SCREEN_Y = 0xEF  # a sprite with this Y byte or more is not drawn
MOWER_SPRITES = max(len(s) for scale in (1, 2) for s in mkmower.frames(scale=scale)[1])
BOXES = mkmower.boxes()

# Two whole cycles are run frame by frame, which takes longer than the usual limit.
pytestmark = pytest.mark.timeout(120)


def read_symbols() -> dict[str, int]:
    dbg = MOW_ROM.with_suffix(".dbg")
    if not MOW_ROM.exists() or not dbg.exists():
        pytest.fail(f"{MOW_ROM} not found: run `make` first (or use `make test`)")
    return {m["name"]: int(m["val"], 16) for m in SYM_LINE.finditer(dbg.read_text())}


@pytest.fixture(scope="module")
def symbols() -> dict[str, int]:
    return read_symbols()


def boot() -> NES:
    nes = NES(str(MOW_ROM))
    nes.step(frames=10)
    return nes


def position(nes: NES, symbols: dict[str, int]) -> tuple[int, int]:
    """Where the mower is: two bytes each way, so that it can be off any side."""
    x, y = (
        int.from_bytes(bytes([nes[symbols[n]], nes[symbols[n + "_hi"]]]), "little", signed=True)
        for n in ("mower_x", "mower_y")
    )
    return x, y


def fast(nes: NES, symbols: dict[str, int]) -> NES:
    nes[symbols["pace"]] = 1
    nes[symbols["tick"]] = 1
    return nes


def run_until(nes: NES, symbols: dict[str, int], state: int, view: int) -> NES:
    for _ in range(12_000):
        if (nes[symbols["state"]], nes[symbols["view"]]) == (state, view):
            return nes
        nes.step()
    raise AssertionError(f"never reached state {state} in view {view}")


def mowing_the_map() -> NES:
    """Booted and run, fast, to where the mower starts on the fairway."""
    symbols = read_symbols()
    return run_until(fast(boot(), symbols), symbols, MOWING, OVERVIEW_VIEW)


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


def changed_outside_sprites(a: np.ndarray, b: np.ndarray) -> set[int]:
    """Tile columns that differ above row 8, where no wipe sprite but the flag stands."""
    flag = {(COURSE.flag_y // 8 + n, COURSE.flag_x // 8) for n in (0, 1)}
    return {column for row, column in changed(a, b) - flag if row < 8}


def lane_of(column: int) -> int:
    return (column - FIRST_LANE) // 2


def sprite_ys(nes: NES, symbols: dict[str, int]) -> list[int]:
    return [nes[symbols["oam"] + 4 * n] for n in range(MOWER_SPRITES)]


@pytest.fixture(scope="module")
def two_cycles(symbols: dict[str, int]) -> dict:
    """Two whole rounds with the speed byte raised, watched every frame."""
    nes = boot()
    seen: dict = {"boot": nes.step().copy(), "wrapped": 0, "wet": set(), "looks": {}}
    seen |= {"holds": [], "tee_holds": [], "regrown": [], "wipes": [], "highest": 240}
    fast(nes, symbols)
    state = PAUSED
    previous_frame = seen["boot"]
    for _ in range(20_000):
        frame = nes.step().copy()
        previous, state = state, nes[symbols["state"]]
        view = nes[symbols["view"]]
        x, y = position(nes, symbols)
        if state == WIPING:
            if previous != WIPING:
                seen["wipes"].append({"from": previous_frame, "steps": []})
            # Background only: rows the mower and the markers never touch.
            seen["wipes"][-1]["steps"].append(changed_outside_sprites(previous_frame, frame))
        if previous == WIPING and state == MOWING:
            frame = nes.step(frames=2).copy()
            seen["wipes"][-1]["to"] = frame
        if state == MOWING and view == OVERVIEW_VIEW:
            seen["highest"] = min(seen["highest"], y)
            heading = nes[symbols["heading"]]
            left, top, right, bottom = BOXES[heading]
            seen["wet"] |= WATER & {
                (row, column)
                for row in range((y + top) // 8, (y + bottom) // 8 + 1)
                for column in range((x + left) // 8, (x + right) // 8 + 1)
            }
            looks = tuple(
                (nes[symbols["oam"] + 4 * n + 1], nes[symbols["oam"] + 4 * n + 2])
                for n in range(MOWER_SPRITES)
                if nes[symbols["oam"] + 4 * n] < OFF_SCREEN_Y
            )
            if 24 < y < 216:  # fully on screen
                seen["looks"].setdefault(heading, set()).add(looks)
        if state == MOWING and y >= 160:
            # Near the bottom edge, no sprite may come out at the top of the screen.
            seen["wrapped"] += sum(sy < 128 for sy in sprite_ys(nes, symbols))
        if previous == MOWING and state == HOLDING:
            frame = nes.step(frames=5).copy()  # let the last queued tiles be written
            seen["tee_holds" if view == TEE_VIEW else "holds"].append(frame)
            seen["hold_sprites"] = sprite_ys(nes, symbols)
        if previous == GROWING and state == PAUSED:
            seen["regrown"].append(nes.step(frames=2).copy())
            if len(seen["regrown"]) == 2:
                break
        previous_frame = frame
    seen["queue_peak"] = nes[symbols["queue_peak"]]
    return seen


def test_shadow_sprite_table_is_at_0200(symbols: dict[str, int]) -> None:
    assert symbols["oam"] == 0x0200  # ADR 0009


def test_a_round_starts_on_the_overview_and_goes_to_the_tee(symbols: dict[str, int]) -> None:
    nes = boot()
    assert (nes[symbols["state"]], nes[symbols["view"]]) == (PAUSED, OVERVIEW_VIEW)
    run_until(fast(nes, symbols), symbols, WIPING, OVERVIEW_VIEW)
    run_until(nes, symbols, MOWING, TEE_VIEW)


def test_the_mower_drives_with_no_input(symbols: dict[str, int]) -> None:
    nes = mowing_the_map()
    x, y = position(nes, symbols)
    nes.step(frames=40)
    new_x, new_y = position(nes, symbols)
    assert new_x == x
    assert new_y < y, "the first lane is driven up the screen"


def test_the_controller_changes_nothing(symbols: dict[str, int]) -> None:
    idle, pressed = boot(), boot()
    pressed.controller = 0xFF  # every button held
    a = idle.step(frames=700)
    b = pressed.step(frames=700)
    assert position(idle, symbols) == position(pressed, symbols)
    assert np.array_equal(a, b)


def test_the_grass_behind_the_mower_changes(symbols: dict[str, int]) -> None:
    nes = mowing_the_map()
    before = nes.step(frames=2).copy()
    while position(nes, symbols)[0] < COURSE.start_x + 16:  # until it is in the next lane
        nes.step()
    after = nes.step(frames=2)
    near_shore = [(row, column) for row, column in GRASS if LINES[row][column] == "g"]
    first_lane = {(row, column) for row, column in near_shore if lane_of(column) == 0}
    mower_free = {cell for cell in changed(before, after) if lane_of(cell[1]) != 1}
    assert mower_free == first_lane


def test_each_wipe_replaces_the_screen_a_strip_at_a_time(two_cycles: dict) -> None:
    assert len(two_cycles["wipes"]) == 4  # to the tee and back, twice
    for wipe in two_cycles["wipes"]:
        strips = [step for step in wipe["steps"] if step]
        assert all(max(step) - min(step) <= 1 for step in strips), "two columns at most"
        assert [min(step) // 2 for step in strips] == sorted(min(s) // 2 for s in strips)


def test_the_wipes_end_on_the_whole_new_screen(two_cycles: dict) -> None:
    to_tee, back = two_cycles["wipes"][:2]
    # The tee view is uncut, then mowed; the overview comes back with the tee striped.
    assert changed(back["from"], two_cycles["tee_holds"][0]) == set()
    assert changed(two_cycles["boot"], back["to"]) >= MAP_TEE
    assert changed(to_tee["from"], two_cycles["boot"]) == set()


def test_every_tee_grass_tile_is_striped_in_wide_lanes(two_cycles: dict) -> None:
    to_tee = two_cycles["wipes"][0]["to"]
    mowed = two_cycles["tee_holds"][0]
    # A marker hides the flecks of the tile it stands on, so that one can look unchanged.
    markers = {(y // 8, x // 8) for x, y in TEE.markers}
    assert changed(to_tee, mowed) - markers == set(TEE_GRASS) - markers
    tones: dict[int, set[tuple[int, ...]]] = {}
    for row, column in ((r, c) for r, c in TEE_GRASS if TEE.tiles[r * 32 + c] == mkcourse.UNCUT):
        if TEE_LINES[row][column] != "o":
            tones.setdefault(column // 4, set()).update(colours_of(mowed, row, column))
    assert len(tones) == 6
    assert all(len(colours) == 1 for colours in tones.values()), "one flat tone per lane"
    for a, b in itertools.pairwise(sorted(tones)):
        assert tones[a] != tones[b]


def test_the_map_mower_leaves_the_tee_stripes_alone(two_cycles: dict) -> None:
    back = two_cycles["wipes"][1]["to"]
    assert not MAP_TEE & changed(back, two_cycles["holds"][0])


def test_a_whole_mow_changes_every_grass_tile_and_nothing_else(two_cycles: dict) -> None:
    # From the uncut overview at boot to the end of the round, the tee included.
    assert changed(two_cycles["boot"], two_cycles["holds"][0]) == set(GRASS)


def colours_of(frame: np.ndarray, row: int, column: int) -> set[tuple[int, ...]]:
    return {tuple(map(int, p)) for p in tile(frame, row, column).reshape(-1, 3)}


def full_tiles(number: int) -> list[tuple[int, int]]:
    """Whole (not rounded) grass tiles of one height, away from the flag."""
    flag = (COURSE.flag_y // 8, COURSE.flag_x // 8)
    cells = [divmod(n, 32) for n, tile in enumerate(COURSE.tiles) if tile == number]
    return [(r, c) for r, c in cells if not (c == flag[1] and abs(r - flag[0]) <= 1)]


def test_the_fairway_is_mowed_in_alternating_upright_stripes(two_cycles: dict) -> None:
    mowed = two_cycles["holds"][0]
    tones: dict[int, set[tuple[int, ...]]] = {}
    for row, column in full_tiles(mkcourse.UNCUT):
        tones.setdefault(lane_of(column), set()).update(colours_of(mowed, row, column))
    assert all(len(colours) == 1 for colours in tones.values()), "one flat tone per lane"
    for a, b in itertools.pairwise(sorted(tones)):
        assert tones[a] != tones[b]


def test_the_green_is_mowed_in_alternating_diagonal_stripes(two_cycles: dict) -> None:
    mowed = two_cycles["holds"][0]
    bands: dict[int, set[tuple[int, ...]]] = {}
    split = 0
    for row, column in full_tiles(mkcourse.UNCUT_GREEN):
        if (row + column) % 2 == 0:  # wholly inside one stripe
            bands.setdefault((row + column) // 2, set()).update(colours_of(mowed, row, column))
        else:  # half in one stripe, half in the next
            pixels = tile(mowed, row, column)
            assert len(colours_of(mowed, row, column)) == 2
            assert not np.array_equal(pixels[0, 0], pixels[7, 7])
            split += 1
    assert split > 0
    assert all(len(colours) == 1 for colours in bands.values()), "one flat tone per stripe"
    for a, b in itertools.pairwise(sorted(bands)):
        assert bands[a] != bands[b]
    light_fairway = max(sum(map(sum, colours_of(mowed, r, c))) for r, c in full_tiles(1))
    assert max(sum(map(sum, colours)) for colours in bands.values()) > light_fairway


def test_the_mower_faces_all_six_ways_and_walks(two_cycles: dict) -> None:
    looks = two_cycles["looks"]
    assert sorted(looks) == list(range(6))
    assert all(len(steps) == 2 for steps in looks.values()), "two walking steps"
    assert len(set().union(*looks.values())) == 12, "and no two headings look alike"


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
