# cartkit: spec

Status: Living document (updated in slices 1-4 and for the cruise scope, 2026-12-28) · Date: 2026-12-15 · Owner: Dan

This spec is for the first ROM. The second, a self-driving golf course mower, has its own: [mow-spec.md](mow-spec.md). How ROMs are laid out from here on, and how they appear on the site: [roms-spec.md](roms-spec.md).

Items marked **(unverified)** come from memory or a quick read, not from a check against current docs or a run on this machine. The last section lists them.

## 1. Problem and goal

Dan wants to make a Nintendo ROM. The first thing a game needs is not a game but a dev cycle: write source, build a ROM, see it run, repeat, quickly, with a way to check a change without watching the screen. cartkit builds that cycle for the NES and stops at the first milestone: a ROM that boots, shows a background and one sprite, and moves the sprite with the controller. It is shaped so a game can later be built on it.

## 2. Non-goals

A game; sound; scrolling and animation beyond what the cruise scope in section 6 names (that scope lifted the first milestone's ban on both); mappers beyond NROM ([ADR 0003](adr/0003-nrom-mapper.md)); C code ([ADR 0002](adr/0002-ca65-assembly-only.md)); flash-cart or real-hardware support; a release pipeline for the ROM (the one thing published is the plain-language page in `docs/site/`, to GitHub Pages); any commercial ROM or Nintendo asset.

## 3. Appetite

- **Time:** a weekend for the first milestone is the honest estimate, and a second weekend is likely, because 6502 assembly and the PPU's rules are new to Dan. Four small PRs after this one.
- **Money:** nothing. No cloud, no paid tool.
- **If time runs short, cut in this order:** the README GIF and case study; `make watch`; debug-symbol polish. Never cut: the build, the headless test, CI, the asset tool.
- **Rank:** after the queued backlog (postings-driven work comes first). This is a side project with a smaller portfolio signal; see section 10.

## 4. How the loop works

```
  *.s ──ca65─▶ build/*.o ─ld65 (cfg/nrom.cfg)─▶ build/cartkit.nes ─▶ Mesen 2   (make run, by eye)
  *.png ─tools/png2chr.py─▶ build/*.chr ─(linked in)─▲                └▶ cynes + pytest (make test, in CI)
```

- **Source:** ca65 assembly in `roms/cartkit/src/`, with the header in `shared/header.s` (the `*.png` above are in `roms/cartkit/assets/`): a header, reset code, an NMI handler (vertical-blank interrupt) that copies sprite data to the PPU by DMA and reads the controller, and a main loop.
- **Linker config:** `cfg/nrom.cfg`, written by hand, not copied from a library ([ADR 0004](adr/0004-make-and-python-tools.md)). It lays out the iNES header, 32 KiB of program ROM and 8 KiB of tile ROM.
- **Assets:** 8x8-pixel tiles drawn as small PNGs with at most four colours; `tools/png2chr.py` writes the NES's two-bit-per-pixel tile format and a palette include ([ADR 0006](adr/0006-python-asset-pipeline.md)).
- **Run by eye:** `make run` builds and opens the ROM in Mesen 2, the debugger-grade emulator ([ADR 0005](adr/0005-mesen-for-humans-cynes-for-ci.md)).
- **Run by machine:** `make test` builds the ROM and runs pytest. The tests use the `cynes` Python package to run the ROM headless, press buttons and read the frame ([ADR 0007](adr/0007-ci-builds-and-runs-the-rom-headless.md)).

## 5. Layout

```
roms/cartkit/   this ROM: src/main.s, assets/ (PNG art, palettes)
roms/mow/       the second ROM, the same way
shared/         header.s, the iNES header both ROMs use
cfg/nrom.cfg    ld65 memory map
tools/          png2chr.py and friends (Python)
tests/          pytest: tool unit tests, headless ROM tests
docs/           spec, ADRs, dev-loop notes
Makefile        rom, run, test, watch, clean
```

## 6. Milestone and slice plan (one PR each, after this spec)

1. **Toolchain skeleton.** Makefile, `cfg/nrom.cfg`, a minimal ROM that boots and fills the screen with one colour, `pyproject.toml` with uv, ruff and pytest, a first test (header is valid, ROM size right), the CI build job, branch ruleset file. Measure and report the build time in words.
2. **Asset pipeline.** `png2chr.py` with unit tests (known PNG in, known bytes out, rejects images with more than four colours); a palette file format; first background tile and sprite from PNGs, linked into the ROM.
3. **Background, sprite, controller.** Draw a background, one sprite via OAM DMA, read the controller in NMI, move the sprite. Headless tests: sprite present at the start position; moves right, left, up, down; stays on screen.
4. **The dev loop.** `make run` (open in Mesen 2), `make watch` (rebuild on change), debug symbols loaded in Mesen, `docs/dev-loop.md` written from what was learned, including what was slow or wrong.
5. **Optional (done):** README GIF from an emulator capture (`make gif`, `cynes`, [docs/ship.gif](ship.gif)); [case study](case-study.md) with how it was built and what went wrong.

Milestone is done when slice 3 merges. The goal "a fast dev loop" is done when slice 4 merges. Slice 5 was optional and is done.

### Cruise: a round-out of the ROM and its page

New scope. Dan approved these mock-ups on 2026-12-28, over a "hover" version with a still sky. **Slices 6 to 9 are built; 10 is not.** It is still not a game.

![Mock-up of the game: a side-on ship with a flame, clouds, two bands of hills and a scrolling brick floor](cruise/game-mockup.gif)

*A mock-up drawn outside the ROM, in the colours `cynes` shows. The ship's flight path is made up.*

![Mock-up of the page: the same sky, clouds, hills and ship](cruise/page-mockup.png)

*A mock-up of `cartkit`'s page. The bar at the top right belongs to the mock-up. When built, the bottom strip hides whatever scrolls behind it.*

**The game**
- **Ship:** 16x16 pixels (four sprites), side-on, always facing right, in the three colours the ship has now. Behind it, one flame sprite with two frames that alternate, in a second sprite palette (red, orange, white).
- **Moving it:** the d-pad as now. The bounds shrink so the whole ship stays on screen and above the floor, with room for the flame at the left edge.
- **Sky:** flat white clouds with a pale base and two flat bands of green hills, in two more background palettes (three of four in use). No dithering or texture.
- **Motion:** the floor and sky drift left whether or not a button is held. The floor moves about half a pixel a frame and the sky about half as fast as the floor.

**The page:** the same clouds (still, at the sides, hidden on narrow screens) and hills, and the new ship crossing the bottom strip. The words change to say what the ROM then does.

**Slices** (one PR each)

6. **Ship and flame.** New sprite tiles and palette; the ship is a group of four sprites. **Built**: the tests find sprites by switching them off for a frame (`PPUMASK`), and the recording's button script is a little longer so the flicker loops cleanly.
7. **Clouds and hills**, still. This needs the attribute table (which palette each 16x16 block uses), not written today. **Built**: the screen is drawn as one picture ([ADR 0019](adr/0019-a-screen-as-one-picture.md)) and uses about 70 of the 256 background tiles. The tests find sprites by switching the background off.
8. **The drift**, floor and sky together at the floor's speed. **Built**: the NMI writes `PPUSCROLL`, and one screen wraps round without a seam (checked in `cynes` and Mesen, not on hardware). The recording is now a whole screen's drift long, and a little under 1 MB.
9. **The slower sky.** The scroll (`PPUSCROLL`) is changed partway down the frame, when the PPU reports "sprite 0 hit" (`PPUSTATUS` bit 6) at the floor. An ADR in this PR records the choice, because it gives sprite 0 a fixed job and the ship moves to later sprites. **Built** ([ADR 0020](adr/0020-split-the-scroll-with-sprite-0.md)): the split is on line 207. The loop is now twice as long, so the recording is made at 1x instead of 2x and stays a little under 1 MB.
10. **The page theme.** Built as `cartkit`'s theme, on the site generator (slice 3 of [roms-spec](roms-spec.md), built since this was written). It does not need the menu.

Until slice 10, the recording on the page shows the new game while the bottom strip and the link-preview picture still show the old ship.

**Testing** (behaviour only, as in section 7)
- White is shared by the ship and the clouds, so the tests can no longer find the ship by colour alone. Slice 6 replaced that.
- The test that nothing but the sprite is above the floor went in slice 7.
- From slice 8: the background moves with no button pressed, and the ship does not. From slice 9: the floor moves further than the sky in the same time.
- **Not covered by CI:** whether the split is steady and the NMI work fits in vertical blank. Checked by eye in Mesen.
- `make gif` must record a whole number of scroll loops, or the GIF jumps when it repeats.

**Unverified:** that the split is steady on hardware (it is in `cynes` and Mesen); that Mesen shows these colours much as `cynes` does.

## 7. Testing (and what it cannot see)

- **Python tools:** ordinary unit tests.
- **ROM, headless:** `cynes` runs the ROM frame by frame, returns a 256x240 RGB frame, and takes controller input. A spike on 2026-12-15 (hand-written ROM, scratch directory, not in this repo) found the sprite's top-left pixel at x=128 and at x=147 after holding Right for 20 frames; i.e. it works and the movement is measurable, with about one pixel per frame. Tests should assert on movement direction and a range, not exact pixels, to avoid pinning emulator timing.
- **Cannot see:** whether the code fits in vertical blank on real hardware, exact cycle timing, sprite flicker limits, and anything that differs between `cynes` and real hardware. Those are checked by eye in Mesen and are not CI claims. **(unverified)**: that `cynes` matches Mesen on this ROM; the first headless test slice should also run the same ROM in Mesen and compare by eye.
- **No assembly unit tests.** Assembly is tested through the built ROM only.

## 8. CI

On every PR and push to `main`: install uv, `uv sync --locked`, install cc65 (apt on Ubuntu, **(unverified)** package name and version; if apt's version is old, build from the cc65 release tarball), `make rom`, `ruff check`, `ruff format --check`, `pytest`. Upload the built ROM as an artifact. Gitleaks runs as in token-keeper. The planning PR has only the gitleaks job, because there is no code to build yet.

Mesen is never run in CI.

## 9. Security and hygiene

No secrets, no accounts. Pinned actions and locked Python dependencies, with Dependabot monthly as in token-keeper (added in slice 1). Mesen is downloaded by hand from the MesenCE releases page (below) and not committed. No ROM binaries are committed (`.gitignore`); no copyrighted ROMs ever.

## 10. What the project shows, and does not show, for a portfolio

**Shows:** curiosity and range; comfort in a low-level language and a hardware-constrained platform; build-system and CI craft; Python tooling around an unusual target; an end-to-end test that runs the artifact; decisions written down.

**Does not show:** anything about cloud, web, data, LLMs or healthcare, which is what the postings searched so far ask for; production engineering at scale; a deployed or used product. Assembly size is small, and the first milestone is a few hundred lines, not a body of work. A reader will see a toy that works. It is worth building because Dan wants to, and the case study (if one is written) should say that, not dress it up as a career move. Do not put it ahead of backlog items that close résumé gaps.

## 11. Acceptance criteria (first milestone, depth 3)

- A clean checkout builds a ROM with `make` given cc65 and uv.
- The ROM boots in Mesen 2, shows a background and one sprite, and the sprite moves with the d-pad.
- `make test` and CI run the headless test and it passes; it fails if the sprite does not move (check by breaking the code once and noting it in the PR).
- At least the ADRs in this PR; one more for any decision the slices reverse.
- README says plainly what it is and is not, and how to run it.

## 12. Open questions

1. ~~Does Mesen 2 on this Intel Mac launch a ROM from the command line, and does it load a symbol file written by ld65?~~ Settled in slice 4 (2026-12-16, MesenCE 2.2.1, [ADR 0010](adr/0010-run-watch-and-symbols.md)): `Mesen <rom>` opens the ROM, and it auto-imports `build/cartkit.dbg` (confirmed by a headless Lua label lookup). Its single-instance hand-off did not work here, so `make run` restarts its own Mesen. Still **(unverified)**: the debugger's source view, by eye. The emulator is MesenCE (`nesdev-org/MesenCE`, the maintained fork; `SourMesen/Mesen2` is archived at 2.1.1). It needed a hand-copied SDL2 library on this Mac; see `docs/dev-loop.md`.
2. Does `cynes` build cleanly on the CI runner and on this machine? On this machine (Intel Mac, Python 3.12) it built from source in about half a minute, because PyPI lists macOS wheels for arm64 only; PyPI has a Linux x86-64 CPython 3.12 wheel, which CI should use (settled when slice 3's CI run passes). **(unverified)**: its licence (the PyPI licence field is empty, the source files carry a GNU licence header) and its long-term maintenance; it is a test-only dependency, pinned to `>=0.1.3,<0.2` in `pyproject.toml` and locked.
3. ~~Do ca65 and ld65 from apt on `ubuntu-latest` match the 2.18 installed here?~~ Settled in slice 1 (2026-12-16): the apt package `cc65` installs 2.19-2build1, whose `ca65 --version` prints V2.18, and `make test` passes on the runner.
4. ~~Palette: how many background and sprite palettes does the milestone need?~~ One each; file format in [ADR 0008](adr/0008-asset-formats.md) (slice 2).
5. ~~Is a `make watch` dependency (`watchfiles`) worth it, or is a shell loop enough?~~ `watchfiles`, a pinned dev dependency (ADR 0010).

## 13. Unverified claims, collected

- Mesen's debugger source view and the debugger and tile viewer menu names (open question 1); not looked at by eye.
- `cynes` licence and its long-term maintenance (open question 2).
- Apt package name and version for cc65 on Ubuntu (section 8).
- That `cynes` and Mesen agree on this ROM (section 7): agreed on the program's state (position and clamps, checked headless on 2026-12-16) and on the ship moving by eye; pixel-level rendering was not compared.
- Everything about the 6502 and PPU in the ADRs is from general knowledge; slices 1-3 confirm it by running code. Confirmed in `cynes` (not yet on real hardware): nametable RAM is not zeroed at power-on; sprite pixels are drawn from one line below the sprite's Y byte; palette index 0 is transparent for sprites; PPUCTRL bit 3 selects the sprite pattern table; the controller reads out A first and Right last, and any wrong claim gets corrected by a new ADR or a note in the PR.
