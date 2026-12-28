"""Turn an indexed PNG into NES tile (CHR) data.

An NES tile is 8x8 pixels, each pixel 2 bits (a number 0-3 that picks one of four
colours from a palette). A tile takes 16 bytes: first 8 bytes hold the low bit of
every pixel (one byte per row, leftmost pixel in the top bit), then 8 bytes hold the
high bit. The two "bit planes" are stored one after the other, not interleaved.

Here the pixel value is the PNG's palette *index*, not its colour: the picture's own
colours are only for looking at (ADR 0008). Save the PNG as indexed with at most
four entries, and put the colour you want for "0" in slot 0.

Usage: python tools/png2chr.py IN.png -o OUT.chr [--size 4096]
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from PIL import Image

TILE = 8
BYTES_PER_TILE = 16


class AssetError(ValueError):
    """The image cannot be turned into tiles; the message says why and how to fix it."""


def tile_bytes(pixels: Sequence[int]) -> bytes:
    """The 16 bytes of one tile, from its 64 pixel values (0-3), row by row."""
    low = bytearray()
    high = bytearray()
    for row in range(TILE):
        low_byte = high_byte = 0
        for pixel in pixels[row * TILE : (row + 1) * TILE]:
            low_byte = (low_byte << 1) | (pixel & 1)  # leftmost pixel ends up on top
            high_byte = (high_byte << 1) | (pixel >> 1)
        low.append(low_byte)
        high.append(high_byte)
    return bytes(low + high)


def convert(path: Path, size: int | None = None) -> bytes:
    """Return the CHR bytes for the PNG at `path`, padded with blank tiles to `size`."""
    with Image.open(path) as image:
        if image.mode != "P":
            raise AssetError(
                f"{path}: image mode is {image.mode!r}; save it as an indexed (palette) PNG "
                "with at most 4 colours"
            )
        width, height = image.size
        if width % TILE or height % TILE:
            raise AssetError(f"{path}: size {width}x{height} is not a multiple of {TILE}")
        indices = image.tobytes()  # one byte per pixel: the palette index

    highest = max(indices, default=0)
    if highest > 3:
        raise AssetError(
            f"{path}: uses palette index {highest}; only indices 0-3 are allowed (4 colours)"
        )

    out = bytearray()
    for tile_y in range(height // TILE):
        for tile_x in range(width // TILE):
            pixels = []
            for row in range(TILE):
                start = (tile_y * TILE + row) * width + tile_x * TILE
                pixels += indices[start : start + TILE]
            out += tile_bytes(pixels)

    if size is not None:
        if len(out) > size:
            raise AssetError(
                f"{path}: {len(out) // BYTES_PER_TILE} tiles do not fit in {size} bytes "
                f"({size // BYTES_PER_TILE} tiles)"
            )
        out += bytes(size - len(out))
    return bytes(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("png", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--size", type=int, default=None, help="pad with blank tiles to N bytes")
    args = parser.parse_args(argv)
    try:
        data = convert(args.png, args.size)
    except AssetError as error:
        print(f"png2chr: {error}", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
