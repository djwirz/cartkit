# 12. Changing the background while running: a small tile queue emptied by the NMI

Date: 2026-12-27
Status: Accepted

## Context
`mow` changes the background while the picture is on. The PPU's memory can only safely be written during vertical blank (about 2273 CPU cycles on NTSC, of which the sprite DMA takes about 513). ADR 0009 puts fixed work in the NMI handler and logic in the main loop; it says nothing about background changes.

## Options considered
1. **A queue of single tiles** (address high, address low, tile), filled by the main loop, emptied by the NMI. Any tile anywhere; about 3 bytes and a fixed cost per tile.
2. **A queue of runs** (address, length, tiles), using the PPU's auto-increment. Cheaper per tile for long rows or columns; more code, and the mower only ever changes two neighbouring tiles.
3. **Turn rendering off and rewrite whole screens.** No budget, but the screen blanks, which the spec rules out.

## Decision
Option 1.
- At most **16 tiles a frame**. A probe on 2026-12-27 fitted 48 in MesenCE with a simple loop; 52 did not fit.
- The main loop appends entries and sets `queue_ready` last. The NMI handler writes them through `$2006` and `$2007` only if it is set, then empties the queue. A main loop that runs late cannot leave half a queue to be written.
- After writing, the NMI handler sets `PPUCTRL` and `PPUSCROLL` again, because `$2006` moves the scroll position.
- Nothing else writes video memory while rendering is on.
- This extends ADR 0009: the NMI handler now also saves X.

## Why
It is the simplest thing with plenty of room for a mower and for grass growing back a few tiles at a time.

## Consequences
- A full queue drops further writes; `queue_peak` lets a test see how full it got.
- CI cannot see an overrun of vertical blank. Any change to the NMI handler is checked in Mesen. On 2026-12-27 the handler finished 6 scanlines into the 20 while mowing.
- Redrawing large areas at once would need option 2 or several frames.
