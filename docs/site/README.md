# Friends' page

A plain-language page about the project, one page per ROM, with two research pages. `tools/mksite.py` writes it from each ROM's `[site]` table in `roms/<name>/rom.toml` and from this folder ([roms-spec](../roms-spec.md)). The research was checked on 2026-12-18; change the date only after checking again.

| What | Where |
|---|---|
| A ROM page's words | `roms/<name>/site/words.html` (`{{recording}}` is where the GIF goes) |
| Its title, description, pictures and six colours | `roms/<name>/rom.toml` |
| Its bottom strip and background | `roms/<name>/site/theme.css`, every rule scoped to `[data-theme=<page name without .html>]` |
| What every look shares | `style.css` here |
| Research pages | `art.html`, `cartridge.html` here (`{{nav}}` and `{{theme}}` are filled in); the list and their cards are in `tools/mksite.py` |

**Preview:** run `make site`, then open `build/site/index.html`. It is public at https://djwirz.github.io/cartkit/, built and deployed from `main` by `.github/workflows/pages.yml`. No ROM is published.

**Two versions, for now.** `index.html` is the spaceship one and `mower.html` (https://djwirz.github.io/cartkit/mower.html) the mower one, each a page of its own so that a shared link previews with its own title, text and picture. The research pages serve both: `?theme=mower` makes `theme.js` mark the page, the `only-index` and `only-mower` classes pick the words, and the style sheet picks the look. Every page has a switch at the end of its links that goes to the other version; on the research pages it needs JavaScript and is hidden without it.

**Pictures.** `sprite.png` and `brick.png` (in `roms/cartkit/site/`) were cut from the recording, and the sky colour was sampled from it; redo them if the art changes. `cartkit-preview.png`, the link-preview picture, was put together once from those two. The mower's words say what `mow` does after slice 2 of [its spec](../mow-spec.md), so check them when a later slice lands, and remake its pictures with `make gif ROM=mow` (plain `make gif` records only `docs/ship.gif`).

A private claude.ai artifact was once made from an earlier copy of these files (the spaceship version). It does not update by itself.
