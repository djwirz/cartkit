# Friends' page

A plain-language page about the project (`index.html`) with two research pages (`art.html`, `cartridge.html`). The research was checked on 2026-12-18; change the date only after checking again.

`sprite.png` and `brick.png` were cut from the recording, and the sky colour was sampled from it; redo them if the art changes.

**Two versions.** `index.html` is the spaceship one. `mower.html` (https://djwirz.github.io/cartkit/mower.html) is the mower one, a page of its own so that a shared link previews with its own title, text and picture (`mow-preview.png`). The two research pages serve both: `?theme=mower` makes `theme.js` mark the page, the `mower-only` and `ship-only` classes pick the words, and `style.css` picks the look. Every page has a switch at the end of its links that goes to the other version; on the research pages it needs JavaScript and is hidden without it.

The mower version is partial. Its words say what `mow` does after slice 2 of [its spec](../mow-spec.md), so check them when a later slice lands, and remake `mow.gif`, `mower.png` and `mow-preview.png` with `make && uv run python tools/capture_mow_site.py build/mow.nes -o docs/site` (`make gif` does not). The claude.ai artifact does not have this version.

`ship.gif` is a link to `../ship.gif`, so `make gif` updates it.

Preview: open `index.html` in a browser. It is public at https://djwirz.github.io/cartkit/, deployed from `main` by `.github/workflows/pages.yml`. A private claude.ai artifact was also made from these files (`index.html`, `art.html`, `cartridge.html`, `style.css`, `sprite.png`, `brick.png`, and `ship.gif` taken from `docs/ship.gif`). The artifact does not update by itself. No ROM is published.
