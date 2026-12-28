# cartkit

**[See it on the website →](https://djwirz.github.io/cartkit/)** What this is in plain language, with recordings. No programming needed.

A from-scratch dev loop for the Nintendo Entertainment System: write 6502 assembly, run `make`, and a ROM boots in an emulator within seconds. CI builds the ROM on every pull request and runs it headless to check that a sprite moves when a button is pressed.

[![A small ship flying over a brick floor](docs/ship.gif)](https://djwirz.github.io/cartkit/)

*Played by `make gif` in the headless `cynes` emulator, not in Mesen; colours may differ slightly from Mesen's palette.*

**Status: finished as planned (slices 1-5): the first milestone, the dev loop, this GIF and a case study.** `make` builds a ROM that boots, draws a brick floor and one sprite, and moves the sprite with the d-pad; `make test` runs it headless and checks that it moves. Not a game. The spec and decisions are in [docs/](docs/spec.md).

```
make          # build every ROM: build/cartkit.nes and build/mow.nes
make run      # build, then open the ROM in Mesen (set MESEN, see docs/dev-loop.md)
make watch    # rebuild and reopen in Mesen whenever a source or asset file changes
make gif      # re-record docs/ship.gif from the ROM (after changing the ROM)
make site     # write the website to build/site/
make test     # build, then ruff and pytest (tool unit tests, ROM header, size and tile data, symbols, and headless runs of the ROM)
make clean
```

Each ROM's source, art and manifest (`rom.toml`, which is what makes the folder a ROM) are in its own folder, [`roms/cartkit/`](roms/cartkit/) and [`roms/mow/`](roms/mow/); the header file both use is [`shared/header.s`](shared/header.s).

How the loop works, how to set up Mesen on a Mac, and what was slow or wrong along the way: [docs/dev-loop.md](docs/dev-loop.md). What was built, how it was tested, and what went wrong: [docs/case-study.md](docs/case-study.md).

## The second ROM: a golf course that mows itself
`mow` is being built as something to leave running and watch: a small person with a mower drives themself and lays down mowing stripes. So far a round starts on an island golf hole seen from above and wipes to close views of the tee, the fairway and the green in turn (straight stripes, then diagonal ones on the green), walking on across the hole between them; then night falls on the finished hole, the grass grows back in the dark, and at daybreak it starts again, forever ([spec](docs/mow-spec.md)).

```
make run ROM=mow     # build, then open build/mow.nes in Mesen
make watch ROM=mow
```

A whole round takes just under ten minutes, and the controller does nothing.

## In plain language
There is a [small website](https://djwirz.github.io/cartkit/) for people who do not program, built by `make site` from the ROMs' manifests and [`docs/site/`](docs/site/): what this is, the recording, and two pages of research (checked 2026-12-18) on [ways to draw the art](https://djwirz.github.io/cartkit/art.html) and [ways to put it on a real cartridge](https://djwirz.github.io/cartkit/cartridge.html). None of the cartridge options has been tried.

## Getting started
You need cc65 (provides `ca65` and `ld65`), make and [uv](https://docs.astral.sh/uv/). The Python tools and tests use Python 3.12 (`requires-python` is `>=3.12,<3.13`; uv fetches it).

```
uv sync          # Python tools and test dependencies
make             # build every ROM
make test        # build, lint, and run the tests headless (no emulator window)
```

`make test` is what CI runs, on Ubuntu with cc65 from apt. To see the ROM yourself you need Mesen 2 (MesenCE) and `make run`; that has only been set up on one Intel Mac (macOS), and the setup is in [docs/dev-loop.md](docs/dev-loop.md). Apple Silicon, Windows and real hardware have not been tried. No ROM binary is committed; the built ROM is a CI artifact.

## Plan in one paragraph
ca65 assembly linked by ld65 (cc65 suite), NROM mapper, a Makefile, Python tools for turning PNGs into tiles, Mesen 2 to develop with, and the `cynes` Python emulator for headless tests in CI. See the [spec](docs/spec.md) and the [decisions](docs/adr/).

## What this is and isn't
It is a learning and tooling project: a working edit-build-run loop, a tested asset pipeline and a ROM small enough to read in an evening. It is not a game, has no sound, no scrolling and no real-hardware support (it has only been run in emulators), uses no commercial ROMs or Nintendo assets, and it says nothing about cloud, web or data work. Section 10 of the spec says what it does and does not show.

## Requirements
cc65 (tested with 2.18), make, [uv](https://docs.astral.sh/uv/), and [Mesen 2 as MesenCE](https://github.com/nesdev-org/MesenCE/releases) (the maintained fork; tested with 2.2.1) to run the ROM by hand. On macOS, Mesen needs SDL2; see spec open question 1 for a Homebrew gotcha.

## Licence
MIT.
