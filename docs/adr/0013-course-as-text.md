# 13. The golf hole is a text drawing; tiles, palette areas and route are generated

Date: 2026-12-27
Status: Accepted

## Context
The hole needs a tile number for each of the 960 screen positions, a palette for each 16x16 area (the attribute table, which allows one feature colour per area) and a route that mows all the grass without driving over anything else. These have to stay in step when the hole is changed.

## Options considered
1. **A text drawing, one character per tile, turned into assembly by a Python tool** that also derives edge shapes, attributes and the route, and rejects what cannot work.
2. **Hand-written tables in assembly.** No tool, but 1024 bytes and a route kept consistent by hand.
3. **A PNG, or a map editor's file.** Nicer to paint; the PNG needs a colour-to-kind code and an editor adds a dependency and a format to learn.
4. **Find the route in the ROM.** Would cope with any hole, at the cost of much more assembly for something that never changes while running.

## Decision
Option 1.
- `roms/mow/assets/course.txt` is the hole; `tools/mkcourse.py` writes `build/mow/course.inc` (format described in the tool).
- The route is one lane per two tile columns, up and down in turn, each only as long as its grass, turning in the rough. The tool fails if the mower would drive over sand, water or a tree, so it never needs to steer round them.
- A tile's number says whether it can be mowed and what it looks like cut: the grass shapes are three blocks of five (uncut, light, dark).

## Why
The hole can be redrawn in a text editor, mistakes are caught at build time, and the ROM stays simple.

## Consequences
- Lanes are straight and vertical, so grass must lie in one unbroken run of an even number of lanes, and features must sit clear of them.
- Other patterns (checkerboard, diagonal) need their own route or tone rules in the tool, decided in that slice.
- The drawing's tile numbering is tied to the order of tiles in `background.png`.
