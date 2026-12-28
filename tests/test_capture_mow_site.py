"""The pictures for the mower's web page can still be made from the ROM as it is."""

from pathlib import Path

import pytest
from PIL import Image

import capture_mow_site

ROM = Path(__file__).resolve().parent.parent / "build" / "mow.nes"

# A whole round is played: about 30 s on a quiet Mac. The same room for a busy machine
# as the usual limit gives (pyproject.toml).
pytestmark = pytest.mark.timeout(600)


def test_the_pictures_are_written(tmp_path: Path) -> None:
    assert capture_mow_site.main([str(ROM), "-o", str(tmp_path)]) == 0
    with Image.open(tmp_path / "mow.gif") as gif:
        assert gif.n_frames > 100
        first = gif.convert("RGB").tobytes()
        gif.seek(gif.n_frames - 1)
        assert gif.convert("RGB").tobytes() == first, "it loops without a jump"
    stills = []
    for name in ("tee", "fairway", "green", "night"):
        with Image.open(tmp_path / f"mow-{name}.png") as still:
            assert still.size == (256, 240)
            stills.append(still.convert("RGB").tobytes())
    assert len(set(stills)) == 4
    with Image.open(tmp_path / "mow-preview.png") as preview:
        assert preview.size == (1200, 630)
    with Image.open(tmp_path / "mower.png") as mower:
        assert mower.width > mower.height, "turned to face right"
        assert mower.getchannel("A").getextrema() == (0, 255)
