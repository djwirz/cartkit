"""Turn the mower's drawings (assets/mower.png) into sprite tiles and placement tables.

The PNG is indexed, in cells of 40x40 pixels. Six columns: facing up, right and up-right,
each with two walking steps. Two rows: the mower (sprite palette 0) and the person
(sprite palette 1), who is drawn in front. The centre of a cell is the mower's position.
The other three headings are the same tiles flipped, which the PPU does for free with
two bits of a sprite's attribute byte.

Outputs the sprite pattern table (the flag's and tee marker's tiles from sprites.png,
then the mower's, then the mower's again at twice the size for the close views) and an
assembly include with one list of sprites for each heading and step, at both sizes.

Usage: python tools/mkmower.py MOWER.png SPRITES.png --chr OUT.chr --inc OUT.inc
"""

import argparse
import sys
from pathlib import Path

from PIL import Image

import png2chr

CELL, CENTRE = 40, 20
FLIP_H, FLIP_V = 0x40, 0x80
HIDDEN = 0x80  # a dy that marks an unused entry
# The ROM's heading numbers: up, down, right, left, up-right, down-left.
# Each is (column pair in the PNG, flip bits).
HEADINGS = ((0, 0), (0, FLIP_V), (1, 0), (1, FLIP_H), (2, 0), (2, FLIP_H | FLIP_V))
DRAWING = Path(__file__).resolve().parent.parent / "roms" / "mow" / "assets" / "mower.png"


def _cells(path: Path) -> list[list[list[list[int]]]]:
    """cells[column][layer] is a 40x40 grid of palette indices."""
    with Image.open(path) as image:
        if image.mode != "P" or image.size != (6 * CELL, 2 * CELL):
            raise png2chr.AssetError(f"{path}: must be an indexed PNG of {6 * CELL}x{2 * CELL}")
        data = image.tobytes()
    width = 6 * CELL
    return [
        [
            [list(data[(layer * CELL + y) * width + column * CELL :][:CELL]) for y in range(CELL)]
            for layer in (0, 1)
        ]
        for column in range(6)
    ]


