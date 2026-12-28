"""Record an animated GIF of the ROM running in the headless cynes emulator.

The ROM is played through a fixed script of button presses (so the same ROM always
gives the same GIF), every second frame is kept, and the frames are scaled up with
nearest-neighbour so the pixels stay sharp. All frames share one palette of the exact
colours that appear, with no dithering.

This is cynes's picture, not Mesen's; colours may differ slightly from Mesen's palette.

A ROM that runs on its own can instead be recorded with no buttons for --frames frames.

Usage: python tools/capture_gif.py build/cartkit.nes -o docs/ship.gif
"""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

# cynes button bits (cynes.NES_INPUT_*): Right 1, Left 2, Down 4, Up 8.
RIGHT, LEFT, DOWN, UP = 0x01, 0x02, 0x04, 0x08

# (buttons held, frames). The ship goes right, up, left and down by the same amounts,
# so it ends where it began and the GIF loops without a jump. The ship moves one
# pixel per frame, so 90 frames is 90 pixels. The total is 1024 frames: the time the sky
# takes to drift one whole screen. The floor (twice as fast) and the flame's 16-frame
# flicker fit into that a whole number of times, so nothing jumps when the GIF loops.
DEFAULT_SCRIPT: list[tuple[int, int]] = [
    (0, 80),
    (RIGHT, 90),
    (UP, 70),
    (0, 100),
    (LEFT, 90),
    (DOWN, 70),
    (0, 80),
    (LEFT, 60),
    (DOWN, 40),
    (0, 80),
    (RIGHT, 60),
    (UP, 40),
    (0, 164),
]


class CaptureError(ValueError):
    """The capture settings are not usable; the message says what to change."""


def capture(
    rom: Path,
    script: list[tuple[int, int]] | None = None,
    scale: int = 2,
    every: int = 2,
) -> list[Image.Image]:
    """Run `rom` through `script` and return palette-mode frames, one per `every` frames."""
    from cynes import NES  # a dev dependency, imported here so --help works without it

    script = DEFAULT_SCRIPT if script is None else script
    if not script:
        raise CaptureError("the button script is empty")
    if any(frames < 0 for _, frames in script):
        raise CaptureError("the button script has a negative frame count")
    if scale < 1 or every < 1:
        raise CaptureError("scale and every must be at least 1")

    nes = NES(str(rom))
    nes.step(frames=5)  # let reset finish and the first frame draw
    captured: list[np.ndarray] = []
    tick = 0
    for buttons, frames in script:
        nes.controller = buttons
        for _ in range(frames):
            frame = nes.step(frames=1)
            if tick % every == 0:
                captured.append(np.array(frame))  # copy: cynes hands out a read-only view
            tick += 1
    if not captured:
        raise CaptureError("the script produced no frames")
    return _to_palette_images(captured, scale)


def _to_palette_images(frames: list[np.ndarray], scale: int) -> list[Image.Image]:
    stack = np.stack(frames).astype(np.uint32)  # (n, 240, 256, 3)
    packed = (stack[..., 0] << 16) | (stack[..., 1] << 8) | stack[..., 2]  # one int per pixel
    values, inverse = np.unique(packed, return_inverse=True)
    if len(values) > 256:
        raise CaptureError(f"{len(values)} colours do not fit in a GIF palette")
    indices = inverse.reshape(packed.shape).astype(np.uint8)
    colours = np.stack([(values >> 16) & 0xFF, (values >> 8) & 0xFF, values & 0xFF], axis=1)
    palette = colours.astype(np.uint8).flatten().tolist()
    images = []
    for frame in indices:
        image = Image.frombytes("P", (frame.shape[1], frame.shape[0]), frame.tobytes())
        image.putpalette(palette + [0] * (768 - len(palette)))
        if scale > 1:
            image = image.resize(
                (image.width * scale, image.height * scale), Image.Resampling.NEAREST
            )
        images.append(image)
    return images


def frame_durations(count: int) -> list[int]:
    """Milliseconds each GIF frame is shown for.

    GIF delays are whole hundredths of a second, so 1/30 s (33.3 ms) cannot be stored.
    Repeating 30, 30, 40 ms averages exactly 1/30 s, so the ship moves at its real speed.
    """
    return [(30, 30, 40)[index % 3] for index in range(count)]


def save_gif(images: list[Image.Image], path: Path) -> None:
    """Write `images` as a looping GIF at 30 frames a second (see `frame_durations`)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Pillow stores a run of identical frames once and adds up their durations, so the
    # file can hold fewer frames than `images`; it plays the same.
    images[0].save(
        path,
        save_all=True,
        append_images=images[1:],
        duration=frame_durations(len(images)),
        loop=0,  # forever
        optimize=False,  # keep the palette identical on every frame
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("rom", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--scale", type=int, default=2, help="pixels per NES pixel (default 2)")
    parser.add_argument(
        "--frames", type=int, help="record this many frames with no buttons, not the default script"
    )
    args = parser.parse_args(argv)
    script = None if args.frames is None else [(0, args.frames)]
    if not args.rom.is_file():
        print(f"capture_gif: {args.rom} not found (run `make` first)", file=sys.stderr)
        return 1
    try:
        images = capture(args.rom, script, scale=args.scale)
    except CaptureError as error:
        print(f"capture_gif: {error}", file=sys.stderr)
        return 1
    save_gif(images, args.output)
    print(f"Wrote {args.output} ({len(images)} frames)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
