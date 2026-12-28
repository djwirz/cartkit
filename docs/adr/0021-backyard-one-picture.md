# 21. backyard's background is one picture too

Date: 2026-12-28
Status: Accepted

## Context
[ADR 0019](0019-a-screen-as-one-picture.md) lets `cartkit` draw its background as one 256x240 indexed picture. `backyard` ([spec](../backyard-spec.md)) is a single still screen of one-off shapes: roofs, fences, a flower slope and a fire pit.

## Options considered
1. **One picture, converted by `tools/png2screen.py`.** The art looks like the screen, and the tool exists.
2. **A tile sheet and a text map**, as `mow` does ([ADR 0013](0013-course-as-text.md)). Suits repeating tiles that change while running; the yard has neither.

## Decision
Option 1: `roms/backyard/assets/scene.png`, converted as ADR 0019 describes, with its build step in `roms/backyard/rom.mk`. Sprites and palette files are as [ADR 0008](0008-asset-formats.md) says.

## Why
It reuses a tool that already has tests, and the yard can be judged by looking at the file.

## Consequences
As in ADR 0019: code cannot name a background tile, so anything in the yard that moves or changes is a sprite.
