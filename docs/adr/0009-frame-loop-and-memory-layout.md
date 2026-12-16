# 9. Frame loop: NMI does fixed work, the main loop does logic; shadow sprites at $0200

Date: 2026-12-16
Status: Accepted

## Context
Slice 3 needs a sprite that moves with the controller. The PPU can only be updated safely in the short window each frame when it is not drawing (vertical blank), and the CPU is told about that window by a non-maskable interrupt (NMI). How the program is split between the interrupt handler and the main loop is hard to change once game code piles up on it, and the tests depend on where sprite data lives.

## Options considered
1. **NMI copies a shadow sprite table and reads the controller; the main loop waits for a flag and does the logic.** Fixed, small NMI cost; logic can take as long as a frame.
2. **All logic inside the NMI handler.** No flag and no waiting, but any logic that overruns vblank corrupts the frame, and the NMI cost grows with the game.
3. **No NMI; poll `$2002` in the main loop.** Simplest to read, but easy to miss the window, and the CPU spins anyway.

## Decision
Option 1.
- Sprite data lives in a shadow table at CPU `$0200`-`$02FF`, a page reserved by `cfg/nrom.cfg` (segment `OAM`). The NMI handler writes `0` to `$2003` and `$02` to `$4014` (OAM DMA, which copies the page into the PPU's sprite memory and stalls the CPU for a few hundred cycles), reads controller 1 into zero-page `buttons`, and sets `nmi_flag`.
- The main loop spins on `nmi_flag`, clears it, and updates the shadow table. Movement is one pixel per frame per held direction, with fixed bounds (X 0-248, Y 7-199, above the brick floor).
- The NMI handler saves and restores only A.
- Tests read sprite 0 at `$0200` (Y) and `$0203` (X) from the emulator's RAM to find where the sprite starts, so that address is part of the contract.

## Why
It keeps vblank work constant and small, makes the sprite's state readable from outside, and matches the way the original spec described the loop (spec §4).

## Consequences
- If the main loop overruns a frame it misses a flag and the sprite skips an update; nothing corrupts. A late NMI during an update could copy a half-moved sprite for one frame (a one-pixel jitter), accepted for now.
- More sprites, scrolling or sound will add fixed work to the NMI; the budget (about 2,300 CPU cycles of vblank, **unverified**) is only checked by eye in Mesen, not by CI.
- Opposite d-pad directions cancel; real controllers cannot press them together.
- Moving the shadow page or changing sprite 0's slot needs this ADR superseded and the tests' addresses updated.
