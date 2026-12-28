"""Turn one indexed 256x240 picture into a whole NES background screen (ADR 0019).

A background screen needs three things: the tiles (8x8 pictures), the nametable (which
tile goes in each of the 32x30 places) and the attribute table (which of the four
palettes each 16x16 block is drawn with). This reads all three from one picture.

A pixel's value is its palette index, 0-15: palette times four, plus the colour (0-3) in
that palette. Colour 0 of every palette shows the backdrop, so it fits any block; the
other pixels of a 16x16 block must all come from one palette.

The tiles are written as CHR data (tools/png2chr.py explains the format), each different
tile once, with the blank tile first. The screen is 1024 bytes, laid out as PPU memory
is from $2000: 960 tile numbers, then 64 attribute bytes.

Usage: python tools/png2screen.py scene.png --chr bg.chr --screen screen.bin
"""

import argparse
import sys
from pathlib import Path

from PIL import Image

from png2chr import BYTES_PER_TILE, TILE, AssetError, tile_bytes

WIDTH, HEIGHT = 256, 240
BLOCK = 16  # pixels on a side of the area that shares one palette
TILES_PER_SHEET = 256
NAMETABLE_SIZE = 960
ATTRIBUTE_SIZE = 64


def _block_palettes(pixels: bytes, path: Path) -> dict[tuple[int, int], int]:
    """The palette of each 16x16 block, keyed by (column, row) in blocks."""
    palettes = {}
    for top in range(0, HEIGHT, BLOCK):
        for left in range(0, WIDTH, BLOCK):
            used = {
                pixels[y * WIDTH + x] // 4
                for y in range(top, top + BLOCK)
                for x in range(left, left + BLOCK)
                if pixels[y * WIDTH + x] % 4  # colour 0 is the backdrop in any palette
            }
            if len(used) > 1:
                raise AssetError(
                    f"{path}: the 16x16 block at x={left}, y={top} mixes palettes "
                    f"{sorted(used)}; one block can use only one"
                )
            palettes[left // BLOCK, top // BLOCK] = used.pop() if used else 0
    return palettes


def _attributes(palettes: dict[tuple[int, int], int]) -> bytes:
    """Pack the blocks' palettes into 64 bytes, each covering 32x32 pixels (four blocks).

    Two bits per block: top left in bits 0-1, top right in 2-3, bottom left in 4-5,
    bottom right in 6-7. The last row of bytes reaches below the screen; those are 0.
    """
    out = bytearray()
    for row in range(8):
        for column in range(8):
            byte = 0
            for shift, (dx, dy) in zip((0, 2, 4, 6), ((0, 0), (1, 0), (0, 1), (1, 1)), strict=True):
                byte |= palettes.get((column * 2 + dx, row * 2 + dy), 0) << shift
            out.append(byte)
    return bytes(out)


def convert(path: Path) -> tuple[bytes, bytes]:
    """Return (tile data padded to 4096 bytes, the 1024-byte screen) for the PNG at `path`."""
    with Image.open(path) as image:
        if image.mode != "P":
            raise AssetError(f"{path}: image mode is {image.mode!r}; save it as an indexed PNG")
        if image.size != (WIDTH, HEIGHT):
            raise AssetError(f"{path}: size {image.size[0]}x{image.size[1]} is not 256x240")
        pixels = image.tobytes()
    if max(pixels) > 15:
        raise AssetError(f"{path}: uses palette index {max(pixels)}; only 0-15 are allowed")

    palettes = _block_palettes(pixels, path)

    tiles = {bytes(BYTES_PER_TILE): 0}  # tile data -> number; the blank tile is number 0
    nametable = bytearray()
    for top in range(0, HEIGHT, TILE):
        for left in range(0, WIDTH, TILE):
            tile = tile_bytes(
                [
                    pixels[y * WIDTH + x] % 4
                    for y in range(top, top + TILE)
                    for x in range(left, left + TILE)
                ]
            )
            number = tiles.setdefault(tile, len(tiles))
            if number >= TILES_PER_SHEET:
                raise AssetError(f"{path}: needs more than {TILES_PER_SHEET} different tiles")
            nametable.append(number)

    chr_data = b"".join(tiles)
    chr_data += bytes(TILES_PER_SHEET * BYTES_PER_TILE - len(chr_data))
    assert len(nametable) == NAMETABLE_SIZE
    return chr_data, bytes(nametable) + _attributes(palettes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("png", type=Path)
    parser.add_argument("--chr", type=Path, required=True, dest="chr_path")
    parser.add_argument("--screen", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        chr_data, screen = convert(args.png)
    except (AssetError, OSError) as error:
        print(f"png2screen: {error}", file=sys.stderr)
        return 1
    for path, data in ((args.chr_path, chr_data), (args.screen, screen)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
