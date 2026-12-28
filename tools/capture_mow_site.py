"""Make the pictures for the mower version of the friends' page from the mow ROM.

Writes three files into the output folder:

- mow.gif: one whole round (mow each section, night, grow back), run headless in cynes
  and sped up. The `pace` byte in the console's memory is set to 1 (the ROM's own
  pace is much slower), the way tests/test_mow.py does it, and every
  16th frame is kept. It ends on the uncut hole it began with, so it loops.
- mower.png: the small mower and its person, as they walk across the hole, transparent
  around them and turned to face right.
- mow-preview.png: the finished hole by day, 1200x630, the picture a link to
  mower.html shows in a messaging app.

Usage: python tools/capture_mow_site.py build/mow.nes -o roms/mow/site
(run `make` first: it needs the ROM and the .dbg symbol file beside it)
"""

import argparse
import re
from pathlib import Path

import numpy as np
from PIL import Image

import mkmower
from capture_gif import _to_palette_images

ROOT = Path(__file__).resolve().parent.parent
SYMBOL = re.compile(r'^sym\s+.*?name="(\w+)".*?val=(0x[0-9A-Fa-f]+)', re.MULTILINE)
KEEP_EVERY = 16
FRAME_MS = 80
HOLDING, GROWING, PAUSED, WALKING = 1, 2, 3, 5  # the `state` byte in main.s
OVERVIEW = 0  # the `view` byte


def capture(rom: Path) -> tuple[list[Image.Image], np.ndarray, np.ndarray, tuple[int, int, int]]:
    """Return one sped-up round, a full-colour frame of the finished hole, a frame of the
    mower walking and where it is in that frame."""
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

    def run_until(nes: NES, state: int) -> None:
        for _ in range(12_000):
            if (nes[symbols["state"]], nes[symbols["view"]]) == (state, OVERVIEW):
                return
            nes.step()
        raise RuntimeError(f"the round never reached state {state} on the overview")

    nes = start()
    frames = [np.array(nes.step())]
    grown = False
    while not (grown and nes[symbols["state"]] == PAUSED):
        if len(frames) > 1000:
            raise RuntimeError("the round did not finish")
        frames.append(np.array(nes.step(frames=KEEP_EVERY)))
        grown = grown or nes[symbols["state"]] == GROWING
    frames[-1] = np.array(nes.step(frames=2))  # the daylight colours are written

    nes = start()
    run_until(nes, WALKING)
    nes.step(frames=20)
    nes[symbols["pace"]] = 255  # stand still, so memory and picture agree
    nes[symbols["tick"]] = 255
    walking = np.array(nes.step(frames=5))
    deck = nes[symbols["mower_x"]], nes[symbols["mower_y"]]
    step = (nes[symbols["walk"]] >> 3) & 1

    fast = start()
    run_until(fast, HOLDING)
    finished = np.array(fast.step(frames=5))
    return _to_palette_images(frames, scale=2), finished, walking, (*deck, step)


def mower_picture(frame: np.ndarray, deck: tuple[int, int, int]) -> Image.Image:
    """The mower as the ROM arranges its sprites, coloured as cynes shows them.

    `frame` shows it facing up at (x, y), on the walking step given.
    """
    x, y, step = deck
    tiles, headings = mkmower.frames()
    left, top, right, bottom = mkmower.boxes()[0]  # facing up
    picture = np.zeros((bottom - top + 1, right - left + 1, 4), dtype=np.uint8)
    for dy, tile, _, dx in headings[step]:  # no flips facing up
        for row in range(8):
            for column in range(8):
                if (tiles[tile][row] | tiles[tile][row + 8]) & (0x80 >> column):
                    px, py = dx + column, dy + row
                    picture[py - top, px - left] = (*frame[y + py, x + px], 255)
    return Image.fromarray(picture).transpose(Image.Transpose.ROTATE_270)  # clockwise


def preview_picture(frame: np.ndarray) -> Image.Image:
    """`frame` at twice size, centred on more rough, 1200x630."""
    picture = Image.fromarray(frame.copy())
    picture = picture.resize((picture.width * 2, picture.height * 2), Image.Resampling.NEAREST)
    rough = picture.getpixel((0, picture.height - 1))  # the bottom corner is rough
    canvas = Image.new("RGB", (1200, 630), rough)
    canvas.paste(picture, ((1200 - picture.width) // 2, (630 - picture.height) // 2))
    return canvas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("rom", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True, help="folder to write into")
    args = parser.parse_args(argv)
    images, finished, walking, deck = capture(args.rom)
    images[0].save(
        args.output / "mow.gif",
        save_all=True,
        append_images=images[1:],
        duration=FRAME_MS,
        loop=0,
        optimize=False,
    )
    mower_picture(walking, deck).save(args.output / "mower.png")
    preview_picture(finished).save(args.output / "mow-preview.png")
    print(
        f"Wrote mow.gif ({len(images) * FRAME_MS / 1000:.0f} s), mower.png and mow-preview.png to {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
