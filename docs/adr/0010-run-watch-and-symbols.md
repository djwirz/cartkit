# 10. Run, watch and symbols: restart our own Mesen, watchfiles, a cc65 .dbg file

Date: 2026-12-16
Status: Accepted

## Context
The goal of the project is a fast edit-to-running-ROM loop (spec §1). Slice 4 needs three things: a way to open the ROM in Mesen from the command line, a way to rebuild and reload on save, and debug symbols so Mesen shows names instead of addresses. The emulator is MesenCE 2.2.1 (the maintained fork of Mesen 2), run from a downloaded app bundle.

What was checked on 2026-12-16 (Intel Mac, macOS 15, MesenCE 2.2.1):
- `Mesen <rom>` opens the ROM; a `.lua` argument runs a script; `--testrunner` runs headless.
- Mesen's source has a single-instance mode, on by default, that should hand a second launch's arguments to the running window. In practice a second launch stayed a separate, running instance, so it cannot be used to reload.
- Mesen did not stop on SIGTERM; SIGKILL did.
- Mesen auto-imports a cc65 `.dbg` file that sits next to the ROM with the same base name. Confirmed by running: with `build/cartkit.dbg` present, a Lua script in Mesen's test runner found the labels `oam` (at `$0200`), `nmi`, `reset` and `update_sprite`; with the same ROM and no `.dbg`, it found none.

## Options considered
1. **Run:** a. start a new Mesen and stop the one this tool started last time, tracked by a pid file. b. Rely on Mesen's single-instance hand-off (does not work here). c. `open -a Mesen.app` (macOS passes no arguments to an app that is already running; unverified). d. Press Mesen's Reload ROM shortcut by scripting the keyboard (needs accessibility permission; fragile).
2. **Watch:** a. `watchfiles`, a small Python package. b. A shell loop that polls modification times. c. `fswatch` or `entr` (not installed here, one more thing to install).
3. **Symbols:** a. cc65's `.dbg` file (`ca65 -g`, `ld65 --dbgfile`), which Mesen imports with source lines. b. A Mesen label file (`.mlb`) written from ld65's map: names only, no source view.

## Decision
- **Run:** 1a. `make run` builds, then `tools/runmesen.py` stops the Mesen recorded in `build/mesen.pid` (only if that pid is still running the same Mesen executable) and starts a new one on the ROM. A Mesen started by hand is never touched. The Mesen executable comes from `MESEN`, set in the environment or in an untracked `local.mk`, defaulting to `/Applications/Mesen.app/Contents/MacOS/Mesen`.
- **Watch:** 2a. `make watch` runs `watchfiles` over `src cfg assets tools`, calling `make run` on every change; a failed build leaves the running Mesen alone. `watchfiles` is a pinned dev dependency (this settles spec open question 5).
- **Symbols:** 3a. The ROM rule writes `build/cartkit.dbg`; it is generated and not committed.

## Why
Each choice was the smallest thing that was shown to work on this machine. Restarting costs a window flash and loses Mesen's debugger state on every reload, but it is reliable, quick (about a second end to end) and needs no GUI scripting. `watchfiles` has wheels for the platforms in use and avoids a hand-written polling loop.

## Consequences
- Every reload is a new Mesen process: breakpoints and open debugger windows are lost on reload, because the old process is force-killed. If that becomes the bottleneck, revisit with option 1d (Reload ROM, which keeps the window) or a Mesen Lua script.
- `make run` and `make watch` are macOS-only in practice (they use `ps` and a Mac app path); Linux works with `MESEN` set, Windows is untested and not a goal.
- CI never runs `run` or `watch`. Tests cover the runner with fake executables, and the `.dbg` contents (labels and the `$0200` address the sprite tests rely on).
- Running Mesen headless with a Lua script (`--testrunner`) is a way to compare it with `cynes`; it is a manual check described in `docs/dev-loop.md`, not part of CI.
