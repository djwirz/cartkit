# Friends' page

A plain-language page about the project, one page per ROM, with two research pages. `tools/mksite.py` writes it from each ROM's `[site]` table in `roms/<name>/rom.toml` and from this folder ([roms-spec](../roms-spec.md)). The research was checked on 2026-12-18; change the date only after checking again.

| What | Where |
|---|---|
| A ROM page's words | `roms/<name>/site/words.html` (`{{recording}}` is where the GIF goes) |
| Its title, description, pictures and six colours | `roms/<name>/rom.toml` |
| Its bottom strip and background | `roms/<name>/site/theme.css`, every rule scoped to `[data-theme=<page name without .html>]` |
| Night colours, for a look with a Night / Day button | `[site.night]` in the manifest, the same six; optional. The button is `light.js` here |
| What every look shares | `style.css` here |
| Research pages | `art.html`, `cartridge.html` here (`{{nav}}` and `{{theme}}` are filled in); the list and their cards are in `tools/mksite.py` |
| Its picture in the ROM menu | `thumb` in the manifest: a 128x96 still from the recording |

**Preview:** run `make site`, then open `build/site/index.html`. It is public at https://djwirz.github.io/cartkit/, built and deployed from `main` by `.github/workflows/pages.yml`. No ROM is published.

**One page per ROM, one menu.** `index.html` is the spaceship page and `mower.html` (https://djwirz.github.io/cartkit/mower.html) the mower one, each its own page so that a shared link previews with its own title, text and picture. The menu at the end of the page links goes between them and opens without JavaScript. The research pages serve every ROM: `?theme=<page name without .html>`, or the menu, makes `theme.js` mark the page, the `only-<theme>` classes pick the words, and the style sheet picks the look. Without JavaScript they show the spaceship look and the menu goes to the ROM pages.

**Pictures.** `cartkit`'s are in `roms/cartkit/site/`: `ship.png` (two flame frames) and the two clouds were cut from the ROM's art in `roms/cartkit/assets/`, in the colours `cynes` shows; `brick.png` was cut from the recording; `hills.png` is a lower drawing of the ROM's two hill greens, made for the strip; `cartkit-preview.png`, the link-preview picture, and `cartkit-thumb.png` were put together once from those. Redo them if the art changes. The menu pictures (`*-thumb.png`) are stills cut from the recordings by hand; remake them if a look changes. The mower's words say what `mow` does after slice 7 of [its spec](../mow-spec.md), so check them when a later slice lands, and remake its pictures (the recording, the link preview, the mower and the four stills) with `make gif ROM=mow` (plain `make gif` records only `docs/ship.gif`).

A private claude.ai artifact was once made from an earlier copy of these files (the spaceship version). It does not update by itself.
