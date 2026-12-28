# 20. The screen is split by sprite 0, so the floor and sky drift at two speeds

Date: 2026-12-28
Status: Accepted

## Context
`cartkit`'s floor should pass faster than its sky and hills, so they look far away. The PPU has one scroll position for the background, but it draws top to bottom, so a program can change the position partway down. It has to know when the PPU has reached that line.

## Options considered
1. **Sprite 0 hit** (`PPUSTATUS`, `$2002`, bit 6): the PPU raises a flag when a solid pixel of the first sprite is drawn over a solid background pixel. Works on this board (NROM). It costs one sprite and the CPU waits for the line.
2. **Count CPU cycles from the NMI.** No sprite, but every change to the NMI or main loop moves the split.
3. **A mapper with a scanline interrupt.** No waiting, but another board than [ADR 0003](0003-nrom-mapper.md) chose.
4. **Move the floor as sprites.** A 256-pixel floor is far past the limit of 8 sprites on a line.

## Decision
Option 1.
- Sprite 0 is a one-pixel dot on line 207, behind the background, so it is hidden. The line is one solid green: changing the scroll in the middle of it cannot be seen.
- The NMI sets the sky's scroll. After its logic the main loop waits for the hit and sets the floor's. If the next NMI comes first it stops waiting.
- This supersedes the part of [ADR 0009](0009-frame-loop-and-memory-layout.md) that gives sprite 0 to the moving sprite: the ship is sprites 1-4 and tests read it from `$0204`. The rest of that ADR stands.

## Consequences
- The main loop spends most of each frame waiting. Logic that runs past line 207 would miss the split for that frame; more game logic would need the wait moved into an interrupt or a different method.
- The background must stay solid under the dot. A test of the drift fails if the split stops working.
- With the background or sprites switched off there is no hit and the whole screen keeps the sky's scroll.
- Checked in `cynes` and Mesen; not on hardware.
