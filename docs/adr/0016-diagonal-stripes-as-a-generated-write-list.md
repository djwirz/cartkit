# 16. Diagonal stripes: split tiles, and a list of writes made at build time

Date: 2026-12-28
Status: Accepted

## Context
The green's stripes run at 45 degrees ([mow-spec](../mow-spec.md) section 1). The background is a grid of square tiles, so a stripe edge cuts many tiles in two, and while mowing, one half of such a tile is cut before the other. The ROM's rule for upright lanes, "add a fixed number to the uncut tile", cannot express that.

## Options considered
1. **Split tiles, and the tool lists what to write and when.** The ROM only counts pixels and plays the list.
2. **Keep the state of every half tile in RAM** and work out each tile in assembly. About 200 bytes of state and more code, for something that is the same every round.
3. **Stripes in steps of whole tiles.** No new tiles, but a staircase edge, not the approved look.

## Decision
Option 1.
- A stripe is 16 pixels of `x + y`, so a tile is either wholly in one stripe or split exactly along its diagonal. The split tiles are six pairs of tones in each of five shapes.
- `tools/mkcourse.py` drives the mower along each stripe in turn and records (pixels driven, video address, tile). The ROM keeps a count of pixels driven and queues the entries that are due (queue of ADR 0012).
- Near shore lanes keep the rule of ADR 0015.

## Why
The hard part runs once, in Python, where it can be tested. The ROM gains a counter and a short loop.

## Consequences
- The list grows with the area striped diagonally: 5 bytes a write, about half a kilobyte for this green.
- Another diagonal area (the close views) reuses the mechanism, one list each.
