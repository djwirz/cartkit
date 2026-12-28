# 14. A round is a set of still screens, changed without blanking

Date: 2026-12-28
Status: Accepted

## Context
The approved design ([mow-spec](../mow-spec.md) section 1) moves between an overview of the hole and close views of its sections. The NES cannot zoom, and changing a whole screen is 1024 bytes of video memory against a budget of a few tens per frame (ADR 0012).

## Options considered
1. **Separate still screens** sharing one tile sheet, the next one written into the hidden nametable while the current one shows.
2. **One large scrolling course.** Smooth movement between sections, but scrolling code, and the overview is still a separate screen. Dan chose the walk across the map over the sliding view.
3. **Another mapper with switchable tile ROM** (for example CNROM). More tiles than needed, and a new linker config and header for this ROM.
4. **Turn the picture off to redraw.** Simplest, but the screen goes blank, which the spec rules out.

## Decision
Option 1, staying on NROM.
- Each view (overview, tee, fairway, green) has its own drawing and route, built by the tool of ADR 0013, extended.
- All views share one 256-tile background sheet. The mock-ups used 129 tiles.
- The next screen is written to the hidden nametable through the queue of ADR 0012, then shown under cover of the wipe.

## Why
It gives the approved journey with what the ROM already has: tiles, a queue and a route list.

## Consequences
- **Not yet proven by code.** Showing the second nametable, writing it while the first is on screen, and swapping palettes between views are to be shown in slice 6. If they fail, a new ADR replaces this one.
- A screen is 1024 bytes of program ROM; ten fit easily in 32 KiB.
- Mowed stripes must be remembered per view, so the overview can show what has been cut.
- New art has to fit the shared sheet; the build should fail when it does not.
