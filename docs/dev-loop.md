# The dev loop

How to go from an edit to a running ROM, and what was learned building it. Everything here was run on one machine (Intel Mac, macOS 15, MesenCE 2.2.1, cc65 2.18, Python 3.12). Things that were only read, not run, are marked **(unverified)**.

## The loop

```
edit a .s file, a PNG or a palettes.toml under roms/ (or shared/header.s)
        |
   make watch  (watchfiles sees the save)
        |
   make run:  make rom  ->  stop our old Mesen  ->  start Mesen on build/cartkit.nes
                  |
                  +-- ca65 -g, ld65 --dbgfile  ->  build/cartkit.nes + build/cartkit.dbg
```

| Command | What it does |
|---|---|
| `make` | Builds every ROM (each folder in `roms/` with a `rom.toml`, [ADR 0018](adr/0018-one-folder-and-manifest-per-rom.md)) and its symbol file: `build/cartkit.nes`, `build/mow.nes`, `build/backyard.nes`. |
| `make run` | Builds, then opens the ROM in a fresh Mesen, replacing the one `make run` started before. |
| `make watch` | Runs `make run` whenever something under `shared`, `cfg`, `tools` or `roms` changes. `ROM=mow` picks the second ROM, here and for `make run`. A build error is printed and the running Mesen is left alone until the next good save. |
| `make test` | Builds, writes the site, then ruff and pytest (tool tests, ROM file checks, headless runs of the ROM, symbol checks). This is what CI runs. |
| `make gif` | Re-records one ROM's committed recording: `docs/ship.gif`, with `ROM=mow` the mower pictures in `roms/mow/site/`, or with `ROM=backyard` `roms/backyard/site/backyard.gif`. |
| `make site` | Writes the website to `build/site/` from the ROM manifests and `docs/site/`. |
| `make clean` | Removes `build/`. |

### How long it takes (in words, on this machine)
- A clean build is about a third of a second; a build with nothing changed is instant. Most of a clean build is Python start-up for the two asset tools.
- Saving a file to a new Mesen process running the new ROM takes about a second. The window then needs a moment to appear; that was not measured.
- `make test` takes about eight seconds, nearly all of it pytest's headless ROM runs.

So the loop is "a few seconds", as the artifact spec hoped, but not "no flicker": every reload is a new Mesen window.

## Setting up Mesen on macOS

1. Download `Mesen_<version>_macOS_x64_Intel.zip` (or the Apple Silicon one) from the **MesenCE** releases, <https://github.com/nesdev-org/MesenCE/releases>. Not from `SourMesen/Mesen2`: that repository is archived at 2.1.1 and points to MesenCE. GitHub publishes a SHA-256 for each asset; compare it with `shasum -a 256`.
2. The zip contains a second zip, `Mesen.app.zip`; unzip that too.
3. The first launch needs Gatekeeper approval (the build is self-signed): right-click the app and choose Open, or allow it under System Settings, Privacy & Security.
4. Tell the Makefile where it is. Either put the app in `/Applications` (the default is `/Applications/Mesen.app/Contents/MacOS/Mesen`), or create an untracked `local.mk` in the repo root:

   ```make
   MESEN = /path/to/Mesen.app/Contents/MacOS/Mesen
   ```

   or set `MESEN` in the environment. `make run` says so if it cannot find Mesen.

### The SDL2 gotcha
The macOS build needs SDL2 and looks for it at a fixed path, `/usr/local/opt/sdl2/lib/libSDL2-2.0.0.dylib`. Homebrew's `sdl2` formula has since become `sdl2-compat` (built on SDL3), which installs elsewhere, so a machine that once had the old formula can end up with the library in the Cellar but no `opt/sdl2` link, and Mesen refuses to start with "SDL2 could not be found". What fixed it here was copying the old library into place by hand:

```bash
mkdir -p /usr/local/opt/sdl2/lib
cp /usr/local/Cellar/sdl2/2.32.4/lib/libSDL2-2.0.0.dylib /usr/local/opt/sdl2/lib/
```

This is a plain file Homebrew does not know about; `brew cleanup` or a reinstall may remove it. A clean fix would be a Mesen build that finds `sdl2-compat` **(unverified: not tried)**.

## Leave it running

`mow` is made to be left on. On a Mac:

```bash
make run ROM=mow
```

```bash
caffeinate -d
```

