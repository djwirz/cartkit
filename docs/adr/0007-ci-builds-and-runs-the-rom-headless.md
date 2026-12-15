# 7. CI builds the ROM and runs it headless

Date: 2026-12-15
Status: Accepted

## Context
The artifact is a ROM, not a deployed service. The honest equivalent of "tests and CI" is: build it from a clean checkout, then prove it behaves by running it. The spike in ADR 0005 shows a headless run is workable.

## Options considered
1. **Build, lint, and headless emulator tests.** Proves boot and movement, in Python.
2. **Build only** (assemble, link, check the iNES header). Simplest and robust, but nothing proves the ROM runs.
3. **Screenshot comparison against golden images.** Strong for graphics; brittle against emulator and palette changes.

## Decision
Option 1 on every PR: build, ruff, pytest (tool tests and headless ROM tests). The ROM is uploaded as an artifact. Screenshot goldens are not used; tests check behaviour (a sprite exists, it moves in the pressed direction).

## Why
It is the strongest check that stays cheap and stable. If `cynes` fails on the runner, the fallback is option 2 for CI with the headless tests kept for local runs, recorded in a new ADR.

## Consequences
- CI needs cc65 on the runner (apt package or a release tarball; unverified, settled in slice 1).
- Timing, cycle counts and real-hardware behaviour remain untested; the docs say so.
- Tests get a short per-test timeout so a hung ROM cannot hold a runner.
