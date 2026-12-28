"""Tests for tools/mkcourse.py, the golf hole drawing to ROM data (ADR 0013, 0015, 0016)."""

import itertools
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


def island(bridge: str = "cccc") -> list[str]:
    """A green with water below it and the given bridge across the water."""
    cells = [["."] * 32 for _ in range(30)]
    for row in range(8, 14):
        cells[row][13:19] = "GGGGGG"
    for row in range(22, 26):
        cells[row] = ["w"] * 32
        cells[row][14 : 14 + len(bridge)] = bridge
    return ["".join(row) for row in cells]


def saved(tmp_path: Path, lines: list[str]) -> Path:
    path = tmp_path / "view.txt"
    path.write_text("\n".join(lines) + "\n")
    return path


def test_a_green_is_reached_by_its_bridge_and_mowed_diagonally(tmp_path: Path) -> None:
    view = mkcourse.build_close(saved(tmp_path, island()))
    codes = {code for code, _ in view.legs}
    assert {mkcourse.UP_RIGHT | mkcourse.TRAVEL, mkcourse.DOWN_LEFT | mkcourse.TRAVEL} <= codes
    assert not {mkcourse.UP, mkcourse.DOWN} & codes, "the green is cut by the write list"
    assert view.start_x == 16 * 8
    assert view.events


def test_the_way_to_the_green_must_be_a_bridge(tmp_path: Path) -> None:
    with pytest.raises(mkcourse.CourseError, match="bridge"):
        mkcourse.build_close(saved(tmp_path, island(bridge="wwww")))


def test_the_green_cannot_share_an_area_with_water() -> None:
    with pytest.raises(mkcourse.CourseError, match="cannot share"):
        mkcourse.attribute_table(drawing((2, 2, "G"), (3, 3, "w")))


def test_every_half_of_every_green_tile_ends_up_cut(tmp_path: Path) -> None:
    lines = island()
    view = mkcourse.build_close(saved(tmp_path, lines))
    final = {at: tile for _, at, tile in view.events}
    green = [(r, c) for r in range(30) for c in range(32) if lines[r][c] == "G"]
    assert sorted(final) == [r * 32 + c for r, c in green]
    assert bytes(final.get(n, tile) for n, tile in enumerate(view.tiles)) == mkcourse.striped(
        lines, view.tiles, mkcourse.CLOSE_BAND, close=True
    )
    uncut_somewhere = {mkcourse.green_tile(s, a, b) for s in range(5) for a in range(3)
                       for b in range(3) if mkcourse.UNTOUCHED in (a, b)}  # fmt: skip
    assert not uncut_somewhere & set(final.values())


def test_green_tiles_are_all_different_and_fit_after_the_others() -> None:
    numbers = [mkcourse.green_tile(s, a, b) for s in range(5) for a in range(3) for b in range(3)]
    assert len(set(numbers)) == 45
    assert max(numbers) == mkcourse.MIXED + 29


def test_the_overview_is_striped_one_section_at_a_time() -> None:
    lines = drawing((20, 12, "T"), (20, 13, "T"), (20, 14, "T"), (20, 15, "T"), (2, 2, "G"))
    start = mkcourse.tile_map(lines)
    maps = [start, *mkcourse.done_maps(lines)]
    added = [
        {divmod(n, 32) for n, (a, b) in enumerate(zip(before, after)) if a != b}
        for before, after in itertools.pairwise(maps)
    ]
    assert added[0] == {(20, c) for c in (12, 13, 14, 15)}
    assert added[1] == {(r, c) for r in range(10, 14) for c in range(12, 16)}
    assert added[2] == {(2, 2)}
    assert maps[1][20 * 32 + 13] != maps[1][20 * 32 + 14], "stripes two tiles wide"


@pytest.mark.parametrize("name", mkcourse.VIEWS)
def test_the_real_close_views_build(name: str) -> None:
    view = mkcourse.build_close(COURSE_TXT.with_name(f"{name}.txt"))
    assert len(view.tiles) == 960
    assert view.start_y > 255, "the big mower starts wholly below the screen"
    assert all(0 < length <= 255 for _, length in view.legs)
    assert view.events == sorted(view.events, key=lambda event: event[0])
    assert bool(view.events) == (name == "green")


def test_the_walks_join_the_sections_without_mowing() -> None:
    lines = mkcourse.parse(COURSE_TXT.read_text())
    first, second = mkcourse.walks(lines)
    for walk, start, end in ((first, "T", "g"), (second, "g", "GF")):
        assert lines[walk.start_y // 8][walk.start_x // 8] in start
        x, y = walk.start_x, walk.start_y
        for code, length in walk.legs:
            assert code & mkcourse.TRAVEL
            dx, dy = mkcourse.STEPS[code & ~mkcourse.TRAVEL]
            x, y = x + dx * length, y + dy * length
        assert lines[y // 8][x // 8] in end


def test_the_real_hole_builds() -> None:
    course = mkcourse.build(COURSE_TXT)
    assert len(course.tiles) == 960
    assert len(course.attributes) == 64
    assert len(course.done) == 3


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


def lanes_drawing(*marks: tuple[int, int, str]) -> list[str]:
    """A patch of grass two close-view lanes wide, plus the given marks."""
    cells = [["."] * 32 for _ in range(30)]
    for row in range(10, 14):
        cells[row][12:20] = "gggggggg"
    for row, column, char in marks:
        cells[row][column] = char
    return ["".join(row) for row in cells]


def test_the_route_goes_up_across_and_back_off_the_bottom(tmp_path: Path) -> None:
    view = mkcourse.build_close(saved(tmp_path, lanes_drawing()))
    assert view.events == []
    codes = [code for code, _ in view.legs]
    travel = mkcourse.TRAVEL
    assert codes == [
        mkcourse.UP | travel,  # up to the foot of the grass
        mkcourse.UP,
        mkcourse.RIGHT | travel,
        mkcourse.DOWN,
        mkcourse.DOWN | travel,  # and drive off
    ]
    assert (mkcourse.RIGHT | travel, 32) in view.legs


def test_a_route_through_water_is_refused(tmp_path: Path) -> None:
    with pytest.raises(mkcourse.CourseError, match="drive over"):
        mkcourse.build_close(saved(tmp_path, lanes_drawing((20, 14, "w"))))


@pytest.mark.parametrize(
    "text, message",
    [("g\n", "30 lines"), ("\n".join(["x" * 32] * 30), "unknown character")],
)
def test_bad_drawings_are_refused(text: str, message: str) -> None:
    with pytest.raises(mkcourse.CourseError, match=message):
        mkcourse.parse(text)
