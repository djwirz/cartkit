# 2. ROM source is ca65 assembly only

Date: 2026-12-15
Status: Accepted

## Context
The goal is a NES ROM and a dev loop for it, and Dan wants to learn how the machine works. The cc65 suite is already installed locally (ca65 and ld65 version 2.18, from Homebrew). The 6502 runs at about 1.8 MHz with 2 KiB of RAM, so compiled C is costly there.

## Options considered
1. **ca65 assembly only.** Closest to the hardware; the learning is the point; the first milestone is a few hundred lines; ca65 has macros, scopes and a real linker, so it is not raw opcodes.
2. **Assembly first, C later (cc65's `cl65`).** Keeps the door open for game logic in C. A real option later, but mixing languages adds calling-convention and runtime setup before anything runs.
3. **C from the start.** Faster to write; cc65's output is bulky and slow, and the hardware stays hidden.
4. **Other assemblers (asm6f, NESASM) or modern toolchains (llvm-mos, Rust).** asm6f and NESASM are simpler but have no linker or segments; llvm-mos is capable but heavier to set up and less documented for the NES. Not considered further for a first loop.

## Decision
ca65 assembly only, linked with ld65.

## Why
It makes the first milestone about the machine, and the toolchain is already here. We accept the learning curve and slower authoring of anything complex.

## Consequences
- No C runtime to set up; the reset code, stack and PPU initialisation are ours.
- Revisit if game logic gets too large to write comfortably: a later ADR could add C for logic with assembly for the NMI and PPU code. Nothing here blocks that.
