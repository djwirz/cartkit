# cartkit

Three small programs for the original Nintendo console (the NES), written from scratch in 6502 assembly, with the tools to build, run and test them.

<h3 align="center"><a href="https://djwirz.github.io/cartkit/">See them on the website →</a></h3>
<p align="center">Plain language and recordings. No programming needed.</p>

<table>
  <tr>
    <th width="33%">Spaceship (<code>cartkit</code>)</th>
    <th width="33%">Mower (<code>mow</code>)</th>
    <th width="33%">Backyard (<code>backyard</code>)</th>
  </tr>
  <tr>
    <td><a href="https://djwirz.github.io/cartkit/"><img src="docs/ship.gif" width="100%" alt="A small ship with a flame flying around a blue sky with clouds, above hills and a brick floor"></a></td>
    <td><a href="https://djwirz.github.io/cartkit/mower.html"><img src="roms/mow/site/mow.gif" width="100%" alt="A golf hole seen from above and close up, as a small person mows light and dark stripes into the grass"></a></td>
    <td><a href="https://djwirz.github.io/cartkit/backyard.html"><img src="roms/backyard/site/backyard.gif" width="100%" alt="A backyard seen from above: smoke from a fire pit drifts over a wooden fence, while a dog and a riding tractor sit in the yard"></a></td>
  </tr>
  <tr>
    <td valign="top">You fly a small ship with the d-pad. No goal and no enemies, so not a game yet.</td>
    <td valign="top">A golf course that mows itself, made to be left running and watched. The controller does nothing. Early version.</td>
    <td valign="top">A backyard fire whose smoke drifts over the fence to the neighbour. The controller does nothing. Early version.</td>
  </tr>
  <tr>
    <td><a href="https://djwirz.github.io/cartkit/">Its page</a> · <a href="docs/spec.md">spec</a> · <a href="roms/cartkit/">source</a></td>
    <td><a href="https://djwirz.github.io/cartkit/mower.html">Its page</a> · <a href="docs/mow-spec.md">spec</a> · <a href="roms/mow/">source</a></td>
    <td><a href="https://djwirz.github.io/cartkit/backyard.html">Its page</a> · <a href="docs/backyard-spec.md">spec</a> · <a href="roms/backyard/">source</a></td>
  </tr>
</table>

<sub>All three are recorded from the built programs in the headless <code>cynes</code> emulator, so colours may differ slightly from other emulators. The mower is sped up about twenty times: a whole round takes just under ten minutes.</sub>

## Run it

You need [cc65](https://cc65.github.io/) (tested with 2.18), make and [uv](https://docs.astral.sh/uv/).

```
uv sync              # Python tools and test dependencies
make                 # build/cartkit.nes, build/mow.nes and build/backyard.nes
make test            # build, lint and test headless, with no emulator window
```

To watch them you also need Mesen 2, in its maintained fork [MesenCE](https://github.com/nesdev-org/MesenCE/releases) (tested with 2.2.1):

```
make run               # the spaceship
make run ROM=mow       # the mower
make run ROM=backyard  # the backyard fire
```

This has been set up on one Intel Mac only; [the setup notes](docs/dev-loop.md#setting-up-mesen-on-macos) cover where `make` looks for Mesen and a problem with SDL2. Apple Silicon, Windows and real hardware have not been tried.

<details>
<summary><b>For developers: other commands and the layout of the repo</b></summary>

| Command | What it does |
|---|---|
| `make watch` | Rebuilds and reopens in Mesen when a source or art file changes (`ROM=mow` or `ROM=backyard` for another) |
| `make gif` | Re-records the spaceship GIF above; `ROM=mow` re-records the mower pictures, `ROM=backyard` the backyard one |
| `make site` | Writes the website to `build/site/` |
| `make clean` | Removes `build/` |

| Folder | What is in it |
|---|---|
| `roms/<name>/` | One ROM: source, art and its manifest, `rom.toml` |
| `shared/` | The file header every ROM uses |
| `tools/` | Python: art to tiles, recordings, the website |
| `tests/` | Tool tests, ROM file checks and headless runs that press buttons and look at the result |

CI runs `make test` on every pull request and keeps the built ROMs as an artifact. No ROM files are committed.

</details>

## Read more

| If you want | Go to |
|---|---|
| The story, including what went wrong | [Case study](docs/case-study.md) (the first milestone, spaceship only) |
| What was planned, and what is next | Specs: [spaceship](docs/spec.md), [mower](docs/mow-spec.md), [backyard](docs/backyard-spec.md), [adding ROMs and the website](docs/roms-spec.md) |
| Why it is built this way | [Decision records](docs/adr/) |
| How the edit, build and run loop works | [Dev loop notes](docs/dev-loop.md) |
| Ways to draw the art, or to put it on a real cartridge | Research on the website, checked 2026-12-18: [art](https://djwirz.github.io/cartkit/art.html), [cartridges](https://djwirz.github.io/cartkit/cartridge.html) (none tried) |

## What this is and isn't

A hobby project for learning how the console works and for making it quick to change something and see it. There is no sound, the only scrolling is the spaceship's drifting background, it has only been run in emulators, and it uses no commercial ROMs or Nintendo art. It is not made or endorsed by Nintendo.

## Licence

[MIT](LICENSE).
