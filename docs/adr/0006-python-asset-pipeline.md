# 6. PNG to tiles with a small Python tool

Date: 2026-12-15
Status: Accepted

## Context
NES graphics are 8x8-pixel tiles stored two bits per pixel in 8 KiB of CHR data, with colours chosen from separate palettes. Writing tile bytes by hand is slow and error-prone. Dan wants the tooling in Python.

## Options considered
1. **A small Python tool (`tools/png2chr.py`, Pillow).** Reads indexed PNGs of up to four colours, writes `.chr` and a palette include; fully testable.
2. **A GUI tile editor (NES Screen Tool, YY-CHR) with binary files committed.** Fast to start; the binaries are opaque in review and the pipeline is not testable.
3. **Hand-written `.byte` tables in assembly.** No tooling, and good for the very first tile only.

## Decision
Option 1. Art is committed as PNGs; `make` generates the CHR data and palette include into `build/`. A hand-written tile is fine for slice 1.

## Why
Images are reviewable, the conversion is unit-testable, and it is the Python tooling piece of the project. Any editor that saves indexed PNGs works.

## Consequences
- Pillow becomes a dependency.
- The tool must reject images with more than four colours or sizes that are not multiples of 8, with a clear error.
- Generated files are not committed.
