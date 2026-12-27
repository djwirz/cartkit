"""Turn a golf hole drawn as text into what the mow ROM needs (ADR 0013).

The drawing is 30 lines of 32 characters, one per 8x8 tile:

    .  rough        ,  rough with a tuft      g  grass to be mowed
    F  grass with the flag standing in it     s  sand      w  water      t  tree

The output is an assembly include: the 960 tile numbers, the 64 attribute bytes that
pick a palette for each 16x16 area, and the mower's route. Trees are 16x16 and must sit
on even columns and rows.

Usage: python tools/mkcourse.py roms/mow/assets/course.txt -o build/mow/course.inc
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

COLUMNS, ROWS = 32, 30
KNOWN = ".,gFswt"
GRASS = "gF"

# Tile numbers in roms/mow/assets/background.png. Each block of five is a full tile
# followed by its four rounded corners: north-west, north-east, south-west, south-east.
UNCUT, LIGHT, DARK, TUFT, SAND, WATER, TREE = 1, 6, 11, 16, 17, 22, 27
# Background palette for each feature (roms/mow/assets/palettes.toml). Grass and rough
# look the same in all four, so they go with whatever shares their 16x16 area.
PALETTE = {"s": 1, "w": 2, "t": 3}

END, UP, DOWN, RIGHT = 0, 1, 2, 3
LANE = 16  # pixels: the mower cuts two tiles
EDGE_Y = 255  # off the bottom of the screen: where the mower drives in and out
MIN_Y = 16  # any higher and the mower's picture would leave the top of the screen


class CourseError(ValueError):
    """The drawing cannot be built; the message says where and why."""


@dataclass
class Course:
    tiles: bytes
    attributes: bytes
    legs: list[tuple[int, int]]
    start_x: int
    flag_x: int
    flag_y: int


def parse(text: str) -> list[str]:
    lines = text.splitlines()
    if len(lines) != ROWS or any(len(line) != COLUMNS for line in lines):
        raise CourseError(f"the drawing must be {ROWS} lines of {COLUMNS} characters")
    for row, line in enumerate(lines):
        for column, char in enumerate(line):
            if char not in KNOWN:
                raise CourseError(f"row {row}, column {column}: unknown character {char!r}")
    return lines


def _kind(lines: list[str], row: int, column: int) -> str:
    if not (0 <= row < ROWS and 0 <= column < COLUMNS):
        return "."
    char = lines[row][column]
    return "g" if char == "F" else char


def _corner(lines: list[str], row: int, column: int) -> int:
    """0 for a full tile, or 1-4 when two sides that meet at a corner are both edges."""
    kind = _kind(lines, row, column)
    north, south = (_kind(lines, row + d, column) != kind for d in (-1, 1))
    west, east = (_kind(lines, row, column + d) != kind for d in (-1, 1))
    for number, edges in enumerate(
        ((north, west), (north, east), (south, west), (south, east)), start=1
    ):
        if all(edges):
            return number
    return 0


def tile_map(lines: list[str]) -> bytes:
    out = bytearray()
    for row in range(ROWS):
        for column in range(COLUMNS):
            kind = _kind(lines, row, column)
            if kind == "g":
                out.append(UNCUT + _corner(lines, row, column))
            elif kind == "s":
                out.append(SAND + _corner(lines, row, column))
            elif kind == "w":
                out.append(WATER + _corner(lines, row, column))
            elif kind == "t":
                top, left = row - row % 2, column - column % 2
                block = [_kind(lines, top + r, left + c) for r in (0, 1) for c in (0, 1)]
                if block != ["t"] * 4:
                    raise CourseError(
                        f"row {row}, column {column}: a tree is 2x2 on even rows and columns"
                    )
                out.append(TREE + (row % 2) * 2 + column % 2)
            else:
                out.append(TUFT if kind == "," else 0)
    return bytes(out)


def attribute_table(lines: list[str]) -> bytes:
    """One byte per 32x32 pixels, two bits for each 16x16 quarter of it."""
    out = bytearray(64)
    for top in range(0, ROWS, 2):
        for left in range(0, COLUMNS, 2):
            features = {
                _kind(lines, top + r, left + c) for r in (0, 1) for c in (0, 1)
            } & PALETTE.keys()
            if len(features) > 1:
                raise CourseError(
                    f"rows {top}-{top + 1}, columns {left}-{left + 1}: sand, water and trees "
                    "cannot share a 16x16 area (one palette each)"
                )
            if features:
                shift = (top % 4) * 2 + (left % 4)  # 0, 2, 4 or 6
                out[(top // 4) * 8 + left // 4] |= PALETTE[features.pop()] << shift
    return bytes(out)


def lanes(lines: list[str]) -> list[tuple[int, int, int]]:
    """(left column, first grass row, last grass row) for each two-column lane."""
    grass = [(r, c) for r in range(ROWS) for c in range(COLUMNS) if lines[r][c] in GRASS]
    if not grass:
        raise CourseError("there is no grass to mow")
    first = min(c for _, c in grass) // 2 * 2
    last = max(c for _, c in grass) // 2 * 2
    out = []
    for left in range(first, last + 1, 2):
        rows = [r for r, c in grass if c in (left, left + 1)]
        if not rows:
            raise CourseError(f"columns {left}-{left + 1}: a gap in the grass between lanes")
        out.append((left, min(rows), max(rows)))
    if len(out) % 2:
        raise CourseError("an odd number of lanes would leave the mower at the top")
    return out


def route(lines: list[str]) -> list[tuple[int, int]]:
    """Up and down the lanes in turn, each only as far as its grass, turning in the rough."""
    plan = lanes(lines)
    legs: list[tuple[int, int]] = []
    y = EDGE_Y
    for number, (_, top, bottom) in enumerate(plan):
        heading = UP if number % 2 == 0 else DOWN
        if number == len(plan) - 1:
            end = EDGE_Y
        elif heading == UP:
            end = min(top, plan[number + 1][1]) * 8 - 8
        else:
            end = max(bottom, plan[number + 1][2]) * 8 + 16
        if not MIN_Y <= end <= EDGE_Y:
            raise CourseError(f"lane {number}: the grass is too close to the screen edge")
        legs.append((heading, abs(end - y)))
        y = end
        if number < len(plan) - 1:
            legs.append((RIGHT, LANE))
    _check_clear(lines, legs, plan[0][0] * 8 + 8)
    return legs


def _check_clear(lines: list[str], legs: list[tuple[int, int]], x: int) -> None:
    """The mower's picture (16 wide, up to 16 above and below) must miss every feature."""
    y = EDGE_Y
    for heading, length in legs:
        for _ in range(length):
            x += heading == RIGHT
            y += {UP: -1, DOWN: 1}.get(heading, 0)
            for row in range((y - 16) // 8, min((y + 15) // 8, ROWS - 1) + 1):
                for column in range((x - 8) // 8, (x + 7) // 8 + 1):
                    if _kind(lines, row, column) in PALETTE:
                        raise CourseError(f"the mower would drive over row {row}, column {column}")


def build(path: Path) -> Course:
    lines = parse(path.read_text())
    flags = [(r, c) for r in range(ROWS) for c in range(COLUMNS) if lines[r][c] == "F"]
    if len(flags) != 1:
        raise CourseError("there must be exactly one flag (F)")
    flag_row, flag_column = flags[0]
    return Course(
        tiles=tile_map(lines),
        attributes=attribute_table(lines),
        legs=route(lines),
        start_x=lanes(lines)[0][0] * 8 + 8,
        flag_x=flag_column * 8,
        flag_y=flag_row * 8,
    )


def _bytes(data: bytes) -> str:
    return "\n".join(
        "    .byte " + ", ".join(f"${b:02X}" for b in data[i : i + 16])
        for i in range(0, len(data), 16)
    )


def render(course: Course) -> str:
    legs = "\n".join(f"    .byte {heading}, {length}" for heading, length in course.legs)
    return (
        "; Generated by tools/mkcourse.py. Do not edit.\n"
        f"START_X = {course.start_x}\n"
        f"FLAG_X = {course.flag_x}\n"
        f"FLAG_Y = {course.flag_y}\n\n"
        "; 960 tile numbers then 64 attribute bytes: one nametable, copied whole.\n"
        f"course_map:\n{_bytes(course.tiles)}\n{_bytes(course.attributes)}\n\n"
        "; Legs of the route: direction, length in pixels.\n"
        f"route:\n{legs}\n    .byte {END}\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("drawing", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        course = build(args.drawing)
    except (CourseError, OSError) as error:
        print(f"mkcourse: {args.drawing}: {error}", file=sys.stderr)
        return 1
    args.output.write_text(render(course))
    return 0


if __name__ == "__main__":
    sys.exit(main())
