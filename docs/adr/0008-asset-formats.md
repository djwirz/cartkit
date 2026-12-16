# 8. Asset formats: index-as-pixel PNGs, TOML palettes, two fixed tile sheets

Date: 2026-12-16
Status: Accepted

## Context
ADR 0006 chose a Python tool that turns PNGs into NES tile data. Slice 2 has to say exactly how: what a pixel in the PNG means, where the palettes live, and how the 8 KiB of tile ROM is split. These are cheap to decide now and annoying once there is a pile of art.

An NES tile pixel is a 2-bit number (0-3). A palette, kept separately in the PPU, says which of the NES's fixed colours each number shows as, so the same tile can be recoloured by changing the palette it is drawn with.

## Options considered
1. **Pixel value = the PNG's palette index; palettes in a separate TOML file; background and sprite tiles in two fixed 4 KiB sheets.**
2. **Map the PNG's RGB colours to NES colours** with a lookup table in the tool, so the picture's colours are the NES colours. Looks right in an image viewer, but needs a table of NES RGB values (they differ between emulators and TVs), and the mapping hides which pixel value a colour became.
3. **Palette inside the PNG.** One file per sprite, but it ties a tile's meaning to one palette, and several palettes can share a tile sheet.
4. **One mixed sheet** with the split between background and sprite tiles chosen per tile. More flexible, and more to get wrong in the first milestone.

## Decision
Option 1.
- `tools/png2chr.py` reads an indexed (palette-mode) PNG and uses each pixel's index, 0-3, as the NES pixel value. RGB images, indices above 3 and sizes that are not multiples of 8 are rejected with a message. The colours in the PNG are for the artist's eyes only.
- `assets/palettes.toml` lists `background` and `sprite` palettes: up to four of each, four NES colour numbers (`0x00`-`0x3F`) per palette. `tools/mkpalette.py` writes the 32-byte block for PPU `$3F00`-`$3F1F`, padding missing palettes with a copy of the first. The milestone uses one of each (this settles spec open question 4).
- The tile ROM is two 4096-byte sheets: `assets/background.png` first (pattern table 0, PPU `$0000`), `assets/sprites.png` second (pattern table 1, PPU `$1000`). Each is padded with blank tiles to 256 tiles. Tile 0 of the background sheet stays blank, because the ROM fills the nametables with 0.

## Why
It keeps the tool small and testable (bytes in, bytes out, no colour tables), and the meaning of a tile stays separate from the colours it is drawn in. Two fixed sheets match how the PPU selects pattern tables and are enough for a sprite and a few background tiles.

## Consequences
- Artists must save indexed PNGs with the colour for slot 0 in slot 0; the error message says so.
- Which pattern table the PPU reads for the background and for sprites is chosen by bits in PPUCTRL (`$2000`). This is from general knowledge, **unverified**, and is set and checked in slice 3. The same goes for slot 0 being transparent in sprites, and for how sprite palette entry 0 interacts with the backdrop.
- Needing more than 256 tiles per kind, or a mapper with more tile ROM, changes this ADR's layout: a new ADR then.
- Found while building this slice: the PPU's nametable memory is not zeroed at power-on (seen in `cynes`; real hardware unverified), so reset code clears it. Without that, once any tile is non-blank the boot screen shows noise.
