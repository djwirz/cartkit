"""The mow ROM, run headless (mow-spec section 6). Behaviour only: it drives itself,
ignores the controller, changes the grass behind it, lets it grow back, does it all
again and keeps its tile queue bounded."""

import re
from pathlib import Path

import numpy as np
import pytest
from cynes import NES

ROOT = Path(__file__).resolve().parent.parent
MOW_ROM = ROOT / "build" / "mow.nes"

SYM_LINE = re.compile(
    r'^sym\s+.*?name="(?P<name>[^"]+)".*?val=(?P<val>0x[0-9A-Fa-f]+)', re.MULTILINE
)

# Screen rectangle of the fairway: tiles 4-27 across and 3-26 down.
LEFT, TOP, SIZE, LANE = 32, 24, 192, 16
LANES = SIZE // LANE
SAMPLE_Y = 120  # mid fairway, away from where the mower parks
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


def lane_colour(frame: np.ndarray, lane: int) -> set[tuple[int, ...]]:
    """The colours in a small block in the middle of a lane."""
    x = LEFT + lane * LANE + 4
    block = frame[SAMPLE_Y : SAMPLE_Y + 8, x : x + 8]
    return {tuple(int(v) for v in pixel) for pixel in block.reshape(-1, 3)}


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
    after = nes.step(frames=200)
    assert lane_colour(after, 0) != lane_colour(before, 0)
    assert lane_colour(after, 1) == lane_colour(before, 1), "not mowed yet"


def test_a_whole_mow_leaves_alternating_stripes(two_cycles: dict) -> None:
    mowed = two_cycles["holds"][0]
    colours = [lane_colour(mowed, lane) for lane in range(LANES)]
    assert all(len(c) == 1 for c in colours), "a mowed lane is one flat tone"
    assert colours[0] != colours[1]
    assert colours == [colours[lane % 2] for lane in range(LANES)]
    for lane in range(LANES):
        assert colours[lane] != lane_colour(two_cycles["boot"], lane)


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
