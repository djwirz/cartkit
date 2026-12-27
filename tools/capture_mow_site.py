"""Make the pictures for the mower version of the friends' page from the mow ROM.

Writes three files into the output folder:

- mow.gif: a whole mow, run headless in cynes and sped up. The `pace` byte in the
  console's memory is set to 1 pixel a frame (the ROM ships with 7), the way
  tests/test_mow.py does it, and every 16th frame is kept.
- mower.png: the mower and its person, built from the sprite tiles, transparent
  around them and turned to face right.
- mow-preview.png: the finished stripes, 1200x630, the picture a link to mower.html
  shows in a messaging app.

Usage: python tools/capture_mow_site.py build/mow.nes -o docs/site
(run `make` first: it needs the ROM and the .dbg symbol file beside it)
"""

import argparse
import re
from pathlib import Path

import numpy as np
from PIL import Image

from capture_gif import _to_palette_images

ROOT = Path(__file__).resolve().parent.parent
SYMBOL = re.compile(r'^sym\s+.*?name="(\w+)".*?val=(0x[0-9A-Fa-f]+)', re.MULTILINE)
KEEP_EVERY = 16
FRAME_MS = 80
HOLD_START_MS = 1000
HOLD_END_MS = 4000


def capture(rom: Path) -> tuple[list[Image.Image], np.ndarray]:
    """Return the sped-up mow and one full-colour frame from before it started."""
    from cynes import NES

    symbols = {
        name: int(value, 16) for name, value in SYMBOL.findall(rom.with_suffix(".dbg").read_text())
    }
    nes = NES(str(rom))
    nes.step(frames=10)  # let reset finish and the first frames draw
    first = np.array(nes.step())
    nes[symbols["pace"]] = 1
    nes[symbols["tick"]] = 1
    frames = [first]
    while not nes[symbols["finished"]]:
        if len(frames) > 1000:
            raise RuntimeError("the mow did not finish")
        frames.append(np.array(nes.step(frames=KEEP_EVERY)))
    frames.append(np.array(nes.step(frames=5)))  # the last tiles have been written
    return _to_palette_images(frames, scale=2), first


def mower_picture(frame: np.ndarray) -> Image.Image:
    """The six sprite tiles as the ROM arranges them, coloured as cynes shows them.

    `frame` is from before the mow, when the mower stands at (40, 224) facing up.
    """
    sheet = np.array(Image.open(ROOT / "roms/mow/assets/sprites.png"))
    left, top = 40 - 8, 224 - 8  # sprite_dx and sprite_up in main.s
    picture = np.zeros((24, 16, 4), dtype=np.uint8)
    for sprite in range(6):
        x, y = (sprite % 2) * 8, (sprite // 2) * 8
        tile = sheet[0:8, (sprite + 1) * 8 : (sprite + 2) * 8]
        picture[y : y + 8, x : x + 8, :3] = frame[top + y : top + y + 8, left + x : left + x + 8]
        picture[y : y + 8, x : x + 8, 3] = np.where(tile % 4 == 0, 0, 255)
    return Image.fromarray(picture).transpose(Image.Transpose.ROTATE_270)  # clockwise


def preview_picture(last: Image.Image) -> Image.Image:
    """The finished mow (already at twice size) centred on more rough, 1200x630."""
    frame = last.convert("RGB")
    canvas = Image.new("RGB", (1200, 630), frame.getpixel((0, 0)))  # the corner is rough
    canvas.paste(frame, ((1200 - frame.width) // 2, (630 - frame.height) // 2))
    return canvas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("rom", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True, help="folder to write into")
    args = parser.parse_args(argv)
    images, first = capture(args.rom)
    durations = [FRAME_MS] * len(images)
    durations[0], durations[-1] = HOLD_START_MS, HOLD_END_MS
    images[0].save(
        args.output / "mow.gif",
        save_all=True,
        append_images=images[1:],
        duration=durations,
        loop=0,
        optimize=False,
    )
    mower_picture(first).save(args.output / "mower.png")
    preview_picture(images[-1]).save(args.output / "mow-preview.png")
    print(
        f"Wrote mow.gif ({sum(durations) / 1000:.0f} s), mower.png and mow-preview.png to {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
