"""Unit tests for tools/png2screen.py: a known picture in, known bytes out."""

from pathlib import Path

import pytest
from PIL import Image

import png2screen
from png2chr import AssetError


def picture(tmp_path: Path, boxes: dict[tuple[int, int, int, int], int]) -> Path:
    """A 256x240 indexed PNG of value 0 with the given (left, top, right, bottom) boxes."""
    image = Image.new("P", (256, 240), 0)
    image.putpalette(bytes(16 * 3))  # without 16 entries Pillow saves fewer bits a pixel
    for box, value in boxes.items():
        image.paste(value, box)
    path = tmp_path / "scene.png"
    image.save(path)
    return path


def test_a_blank_picture_is_all_tile_zero(tmp_path: Path) -> None:
    chr_data, screen = png2screen.convert(picture(tmp_path, {}))
    assert chr_data == bytes(4096)
    assert screen == bytes(1024)


def test_each_different_tile_is_stored_once(tmp_path: Path) -> None:
    # Two tiles of solid colour 1 (palette 0), side by side.
    chr_data, screen = png2screen.convert(picture(tmp_path, {(0, 0, 16, 8): 1}))
    assert chr_data[16:32] == b"\xff" * 8 + bytes(8)
    assert chr_data[32:] == bytes(4096 - 32)
    assert screen[:3] == bytes([1, 1, 0])


def test_the_same_shape_in_two_palettes_shares_a_tile(tmp_path: Path) -> None:
    _, screen = png2screen.convert(picture(tmp_path, {(0, 0, 8, 8): 1, (16, 0, 24, 8): 5}))
    assert screen[0] == screen[2] == 1


def test_attribute_bytes_hold_each_blocks_palette(tmp_path: Path) -> None:
    # Colour 1 of palettes 0-3, one in each 16x16 block of the top-left 32x32 area, then
    # palette 2 in the block at x=32, y=208 (row 13).
    boxes = {
        (0, 0, 1, 1): 1,
        (16, 0, 17, 1): 5,
        (0, 16, 1, 17): 9,
        (16, 16, 17, 17): 13,
        (32, 208, 33, 209): 9,
    }
    _, screen = png2screen.convert(picture(tmp_path, boxes))
    attributes = screen[960:]
    assert attributes[0] == 0b11_10_01_00
    assert attributes[6 * 8 + 1] == 0b00_10_00_00  # block (2, 13): bottom left of byte (1, 6)


def test_a_block_that_mixes_palettes_is_refused(tmp_path: Path) -> None:
    with pytest.raises(AssetError, match="mixes palettes"):
        png2screen.convert(picture(tmp_path, {(0, 0, 1, 1): 1, (8, 8, 9, 9): 5}))


def test_backdrop_of_another_palette_does_not_count(tmp_path: Path) -> None:
    png2screen.convert(picture(tmp_path, {(0, 0, 1, 1): 1, (8, 8, 9, 9): 4}))


def test_more_than_256_tiles_is_refused(tmp_path: Path) -> None:
    image = Image.new("P", (256, 240), 0)
    for number in range(300):  # each tile spells its own number in its top two rows
        left, top = number % 32 * 8, number // 32 * 8
        for bit in range(9):
            if (number + 1) >> bit & 1:
                image.putpixel((left + bit % 8, top + bit // 8), 1)
    image.save(tmp_path / "scene.png")
    with pytest.raises(AssetError, match="more than 256"):
        png2screen.convert(tmp_path / "scene.png")
