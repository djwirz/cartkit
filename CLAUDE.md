# cartkit: instructions for Claude

A NES development loop: build a ROM from ca65 assembly, run it in an emulator, and test it headless in CI. First milestone: boot, show a background and one sprite, move it with the controller. Not a game yet. Use they/them for Dan.

## Status
All planned slices (1-5) are done: the milestone, the dev loop, the README GIF and the case study. Further work is new scope: spec first, a new ADR for anything expensive to reverse. Read `docs/spec.md` (slice plan in section 6) and `docs/artifact-spec.md` first. Items marked unverified in the spec are not facts yet: check them when their slice comes up.
Second ROM, `mow` (a self-driving golf course mower): `docs/mow-spec.md` (slices in section 7) and ADR 0011. Dan approves mock-ups of a new look before it is built. Mower work leaves the first ROM as it is.
The first ROM's next scope, "cruise" (a bigger ship, a sky and a drifting floor), is in `docs/spec.md` section 6, slices 6-10. Slices 6 (ship and flame), 7 (clouds and hills), 8 (the drift), 9 (the slower sky) and 10 (the page theme) are built: the cruise scope is done.
Adding ROMs and the site selector: `docs/roms-spec.md` (slices in section 7) and ADR 0018. Agreed. All four slices are built (one folder and `rom.toml` per ROM, the `Makefile` finds them; the shared header is in `shared/`; `tools/mksite.py` generates the site, with a ROM menu). Adding a ROM: the checklist in section 3.

Third ROM, `backyard` (a yard seen from above): `docs/backyard-spec.md` (slices in section 5) and ADR 0021. All three slices are built (the yard, fire and smoke, its website page). It reads no controller; don't call it self-playing in anything a visitor reads.

## How we work
- Pull requests only; never push to `main`. Merged PRs are the project's record.
- Spec first, then one thin slice per PR. Start each slice in plan mode.
- Every decision that would be expensive to reverse gets an ADR in `docs/adr/` (format: ADR 0001). Don't decide silently in code.
- ADRs are written as `Accepted` in the PR that adds them; merging is the acceptance. Never rewrite a merged ADR's decision: add a new ADR that supersedes it.
- When the spec and the code disagree, stop and ask; update the spec in the same PR if the decision changes.
- Built with Claude Code. If a case study is written, it says so once, briefly, under "How it was built"; mistakes go under "What went wrong" without attributing them to the AI. Note real mistakes in PR descriptions.
- Dan is new to 6502 and the PPU. Explain what a piece of assembly does and why, and name the hardware register, not just the opcode. Never state a hardware fact as certain unless it was checked by running code or against a source; mark it unverified.

## Constraints
- Never employer code, data or names beyond what's public. No commercial ROMs, Nintendo assets or copyrighted art; art is original or public domain.
- Art is indexed PNGs in `roms/<name>/assets/` (pixel value = palette index) and palettes are `palettes.toml` beside them; see ADR 0008 (`cartkit`'s background is one picture of the screen: ADR 0019). Generated files go in `build/`.
- Python for tooling (uv, ruff, pytest); ca65 assembly for the ROM (ADR 0002). No C layer, no NES framework.
- Free tools only; no cloud account.
- No ROM binaries in the repo; the built ROM is a CI artifact.
- Develop against the real thing: `make run` in Mesen 2 is how a change is judged; `make test` (cynes, headless) is how CI judges it. Tests assert behaviour (sprite exists, moves the right way), never exact pixels or cycle timing.
- Secrets never in the repo or PR text (there should be none).
- Numbers in docs: honest estimates in words, never false precision.
- Target depth: tests and CI, ADRs. "Deployed" and "observability" don't apply to a ROM; don't fake them.

## Commands
`make` builds every ROM in `roms/*/rom.toml` (and their `.dbg` symbols); `make run` opens `cartkit` in Mesen, `make run ROM=mow` the second ROM (`MESEN` in the environment or untracked `local.mk`); `make watch` rebuilds and reopens on change; `make test` builds, then runs ruff and pytest; `make gif` (re-record `docs/ship.gif` in `cynes`, or `ROM=mow` for the mower pictures; regenerate after changing the ROM); `make site` (writes the website to `build/site/`); `make clean`. See `docs/dev-loop.md`.
