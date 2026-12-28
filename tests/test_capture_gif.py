"""Tests for tools/capture_gif.py, run on the real ROM with short scripts."""

from pathlib import Path

import pytest
from PIL import Image, ImageChops

import capture_gif
from capture_gif import CaptureError

IDLE_AND_RIGHT = [(0, 10), (capture_gif.RIGHT, 40)]


def same(a: Image.Image, b: Image.Image) -> bool:
    return ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is None


def test_one_frame_in_every_n_is_kept(rom_path: Path) -> None:
    images = capture_gif.capture(rom_path, [(0, 10)], every=2)
    assert len(images) == 5
    images = capture_gif.capture(rom_path, [(0, 9)], every=3)
    assert len(images) == 3


def test_frames_are_scaled_with_nearest_neighbour(rom_path: Path) -> None:
    one = capture_gif.capture(rom_path, [(0, 2)], scale=1, every=1)[0]
    three = capture_gif.capture(rom_path, [(0, 2)], scale=3, every=1)[0]
    assert one.size == (256, 240)
    assert three.size == (768, 720)
    assert three.getpixel((3, 3)) == one.getpixel((1, 1))  # blocks of 3x3 identical pixels


def test_all_frames_share_one_palette(rom_path: Path) -> None:
    images = capture_gif.capture(rom_path, IDLE_AND_RIGHT)
    palettes = {tuple(image.getpalette() or ()) for image in images}
    assert len(palettes) == 1
    assert all(image.mode == "P" for image in images)


def test_the_ship_moves_when_a_button_is_held(rom_path: Path) -> None:
    images = capture_gif.capture(rom_path, IDLE_AND_RIGHT)
    assert not same(images[0], images[-1])


def test_the_world_drifts_when_idle(rom_path: Path) -> None:
    images = capture_gif.capture(rom_path, [(0, 20)])
    assert not same(images[0], images[-1])


def test_default_script_ends_where_it_began(rom_path: Path) -> None:
    # Right, Up, Left and Down by equal amounts, so the GIF loops without a jump.
    # Two more frames: the picture after the last one kept, which is where the GIF loops to.
    images = capture_gif.capture(rom_path, [*capture_gif.DEFAULT_SCRIPT, (0, 2)], scale=1)
    assert same(images[0], images[-1])
    assert not same(images[0], images[len(images) // 2])


def test_saved_gif_is_an_animated_loop(rom_path: Path, tmp_path: Path) -> None:
    images = capture_gif.capture(rom_path, IDLE_AND_RIGHT)
    out = tmp_path / "out" / "ship.gif"
    capture_gif.save_gif(images, out)
    with Image.open(out) as gif:
        assert gif.format == "GIF"
        assert gif.info.get("loop") == 0
        # Identical neighbouring frames are merged, so compare the total playing time.
        total = 0
        for index in range(gif.n_frames):
            gif.seek(index)
            total += gif.info["duration"]
        assert total == sum(capture_gif.frame_durations(len(images)))
    assert out.stat().st_size < 500_000


def test_frame_durations_average_one_thirtieth_of_a_second() -> None:
    durations = capture_gif.frame_durations(30)
    assert all(d % 10 == 0 for d in durations), "GIF delays are whole hundredths of a second"
    assert sum(durations) == 1000


@pytest.mark.parametrize(
    "script",
    [[], [(0, -1)], [(0, 0)]],
    ids=["empty", "negative", "no frames"],
)
def test_bad_scripts_are_rejected(rom_path: Path, script: list[tuple[int, int]]) -> None:
    with pytest.raises(CaptureError):
        capture_gif.capture(rom_path, script)


def test_cli_reports_a_missing_rom(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    code = capture_gif.main([str(tmp_path / "none.nes"), "-o", str(tmp_path / "x.gif")])
    assert code == 1
    assert "make" in capsys.readouterr().err


def test_frames_records_that_many_without_buttons(rom_path: Path, tmp_path: Path) -> None:
    out = tmp_path / "short.gif"
    assert capture_gif.main([str(rom_path), "-o", str(out), "--frames", "20"]) == 0
    with Image.open(out) as image:
        total = 0
        for index in range(image.n_frames):
            image.seek(index)
            total += image.info["duration"]
    # 20 frames at 60 a second, every second one kept: ten GIF frames of 30 or 40 ms.
    assert 300 <= total <= 400
