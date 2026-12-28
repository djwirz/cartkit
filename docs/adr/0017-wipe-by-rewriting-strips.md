# 17. A view changes by rewriting the screen on show, a strip at a time

Date: 2026-12-28
Status: Accepted. Supersedes one point of [ADR 0014](0014-a-round-is-still-screens.md): where the next screen is written.

## Context
The approved journey changes view by a wipe: the mower drives across and leaves the next screen behind it. ADR 0014 planned to write that screen into the hidden nametable and then show it, and marked this unproven. Showing another nametable swaps the whole picture at once; a sideways wipe needs the old screen on one side and the new on the other.

## Options considered
1. **Rewrite the screen on show, left to right**, under the mower.
2. **Hidden nametable, then swap.** A hard cut, not a wipe.
3. **Two nametables and a horizontal scroll.** That slides the view, which the spec rules out.

## Decision
Option 1.
- A strip is 2 tile columns: 60 tile numbers and 8 attribute bytes, built by the main loop and written by the NMI handler in one vertical blank. `PPUCTRL` bit 2 makes each write step down a column.
- An attribute byte covers 4 tiles across, so for the left strip of a pair it takes half its bits from the new screen and half from the old.
- The rest of ADR 0014 stands: still screens, one tile sheet, NROM.

## Why
It is the approved look, and it needs no second nametable, no scroll and no blank frame.

## Consequences
- A strip write and the OAM DMA finished 16 of the 20 lines of vertical blank in MesenCE (2026-12-28). Not tried on real hardware **(unverified)**. There is little room to add work to those frames, and the tile queue is left empty during a wipe.
- Screens a wipe passes between must share their palettes, since those are not changed.
- A wipe takes about three seconds.
