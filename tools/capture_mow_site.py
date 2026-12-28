"""Make the pictures for the mower version of the friends' page from the mow ROM.

Writes three files into the output folder:

- mow.gif: one whole cycle (mow, hold, grow back), run headless in cynes and sped up.
  The `pace` byte in the console's memory is set to 1 (the ROM ships with 7), the way
  tests/test_mow.py does it, and every 16th frame is kept. It ends as it began, so it
  loops without a jump.
- mower.png: the mower and its person, built from the sprite tiles, transparent
  around them and turned to face right.
- mow-preview.png: the mow part way through, 1200x630, the picture a link to
  mower.html shows in a messaging app.

Usage: python tools/capture_mow_site.py build/mow.nes -o roms/mow/site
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
MOWING, GROWING = 0, 2  # the `state` byte in main.s
STILL_X, STILL_Y = 168, 120  # ninth lane, half way up: where the still picture is taken


def capture(rom: Path) -> tuple[list[Image.Image], np.ndarray, tuple[int, int]]:
    """Return one sped-up cycle, a full-colour frame from part way through the mow and
    where the mower's deck is in that frame."""
    from cynes import NES

    symbols = {
        name: int(value, 16) for name, value in SYMBOL.findall(rom.with_suffix(".dbg").read_text())
    }

    def start() -> NES:
        nes = NES(str(rom))
        nes.step(frames=10)  # let reset finish and the first frames draw
        nes[symbols["pace"]] = 1
        nes[symbols["tick"]] = 1
        return nes

    def where(nes: NES) -> tuple[int, int]:
        return nes[symbols["mower_x"]], nes[symbols["mower_y"]]

    nes = start()
    frames = [np.array(nes.step())]
    grown = False
    while not (grown and nes[symbols["state"]] == MOWING):
        if len(frames) > 1000:
            raise RuntimeError("the cycle did not finish")
        frames.append(np.array(nes.step(frames=KEEP_EVERY)))
        grown = grown or nes[symbols["state"]] == GROWING

    nes = start()
    for _ in range(12_000):
        nes.step()
        x, y = where(nes)
        if x == STILL_X and y <= STILL_Y:
            break
    else:
        raise RuntimeError("the mower never reached the spot for the still picture")
    nes[symbols["pace"]] = 255  # stand still, so memory and picture agree
    nes[symbols["tick"]] = 255
    still = np.array(nes.step(frames=5))
    return _to_palette_images(frames, scale=2), still, where(nes)


def mower_picture(frame: np.ndarray, deck: tuple[int, int]) -> Image.Image:
    """The six sprite tiles as the ROM arranges them, coloured as cynes shows them.

    `frame` shows the mower facing up with the centre of its deck at `deck`.
    """
    sheet = np.array(Image.open(ROOT / "roms/mow/assets/sprites.png"))
    left, top = deck[0] - 8, deck[1] - 8  # sprite_dx and sprite_up in main.s
    picture = np.zeros((24, 16, 4), dtype=np.uint8)
    for sprite in range(6):
        x, y = (sprite % 2) * 8, (sprite // 2) * 8
        tile = sheet[0:8, (sprite + 1) * 8 : (sprite + 2) * 8]
        picture[y : y + 8, x : x + 8, :3] = frame[top + y : top + y + 8, left + x : left + x + 8]
        picture[y : y + 8, x : x + 8, 3] = np.where(tile % 4 == 0, 0, 255)
    return Image.fromarray(picture).transpose(Image.Transpose.ROTATE_270)  # clockwise


def preview_picture(frame: np.ndarray) -> Image.Image:
    """`frame` at twice size, centred on more rough, 1200x630."""
    picture = Image.fromarray(frame.copy())
    picture = picture.resize((picture.width * 2, picture.height * 2), Image.Resampling.NEAREST)
    canvas = Image.new("RGB", (1200, 630), picture.getpixel((0, 0)))  # the corner is rough
    canvas.paste(picture, ((1200 - picture.width) // 2, (630 - picture.height) // 2))
    return canvas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("rom", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True, help="folder to write into")
    args = parser.parse_args(argv)
    images, still, deck = capture(args.rom)
    images[0].save(
        args.output / "mow.gif",
        save_all=True,
        append_images=images[1:],
        duration=FRAME_MS,
        loop=0,
        optimize=False,
    )
    mower_picture(still, deck).save(args.output / "mower.png")
    preview_picture(still).save(args.output / "mow-preview.png")
    print(
        f"Wrote mow.gif ({len(images) * FRAME_MS / 1000:.0f} s), mower.png and mow-preview.png to {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
