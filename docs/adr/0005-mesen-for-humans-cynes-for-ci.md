# 5. Mesen 2 for people, cynes for tests

Date: 2026-12-15
Status: Accepted

## Context
Two different needs: a good emulator and debugger to develop with, and a scriptable one to test in CI. A spike on 2026-12-15 showed that the `cynes` Python package (version 0.1.3) can boot a hand-written ROM headless, accept controller input, and return RGB frames; holding Right moved the sprite from x=128 to x=147 in 20 frames. Mesen 2 (release 2.1.1 seen on 2026-12-15) has builds for macOS Intel, macOS ARM, Linux and Windows.

## Options considered
1. **Mesen 2 by hand, cynes in tests.** Best debugger for people (memory, PPU and event viewers; breakpoints); a pure-Python test harness.
2. **Mesen 2 for both**, using its Lua scripting and test-runner mode. One emulator, authoritative, but headless mode on Linux CI is untested here and takes setup.
3. **FCEUX or others.** Older tooling and weaker debugging for the effort.
4. **Hand-written 6502 and PPU emulation in Python.** A different, larger project.

## Decision
Option 1. Mesen 2 is the development emulator and debugger; `cynes` runs the headless tests. Mesen is never run in CI.

## Why
Each tool does what it is best at, and the tests stay in Python. The cost is that two emulators could disagree.

## Consequences
- Tests assert on direction and ranges, not exact pixels or cycle timing, and slice 3 checks the ROM in Mesen by eye as well.
- Risks to watch: `cynes` is a young project with no licence field on PyPI (unverified: check the repository before relying on it), and it ships macOS wheels for arm64 only, so it builds from source on this Intel Mac.
- If `cynes` proves unreliable, revisit with option 2.
- The Mesen download and its command-line and symbol-file behaviour are checked in slice 4.
