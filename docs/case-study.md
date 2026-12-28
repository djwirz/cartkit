# cartkit: a NES dev loop, built in small slices

![A small ship flying over a brick floor](ship.gif)

*Captured by `make gif` from the headless `cynes` emulator, not from Mesen; colours may differ slightly from Mesen's palette.*

cartkit is a from-scratch development loop for the Nintendo Entertainment System: 6502 assembly goes in, a ROM comes out, it opens in an emulator about a second after a file is saved, and a headless test in CI proves that the sprite moves when a button is pressed. The ROM itself is deliberately tiny: it boots, draws a brick floor, and lets you fly one ship around the screen. It is not a game.

## Why it exists, and what it is not

It was built because its owner has always wanted to make a Nintendo ROM and had no working setup. A dev loop is the part that decides whether a later game gets made: if an edit takes a minute to see, nothing gets made. So the first milestone is the loop, not the game.

It is a curiosity project. It does not show cloud, web, data, LLM or healthcare work, which is what most job postings ask for, and it is not a deployed or used product. Under 300 lines of assembly is a toy that works, not a body of work. It is worth having because the owner wanted it, and it is written up here as that, not as a career move.

## How it works

- **Source and build.** ca65 assembly in `roms/cartkit/src/`, linked by ld65 with a hand-written NROM memory map (`cfg/nrom.cfg`). `make` builds `build/cartkit.nes` and a symbol file.
- **Art.** Tiles are small indexed PNGs; a Python tool turns them into the NES's two-bit-per-pixel tile format, and palettes live in a TOML file (ADR 0008).
- **Frame loop.** Each frame the vertical-blank interrupt copies a shadow sprite table to the PPU by DMA and reads the controller; the main loop waits for that and moves the sprite (ADR 0009).
- **Dev loop.** `make run` opens the ROM in Mesen, `make watch` rebuilds and reopens on every save, and Mesen loads the debug symbols (ADR 0010). The details and the macOS setup are in [dev-loop.md](dev-loop.md).
- **Tests.** Unit tests for the Python tools, checks on the built ROM file and its symbol file, and headless runs of the ROM in `cynes` that press buttons and look at the frame.

## Decisions that mattered

Each is a short record in [docs/adr/](adr/), written in the pull request that made the decision.

| ADR | Decision |
|---|---|
| 0001 | Record decisions in the repository, as short ADRs. |
| 0002 | ca65 assembly only: no C layer, no NES framework. |
| 0003 | Mapper 0 (NROM): no bank switching. |
| 0004 | A Makefile for the build, Python for the tools. |
| 0005 | Mesen for people, `cynes` for tests. Mesen is never run in CI. |
| 0006 | PNGs converted to tiles by a small Python tool. |
| 0007 | CI builds the ROM and runs it headless, not just builds it. |
| 0008 | PNG palette index is the pixel value; palettes in TOML; two fixed tile sheets. |
| 0009 | The interrupt does fixed work; the main loop does logic; shadow sprites at `$0200`. |
| 0010 | `make run` restarts its own Mesen; `watchfiles`; cc65's `.dbg` symbols. |

## How it was tested, and what the tests cannot see

The tests assert behaviour, never exact pixels or cycle timing: a sprite exists at the start; each d-pad direction moves it that way by about a pixel per frame; it stops on release; after holding a direction for a long time it is still whole, on screen and above the floor. The ROM was also run in Mesen headless with a script, and Mesen and `cynes` gave the same numbers for the sprite's position and its limits. Two checks were done by eye in Mesen: the ship and floor look right, and the ship flies with the d-pad.

Not covered, and said so wherever it matters: whether the code fits in the vertical blank on real hardware, exact cycle timing, anything that differs between the emulators and a real console, and whether the debugger's source view shows `roms/cartkit/src/main.s` (the labels were checked, the source view was not). Hardware facts written from memory were marked unverified until a run confirmed them (see below).

## Numbers, in words

- The spec and its first ADRs were written on one day and the four slices were built and merged on the next. The spec had guessed a weekend, probably a second one; it went faster, probably because the work was planned a slice at a time and the questions that could sink it were checked early.
- Under 300 lines of assembly, roughly three quarters of it instructions and the rest comments; about 400 lines of Python tooling; about 700 lines of tests, 74 tests in all.
- CI passed on the first run of each of the five pull requests before this one.
- A clean build takes about a third of a second. From saving a file to the new ROM running in a new Mesen window takes about a second. `make test` takes about eight seconds, nearly all of it the headless runs.

## How it was built

Built with Claude Code, using a written spec, one pull request per slice, a decision record for anything expensive to reverse, and tests that run the real artifact as the working agreement.

## What went wrong

- **The spec linked the wrong Mesen.** It pointed at `SourMesen/Mesen2`, which showed a recent-looking release but is archived; the maintained fork is `nesdev-org/MesenCE`. Found when the repository's README was read.
- **Mesen would not start on macOS.** It looks for SDL2 at a fixed path that Homebrew's renamed `sdl2` formula no longer provides. The library had to be copied into place by hand. `brew list` showed `sdl2` and looked fine, which cost a round of diagnosis.
- **The screen filled with noise once real tiles existed.** The PPU's nametable memory is not zero at power-on (seen in `cynes`; real hardware not checked), and the first ROM only looked clean because every tile was blank. The reset code now clears it.
- **A test passed for a broken ROM.** The "stays on screen" check accepted a sprite that had wrapped around the edge to a one-pixel sliver. It was found by breaking the ROM on purpose, and the test now requires the sprite to keep its full size.
- **An assumption about Mesen was wrong.** Its single-instance mode was expected to hand a second launch to the open window; on this Mac it started a second window, and Mesen also ignores the normal quit signal. The run command was redesigned to restart its own Mesen, and a second window was opened next to the running one during the test.
- **A version pin was written from memory.** A pinned GitHub Action hash was typed in rather than copied from another repository. It was caught before the commit and replaced.
- **A failure check edited an untracked file.** The check that breaks the linker config on purpose could not be undone with `git checkout`, because the file was not tracked yet. It was restored by hand and the build rechecked.

What helped: writing every hardware claim down as unverified until a run confirmed it. Several were confirmed this way, in `cynes` (a sprite is drawn one line below its Y byte, palette index 0 is transparent for sprites, the controller reads out Right last) and one turned out to matter (the nametable noise).

## What is left

It is not a game. Scrolling, sound, animation and a bigger mapper were left out on purpose; each would start with a new decision record, and nothing here promises them.
