"""Turn golf hole drawings into what the mow ROM needs (ADR 0013).

A drawing is 30 lines of 32 characters, one per 8x8 tile:

    .  rough        ,  rough with a tuft      g  fairway or tee, to be mowed
    G  green, mowed shorter                   F  green with the flag standing in it
    c  collar and bridge: short grass that is never mowed
    s  sand         w  water                  t  tree
    T  the tee as it appears on the overview: striped in narrow lanes like the fairway
    o  a tee marker: fairway grass with a white marker standing on it (close view)

There are four drawings: the overview of the hole (course.txt), which nobody mows, and
the close views of tee, fairway and green, mowed by the double-size mower (ADR 0017).

The output is an assembly include. For the overview: its map (960 tile numbers and the
64 attribute bytes that pick a palette for each 16x16 area) as it is at the start of a
round and after each section is done, and the two walks the small mower takes across it,
from the tee to the fairway and from the fairway to the green. For each close view: its map, the mower's route
and, for the green's diagonal stripes, the list of tiles to write as the mower goes
(ADR 0016). Trees are 16x16 and must sit on even columns and rows.

Usage: python tools/mkcourse.py course.txt --tee tee.txt --fairway fairway.txt
       --green green.txt -o build/mow/course.inc
"""

import argparse
import itertools
import sys
from dataclasses import dataclass
from pathlib import Path

import mkmower

COLUMNS, ROWS = 32, 30
KNOWN = ".,gGFcswtoT"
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
CLOSE_BAND = 32  # twice as wide in the close view
CLOSE_MARGIN = 8  # how far past a stripe's last tile the mower drives, in x - y
# Background palette for each feature that needs its own colour 3
# (roms/mow/assets/palettes.toml). Rough and fairway look the same in all four.
PALETTE = {"G": 0, "s": 1, "w": 2, "t": 3}
VIEWS = ("tee", "fairway", "green")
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
LANE_TILES = 2  # a stripe on the overview is two tiles wide
CLOSE_TILES = 4  # and four in a close view, the width the mower cuts
CLOSE_GRASS = "go"  # what is mowed in upright lanes
EDGE_Y = 255  # off the bottom of the screen: where the mower drives in and out
HEIGHT = 240
MIN_Y = 16  # any higher and the mower's picture would leave the top of the screen


class CourseError(ValueError):
    """The drawing cannot be built; the message says where and why."""


@dataclass
class Course:
    """The overview, at each stage of a round."""

    tiles: bytes
    attributes: bytes
    flag: tuple[int, int]
    done: list[bytes]  # after the tee, after the fairway too, and after the green too
    walks: list["Walk"]


@dataclass
class Walk:
    start_x: int
    start_y: int
    legs: list[tuple[int, int]]


@dataclass
class Close:
    tiles: bytes
    attributes: bytes
    legs: list[tuple[int, int]]
    start_x: int
    start_y: int
    events: list[tuple[int, int, int]]  # (pixels driven, nametable offset, tile)
    markers: list[tuple[int, int]]
    flag: tuple[int, int] | None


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
    if close and kind in ("g", "G"):
        inside = kind + "c"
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
                out.append(UNCUT_GREEN + _corner(lines, row, column, close))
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


