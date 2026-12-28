# 18. One folder and one manifest per ROM; the site is generated from them

Date: 2026-12-28
Status: Accepted

## Context
More ROMs are expected, each with its own look on the site and a selector to move between them. Today the second ROM costs hand-copied `Makefile` rules, a CI line and a test file, and the site is built for exactly two looks: a toggle, `ship-only` and `mower-only` classes, and a `theme.js` that names `mower`. [ADR 0011](0011-two-roms-one-repo.md) left the first ROM's folders at the top of the repo and said moving it later would be a new ADR.

## Options considered
1. **A written checklist, everything still edited by hand.** Cheapest now, but every new ROM still edits every page.
2. **A manifest per ROM; the build, tests and a small site generator read it.** A new ROM is mostly a new folder. There is a generator to keep.
3. **One page that switches ROMs with JavaScript.** Little to generate, but a shared link loses its own title, text and picture, which `mower.html` was made to have.

For the first ROM: **leave it** (a special case in every rule that looks for ROMs) or **move it** under `roms/` (a one-time change of many paths).

## Decision
Option 2, and move the first ROM. [roms-spec.md](../roms-spec.md) has the detail.

- Every ROM is `roms/<name>/` with `rom.toml`, `src/` and `assets/`. The first becomes `roms/cartkit/` and still builds `build/cartkit.nes`.
- `rom.toml` is what marks a folder as a ROM. The `Makefile`, the tests and the site generator find ROMs through it; none of them keeps its own list.
- Build steps only one ROM needs go in `roms/<name>/rom.mk`.
- The header both ROMs share moves to `shared/header.s`.
- A `[site]` table in the manifest puts a ROM on the site. A Python tool writes one page per ROM, a menu listing them all and the themed research pages. The generated site is not committed.
- A theme is how the website looks for one ROM. It does not change the ROM, and it does not group ROMs.
- Recordings and link-preview pictures stay committed. The site is never given a ROM or symbol file.

This replaces two parts of ADR 0011: where the first ROM's files are, and where the shared header is. The rest of it stands.

## Why
The number of ROMs is expected to keep growing, so the cost that matters is the cost of the next one. Moving the first ROM is cheapest while there are only two.

## Consequences
- Paths in merged ADRs and pull requests (0008, 0010, 0011) describe the old places.
- Publishing the site gains a build step, so a broken manifest can break it. The same build runs in `make test`.
- Page words stay hand-written HTML, one file per ROM. Only what surrounds them is generated.
- Theme colours are typed into the manifest, not derived from the ROM's palettes, so they can drift.
- A ROM that needs another mapper still needs its own linker config and header (ADR 0011).