The second keeps the display awake until you stop it with Ctrl-C. Without it the display sleeps after the time set in System Settings. In Mesen, leave pausing when in the background off (`PauseWhenInBackground` in its `settings.json`), or the mower stops when you switch to another app.

Checked on one Intel Mac on 2026-12-28: a Mesen window open for over three hours was still mowing correctly (two screenshots at the end, and processor time that had kept growing), and `caffeinate -d` showed up in `pmset -g assertions` as holding the display awake. Not tried: full screen, days at a time, or an OLED or plasma screen, where the parts that never move might burn in (**unverified**).

## Debug symbols

`ca65 -g` puts debug information in each object file and `ld65 --dbgfile build/cartkit.dbg` writes it out. Mesen imports a `.dbg` file that sits next to the ROM with the same name (`build/cartkit.dbg` beside `build/cartkit.nes`); the option is on by default. Checked by running, without opening a window: a Lua script in Mesen's headless mode found the labels `oam` (at `$0200`), `nmi`, `reset` and `update_ship`; with the same ROM and no `.dbg` it found none.

**(Unverified: not looked at by eye.)** The debugger's disassembly should show those names and offer `roms/cartkit/src/main.s` as source, found by walking up from `build/` to the repo root. Menu names (the debugger and the tile or CHR viewer live under Mesen's Debug menu, as far as I know) were not checked.

`tests/test_symbols.py` checks the `.dbg` file in CI: the main labels exist, the code labels are inside program ROM, and `oam` is at `$0200`, the address `tests/test_cartkit.py` reads.

## Comparing Mesen with cynes, headless

The CI tests run the ROM in `cynes`. To check that Mesen agrees, Mesen can run a ROM with a Lua script and no window. Mesen returns the script's `emu.stop(code)` value as its exit code, and `emu.log` does not reach standard output, so the exit code is the way to get a number out:

```lua
-- hold Right for 20 frames starting at frame 5, then exit with the sprite's X
local frames = 0
local function ram(a) return emu.read(a, emu.memType.nesInternalRam) end
emu.addEventCallback(function()
  if frames >= 5 and frames < 25 then emu.setInput({right = true}, 0, 0) end
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  frames = frames + 1
  if frames == 25 then emu.stop(ram(0x203)) end
end, emu.eventType.endFrame)
```

```bash
Mesen --testrunner --timeout=20 build/cartkit.nes check.lua; echo $?
```

Run on 2026-12-16 against the slice 3 ROM, Mesen and `cynes` gave the same numbers: start X 128 and Y 119, X 148 after Right for 20 frames, X 108 after Left, Y 99 after Up, Y 139 after Down, and after 400 frames X stops at 248 and Y at 199 (the clamps). (The exact `cynes` numbers were measured for the start, Right and Up; the Left and Down values equal what the code is meant to do and what the `cynes` tests accept.) That is agreement on the program's state, not on pixels; the ship was also seen to move in Mesen by eye. This is a manual check, not part of CI.

## What was slow or wrong

- **The first Mesen link was the wrong one.** The spec pointed at `SourMesen/Mesen2` because it showed a recent-looking release (2.1.1). The repository is archived, and the maintained fork is `nesdev-org/MesenCE`. Found only when the README was read.
- **Mesen would not start: SDL2.** See above. Cost: a round trip of diagnosis, because `brew list` showed `sdl2` and looked fine.
- **Nametable RAM is not zero at power-on.** Once real tiles were linked in, about half the screen filled with bricks in `cynes`. Slice 1 had hidden it because every tile was blank. The reset code now clears all 2 KiB. Not checked on real hardware.
- **A test that passed for a broken ROM.** The "stays on screen" test accepted a sprite that had wrapped round the screen edge to a one-pixel sliver. Found by breaking the ROM on purpose; the test now also requires the sprite to keep its full size.
- **Make 3.81 and one-second timestamps.** An edit made in the same second as a build was not always noticed. Probably the old Make comparing times to the second; not confirmed. Matters only when scripts edit and build within a second.
- **`cynes` builds from source on Intel Macs.** No macOS Intel wheel; the first install took about half a minute. CI uses the Linux wheel.
- **Mesen's single-instance mode does not hand over.** Its source says a second launch passes the ROM to the running window. On this Mac it started a second window instead, so `make run` stops and restarts its own Mesen. Mesen also ignores SIGTERM, so the restart ends with SIGKILL after half a second; that was a three-second wait until the grace period was cut.