def lanes(lines: list[str], kinds: str, width: int = CLOSE_TILES) -> list[tuple[int, int, int]]:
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
    width = len(columns)
    if width < 4 or width % 2 or columns != list(range(columns[0], columns[0] + width)):
        raise CourseError("the way to the green must be one bridge of collar, 4 or more wide")
    return (columns[0] + width // 2) * 8


def green_tile(shape: int, upper: int, lower: int) -> int:
    """The tile for a green square of this shape whose two halves have these tones."""
    if upper == lower:
        return (UNCUT_GREEN, LIGHT + 5, DARK + 5)[upper] + shape
    return MIXED + shape * len(PAIRS) + PAIRS.index((upper, lower))


def stripes(lines: list[str], width: int = BAND) -> dict[int, list[tuple[int, int, int, int]]]:
    """For each diagonal stripe, the half tiles of green in it: (x - y, row, column,
    half), where half 0 is upper left and 1 lower right."""
    out: dict[int, list[tuple[int, int, int, int]]] = {}
    for row in range(ROWS):
        for column in range(COLUMNS):
            if _kind(lines, row, column) != "G":
                continue
            corner = (row + column) * 8  # x + y at the tile's top left
            for half in (0, 1):
                band = (corner + half * 8) // width
                out.setdefault(band, []).append(((column - row) * 8, row, column, half))
    return out


def striped(lines: list[str], tiles: bytes, width: int = BAND, close: bool = False) -> bytes:
    """The tile map with the whole green mowed: what the write list leaves behind."""
    tones: dict[tuple[int, int], list[int]] = {}
    for number, (_, halves) in enumerate(sorted(stripes(lines, width).items())):
        for _, row, column, half in halves:
            state = tones.setdefault((row, column), [UNTOUCHED, UNTOUCHED])
            state[half] = LIGHT_TONE if number % 2 == 0 else DARK_TONE
    out = bytearray(tiles)
    for (row, column), state in tones.items():
        out[row * COLUMNS + column] = green_tile(_corner(lines, row, column, close), *state)
    return bytes(out)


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

    def __init__(self, lines: list[str], x: int, scale: int = 2) -> None:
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

    def mow(self, plan: list[tuple[int, int, int]]) -> None:
        """Up and down the lanes in turn, each as far as it and the next one need. Drives
        up to the foot of the first one without cutting."""
        if plan:
            self.vertical(plan[0][2] * 8 + 8)
        for number, (left, top, bottom) in enumerate(plan):
            self.across(left * 8 + CLOSE_TILES * 4)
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
        for number, (band, halves) in enumerate(sorted(stripes(self.lines, CLOSE_BAND).items())):
            upward = number % 2 == 0
            tone = LIGHT_TONE if upward else DARK_TONE
            line = band * CLOSE_BAND + CLOSE_BAND // 2  # x + y along the middle of the stripe
            # Positions along the stripe are x - y, in the order the mower meets them.
            along = sorted({t for t, *_ in halves}, reverse=not upward)
            sign = 1 if upward else -1
            first = along[0] - sign * CLOSE_MARGIN
            last = along[-1] + sign * CLOSE_MARGIN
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
                    shape = _corner(self.lines, row, column, close=True)
                    when = before + abs(t - first) // 2
                    events.append((when, row * COLUMNS + column, green_tile(shape, *state)))
        return events


def done_maps(lines: list[str]) -> list[bytes]:
    """The overview after each section: tee, then fairway, then green. Upright stripes
    share their columns, so the tee's line up with the fairway's."""
    out = bytearray(tile_map(lines))
    maps = []
    for kind in ("T", "g"):
        for row in range(ROWS):
            for column in range(COLUMNS):
                if lines[row][column] == kind:
                    tone = LIGHT if (column // LANE_TILES) % 2 == 0 else DARK
                    out[row * COLUMNS + column] += tone - UNCUT
        maps.append(bytes(out))
    maps.append(striped(lines, maps[-1]))
    return maps


def middle(lines: list[str], kinds: str) -> tuple[int, int]:
    """The pixel in the middle of the overview's grass of these kinds."""
    cells = [(r, c) for r in range(ROWS) for c in range(COLUMNS) if lines[r][c] in kinds]
    if not cells:
        raise CourseError(f"the overview needs grass marked {kinds!r} to walk to")
    rows, columns = [r for r, _ in cells], [c for _, c in cells]
    return (min(columns) + max(columns) + 1) * 4, (min(rows) + max(rows) + 1) * 4


def walks(lines: list[str]) -> list[Walk]:
    """From the tee to the fairway, and on to the green, without mowing."""
    stops = [middle(lines, kinds) for kinds in ("T", "g", "GF")]
    out = []
    for (x, y), end in itertools.pairwise(stops):
        plan = _Route(lines, x, scale=1)
        plan.y = y
        plan.go_to(*end)
        out.append(Walk(x, y, plan.legs))
    return out


def _flag(lines: list[str]) -> tuple[int, int] | None:
    flags = [(c * 8, r * 8) for r in range(ROWS) for c in range(COLUMNS) if lines[r][c] == "F"]
    if len(flags) > 1:
        raise CourseError("there can only be one flag (F)")
    return flags[0] if flags else None


def build(path: Path) -> Course:
    lines = parse(path.read_text())
    flag = _flag(lines)
    if not flag:
        raise CourseError("there must be exactly one flag (F)")
    return Course(
        tiles=tile_map(lines),
        attributes=attribute_table(lines),
        flag=flag,
        done=done_maps(lines),
        walks=walks(lines),
    )


def build_close(path: Path) -> Close:
    """A close view. A drawing with a green is striped diagonally, reached from below by
    its bridge; any other is mowed up and down in lanes."""
    lines = parse(path.read_text())
    green = [(r, c) for r in range(ROWS) for c in range(COLUMNS) if _kind(lines, r, c) == "G"]
    events: list[tuple[int, int, int]] = []
    if green:
        start = bridge_x(lines)
        plan = _Route(lines, start)
        start_y = plan.y
        landing = max(row for row, _ in green) * 8 + 8
        plan.vertical(landing)
        events = plan.mow_diagonally()
        plan.go_to(start, landing)
    else:
        plan_lanes = lanes(lines, CLOSE_GRASS)
        if not plan_lanes:
            raise CourseError("there is no grass to mow")
        start = plan_lanes[0][0] * 8 + CLOSE_TILES * 4
        plan = _Route(lines, start)
        start_y = plan.y
        plan.mow(plan_lanes)
    plan.vertical(plan.edge_y)
    markers = [(c * 8, r * 8) for r in range(ROWS) for c in range(COLUMNS) if lines[r][c] == "o"]
    return Close(
        tiles=tile_map(lines, close=True),
        attributes=attribute_table(lines),
        legs=plan.legs,
        start_x=start,
        start_y=start_y,
        events=events,
        markers=markers,
        flag=_flag(lines),
    )


def _bytes(data: bytes) -> str:
    return "\n".join(
        "    .byte " + ", ".join(f"${b:02X}" for b in data[i : i + 16])
        for i in range(0, len(data), 16)
    )


def _legs(legs: list[tuple[int, int]]) -> str:
    return "\n".join(f"    .byte {heading}, {length}" for heading, length in legs)


def _map(label: str, tiles: bytes, attributes: bytes) -> str:
    return f"{label}:\n{_bytes(tiles)}\n{_bytes(attributes)}\n\n"


def render(course: Course, views: dict[str, Close]) -> str:
    """`views` maps the name used in the ROM to each close view."""
    tee, green = views["tee"], views["green"]
    if len(tee.markers) != 2 or not green.flag:
        raise CourseError("the tee needs two markers (o) and the green a flag (F)")
    out = [
        "; Generated by tools/mkcourse.py. Do not edit.",
        f"FLAG_X = {course.flag[0]}",
        f"FLAG_Y = {course.flag[1]}",
        f"GREEN_FLAG_X = {green.flag[0]}",
        f"GREEN_FLAG_Y = {green.flag[1]}",
    ]
    for n, (x, y) in enumerate(tee.markers, 1):
        out += [f"MARKER{n}_X = {x}", f"MARKER{n}_Y = {y}"]
    for name, view in views.items():
        out += [f"{name.upper()}_START_X = {view.start_x}"]
        out += [f"{name.upper()}_START_Y = {view.start_y}"]
    text = "\n".join(out) + "\n\n; A map is 960 tile numbers then 64 attribute bytes.\n"
    text += "; The overview at the start of a round, and after each section.\n"
    text += _map("course_map", course.tiles, course.attributes)
    for label, tiles in zip(("done_tee_map", "done_fairway_map", "done_map"), course.done):
        text += _map(label, tiles, course.attributes)
    text += "; The walks across the overview, and the empty list of tiles they write.\n"
    for n, walk in enumerate(course.walks, 1):
        text += f"WALK{n}_X = {walk.start_x}\nWALK{n}_Y = {walk.start_y}\n"
        text += f"walk{n}_route:\n{_legs(walk.legs)}\n    .byte {END}\n"
    text += "no_events:\n    .word $FFFF\n\n"
    for name, view in views.items():
        events = "".join(
            f"    .word {when}\n    .byte ${0x20 | at >> 8:02X}, ${at & 0xFF:02X}, {tile}\n"
            for when, at, tile in view.events
        )
        text += f"; The close view of the {name}.\n"
        text += _map(f"{name}_map", view.tiles, view.attributes)
        text += "; Legs of the route: direction, length in pixels.\n"
        text += f"{name}_route:\n{_legs(view.legs)}\n    .byte {END}\n\n"
        text += "; Tile writes: pixels driven, video address (high byte first), tile.\n"
        text += f"{name}_events:\n{events}    .word $FFFF\n\n"
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("drawing", type=Path)
    for name in VIEWS:
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args(argv)
    drawing = args.drawing
    try:
        course = build(drawing)
        views = {}
        for name in VIEWS:
            drawing = getattr(args, name)
            views[name] = build_close(drawing)
        text = render(course, views)
    except (CourseError, OSError) as error:
        print(f"mkcourse: {drawing}: {error}", file=sys.stderr)
        return 1
    args.output.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
