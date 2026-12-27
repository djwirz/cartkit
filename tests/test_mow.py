"""The mow ROM, run headless (mow-spec section 6). Behaviour only: it drives itself,
ignores the controller, changes the grass behind it and keeps its tile queue bounded."""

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


@pytest.fixture(scope="module")
def full_mow(symbols: dict[str, int]) -> dict:
    """One whole mow with the speed byte raised, shared by the tests that need it."""
    nes = boot()
    before = nes.step().copy()
    nes[symbols["pace"]] = 1
    nes[symbols["tick"]] = 1
    for _ in range(100):
        frame = nes.step(frames=60)
        if nes[symbols["finished"]]:
            break
    after = nes.step(frames=5).copy()
    assert frame is not None
    return {
        "before": before,
        "after": after,
        "finished": nes[symbols["finished"]],
        "queue_peak": nes[symbols["queue_peak"]],
        "parked": position(nes, symbols),
        "later": (nes.step(frames=120).copy(), position(nes, symbols)),
    }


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


def test_a_whole_mow_leaves_alternating_stripes(full_mow: dict) -> None:
    assert full_mow["finished"] == 1
    colours = [lane_colour(full_mow["after"], lane) for lane in range(LANES)]
    assert all(len(c) == 1 for c in colours), "a mowed lane is one flat tone"
    assert colours[0] != colours[1]
    assert colours == [colours[lane % 2] for lane in range(LANES)]
    for lane in range(LANES):
        assert colours[lane] != lane_colour(full_mow["before"], lane)


def test_it_stays_parked_when_done(full_mow: dict) -> None:
    frame, where = full_mow["later"]
    assert where == full_mow["parked"]
    assert np.array_equal(frame, full_mow["after"])


def test_the_tile_queue_stays_within_its_limit(full_mow: dict) -> None:
    assert 0 < full_mow["queue_peak"] <= QUEUE_MAX_BYTES
