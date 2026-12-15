# 3. Mapper 0 (NROM) for the first ROM

Date: 2026-12-15
Status: Accepted

## Context
Every NES cartridge has a mapper, which decides how program and tile ROM are banked into the CPU's and PPU's address space. The first milestone needs one program, one set of tiles and no switching.

## Options considered
1. **NROM (mapper 0):** 32 KiB program ROM (or 16), 8 KiB tile ROM, no banking. The simplest, and every emulator supports it. Enough room for a small game.
2. **UxROM, MMC1, MMC3 and others:** bank switching and extra features (scanline IRQs for MMC3). More room, more concepts, and more emulator behaviour to get wrong.

## Decision
NROM, with 2 x 16 KiB program banks and one 8 KiB tile bank. The iNES header is written in the source.

## Why
Nothing in the milestone needs more, and the dev loop is what is being proved. A game that outgrows it changes mapper in its own ADR.

## Consequences
- The linker config is short and the memory map fixed.
- Anything like a large game needs a new mapper and a changed config; that is a known, bounded cost.
