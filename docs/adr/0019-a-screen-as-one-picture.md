# 19. A background screen is drawn as one picture

Date: 2026-12-28
Status: Accepted

## Context
`cartkit`'s sky needs a whole screen: which tile goes in each of the 32x30 places (the nametable) and which palette each 16x16 block uses (the attribute table), as well as the tiles. [ADR 0008](0008-asset-formats.md) only says how a sheet of tiles is written. The first sky uses about 70 different tiles.

## Options considered
1. **One 256x240 indexed picture**, cut into tiles by a tool. The art looks like the screen. A tool to keep, and a new meaning for pixel values.
2. **A hand-drawn tile sheet and a text map**, as `mow` does for its course ([ADR 0013](0013-course-as-text.md)). Good for a course made of a few repeating tiles; unreadable for rounded clouds and hills cut into dozens of one-off pieces.
3. **A NES screen editor** and its binary files. Another program to install, and files that cannot be reviewed as pictures.

## Decision
Option 1, for `cartkit`'s background.
- `roms/cartkit/assets/scene.png` is 256x240, indexed. A pixel's value is 0-15: palette times four, plus the colour in that palette. Colour 0 of any palette is the backdrop.
- `tools/png2screen.py` writes the tile sheet (each different tile once, the blank one first) and the 1024 bytes for PPU `$2000`. It refuses a 16x16 block that mixes palettes, or more than 256 tiles.
- This adds to ADR 0008: sprite sheets, palette files and `mow`'s background are as it says.

## Consequences
- Which tile gets which number is decided by the tool, so code cannot name a background tile. Anything that changes single tiles while running would need another way.
- The PNG needs its full 16-entry palette; with fewer entries an image library may save fewer bits a pixel and lose the values.
- A screen costs 1 KiB of program ROM. A second screen for scrolling would share the 256 tiles.
