# mow: spec for the second ROM

Status: Living document · Date: 2026-12-27, journey approved 2026-12-28 · Owner: Dan

An island golf hole seen from above. A small person pushes a mower by themselves and lays the striped mowing patterns into the grass. Nobody plays it: it is an art installation, meant to be left running and watched. The first ROM (`cartkit`, [spec](spec.md)) is kept as it is; how the two share the repo is [ADR 0011](adr/0011-two-roms-one-repo.md).

Items marked **(unverified)** were not checked by running code or against a source.

## 1. What you see

Dan approved these mock-ups on 2026-12-28. They set the look and the order of events; they are not the ROM. **Sections 1 and 2 say where the ROM is going.** The ROM shows all of this (section 7).

![Mock-up of a whole round](mow/journey.gif)

*Still screens from an emulator with the movement drawn on top, much faster than the real pace.*

One **round**:

1. **Overview.** The whole island hole: tee and fairway on the near shore, the green on an island, a bridge between.
2. **Into the tee.** The mower drives across the screen and leaves the close view of the tee behind it (a *wipe*). The person mows it close up, in straight stripes.
3. **Across the map.** Back on the overview, where the tee now shows its stripes, the mower walks to the fairway.
4. **Fairway**, close up, straight stripes. Then across the map again.
5. **Green**, close up, diagonal stripes, with the flag.
6. **Finished hole** on the overview, by day and then by night. The grass grows back, and the next round starts in daylight.

| | |
|---|---|
| ![Overview](mow/over.png) | ![Tee](mow/tee-cut.png) |
| ![Fairway](mow/fair-cut.png) | ![Green](mow/green-cut.png) |
| ![Finished hole](mow/over-done.png) | ![Night](mow/night-over-done.png) |

Across the map between sections:

![The mower walking across the overview](mow/t-map.gif)

No controller, no score, no text, no sound.

## 2. Decisions on the look

| Question | Decided by Dan |
|---|---|
| Grass | Each length has its own green, lighter the shorter it is: rough, fairway, green. Flat colour, with small regular flecks on uncut grass. **No dot-by-dot mixing or irregular texture**: it is not soothing. |
| Patterns | Straight and diagonal only, to start. |
| Mower | As drawn now, with walking steps and proper turns. Double size in close views. |
| Light | Day and night. No evening. |
| Between sections | The walk across the overview map. |

| Question | Default chosen (change any by saying so) |
|---|---|
| Changing view | Into a section by the wipe, as in the mock-up. Back to the overview by the same wipe, so there is never a hard cut. |
| Stripe width | The mower's cut: 16 pixels on the overview, 32 in close views. |
| Pace | Calm: about as fast on screen as the mower moves now. A round is timed in slice 6, aiming for under ten minutes. |
| Loop | Forever. No blank or flashing screen after boot. |
| Input | The controller is ignored. The console's reset button starts over. |
| TV system | NTSC only. |

## 3. Running unattended

- **Nothing grows without limit.** Every counter and position is reset each cycle, so hour ten is the same as minute one. A test runs more than one full cycle.
- **Calm.** Flat colour, gentle changes of view, and the APU (the sound hardware) stays silent.
- **The host.** On a Mac the display sleeps and an emulator may pause when it is not in front. `caffeinate -d` keeps the display awake, and Mesen's setting for pausing in the background must be off (both checked on 2026-12-28; how to do it is in [dev-loop.md](dev-loop.md#leave-it-running)).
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
- **Grass heights as colours.** The backdrop is the rough (`$09`). Every palette has the fairway pair (`$1A` dark, `$2A` light). The third colour is what differs: sand, water, tree, or the pale green (`$3A`) that with `$2A` makes the green's pair. So a green can never share a 16x16 area with sand, water or trees. Night is the same screens in another palette (`$0F`, `$0C`, `$1C`, `$2C`), with one darker step for half a second on the way there and back (chosen by Dan on 2026-12-28). The NMI handler rewrites the four background palettes at `$3F00` during vertical blank.
- **The sprite palettes share the backdrop.** Writing colour 0 of a sprite palette changes the rough too, so it must be written with the same value (seen in `cynes` while making the mock-ups).
- **Room for the screens** ([ADR 0014](adr/0014-a-round-is-still-screens.md)). The ten mock-up screens used 129 different background tiles of the 256 in one pattern table. The close-up mower is up to 27 sprites, at most 8 on a line (diagonally; 4 to 6 otherwise).
- **Changing view** ([ADR 0017](adr/0017-wipe-by-rewriting-strips.md)). The screen on show is rewritten a strip of 2 tile columns at a time, behind the mower. A strip and the sprite copy finished 16 of the 20 lines of vertical blank in MesenCE (2026-12-28; not on real hardware **(unverified)**).
- **Sprites:** at most 8 on a line and 64 on screen limits how big the wipe's mower can be.
- **Edges:** TVs may hide the top and bottom few lines (overscan), so nothing to be mowed goes there **(unverified amount)**.

