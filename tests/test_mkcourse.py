"""Tests for tools/mkcourse.py, the golf hole drawing to ROM data (ADR 0013, 0015, 0016)."""

from pathlib import Path

import pytest

import mkcourse

COURSE_TXT = Path(__file__).resolve().parent.parent / "roms" / "mow" / "assets" / "course.txt"


def drawing(*marks: tuple[int, int, str]) -> list[str]:
    """A blank hole with a 4x4 patch of grass (two lanes), plus the given marks."""
    cells = [["."] * 32 for _ in range(30)]
    for row in range(10, 14):
        for column in range(12, 16):
            cells[row][column] = "g"
    for row, column, char in marks:
        cells[row][column] = char
    return ["".join(row) for row in cells]


def island(bridge: str = "cc") -> list[str]:
    """Fairway below, green above, water between with the given bridge across it."""
    cells = [["."] * 32 for _ in range(30)]
    for row in range(4, 8):
        cells[row][12:16] = "GGGG"
    for row in range(14, 18):
        cells[row] = ["w"] * 32
        cells[row][14 : 14 + len(bridge)] = bridge
    for row in range(21, 25):
        cells[row][12:16] = "gggg"
    return ["".join(row) for row in cells]


def test_the_route_mows_the_fairway_then_crosses_the_bridge_to_the_green() -> None:
    legs, events = mkcourse.route(island())
    cutting = [code for code, _ in legs if code in (mkcourse.UP, mkcourse.DOWN)]
    assert cutting == [mkcourse.UP, mkcourse.DOWN]  # the fairway; the green is by events
    assert (mkcourse.RIGHT | mkcourse.TRAVEL, 16) in legs  # over to the bridge
    diagonals = {mkcourse.UP_RIGHT | mkcourse.TRAVEL, mkcourse.DOWN_LEFT | mkcourse.TRAVEL}
    assert diagonals <= {code for code, _ in legs}
    assert events


def test_the_way_to_the_green_must_be_a_bridge() -> None:
    with pytest.raises(mkcourse.CourseError, match="bridge"):
        mkcourse.route(island(bridge="ww"))


def test_the_green_cannot_share_an_area_with_water() -> None:
    with pytest.raises(mkcourse.CourseError, match="cannot share"):
        mkcourse.attribute_table(drawing((2, 2, "G"), (3, 3, "w")))


def test_every_half_of_every_green_tile_ends_up_cut() -> None:
    lines = island()
    _, events = mkcourse.route(lines)
    final = {at: tile for _, at, tile in events}
    green = [(r, c) for r in range(30) for c in range(32) if lines[r][c] == "G"]
    assert sorted(final) == [r * 32 + c for r, c in green]
    uncut_somewhere = {mkcourse.green_tile(s, a, b) for s in range(5) for a in range(3)
                       for b in range(3) if mkcourse.UNTOUCHED in (a, b)}  # fmt: skip
    assert not uncut_somewhere & set(final.values())


def test_green_tiles_are_all_different_and_fit_after_the_others() -> None:
    numbers = [mkcourse.green_tile(s, a, b) for s in range(5) for a in range(3) for b in range(3)]
    assert len(set(numbers)) == 45
    assert max(numbers) == mkcourse.MIXED + 29


def test_the_overview_tee_is_left_for_its_close_view() -> None:
    lines = drawing((20, 12, "T"), (20, 13, "T"), (20, 14, "T"), (20, 15, "T"))
    assert mkcourse.lanes(lines, "g") == mkcourse.lanes(drawing(), "g")
    done = mkcourse.done_tiles(lines)
    differs = [n for n, (a, b) in enumerate(zip(done, mkcourse.tile_map(lines))) if a != b]
    assert differs == [20 * 32 + c for c in (12, 13, 14, 15)]
    assert done[20 * 32 + 13] != done[20 * 32 + 14], "stripes as wide as a lane"


def test_the_real_tee_builds() -> None:
    tee = mkcourse.build_close(COURSE_TXT.with_name("tee.txt"))
    assert len(tee.tiles) == 960
    assert len(tee.markers) == 2
    assert tee.start_y > 255, "the big mower starts wholly below the screen"
    cutting = [code for code, _ in tee.legs if code in (mkcourse.UP, mkcourse.DOWN)]
    assert cutting.count(mkcourse.UP) >= 3


def test_the_real_hole_builds() -> None:
    course = mkcourse.build(COURSE_TXT)
    assert len(course.tiles) == 960
    assert len(course.attributes) == 64
    assert course.legs[0][0] == mkcourse.UP | mkcourse.TRAVEL
    assert all(0 < length <= 255 for _, length in course.legs)
    assert course.events == sorted(course.events, key=lambda event: event[0])
    assert course.events[-1][0] < sum(length for _, length in course.legs)


def test_outer_corners_of_grass_are_rounded() -> None:
    tiles = mkcourse.tile_map(drawing())
    corners = [tiles[10 * 32 + 12], tiles[10 * 32 + 15], tiles[13 * 32 + 12], tiles[13 * 32 + 15]]
    assert corners == [mkcourse.UNCUT + n for n in (1, 2, 3, 4)]
    assert tiles[11 * 32 + 13] == mkcourse.UNCUT


def test_attribute_bits_pick_the_features_palette() -> None:
    # Row 2, column 6 is in the bottom-right quarter of the second 32x32 block.
    table = mkcourse.attribute_table(drawing((2, 6, "w")))
    assert table[1] == 2 << 6
    assert sum(table) == 2 << 6


def test_two_features_in_one_area_are_refused() -> None:
    with pytest.raises(mkcourse.CourseError, match="cannot share"):
        mkcourse.attribute_table(drawing((2, 2, "s"), (3, 3, "w")))


def test_a_lopsided_tree_is_refused() -> None:
    with pytest.raises(mkcourse.CourseError, match="tree"):
        mkcourse.tile_map(drawing((2, 2, "t")))


def test_the_route_goes_up_across_and_back_off_the_bottom() -> None:
    legs, events = mkcourse.route(drawing())
    assert events == []
    assert legs == [
        (mkcourse.UP | mkcourse.TRAVEL, 256 - 112),  # up to the foot of the grass
        (mkcourse.UP, 112 - 79),  # to just past the top of the grass
        (mkcourse.RIGHT | mkcourse.TRAVEL, 16),
        (mkcourse.DOWN, 112 - 79),  # to just past the bottom of the grass
        (mkcourse.DOWN | mkcourse.TRAVEL, 256 - 112),  # and drive off
    ]


def test_a_route_through_water_is_refused() -> None:
    with pytest.raises(mkcourse.CourseError, match="drive over"):
        mkcourse.route(drawing((20, 12, "w")))


@pytest.mark.parametrize(
    "text, message",
    [("g\n", "30 lines"), ("\n".join(["x" * 32] * 30), "unknown character")],
)
def test_bad_drawings_are_refused(text: str, message: str) -> None:
    with pytest.raises(mkcourse.CourseError, match=message):
        mkcourse.parse(text)
