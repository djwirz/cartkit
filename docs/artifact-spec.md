# Artifact spec: cartkit

## One line
A from-scratch NES development loop: edit 6502 assembly, run `make`, and a ROM boots in an emulator in seconds, with Python tools for the art and a headless test that proves in CI that the sprite moves. Not a game yet.

## Market skills it proves
Be honest about this one: it does not map onto the top-demand skills in the postings searched so far (cloud, LLM, data, web). What it does show:
- Low-level systems work: memory-mapped hardware, interrupts, a fixed cycle budget (6502 assembly, linker configuration).
- Build and toolchain engineering: a cross-assembler and linker driven by Make, reproducible builds, a fast edit-build-run loop.
- Python tooling and testing: an asset pipeline (PNG to NES tiles) and pytest tests that drive an emulator headless.
- CI that builds an artifact and tests it by running it.

It is a curiosity-and-craft project. It ranks after the postings-driven work in the backlog, and the résumé should not lean on it (see spec section 10).

## Problem and users
- Who has the problem: Dan, who has always wanted to make a Nintendo ROM and has no working NES dev setup.
- What they do today: nothing; there is no loop. cc65 is installed on this machine (version 2.18); no emulator is.
- Why it matters: a dev loop is the part that decides whether a later game gets built. If an edit takes a minute to see, nothing gets made. A weekend spent on the loop, not the game, is what makes the game cheap.

## Scope
- Must have (first milestone): a ROM built from source that boots, shows a background and one sprite, and moves the sprite with the controller, in Mesen 2 and in the headless test.
- Must have: `make` builds the ROM; `make run` builds and opens it in Mesen 2; `make test` runs the checks; CI builds the ROM and runs the headless test on every pull request.
- Must have: a Python tool that turns PNGs into NES tile data and palettes, so art is edited as images.
- Nice to have: `make watch` rebuilds on save; debug symbols so Mesen shows labels; a short "how the dev loop works" doc.
- Non-goals (on purpose): a game, music or sound, scrolling, sprite animation, mappers beyond NROM, a C layer, real-hardware (flash cart) support, a release or publishing pipeline for the ROM.

## Success metric
- An edit-to-running-ROM loop of a few seconds in Mesen 2 on this machine (measured and reported in words in the first slice; no promised number).
- The sprite-moves test passes in CI: it boots the ROM headless, holds Right, and checks that the sprite's pixels moved.
- Dan can say, from memory, what the NMI handler, the OAM DMA and the controller read each do.

## Constraints
- Time: a weekend of focused work for the first milestone is the honest estimate; 6502 is a real learning curve, so a second weekend is likely.
- Budget: nothing. Free tools only; no cloud account; no paid service.
- Data and privacy: none. Art is made for the project (or public-domain); no commercial ROMs or Nintendo assets in the repo.
- Hosting: the ROM is not deployed; the artifact is the ROM built in CI. The plain-language page in `docs/site/` is on GitHub Pages.
- Platform: development on this Mac (Intel, macOS), CI on Ubuntu.

## Quality plan
- Tests: unit tests for the Python asset tools; an end-to-end headless emulator test of the built ROM (boots, background drawn, sprite present, sprite moves for each direction). No unit tests of assembly beyond that; stated plainly in spec section 10.
- Evals: none (no AI feature).
- Observability: not applicable to a ROM. The nearest thing is Mesen's debugger and the symbol file from the linker, documented, not automated.
- Accessibility and performance targets: the main loop must finish its work inside the vertical blank each frame (a cycle budget, checked by eye in Mesen's profiler or event viewer; headless checks cannot see it).
- Security basics: no secrets; gitleaks in CI; third-party tools pinned in `pyproject.toml` and `uv.lock`; Mesen downloaded from its official release page by hand, never executed in CI.
- CI/CD: on every PR, build the ROM with cc65, run ruff and pytest (including the headless run). The ROM is never deployed; a push to `main` that changes the page in `docs/site/` publishes it to GitHub Pages. The ROM is uploaded as a build artifact.

## Depth target
Current rung: 0 (planning only) · Target rung: 3 (engineered: tests and CI, at least one ADR). "Deployed" and "observability" have no meaning for a ROM; the README says so and does not pretend otherwise.

## Build stack (in order)
1. Toolchain skeleton: Makefile, linker config, header, a ROM that boots to a solid background colour; CI builds it.
2. Asset pipeline: Python PNG-to-CHR and palette tool with tests; the first tiles and sprite come from PNGs.
3. Background and one sprite on screen; controller read; the sprite moves; headless test for it.
4. The dev loop: `make run`, `make watch`, debug symbols in Mesen, the how-it-works doc.
5. (Optional, later) README GIF captured from the emulator, case study.