## 5. The route

Routes are lists in the ROM of straight legs and turns; there is no path finding while running. Each close view has its own drawing and route (`roms/mow/assets/tee.txt`, `fairway.txt`, `green.txt`): lanes up and down for the tee and fairway, and for the green diagonals reached by the bridge, with the tiles to write listed at build time ([ADR 0013](adr/0013-course-as-text.md), [ADR 0016](adr/0016-diagonal-stripes-as-a-generated-write-list.md)). Nothing is mowed on the overview: its stripes come from four maps made at build time from `course.txt`, one for each stage of a round, and the small mower's two walks across it are routes of travel legs made from the same drawing. Only grass tiles change. The build fails if the mower would drive over sand, water or a tree.

## 6. Testing

- Headless in `cynes`, behaviour only: the mower moves with no buttons pressed; pressing buttons changes nothing; grass behind the mower changes colour; a full cycle ends and the next begins; the tile queue never exceeds its limit.
- **Speed for tests:** a full cycle is many thousands of frames and `cynes` ran about 350 a second on this Mac, so the mower's speed is a byte in RAM that tests raise. The shipped value is the slow one.
- **Not covered by CI:** whether the NMI work fits in vertical blank. That is checked in Mesen (by eye, or with the headless Lua method in [dev-loop.md](dev-loop.md)) in any slice that changes the NMI.

## 7. Slices (one PR each)

1. **A mower that drives itself and stripes a plain fairway** (built).
2. **The calm loop** (built). Hold, grow back, start again; the speed byte; the more-than-one-cycle test.
3. **The golf hole** (built). One mainland hole on one screen.
4. **The island overview** (built). The island hole in the new grass colours, straight stripes. At the current speed a mow takes about three and a half minutes and a round about five.
5. **The mower** (built). Walking steps, turns, a diagonal drawing; the diagonal green. The drawings are `roms/mow/assets/mower.png`; `tools/mkmower.py` cuts them into sprites and flips them for the other directions. The mower is at most 9 sprites.
6. **The journey**, in three parts:
   - 6a (built): the wipe, and the close view of the tee with the double-size mower.
   - 6b (built): the close views of the fairway and green. Every section is now mowed close up, and a round is just under ten minutes at the shipped pace.
   - 6c (built): the walk across the map, from tee to fairway and from fairway to green.
7. **Night** (built). The finished hole shows by day for about 15 seconds and by night for as long; the grass grows back in the dark, then day breaks.
8. **The installation finish** (built). Leaving it running on a Mac (checked), README and GIF. Then the full mower theme for the website.
   - 8a (built): the mower's page theme, with a Night / Day button, stills of a round and flags (mock-up approved by Dan).
   - 8b (built): left running in Mesen for over three hours and still mowing correctly; how to leave it running is written up; the README shows the GIF.

Done means: it runs for an hour in Mesen without anything going wrong, and Dan likes watching it.

## 8. Not doing

Sound, a game or any interaction, scrolling (including a view that slides to the next section), checkerboard, an evening palette, several holes, PAL timing, a mapper beyond NROM, real hardware support. Art is drawn for this project.
