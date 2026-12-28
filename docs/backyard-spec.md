# backyard: spec for the third ROM

Status: Living document · Date: 2026-12-28 · Owner: Dan

**The point of it, so far: a fire that annoys your neighbour.** A backyard seen from straight above, with a fire in the pit and its smoke drifting over the fence to the house next door. It runs on its own and reads no controller. That is how it is built, not a selling point: the title, description and website words do not call it self-playing or self-running.

`backyard` is the folder and ROM name. It can be changed until slice 1 is merged.

Items marked **(unverified)** were not checked by running code or against a source. Items marked **(proposed)** are not yet Dan's choice; merging this spec accepts them.

## 1. What you see

Dan chose this view (straight down, roofs only) on 2026-12-28.

![Mock-up of the yard, moving](backyard/yard.gif)

![The key items, enlarged](backyard/items.png)

*Mock-ups drawn by a script within the limits of section 3. Nothing here has run on an emulator.*

| Where | What |
|---|---|
| Middle | Fire pit with a ring of stones |
| Top | A slight hill, about 5 ft, with flowers, rising to a chain-link fence |
| Left | Wooden fence, with the neighbour's house beyond it |
| Bottom | The house: two storeys, white, black roof |
| Right | The garage, in the same colours |
| Bottom right | The driveway, between the house and garage, with the fence stepping in around it |

The key things are a green and yellow riding tractor (no maker's name or logo), a black and white pit bull, coloured rather like a small cow, and the fire and its smoke.

**Open:** whether the driveway fence is chain link or wood, its exact shape, the neighbour's house colour, and where the tractor and dog usually are. The mock-up's choices stand until Dan says otherwise.

## 2. What moves

| Thing | Behaviour |
|---|---|
| Fire | Flickers between two frames, all the time |
| Smoke | Puffs rise from the pit, grow, and drift left over the wooden fence to the neighbour's roof |
| Dog | Stands in the yard |
| Tractor | Parked by the garage |

The fire and smoke loop for as long as it is left on. No controller, score, text or sound.

Dan said on 2026-12-28 that this is all they want for the start of the ROM.

## 3. What the NES allows, and what that means here

- **The yard is one still picture** ([ADR 0021](adr/0021-backyard-one-picture.md)): each 16x16 block uses one of four background palettes, which share one background colour (grass), and there are at most 256 different tiles. The mock-up uses about 150.
- **Everything that moves is made of sprites:** at most 64 on screen and 8 on any one line, past which the PPU leaves sprites out. The hardware limits are from general knowledge, **unverified** here.
- **Four sprite palettes**, each three colours: tractor, dog, fire, smoke. All are taken.
- The tractor is 32x40 pixels, so four sprites on each of its lines. The dog is two wide, the fire two and each smoke puff two. Where things stand and the smoke's path must keep every line at eight or fewer.
- A television may hide the top and bottom few lines, so nothing important goes there **(unverified)**.

## 4. Testing

As for every ROM ([roms-spec](roms-spec.md), section 3), plus `tests/test_backyard.py`, run headless in `cynes`: the fire changes, smoke crosses to the left of the wooden fence, and no line ever holds more than eight sprites. Behaviour, not exact pixels or timing. How it looks is judged in Mesen.

## 5. Slices (one PR each)

1. **The yard.** `roms/backyard/` with its manifest, the picture, palettes, the dog and tractor standing still, and a test that it draws. **Built:** checked in `cynes`; not yet judged in Mesen.
2. **Fire and smoke.** **Built:** checked in `cynes`; not yet judged in Mesen.
3. **A website theme of its own.** Dan approves a mock-up of the look first, then the `[site]` table, recording and pictures. **Built.**

**Noted for later, not planned:**
- The dog (Dan).
- Tidying up the proportions of the top-down view (Dan).
- The dog walking between a few spots, and the tractor driving a slow lap. A lap needs the tractor drawn sideways too.

## 6. Not doing

Controller input, sound, night, seasons, scrolling, a person in the yard.
