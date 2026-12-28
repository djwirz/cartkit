# Adding ROMs: layout, manifest and site selector

Status: Living document · Date: 2026-12-28 · Owner: Dan

How a ROM is laid out in this repo and how it appears on the [site](site/README.md). The decision is [ADR 0018](adr/0018-one-folder-and-manifest-per-rom.md). **All four slices of section 7 are built.** To add a ROM, follow the checklist in section 3. What each ROM does stays in its own spec ([cartkit](spec.md), [mow](mow-spec.md)).

Items marked **(unverified)** were not checked by running code or against a source.

## 1. Layout

```
roms/
  cartkit/   rom.toml  src/  assets/  site/
  mow/       rom.toml  rom.mk  src/  assets/  site/
shared/      header.s
cfg/         nrom.cfg
tools/       shared Python tools, including the site generator
docs/site/   the parts of the site no single ROM owns: style.css, research pages
```

- The folder name is the ROM's name: it builds `build/<name>.nes` and `build/<name>.dbg`.
- `site/` holds what the website needs for that ROM: the page's words, its pictures, any extra CSS.
- `rom.mk` is optional, for what only this ROM has: build steps (`mow`: the course and mower tools) or a different recording (below). The `Makefile` names the variables it may set.
- `docs/ship.gif` stays where it is, because the README shows it. `cartkit`'s manifest points to it.

## 2. The manifest

`roms/<name>/rom.toml`. Paths are relative to the repo root. `mow`'s, shortened; `tools/mksite.py` names any key that is missing.

```toml
# Its presence is what makes the folder a ROM.
description = "A golf course that mows itself."

[site]                      # leave the table out to keep a ROM off the site
label       = "Mower"        # the name in the menu
order       = 2              # place in the menu; the first is the research pages' default
page        = "mower.html"   # published address
title       = "A golf course that mows itself"
summary     = "..."          # the description shared links show
words       = "roms/mow/site/words.html"     # {{recording}} marks where the GIF goes
gif         = "roms/mow/site/mow.gif"
gif_alt     = "..."
preview     = "roms/mow/site/mow-preview.png"  # 1200x630, for shared links
preview_alt = "..."
css         = "roms/mow/site/theme.css"      # optional
# search = "..."             # optional: the claude:search description
thumb       = "roms/mow/site/mow-thumb.png"    # 128x96, the picture in the menu

[site.theme]
paper = "#8fcd6c"
card  = "#f6fbef"
ink   = "#0b2108"
soft  = "#35502f"
line  = "#0b2108"
link  = "#14532d"
```

## 3. What a ROM must have

**To be in the repo**
- `rom.toml`, `src/main.s` and art that follows [ADR 0008](adr/0008-asset-formats.md).
- It builds with `make`.
- The shared tests pass: the file has an iNES header, its `.dbg` exists, and it runs headless in `cynes` and draws something other than one flat colour.
- Its own behaviour tests, `tests/test_<name>.py`.

**To appear on the site**, also every `[site]` key except `css`:
- a title, a description, and words that say what works today and what has not been tried;
- a committed recording made from the ROM, a menu picture and a link-preview picture;
- the six theme colours, readable as text on their backgrounds;
- **a mock-up of the look, approved by Dan** before it is built.

Optional: a `[site.night]` table with the same six colours gives that look a Night / Day button (`mow` has one).

A custom bottom strip or background (`css`) is optional. Without it the page is flat colour with no moving strip. One style sheet holds every look, so each rule in it starts with `[data-theme=<page name without .html>]`; a test checks this.

### Adding a ROM: checklist
1. `roms/<name>/src/main.s`, art in `roms/<name>/assets/` ([ADR 0008](adr/0008-asset-formats.md)) and `roms/<name>/rom.toml` with a `description`.
2. `tests/test_<name>.py` for what it does. Run `make test`.
3. Only if it has build steps or a recording of its own: `roms/<name>/rom.mk` (the `Makefile` comment lists the variables).
4. To put it on the site: get a mock-up of the look approved; add `words.html` (with `{{recording}}`), the recording (`make gif ROM=<name>`), a 1200x630 preview and a 128x96 menu picture in `roms/<name>/site/`, then the `[site]` table. `theme.css` is optional.
5. `make site`, open `build/site/index.html`, and look at the new page, the menu and a research page in the new look, wide and at phone width.

