"""The mow ROM, run headless (mow-spec section 6). Behaviour only: it drives itself,
ignores the controller, wipes to each section and back, stripes the grass it drives over,
lets it grow back, does it all again and keeps its tile queue bounded."""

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

ASSETS = ROOT / "roms" / "mow" / "assets"
COURSE = mkcourse.build(ASSETS / "course.txt")
NAMES = ("tee", "fairway", "green")  # views 1, 2 and 3
VIEWS = {name: mkcourse.build_close(ASSETS / f"{name}.txt") for name in NAMES}
LINES = {name: mkcourse.parse((ASSETS / f"{name}.txt").read_text()) for name in NAMES}
OVERVIEW_LINES = mkcourse.parse((ASSETS / "course.txt").read_text())
OVERVIEW_WATER = {(r, c) for r in range(30) for c in range(32) if OVERVIEW_LINES[r][c] == "w"}
# Screen tiles (row, column) that hold grass, of either height, and so can be mowed.
UNCUT = range(mkcourse.UNCUT, mkcourse.LIGHT)


def cells(tiles: bytes, wanted=UNCUT) -> set[tuple[int, int]]:
    return {divmod(n, 32) for n, tile in enumerate(tiles) if tile in wanted}


def of_kind(lines: list[str], kinds: str) -> set[tuple[int, int]]:
    return {(r, c) for r in range(30) for c in range(32) if lines[r][c] in kinds}


QUEUE_MAX_BYTES = 16 * 3
MOWING, HOLDING, GROWING, PAUSED, WIPING, WALKING = 0, 1, 2, 3, 4, 5
FALLING, NIGHT, DAWNING = 6, 7, 8
OVERVIEW, TEE, FAIRWAY, GREEN = 0, 1, 2, 3
OFF_SCREEN_Y = 0xEF  # a sprite with this Y byte or more is not drawn
MOWER_SPRITES = max(len(s) for scale in (1, 2) for s in mkmower.frames(scale=scale)[1])
BOXES = mkmower.boxes(scale=2)
SMALL_BOXES = mkmower.boxes()

# Two whole cycles are run frame by frame: about 45 s on a quiet Mac, nearly all of it
# emulation. The same room for a busy machine as the usual limit gives (pyproject.toml).
pytestmark = pytest.mark.timeout(600)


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


def mowing(view: int) -> NES:
    """Booted and run, fast, to where the mower starts in a view."""
    symbols = read_symbols()
    return run_until(fast(boot(), symbols), symbols, MOWING, view)


def tile(frame: np.ndarray, row: int, column: int) -> np.ndarray:
    return frame[row * 8 : row * 8 + 8, column * 8 : column * 8 + 8]


def changed(a: np.ndarray, b: np.ndarray) -> set[tuple[int, int]]:
    """The screen tiles (row, column) that look different in two frames."""
    differs = (a != b).any(axis=2).reshape(30, 8, 32, 8).any(axis=(1, 3))
    return {(int(row), int(column)) for row, column in zip(*np.nonzero(differs), strict=True)}


