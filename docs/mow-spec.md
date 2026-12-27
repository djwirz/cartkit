# mow: spec for the second ROM

Status: Living document · Date: 2026-12-27 · Owner: Dan

A golf hole seen from above. A small person pushes a mower by themselves and lays the striped mowing patterns into the grass. Nobody plays it: it is an art installation, meant to be left running and watched. The first ROM (`cartkit`, [spec](spec.md)) is kept as it is; how the two share the repo is [ADR 0011](adr/0011-two-roms-one-repo.md).

Items marked **(unverified)** were not checked by running code or against a source.

## 1. What you see

- One screen, no scrolling: tee at the bottom, a fairway running up, a round green with a flag at the top, rough around them, a couple of bunkers, a pond and a few trees.
- A walk-behind mower with its person, seen from above, facing the way it travels.
- The person mows the hole lane by lane. Behind the mower the grass turns light or dark depending on the direction of travel, so neighbouring lanes make stripes.
- No controller, no score, no text, no sound.

## 2. Defaults chosen (change any by saying so)

| Question | Default |
|---|---|
| Patterns | Straight stripes first. Later, in turn: stripes, checkerboard (a second pass across the first), diagonal. |
| Stripe width | 16 pixels (two background tiles), the width of the mower's cut. |
| Speed | A full single-pass mow takes about five minutes. A two-pass pattern takes about twice that. |
| When it is done | The mower leaves the screen, the finished hole holds for about half a minute, then the grass grows back a few tiles at a time over about a minute, and the next mow starts. |
| Loop | Forever. No screen blanking, flashing or cuts after boot. |
| Input | The controller is ignored. The console's reset button starts over. |
| TV system | NTSC only. |

## 3. Running unattended

- **Nothing grows without limit.** Every counter and position is reset each cycle, so hour ten is the same as minute one. A test runs more than one full cycle.
- **Calm.** Only a few tiles change in any frame, and the APU (the sound hardware) stays silent.
- **The host.** On a Mac the display sleeps and an emulator may pause when it is not in front. `caffeinate -d` should keep the display awake, and Mesen has a setting for pausing in the background **(unverified: both, to be checked in slice 5)**.
- **Screens that burn in.** The trees, bunkers and pond never move. On an OLED or plasma screen left on for days that may matter **(unverified)**.

## 4. What the NES allows, and what that means here

The background is a grid of 32x30 tiles of 8x8 pixels, held in the PPU's *nametable* memory. The mower changes the picture by rewriting tile numbers there. The CPU can only safely do that during *vertical blank*, the gap between frames when the PPU is not drawing.

| Fact | Checked how |
|---|---|
| NTSC vertical blank is 20 scanlines, about 2273 CPU cycles. | [Cycle reference chart](https://www.nesdev.org/wiki/Cycle_reference_chart) |
| Copying the sprite table (OAM DMA, register `$4014`) takes 513 or 514 of them. | [PPU OAM](https://www.nesdev.org/wiki/PPU_OAM) |
| After the DMA, 48 single-tile writes from a queue (address and value through `$2006` and `$2007`) fit; 52 did not. | Run on 2026-12-27: a throwaway probe ROM in MesenCE headless, with a Lua script reading the scanline when the writes finished. A tighter loop would fit more. Not on real hardware **(unverified)**. |
| Writing the VRAM address disturbs the scroll position, so `PPUCTRL` and `PPUSCROLL` are set again after the writes. | [PPU scrolling](https://www.nesdev.org/wiki/PPU_scrolling) |
| Colours are chosen per 16x16-pixel area: one of four background palettes (the *attribute table*). | [PPU attribute tables](https://www.nesdev.org/wiki/PPU_attribute_tables) |
| Each palette has three colours of its own plus one backdrop shared by all four. | [PPU palettes](https://www.nesdev.org/wiki/PPU_palettes) |
| At most 8 sprites show on one scanline, 64 on screen. | [PPU OAM](https://www.nesdev.org/wiki/PPU_OAM) |

**Consequences for the design**

- **Budget: at most 16 tile writes a frame**, a third of what was measured. A mower two tiles wide needs two new tiles each time it moves 8 pixels, so this is ample, and growing back fits too. The main loop fills a queue; the NMI handler empties it. The queue is [ADR 0012](adr/0012-background-tile-queue.md).
- **Stripes are tiles, not palettes.** Light and dark are different tiles, so stripes can change every 8 pixels and no attribute bytes are written while running.
- **One palette layout for the whole hole.** In all four palettes, the backdrop is the rough and the first two colours are the light and dark stripe. Only the third colour differs: sand, water, tree or flag green. So a bunker or pond can sit anywhere without the 16x16 areas showing seams. Each area still gets only one of those third colours.
- **Sprites:** the person and mower are two sprites wide (16 pixels), well under the per-line limit.
- **Edges:** TVs may hide the top and bottom few lines (overscan), so nothing to be mowed goes there **(unverified amount)**.

## 5. The route

The route is a list in the ROM of straight legs and turns; there is no path finding while running. It is generated at build time from the drawing of the hole, `roms/mow/assets/course.txt` ([ADR 0013](adr/0013-course-as-text.md)), and is the same every cycle. Lanes go up and down, each only as far as its grass, and turn in the rough. Only grass tiles change. Sand, water and trees sit clear of the lanes; the build fails if the mower would drive over one. The flag is a sprite, so the grass under it is mowed.

## 6. Testing

- Headless in `cynes`, behaviour only: the mower moves with no buttons pressed; pressing buttons changes nothing; grass behind the mower changes colour; a full cycle ends and the next begins; the tile queue never exceeds its limit.
- **Speed for tests:** a full cycle is many thousands of frames and `cynes` ran about 350 a second on this Mac, so the mower's speed is a byte in RAM that tests raise. The shipped value is the slow one.
- **Not covered by CI:** whether the NMI work fits in vertical blank. That is checked in Mesen (by eye, or with the headless Lua method in [dev-loop.md](dev-loop.md)) in any slice that changes the NMI.

## 7. Slices (one PR each, after this one)

1. **A mower that drives itself and stripes a plain fairway** (built). The second ROM in the build (ADR 0011), `make run ROM=mow`, placeholder person, straight lanes over a rectangle, the tile queue and its ADR. It stops when the fairway is done.
2. **The calm loop** (built). Hold, grow back, start again; the speed byte; the more-than-one-cycle test. A whole cycle is about seven minutes. The speed byte sets one clock for driving, holding and growing.
3. **The golf hole** (built). Tee, green, flag, bunkers, pond, trees; the route around them. The mower moves every 10th frame so that a mow of this hole still takes about five minutes.
4. **Patterns.** Checkerboard and diagonal, taking turns with straight stripes.
5. **The installation finish.** Person and mower animation and turns, how to leave it running on a Mac (checked), README and GIF.

Done means: it runs for an hour in Mesen without anything going wrong, and Dan likes watching it.

## 8. Not doing

Sound, a game or any interaction, scrolling, several holes, PAL timing, a mapper beyond NROM, real hardware support. Art is drawn for this project.
