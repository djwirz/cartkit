# cartkit

A from-scratch dev loop for the Nintendo Entertainment System: write 6502 assembly, run `make`, and a ROM boots in an emulator within seconds. CI builds the ROM on every pull request and runs it headless to check that a sprite moves when a button is pressed.

**Status: planning.** Nothing builds yet. The spec and decisions are in [docs/](docs/spec.md); the first milestone is a ROM that boots, shows a background and one sprite, and moves it with the controller. It is not a game.

## Plan in one paragraph
ca65 assembly linked by ld65 (cc65 suite), NROM mapper, a Makefile, Python tools for turning PNGs into tiles, Mesen 2 to develop with, and the `cynes` Python emulator for headless tests in CI. See the [spec](docs/spec.md) and the [decisions](docs/adr/).

## What this is and isn't
It is a learning and tooling project: a working edit-build-run loop, a tested asset pipeline and a ROM small enough to read in an evening. It is not a game, has no sound, no scrolling and no real-hardware support, and it says nothing about cloud, web or data work. Section 10 of the spec says what it does and does not show.

## Requirements (once slice 1 lands)
cc65 (tested with 2.18), make, [uv](https://docs.astral.sh/uv/), and [Mesen 2](https://github.com/SourMesen/Mesen2) to run the ROM by hand.

## Licence
MIT.
