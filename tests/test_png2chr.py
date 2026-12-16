"""Unit tests for tools/png2chr.py. Images are built in tmp_path from known pixels."""

from pathlib import Path

import pytest
from PIL import Image

import png2chr
from png2chr import AssetError


def make_png(path: Path, width: int, height: int, pixels: dict[tuple[int, int], int]) -> Path:
    """Write an indexed PNG; unlisted pixels are index 0."""
    image = Image.new("P", (width, height), 0)
    image.putpalette([0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0, 255] + [0] * (768 - 12))
    for position, index in pixels.items():
        image.putpixel(position, index)
    image.save(path)
    return path


def test_row_0123_0123_gives_known_bit_planes(tmp_path: Path) -> None:
    # Pixels 0,1,2,3,0,1,2,3: low bits 0,1,0,1,0,1,0,1 = 0x55; high bits 0,0,1,1,0,0,1,1 = 0x33.
    pixels = {(x, 0): x % 4 for x in range(8)}
    data = png2chr.convert(make_png(tmp_path / "a.png", 8, 8, pixels))
    assert len(data) == 16
    assert data[0] == 0x55  # low plane, row 0
    assert data[8] == 0x33  # high plane, row 0
    assert data[1:8] == bytes(7) and data[9:16] == bytes(7)


def test_leftmost_pixel_is_top_bit(tmp_path: Path) -> None:
    data = png2chr.convert(make_png(tmp_path / "a.png", 8, 8, {(0, 0): 1}))
    assert data[0] == 0b10000000
    data = png2chr.convert(make_png(tmp_path / "b.png", 8, 8, {(7, 0): 1}))
    assert data[0] == 0b00000001


def test_row_order_within_a_tile(tmp_path: Path) -> None:
    data = png2chr.convert(make_png(tmp_path / "a.png", 8, 8, {(0, 3): 1}))
    assert data[3] == 0b10000000
    assert data[:3] == bytes(3)


def test_tiles_are_in_reading_order(tmp_path: Path) -> None:
    # 16x16 image: four tiles. Mark the top-left pixel of each with a different index.
    pixels = {(0, 0): 1, (8, 0): 2, (0, 8): 3, (8, 8): 1}
    data = png2chr.convert(make_png(tmp_path / "a.png", 16, 16, pixels))
    assert len(data) == 64
    tile = lambda n: data[n * 16 : n * 16 + 16]
    assert tile(0)[0] == 0x80 and tile(0)[8] == 0x00  # index 1: low plane only
    assert tile(1)[0] == 0x00 and tile(1)[8] == 0x80  # index 2: high plane only (right of tile 0)
    assert tile(2)[0] == 0x80 and tile(2)[8] == 0x80  # index 3: both (below tile 0)
    assert tile(3)[0] == 0x80 and tile(3)[8] == 0x00


def test_pads_with_blank_tiles_to_size(tmp_path: Path) -> None:
    data = png2chr.convert(make_png(tmp_path / "a.png", 8, 8, {(0, 0): 1}), size=64)
    assert len(data) == 64
    assert data[16:] == bytes(48)


def test_rejects_too_many_tiles_for_size(tmp_path: Path) -> None:
    path = make_png(tmp_path / "a.png", 16, 8, {})
    with pytest.raises(AssetError, match="do not fit"):
        png2chr.convert(path, size=16)


def test_rejects_rgb_image(tmp_path: Path) -> None:
    path = tmp_path / "rgb.png"
    Image.new("RGB", (8, 8)).save(path)
    with pytest.raises(AssetError, match="indexed"):
        png2chr.convert(path)


def test_rejects_palette_index_above_3(tmp_path: Path) -> None:
    path = make_png(tmp_path / "a.png", 8, 8, {(0, 0): 4})
    with pytest.raises(AssetError, match="index 4"):
        png2chr.convert(path)


def test_rejects_five_colours(tmp_path: Path) -> None:
    pixels = {(x, 0): x for x in range(5)}
    with pytest.raises(AssetError, match="index 4"):
        png2chr.convert(make_png(tmp_path / "a.png", 8, 8, pixels))


@pytest.mark.parametrize("size", [(9, 8), (8, 12), (7, 7)])
def test_rejects_size_not_multiple_of_8(tmp_path: Path, size: tuple[int, int]) -> None:
    path = make_png(tmp_path / "a.png", *size, {})
    with pytest.raises(AssetError, match="multiple of 8"):
        png2chr.convert(path)


def test_cli_writes_file_and_reports_errors(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    good = make_png(tmp_path / "good.png", 8, 8, {(0, 0): 1})
    out = tmp_path / "out" / "good.chr"
    assert png2chr.main([str(good), "-o", str(out), "--size", "32"]) == 0
    assert len(out.read_bytes()) == 32

    bad = make_png(tmp_path / "bad.png", 8, 8, {(0, 0): 7})
    assert png2chr.main([str(bad), "-o", str(tmp_path / "bad.chr")]) == 1
    assert "png2chr:" in capsys.readouterr().err
    assert not (tmp_path / "bad.chr").exists()
