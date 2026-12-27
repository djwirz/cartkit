"""Tests for tools/mkcourse.py, the golf hole drawing to ROM data (ADR 0013)."""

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


def test_the_real_hole_builds() -> None:
    course = mkcourse.build(COURSE_TXT)
    assert len(course.tiles) == 960
    assert len(course.attributes) == 64
    assert course.legs[0][0] == mkcourse.UP
    assert all(0 < length <= 255 for _, length in course.legs)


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
    legs = mkcourse.route(drawing())
    assert legs == [(mkcourse.UP, 255 - 72), (mkcourse.RIGHT, 16), (mkcourse.DOWN, 255 - 72)]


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
