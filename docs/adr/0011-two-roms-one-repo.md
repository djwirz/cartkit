# 11. Two ROMs in one repo: the first stays put, later ones go under roms/

Date: 2026-12-27
Status: Accepted

## Context
A second ROM is wanted ([docs/mow-spec.md](../mow-spec.md)) and the first one is to be kept, still building and passing its tests. The Makefile, tests, docs and earlier ADRs assume one ROM: `src/`, `assets/`, `build/cartkit.nes`.

## Options considered
1. **First ROM where it is; each new one under `roms/<name>/{src,assets}`.** Nothing existing moves. The layout is uneven.
2. **Move both under `roms/`.** Even, but moves every file of a finished ROM and leaves paths in merged ADRs (0008, 0010) pointing at nothing.
3. **One ROM with both inside, picked at boot.** One build, but the two share RAM, tiles and an NMI handler, so work on one can break the other, and an installation would have to boot into a menu.
4. **A separate repo or long-lived branch.** Isolated, but the tools, CI and dev loop are copied and drift apart.

## Decision
Option 1.
- `cartkit` keeps `src/`, `assets/` and `build/cartkit.nes`.
- `mow` lives in `roms/mow/src/` and `roms/mow/assets/`, builds its objects in `build/mow/`, and produces `build/mow.nes` and `build/mow.dbg`.
- Shared by both: `tools/`, `cfg/nrom.cfg` and `src/header.s` (both are NROM, ADR 0003). Each ROM has its own `main.s`; assembly is not shared until something is worth extracting.
- `make` builds every ROM. `make run` and `make watch` take `ROM=<name>`, default `cartkit`. `make test` and CI build and test every ROM, and CI uploads each.
- ADR 0008 (asset formats) and ADR 0009 (frame loop) apply to `mow` too, inside its own folders.

## Why
The finished ROM is left alone, and the second is separate enough that changing it cannot change the first. `ROM=` keeps one set of commands.

## Consequences
- `make watch` must watch `roms/` as well as `src`, `cfg`, `assets` and `tools`.
- A change to a shared file (a tool, the linker config, the header) affects both; the tests of both run on every pull request.
- A ROM that needs another mapper needs its own linker config and header, decided then.
- The first ROM's folders do not say its name. Moving it later would be a new ADR.