def under(x: int, y: int, box: tuple[int, int, int, int]) -> set[tuple[int, int]]:
    """The screen tiles a mower's picture covers."""
    left, top, right, bottom = box
    return {
        (row, column)
        for row in range((y + top) // 8, (y + bottom) // 8 + 1)
        for column in range((x + left) // 8, (x + right) // 8 + 1)
    }


# Where the small mower stands at the end of the last walk, on the green.
ARRIVED = under(
    COURSE.walks[-1].start_x,
    mkcourse.middle(OVERVIEW_LINES, "GF")[1],
    SMALL_BOXES[0],
)


def changed_outside_sprites(a: np.ndarray, b: np.ndarray) -> set[int]:
    """Tile columns that differ above row 8, where no wipe sprite but a flag stands and
    only the small mower, arriving on the green, can vanish."""
    flags = {(y // 8 + n, x // 8) for x, y in (COURSE.flag, VIEWS["green"].flag) for n in (0, 1)}
    return {column for row, column in changed(a, b) - flags - ARRIVED if row < 8}


def sprite_ys(nes: NES, symbols: dict[str, int]) -> list[int]:
    return [nes[symbols["oam"] + 4 * n] for n in range(MOWER_SPRITES)]


@pytest.fixture(scope="module")
def two_cycles(symbols: dict[str, int]) -> dict:
    """Two whole rounds with the speed byte raised, watched every frame."""
    nes = boot()
    seen: dict = {"boot": nes.step().copy(), "wrapped": 0, "wet": set(), "looks": {}}
    seen |= {"rounds": [], "regrown": [], "wipes": [], "walks": [], "finished": [], "sky": []}
    water = {view: of_kind(LINES[name], "w") for view, name in enumerate(NAMES, 1)}
    fast(nes, symbols)
    state = PAUSED
    previous_frame = seen["boot"]
    done: dict = {}  # view -> the frame once mowed, for the round being run
    for _ in range(30_000):
        frame = nes.step().copy()
        previous, state = state, nes[symbols["state"]]
        view = nes[symbols["view"]]
        x, y = position(nes, symbols)
        if state == WIPING:
            if previous != WIPING:
                seen["wipes"].append({"from": previous_frame, "steps": []})
            seen["wipes"][-1]["steps"].append(changed_outside_sprites(previous_frame, frame))
        if previous == WIPING and state != WIPING:
            frame = nes.step(frames=2).copy()
            seen["wipes"][-1]["to"] = frame
        if state == WALKING:
            if previous != WALKING:
                seen["walks"].append({"from": previous_frame, "path": [], "queued": 0})
            walk = seen["walks"][-1]
            walk["path"].append((x, y))
            walk["queued"] = max(walk["queued"], nes[symbols["queue_len"]])
            walk["to"] = frame
            seen["wet"] |= OVERVIEW_WATER & under(x, y, SMALL_BOXES[nes[symbols["heading"]]])
        if state == MOWING:
            heading = nes[symbols["heading"]]
            left, top, right, bottom = BOXES[heading]
            seen["wet"] |= water[view] & {
                (row, column)
                for row in range((y + top) // 8, (y + bottom) // 8 + 1)
                for column in range((x + left) // 8, (x + right) // 8 + 1)
            }
            looks = tuple(
                (nes[symbols["oam"] + 4 * n + 1], nes[symbols["oam"] + 4 * n + 2])
                for n in range(MOWER_SPRITES)
                if nes[symbols["oam"] + 4 * n] < OFF_SCREEN_Y
            )
            if 40 < y < 200:  # fully on screen
                seen["looks"].setdefault(heading, set()).add(looks)
            if y >= 200:  # near the bottom edge, nothing may come out at the top
                seen["wrapped"] += sum(sy < 128 for sy in sprite_ys(nes, symbols))
        if previous == MOWING and state == HOLDING:
            frame = nes.step(frames=5).copy()  # let the last queued tiles be written
            done[view] = frame
            seen["hold_sprites"] = sprite_ys(nes, symbols)
        if previous == WIPING and state == HOLDING:  # the finished hole
            seen["rounds"].append(done)
            seen["finished"].append(sprite_ys(nes, symbols))
            done = {}
        # The overview after the last section: each stretch of one state, and its last frame.
        if view == OVERVIEW and state in (HOLDING, FALLING, NIGHT, GROWING, DAWNING):
            if not seen["sky"] or seen["sky"][-1][0] != state:
                seen["sky"].append([state, frame])
            seen["sky"][-1][1] = frame
        if previous == DAWNING and state == PAUSED:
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
    assert (nes[symbols["state"]], nes[symbols["view"]]) == (PAUSED, OVERVIEW)
    run_until(fast(nes, symbols), symbols, WIPING, OVERVIEW)
    run_until(nes, symbols, MOWING, TEE)


def test_the_mower_drives_with_no_input(symbols: dict[str, int]) -> None:
    nes = mowing(TEE)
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
    nes = mowing(TEE)
    before = nes.step(frames=2).copy()
    start = VIEWS["tee"].start_x
    while position(nes, symbols)[0] < start + 32:  # until it is in the next lane
        nes.step()
    after = nes.step(frames=2)
    first = (start - 16) // 8
    lane = {(r, c) for r, c in cells(VIEWS["tee"].tiles) if first <= c < first + 4}
    markers = {(y // 8, x // 8) for x, y in VIEWS["tee"].markers}
    mowed = {(r, c) for r, c in changed(before, after) if not first + 4 <= c < first + 8}
    assert mowed - markers == lane - markers


def test_a_round_is_six_wipes_a_strip_at_a_time(two_cycles: dict) -> None:
    assert len(two_cycles["wipes"]) == 12
    for wipe in two_cycles["wipes"]:
        strips = [step for step in wipe["steps"] if step]
        assert all(max(step) - min(step) <= 1 for step in strips), "two columns at most"
        assert [min(step) // 2 for step in strips] == sorted(min(s) // 2 for s in strips)


@pytest.mark.parametrize("view, name", list(enumerate(NAMES, 1)))
def test_every_grass_tile_of_a_close_view_is_cut_and_nothing_else(
    two_cycles: dict, view: int, name: str
) -> None:
    close = VIEWS[name]
    uncut = two_cycles["wipes"][2 * (view - 1)]["to"]
    mowed = two_cycles["rounds"][0][view]
    # A marker or flag hides the flecks under it, so its tiles can look unchanged.
    stood_on = {(y // 8, x // 8) for x, y in close.markers}
    if close.flag:
        stood_on |= {(close.flag[1] // 8 + n, close.flag[0] // 8) for n in (0, 1)}
    assert changed(uncut, mowed) - stood_on == cells(close.tiles) - stood_on


def colours_of(frame: np.ndarray, row: int, column: int) -> set[tuple[int, ...]]:
    return {tuple(map(int, p)) for p in tile(frame, row, column).reshape(-1, 3)}


@pytest.mark.parametrize("view, name", [(TEE, "tee"), (FAIRWAY, "fairway")])
def test_the_tee_and_fairway_are_striped_in_wide_upright_lanes(
    two_cycles: dict, view: int, name: str
) -> None:
    mowed = two_cycles["rounds"][0][view]
    tones: dict[int, set[tuple[int, ...]]] = {}
    for row, column in cells(VIEWS[name].tiles, (mkcourse.UNCUT,)):
        if LINES[name][row][column] != "o":
            tones.setdefault(column // 4, set()).update(colours_of(mowed, row, column))
    assert len(tones) == 6
    assert all(len(colours) == 1 for colours in tones.values()), "one flat tone per lane"
    for a, b in itertools.pairwise(sorted(tones)):
        assert tones[a] != tones[b]


def test_the_green_is_striped_in_wide_diagonals(two_cycles: dict) -> None:
    mowed = two_cycles["rounds"][0][GREEN]
    flag = VIEWS["green"].flag
    bands: dict[int, set[tuple[int, ...]]] = {}
    split = 0
    for row, column in cells(VIEWS["green"].tiles, (mkcourse.UNCUT_GREEN,)):
        if column == flag[0] // 8 and row - flag[1] // 8 in (0, 1):
            continue
        # A stripe is 4 tiles of row + column; its edges run along tile diagonals.
        if (row + column) % 4 == 3:
            split += len(colours_of(mowed, row, column)) == 2
        else:
            bands.setdefault((row + column) // 4, set()).update(colours_of(mowed, row, column))
    assert split > 0
    assert all(len(colours) == 1 for colours in bands.values()), "one flat tone per stripe"
    for a, b in itertools.pairwise(sorted(bands)):
        assert bands[a] != bands[b]


def test_the_overview_shows_the_sections_done_so_far(two_cycles: dict) -> None:
    backs = [two_cycles["wipes"][n]["to"] for n in (1, 3, 5)]
    standing = [under(w.start_x, w.start_y, SMALL_BOXES[0]) for w in COURSE.walks] + [set()]
    shown: set[tuple[int, int]] = set()
    for back, kind, mower in zip(backs, "TgG", standing, strict=True):
        shown |= of_kind(OVERVIEW_LINES, kind + ("F" if kind == "G" else ""))
        flag = {(COURSE.flag[1] // 8 + n, COURSE.flag[0] // 8) for n in (0, 1)}
        assert changed(two_cycles["boot"], back) - flag - mower == shown - flag - mower


def test_the_mower_walks_to_the_next_section(two_cycles: dict) -> None:
    walks = two_cycles["walks"]
    assert len(walks) == 4  # to the fairway and to the green, twice
    for walk, kinds in zip(walks, ("g", "GF") * 2, strict=True):
        x, y = walk["path"][-1]
        assert OVERVIEW_LINES[y // 8][x // 8] in kinds
    assert all(w["path"][-1][1] < w["path"][0][1] for w in walks), "up the hole"


def test_walking_cuts_nothing(two_cycles: dict) -> None:
    for walk in two_cycles["walks"]:
        assert walk["queued"] == 0
        ends = (walk["path"][0], walk["path"][-1])
        mower = set().union(*(under(x, y, SMALL_BOXES[0]) for x, y in ends))
        assert changed(walk["from"], walk["to"]) <= mower


def test_nobody_stands_on_the_finished_hole(two_cycles: dict) -> None:
    assert all(y >= OFF_SCREEN_Y for ys in two_cycles["finished"] for y in ys)


def test_the_mower_faces_every_way_it_drives_and_walks(two_cycles: dict) -> None:
    looks = two_cycles["looks"]
    assert sorted(looks) == list(range(6))
    assert all(len(steps) >= 2 for steps in looks.values()), "two walking steps"


def test_the_mower_never_drives_over_water(two_cycles: dict) -> None:
    assert two_cycles["wet"] == set()


def test_the_mower_is_off_screen_while_the_stripes_hold(two_cycles: dict) -> None:
    assert all(y >= OFF_SCREEN_Y for y in two_cycles["hold_sprites"])


def test_leaving_the_bottom_never_wraps_to_the_top(two_cycles: dict) -> None:
    assert two_cycles["wrapped"] == 0


def test_the_grass_grows_back_to_how_it_was(two_cycles: dict) -> None:
    assert len(two_cycles["regrown"]) == 2
    for frame in two_cycles["regrown"]:
        assert np.array_equal(frame, two_cycles["boot"])


def test_the_second_round_is_the_same_as_the_first(two_cycles: dict) -> None:
    first, second = two_cycles["rounds"]
    assert sorted(first) == sorted(second) == [TEE, FAIRWAY, GREEN]
    assert all(np.array_equal(first[view], second[view]) for view in first)


def test_the_tile_queue_stays_within_its_limit(two_cycles: dict) -> None:
    assert 0 < two_cycles["queue_peak"] <= QUEUE_MAX_BYTES


def edges(frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Where one colour meets another, across and down."""
    return (frame[:, 1:] != frame[:, :-1]).any(axis=2), (frame[1:] != frame[:-1]).any(axis=2)


def brightness(frame: np.ndarray) -> float:
    """Average luminance: to the eye green is far brighter than blue."""
    return float((frame @ np.array([0.21, 0.72, 0.07])).mean())


def colours_in(frame: np.ndarray) -> set[tuple[int, ...]]:
    return {tuple(map(int, c)) for c in np.unique(frame.reshape(-1, 3), axis=0)}


def test_the_finished_hole_goes_from_day_to_night_and_back(two_cycles: dict) -> None:
    states = [state for state, _ in two_cycles["sky"]]
    assert states == [HOLDING, FALLING, NIGHT, GROWING, DAWNING] * 2
    day, dusk, night, grown, dawn = (frame for _, frame in two_cycles["sky"][:5])
    assert brightness(day) > brightness(dusk) > brightness(night)
    assert colours_in(grown) <= colours_in(night), "the grass grows back in the dark"
    assert colours_in(dawn) <= colours_in(dusk), "and dawn is the same step as dusk"


def test_night_is_the_same_hole_in_other_colours(two_cycles: dict) -> None:
    day, dusk, night = (frame for _, frame in two_cycles["sky"][:3])
    for darker in (dusk, night):
        for in_dark, by_day in zip(edges(darker), edges(day), strict=True):
            assert not (in_dark & ~by_day).any(), "no new shapes"
        assert edges(darker)[0].sum() > edges(day)[0].sum() * 0.8, "and they can be seen"


def test_only_the_finished_hole_is_dark(two_cycles: dict) -> None:
    rough = two_cycles["boot"][-1, 0]
    frames = [frame for done in two_cycles["rounds"] for frame in done.values()]
    frames += [wipe[end] for wipe in two_cycles["wipes"] for end in ("from", "to")]
    frames += [walk["to"] for walk in two_cycles["walks"]]
    assert all((frame == rough).all(axis=2).any() for frame in frames)
