# 15. Two grass heights, and a route made section by section

Date: 2026-12-28
Status: Accepted

Supersedes the route and tile-numbering points of [ADR 0013](0013-course-as-text.md). The rest of 0013 (the hole is a text drawing turned into data by a tool) stands.

## Context
The island hole ([mow-spec](../mow-spec.md) section 1) has fairway and green in different shades, and water between them. ADR 0013's route, one run of lanes across the whole screen, would drive into the sea.

## Options considered
1. **Two kinds of grass in the drawing, and a route per section joined by travel legs.** The tool plans the near shore, then the bridge, then the green.
2. **Path finding over any drawing.** Handles more shapes; much more code for one hole.
3. **Hand-written route.** Simple to read, but has to be kept in step with the drawing by hand.

## Decision
Option 1.
- The drawing gains `G` (green) and `c` (collar and bridge, never mowed).
- Background tiles for mowable grass are three blocks of ten: uncut, light, dark, each fairway then green, so the ROM still cuts a tile by adding a fixed number.
- The pale green is colour 3 of background palette 0, so the green counts as a feature: it cannot share a 16x16 area with sand, water or trees.
- A leg's direction byte has bit 7 set when the mower is only travelling.
- The bridge is the collar in the lowest row that has water.

## Why
It is the smallest change that gets the mower across, and the build still rejects a hole that would not work.

## Consequences
- The tool knows the shape of this kind of hole: one near shore, one green, one bridge. Another layout needs more planning code.
- Close views (ADR 0014) will need their own drawings; a diagonal green needs a new kind of route, decided in its slice.