def _cut(grid: list[list[int]]) -> list[tuple[int, int, tuple]]:
    """(top, left, pixels) of the 8x8 tiles that show a layer, at the grid alignment
    that needs fewest."""
    size = len(grid)
    drawn = [(y, x) for y, row in enumerate(grid) for x, v in enumerate(row) if v]

    def corners(alignment: tuple[int, int]) -> set[tuple[int, int]]:
        """(top, left) of the tiles with something in them, for a grid starting there."""
        oy, ox = alignment
        return {((y - oy) // 8 * 8 + oy, (x - ox) // 8 * 8 + ox) for y, x in drawn}

    best = min(((oy, ox) for oy in range(8) for ox in range(8)), key=lambda a: len(corners(a)))
    return [
        (
            top,
            left,
            tuple(
                tuple(
                    grid[y][x] if 0 <= y < size and 0 <= x < size else 0
                    for x in range(left, left + 8)
                )
                for y in range(top, top + 8)
            ),
        )
        for top, left in sorted(corners(best))
    ]


def _flip(dy: int, dx: int, flip: int) -> tuple[int, int]:
    """Where a sprite goes when the picture is mirrored. Across: about the position.
    Top to bottom: facing down keeps the rows facing up covers, so the mower does not
    jump at the end of a lane; the diagonal turns about its centre."""
    if flip & FLIP_H:
        dx = -dx - 8
    if flip & FLIP_V:
        dy = -dy - 8 if flip & FLIP_H else -dy
    return dy, dx


def _enlarge(grid: list[list[int]], scale: int) -> list[list[int]]:
    """Each pixel becomes a square of `scale` pixels, for the close views."""
    return [[v for v in row for _ in range(scale)] for row in grid for _ in range(scale)]


def frames(
    path: Path = DRAWING, scale: int = 1
) -> tuple[list[bytes], list[list[tuple[int, int, int, int]]]]:
    """The tiles (CHR bytes, not counting the flag's) and, for heading * 2 + step, the
    sprites as (dy of the top row, tile index, attribute, dx)."""
    cells = _cells(path)
    tiles: list[tuple] = []
    out = []
    for column_pair, flip in HEADINGS:
        for step in (0, 1):
            sprites = []
            for layer in (1, 0):  # the person first: earlier sprites are in front
                grid = _enlarge(cells[column_pair * 2 + step][layer], scale)
                for top, left, pixels in _cut(grid):
                    if pixels not in tiles:
                        tiles.append(pixels)
                    dy, dx = _flip(top - CENTRE * scale, left - CENTRE * scale, flip)
                    sprites.append((dy, tiles.index(pixels), flip | layer, dx))
            out.append(sprites)
    chr_tiles = []
    for pixels in tiles:
        planes = [
            [sum(((v >> bit) & 1) << (7 - x) for x, v in enumerate(row)) for row in pixels]
            for bit in (0, 1)
        ]
        chr_tiles.append(bytes(planes[0] + planes[1]))
    return chr_tiles, out


def boxes(path: Path = DRAWING, scale: int = 1) -> list[tuple[int, int, int, int]]:
    """For each heading, (left, top, right, bottom) of the pixels drawn, inclusive,
    relative to the mower's position."""
    chr_tiles, all_frames = frames(path, scale)
    out = []
    for heading in range(len(HEADINGS)):
        xs, ys = [], []
        for dy, tile, attribute, dx in all_frames[heading * 2] + all_frames[heading * 2 + 1]:
            data = chr_tiles[tile]
            for y in range(8):
                for x in range(8):
                    if (data[y] | data[y + 8]) & (0x80 >> x):
                        xs.append(dx + (7 - x if attribute & FLIP_H else x))
                        ys.append(dy + (7 - y if attribute & FLIP_V else y))
        out.append((min(xs), min(ys), max(xs), max(ys)))
    return out


def render(all_frames: list, first_tile: int) -> str:
    most = max(len(sprites) for sprites in all_frames)
    lines = [
        "; Generated by tools/mkmower.py. Do not edit.",
        f"MOWER_SPRITES = {most}",
        f"HIDDEN = ${HIDDEN:02X}",
        "",
        f"CLOSE_FRAMES = {len(all_frames) // 2}  ; the double-size lists start here",
        "",
        "; One list for each heading and step. A sprite is 4 bytes, in OAM's order: Y offset",
        "; (one less than where it shows), tile, attribute, X offset. 256 - n means minus n.",
        "mower_frames:",
        "    .word " + ", ".join(f"mower_{n}" for n in range(len(all_frames))),
    ]
    for n, sprites in enumerate(all_frames):
        lines.append(f"mower_{n}:")
        for dy, tile, attribute, dx in sprites:
            values = ((dy - 1) & 0xFF, first_tile + tile, attribute, dx & 0xFF)
            lines.append("    .byte " + ", ".join(f"${v:02X}" for v in values))
        lines += [f"    .byte ${HIDDEN:02X}, 0, 0, 0"] * (most - len(sprites))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mower", type=Path)
    parser.add_argument("flag", type=Path)
    parser.add_argument("--chr", type=Path, required=True)
    parser.add_argument("--inc", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        flag = png2chr.convert(args.flag)  # the flag's two tiles and the tee marker
        chr_tiles, all_frames = frames(args.mower)
        close_tiles, close_frames = frames(args.mower, scale=2)
        all_frames += [
            [(dy, len(chr_tiles) + tile, attribute, dx) for dy, tile, attribute, dx in sprites]
            for sprites in close_frames
        ]
        chr_tiles += close_tiles
    except (png2chr.AssetError, OSError) as error:
        print(f"mkmower: {error}", file=sys.stderr)
        return 1
    data = flag + b"".join(chr_tiles)
    if len(data) > 4096:
        print("mkmower: more than 256 sprite tiles", file=sys.stderr)
        return 1
    args.chr.write_bytes(data + bytes(4096 - len(data)))
    args.inc.write_text(render(all_frames, len(flag) // 16))
    return 0


if __name__ == "__main__":
    sys.exit(main())
