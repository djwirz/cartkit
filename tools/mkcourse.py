"""Turn a golf hole drawn as text into what the mow ROM needs (ADR 0013).

The drawing is 30 lines of 32 characters, one per 8x8 tile:

    .  rough        ,  rough with a tuft      g  fairway or tee, to be mowed
    G  green, mowed shorter                   F  green with the flag standing in it
    c  collar and bridge: short grass that is never mowed
    s  sand         w  water                  t  tree
    T  the tee on the overview: not mowed from the map, it has a close view of its own
    o  a tee marker: fairway grass with a white marker standing on it (close view)

There are two drawings: the overview of the hole (course.txt) and the close view of the
tee (tee.txt), mowed in lanes twice as wide by a mower drawn twice the size (ADR 0017).

The output is an assembly include: the 960 tile numbers, the 64 attribute bytes that
pick a palette for each 16x16 area, the mower's route (the fairway and tee first, then
over the bridge to the green, and back: ADR 0015) and, for the green's diagonal stripes,
the list of tiles to write as the mower goes (ADR 0016). Trees are 16x16 and must sit on
even columns and rows.

Usage: python tools/mkcourse.py course.txt --tee tee.txt -o build/mow/course.inc
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import mkmower

COLUMNS, ROWS = 32, 30
KNOWN = ".,gGFcswtoT"
FAIRWAY, GREEN = "g", "GF"
SHORT = "gGc"  # kinds that count as grass when rounding the collar's corners

# Tile numbers in roms/mow/assets/background.png. Each block of five is a full tile
# followed by its four rounded corners: north-west, north-east, south-west, south-east.
# The mowable blocks come as uncut, light, dark, each fairway then green, so that cutting
# a tile adds the same number whichever grass it is.
UNCUT, UNCUT_GREEN, LIGHT, DARK = 1, 6, 11, 21
TUFT, COLLAR, SAND, WATER, TREE = 31, 32, 37, 42, 47
# A green tile on a stripe edge is split along its "/" diagonal into two halves with
# different tones. Six pairs, for each of the five shapes.
MIXED = 51
UNTOUCHED, LIGHT_TONE, DARK_TONE = 0, 1, 2
PAIRS = [(a, b) for a in range(3) for b in range(3) if a != b]
BAND = 16  # a diagonal stripe: the pixels whose x + y falls in one run of this length
MARGIN = 8  # how far past a stripe's last tile the mower drives, in x - y
# Background palette for each feature that needs its own colour 3
# (roms/mow/assets/palettes.toml). Rough and fairway look the same in all four.
PALETTE = {"G": 0, "s": 1, "w": 2, "t": 3}
HAZARDS = "swt"  # the mower must never drive over these

END, UP, DOWN, RIGHT, LEFT, UP_RIGHT, DOWN_LEFT = 0, 1, 2, 3, 4, 5, 6
STEPS = {
    UP: (0, -1),
    DOWN: (0, 1),
    RIGHT: (1, 0),
    LEFT: (-1, 0),
    UP_RIGHT: (1, -1),
    DOWN_LEFT: (-1, 1),
}
TRAVEL = 0x80  # added to a direction: drive without cutting
LANE_TILES = 2  # the mower cuts two tiles on the overview
CLOSE_TILES = 4  # and four in a close view
CLOSE_GRASS = "go"
EDGE_Y = 255  # off the bottom of the screen: where the mower drives in and out
HEIGHT = 240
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
    events: list[tuple[int, int, int]]  # (pixels driven, nametable offset, tile)
    done_tiles: bytes  # the overview once the tee has been mowed
    start_y: int


@dataclass
class Close:
    tiles: bytes
    attributes: bytes
    legs: list[tuple[int, int]]
    start_x: int
    start_y: int
    markers: list[tuple[int, int]]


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
    return {"F": "G", "o": "g", "T": "g"}.get(char, char)


def _corner(lines: list[str], row: int, column: int, close: bool = False) -> int:
    """0 for a full tile, or 1-4 when two sides that meet at a corner are both edges. In
    a close view grass stays square against a collar: a rounded corner would show a notch
    of rough between the two."""
    kind = _kind(lines, row, column)
    inside = SHORT if kind == "c" else kind
    if close and kind == "g":
        inside = "gc"
    north, south = (_kind(lines, row + d, column) not in inside for d in (-1, 1))
    west, east = (_kind(lines, row, column + d) not in inside for d in (-1, 1))
    for number, edges in enumerate(
        ((north, west), (north, east), (south, west), (south, east)), start=1
    ):
        if all(edges):
            return number
    return 0


def tile_map(lines: list[str], close: bool = False) -> bytes:
    out = bytearray()
    for row in range(ROWS):
        for column in range(COLUMNS):
            kind = _kind(lines, row, column)
            if kind == "g":
                out.append(UNCUT + _corner(lines, row, column, close))
            elif kind == "G":
                out.append(UNCUT_GREEN + _corner(lines, row, column))
            elif kind == "c":
                out.append(COLLAR + _corner(lines, row, column))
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
                    f"rows {top}-{top + 1}, columns {left}-{left + 1}: green, sand, water and "
                    "trees cannot share a 16x16 area (one palette each)"
                )
            if features:
                shift = (top % 4) * 2 + (left % 4)  # 0, 2, 4 or 6
                out[(top // 4) * 8 + left // 4] |= PALETTE[features.pop()] << shift
    return bytes(out)


def lanes(lines: list[str], kinds: str, width: int = LANE_TILES) -> list[tuple[int, int, int]]:
    """(left column, first grass row, last grass row) for each lane `width` columns wide."""
    grass = [(r, c) for r in range(ROWS) for c in range(COLUMNS) if lines[r][c] in kinds]
    if not grass:
        return []
    first = min(c for _, c in grass) // width * width
    last = max(c for _, c in grass) // width * width
    out = []
    for left in range(first, last + 1, width):
        rows = [r for r, c in grass if left <= c < left + width]
        if not rows:
            raise CourseError(
                f"columns {left}-{left + width - 1}: a gap in the grass between lanes"
            )
        out.append((left, min(rows), max(rows)))
    if len(out) % 2:
        raise CourseError("an odd number of lanes would leave the mower at the top")
    return out


def bridge_x(lines: list[str]) -> int:
    """The middle of the bridge: the collar in the lowest row that has water in it."""
    wet = [line for line in lines if "w" in line]
    columns = [c for c, char in enumerate(wet[-1]) if char == "c"] if wet else []
    if len(columns) != 2 or columns[1] != columns[0] + 1:
        raise CourseError("the way to the green must be one bridge of collar, 2 tiles wide")
    return columns[1] * 8


def green_tile(shape: int, upper: int, lower: int) -> int:
    """The tile for a green square of this shape whose two halves have these tones."""
    if upper == lower:
        return (UNCUT_GREEN, LIGHT + 5, DARK + 5)[upper] + shape
    return MIXED + shape * len(PAIRS) + PAIRS.index((upper, lower))


def stripes(lines: list[str]) -> dict[int, list[tuple[int, int, int, int]]]:
    """For each diagonal stripe, the half tiles of green in it: (x - y, row, column,
    half), where half 0 is upper left and 1 lower right."""
    out: dict[int, list[tuple[int, int, int, int]]] = {}
    for row in range(ROWS):
        for column in range(COLUMNS):
            if _kind(lines, row, column) != "G":
                continue
            corner = (row + column) * 8  # x + y at the tile's top left
            for half in (0, 1):
                band = (corner + half * 8) // BAND
                out.setdefault(band, []).append(((column - row) * 8, row, column, half))
    return out


def _hazard(lines: list[str], x: int, y: int, box: tuple[int, int, int, int]) -> str | None:
    left, top, right, bottom = box
    for row in range((y + top) // 8, min((y + bottom) // 8, ROWS - 1) + 1):
        for column in range((x + left) // 8, (x + right) // 8 + 1):
            if _kind(lines, row, column) in HAZARDS:
                return f"row {row}, column {column}"
    return None


class _Route:
    """Collects legs while keeping track of where the mower is. Every pixel of every
    leg is checked: the mower's picture, which differs by heading, must miss hazards."""

    def __init__(self, lines: list[str], x: int, scale: int = 1) -> None:
        self.lines = lines
        self.boxes = mkmower.boxes(scale=scale)
        top = min(box[1] for box in self.boxes)
        # Far enough down that none of the mower shows, far enough up that all of it does.
        self.edge_y = max(EDGE_Y, HEIGHT - top)
        self.min_y = max(MIN_Y, -top)
        self.start = self.x = x
        self.y = self.edge_y
        self.driven = 0
        self.legs: list[tuple[int, int]] = []

    def _blocked(self, heading: int, length: int, x: int, y: int) -> str | None:
        dx, dy = STEPS[heading]
        for n in range(1, length + 1):
            where = _hazard(self.lines, x + dx * n, y + dy * n, self.boxes[heading - 1])
            if where:
                return where
        return None

    def leg(self, heading: int, length: int, mow: bool = False) -> None:
        if not length:
            return
        where = self._blocked(heading, length, self.x, self.y)
        if where:
            raise CourseError(f"the mower would drive over {where}")
        self.x += STEPS[heading][0] * length
        self.y += STEPS[heading][1] * length
        if not self.min_y <= self.y <= self.edge_y:
            raise CourseError("the grass is too close to the screen edge")
        self.driven += length
        while length:  # a leg's length is one byte
            step = min(length, 255)
            self.legs.append((heading | (0 if mow else TRAVEL), step))
            length -= step

    def across(self, x: int) -> None:
        self.leg(RIGHT if x > self.x else LEFT, abs(x - self.x))

    def vertical(self, y: int, mow: bool = False) -> None:
        self.leg(UP if y < self.y else DOWN, abs(y - self.y), mow)

    def go_to(self, x: int, y: int) -> None:
        """Travel there in two straight legs, in whichever order stays clear."""
        sideways = (RIGHT if x > self.x else LEFT, abs(x - self.x))
        upright = (UP if y < self.y else DOWN, abs(y - self.y))
        first_way = not (
            self._blocked(*sideways, self.x, self.y) or self._blocked(*upright, x, self.y)
        )
        for leg in (sideways, upright) if first_way else (upright, sideways):
            self.leg(*leg)

    def mow(self, plan: list[tuple[int, int, int]], width: int = LANE_TILES) -> None:
        """Up and down the lanes in turn, each as far as it and the next one need. Drives
        up to the foot of the first one without cutting."""
        if plan:
            self.vertical(plan[0][2] * 8 + 8)
        for number, (left, top, bottom) in enumerate(plan):
            self.across(left * 8 + width * 4)
            following = plan[number + 1] if number + 1 < len(plan) else plan[number]
            if number % 2 == 0:
                self.vertical(min(top, following[1]) * 8 - 1, mow=True)
            else:
                self.vertical(max(bottom, following[2]) * 8 + 8, mow=True)

    def mow_diagonally(self) -> list[tuple[int, int, int]]:
        """Stripe the green, up-right and down-left in turn. Returns what to write:
        (pixels driven, nametable offset, tile)."""
        events = []
        tones: dict[tuple[int, int], list[int]] = {}
        for number, (band, halves) in enumerate(sorted(stripes(self.lines).items())):
            upward = number % 2 == 0
            tone = LIGHT_TONE if upward else DARK_TONE
            line = band * BAND + BAND // 2  # x + y along the middle of the stripe
            # Positions along the stripe are x - y, in the order the mower meets them.
            along = sorted({t for t, *_ in halves}, reverse=not upward)
            sign = 1 if upward else -1
            first, last = along[0] - sign * MARGIN, along[-1] + sign * MARGIN
            self.go_to((line + first) // 2, (line - first) // 2)
            before = self.driven
            self.leg(UP_RIGHT if upward else DOWN_LEFT, abs(last - first) // 2)
            for t in along:
                cells = sorted({(row, column) for u, row, column, _ in halves if u == t})
                for row, column in cells:
                    state = tones.setdefault((row, column), [UNTOUCHED, UNTOUCHED])
                    for u, r, c, half in halves:
                        if (u, r, c) == (t, row, column):
                            state[half] = tone
                    shape = _corner(self.lines, row, column)
                    when = before + abs(t - first) // 2
                    events.append((when, row * COLUMNS + column, green_tile(shape, *state)))
        return events


def route(lines: list[str]) -> tuple[list[tuple[int, int]], list[tuple[int, int, int]]]:
    """Drive in from below, mow the fairway and tee, then the green, and drive off.
    Returns the legs and the green's tile writes."""
    near = lanes(lines, FAIRWAY)
    green = [(r, c) for r in range(ROWS) for c in range(COLUMNS) if _kind(lines, r, c) == "G"]
    if not near and not green:
        raise CourseError("there is no grass to mow")
    start = near[0][0] * 8 + 8 if near else (green[0][1] + 1) * 8
    plan = _Route(lines, start)
    plan.mow(near)
    events: list[tuple[int, int, int]] = []
    if near and green:
        bridge = bridge_x(lines)
        landing = max(row for row, _ in green) * 8 + 8
        plan.across(bridge)
        plan.vertical(landing)
        events = plan.mow_diagonally()
        plan.go_to(bridge, landing)
    elif green:
        events = plan.mow_diagonally()
        plan.across(start)
    plan.vertical(plan.edge_y)
    return plan.legs, events


def done_tiles(lines: list[str]) -> bytes:
    """The overview with the tee already striped, in the same columns as the fairway."""
    out = bytearray(tile_map(lines))
    for row in range(ROWS):
        for column in range(COLUMNS):
            if lines[row][column] == "T":
                tone = LIGHT if (column // LANE_TILES) % 2 == 0 else DARK
                out[row * COLUMNS + column] += tone - UNCUT
    return bytes(out)


def build_close(path: Path) -> Close:
    lines = parse(path.read_text())
    plan_lanes = lanes(lines, CLOSE_GRASS, CLOSE_TILES)
    if not plan_lanes:
        raise CourseError("there is no grass to mow")
    start = plan_lanes[0][0] * 8 + CLOSE_TILES * 4
    plan = _Route(lines, start, scale=2)
    start_y = plan.y
    plan.mow(plan_lanes, CLOSE_TILES)
    plan.vertical(plan.edge_y)
    markers = [(c * 8, r * 8) for r in range(ROWS) for c in range(COLUMNS) if lines[r][c] == "o"]
    if len(markers) != 2:
        raise CourseError("there must be exactly two tee markers (o)")
    return Close(
        tiles=tile_map(lines, close=True),
        attributes=attribute_table(lines),
        legs=plan.legs,
        start_x=start,
        start_y=start_y,
        markers=markers,
    )


def build(path: Path) -> Course:
    lines = parse(path.read_text())
    flags = [(r, c) for r in range(ROWS) for c in range(COLUMNS) if lines[r][c] == "F"]
    if len(flags) != 1:
        raise CourseError("there must be exactly one flag (F)")
    flag_row, flag_column = flags[0]
    legs, events = route(lines)
    return Course(
        tiles=tile_map(lines),
        attributes=attribute_table(lines),
        legs=legs,
        events=events,
        start_x=(lanes(lines, FAIRWAY) or lanes(lines, GREEN))[0][0] * 8 + 8,
        flag_x=flag_column * 8,
        flag_y=flag_row * 8,
        done_tiles=done_tiles(lines),
        start_y=_Route(lines, 0).edge_y,
    )


def _bytes(data: bytes) -> str:
    return "\n".join(
        "    .byte " + ", ".join(f"${b:02X}" for b in data[i : i + 16])
        for i in range(0, len(data), 16)
    )


def _legs(legs: list[tuple[int, int]]) -> str:
    return "\n".join(f"    .byte {heading}, {length}" for heading, length in legs)


def render(course: Course, tee: Close) -> str:
    events = "".join(
        f"    .word {when}\n    .byte ${0x20 | at >> 8:02X}, ${at & 0xFF:02X}, {tile}\n"
        for when, at, tile in course.events
    )
    return (
        "; Generated by tools/mkcourse.py. Do not edit.\n"
        f"START_X = {course.start_x}\n"
        f"FLAG_X = {course.flag_x}\n"
        f"FLAG_Y = {course.flag_y}\n"
        f"START_Y = {course.start_y}\n"
        f"TEE_START_X = {tee.start_x}\n"
        f"TEE_START_Y = {tee.start_y}\n"
        + "".join(
            f"MARKER{n}_X = {x}\nMARKER{n}_Y = {y}\n" for n, (x, y) in enumerate(tee.markers, 1)
        )
        + "\n"
        "; 960 tile numbers then 64 attribute bytes: one nametable, copied whole.\n"
        f"course_map:\n{_bytes(course.tiles)}\n{_bytes(course.attributes)}\n\n"
        "; Legs of the route: direction, length in pixels.\n"
        f"route:\n{_legs(course.legs)}\n    .byte {END}\n\n"
        "; The green's tile writes: pixels driven, video address (high byte first), tile.\n"
        f"green_events:\n{events}    .word $FFFF\n\n"
        "; The overview again, with the tee striped: shown on the way back from the tee.\n"
        f"done_map:\n{_bytes(course.done_tiles)}\n{_bytes(course.attributes)}\n\n"
        "; The close view of the tee.\n"
        f"tee_map:\n{_bytes(tee.tiles)}\n{_bytes(tee.attributes)}\n\n"
        f"tee_route:\n{_legs(tee.legs)}\n    .byte {END}\n\n"
        "tee_events:\n    .word $FFFF\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("drawing", type=Path)
    parser.add_argument("--tee", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args(argv)
    drawing = args.drawing
    try:
        course = build(drawing)
        drawing = args.tee
        tee = build_close(drawing)
    except (CourseError, OSError) as error:
        print(f"mkcourse: {drawing}: {error}", file=sys.stderr)
        return 1
    args.output.write_text(render(course, tee))
    return 0


if __name__ == "__main__":
    sys.exit(main())