## 4. Build and test

- The `Makefile` finds ROMs by `roms/*/rom.toml` and gives each the same rules: tiles, palette, assemble, link, with its intermediate files in `build/<name>/`. GNU Make 3.81 (the version on this Mac) handles the generated rules: checked with a clean, a repeated and a parallel (`-j8`) build, and rebuilds after touching the shared header and a ROM's art.
- `make run ROM=<name>` and `make watch ROM=<name>` work as now, default `cartkit`.
- `make gif ROM=<name>` re-records one ROM, default `cartkit`. The default is the scripted button presses of `tools/capture_gif.py`, written to `roms/<name>/site/<name>.gif`; a ROM that needs something else says so in its `rom.mk`, as `cartkit` does (to `docs/ship.gif`) and `mow` does (its own tool, three pictures into `roms/mow/site/`).
- `make site` writes the site to `build/site/`. `make test` runs it.
- CI uploads `build/*.nes`. The Pages workflow runs the same tool, and also triggers on changes under `roms/` and to the generator.

## 5. The site

Dan chose the menu (mock-up, 2026-12-28) over a row of pictures.

![Mock-up of the menu](roms/selector-mockup.png)

*A mock-up, not the site. "Third ROM" is a made-up placeholder, and the bar at the top belongs to the mock-up.*

- The menu takes the toggle's place at the end of the page links, and lists every ROM with a `[site]` table, in `order`.
- **Addresses already shared keep working:** `index.html` (cartkit), `mower.html`, `art.html`, `cartridge.html` and `?theme=mower`. A new ROM's page is `<name>.html`.
- Each ROM keeps a page of its own, with its own title, description and preview picture.
- On the research pages, `?theme=<page name without .html>` picks the look, and the menu changes the look without leaving the page.
- The menu opens without JavaScript. Without it, its links go to each ROM's own page, and the research pages show cartkit's look.
- The generator copies only what the manifests and `docs/site/` name. A test fails if a `.nes` or `.dbg` file is in `build/site/`.
- The private claude.ai copy of the site is still not updated by any of this.

## 6. Testing

- Shared tests run once for each manifest found, so a new ROM is covered without editing them.
- The generator is tested on what it writes: a page for each ROM on the site, every page linking to every other through the menu, no missing files, the old addresses present, no ROM files.
- How the looks actually appear is judged by eye, in a browser. CI cannot see it.

## 7. Slices (one PR each)

1. **Move cartkit** to `roms/cartkit/` and the header to `shared/`. Done when tests pass and `cartkit.nes` and `mow.nes` are byte-for-byte what they were. Updates `README.md`, `CLAUDE.md`, `docs/dev-loop.md`, `docs/spec.md` and `tools/`. **Built**: both ROMs hashed the same before and after.
2. **Manifests and shared rules.** `rom.toml` for both, `rom.mk` for `mow`, the `Makefile` finds ROMs, shared tests, CI uploads by pattern. The ROMs stay byte-for-byte the same. **Built**: both ROMs hashed the same before and after.
3. **Generated site, same look.** The generator reproduces today's pages, toggle included. Pages publishes its output. Done when old and new look the same in a browser. **Built**: at desktop and phone widths the old and new pages had the same text, links, layout and computed styles, apart from renamed classes and the moving strip's momentary position.
4. **The menu.** Replaces the toggle, `theme.js` stops naming `mower`, and a short "adding a ROM" checklist is added. **Built.**

**Order against the mower's slices** ([mow-spec](mow-spec.md), section 7):
- Slices 1 and 2 touch files mower work also changes, so each goes in a gap: no mower PR open or about to be.
- Slices 3 and 4 come before the mower's "full mower theme for the website" (its slice 8), so that theme is built once, as `mow`'s manifest and CSS.

## 8. Not doing

Grouping several ROMs under one theme, a gallery or home page listing ROMs, ROM downloads or an in-browser emulator, deriving site colours from ROM palettes, generating the words, search or filtering in the menu.
