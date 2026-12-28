"""Write the website from the ROMs' manifests and docs/site/ (ADR 0018, docs/roms-spec.md).

One page per ROM with a [site] table in roms/<name>/rom.toml, the research pages in
docs/site/, one style sheet, and the pictures those name. Nothing else is copied, so no
ROM or symbol file can reach the site.

Usage: python tools/mksite.py -o build/site
"""

import argparse
import html
import re
import shutil
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE_URL = "https://djwirz.github.io/cartkit/"
# The pages about no one ROM, in the order of the links: file in docs/site/, link text, card.
RESEARCH = [
    (
        "art.html",
        "Drawing the art",
        "Drawing the art",
        "Ways to make the little pictures (pixel art), what they cost, and what the old console allows.",
    ),
    (
        "cartridge.html",
        "Real cartridges",
        "Putting it on a real cartridge",
        "From buying a ready-made cartridge to building one yourself.",
    ),
]
KEYS = ("label", "order", "page", "title", "summary", "words", "gif", "gif_alt", "preview")
KEYS += ("preview_alt", "thumb", "theme")
COLOURS = ("paper", "card", "ink", "soft", "line", "link")
FONTS = (
    "https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700"
    "&family=Pixelify+Sans:wght@500;700&display=swap"
)
FOOTER = (
    "<footer><p>A personal hobby project, not made or endorsed by Nintendo. It uses no "
    "Nintendo art or games. Built with Claude Code.</p></footer>"
)
CSS_URL = re.compile(r"url\(([^)]+)\)")
WORDS_PICTURE = re.compile(r'src="([\w.-]+\.(?:png|gif))"')
# Hidden until light.js runs: without JavaScript the page is by day.
LIGHT_BUTTON = '<button class="light" type="button" hidden></button>'
LIGHT_SCRIPT = '<script src="light.js"></script>\n'


class SiteError(ValueError):
    """A manifest or a file it names cannot make a site; the message says which."""


@dataclass
class Rom:
    name: str
    site: dict

    @property
    def theme(self) -> str:
        """What data-theme and ?theme= call this ROM's look: its page without .html."""
        return self.site["page"].removesuffix(".html")


def load(root: Path = ROOT) -> list[Rom]:
    """The ROMs on the site, in menu order. The first is the research pages' default."""
    roms = []
    for manifest in sorted(root.glob("roms/*/rom.toml")):
        with manifest.open("rb") as handle:
            site = tomllib.load(handle).get("site")
        if site is None:
            continue
        name = manifest.parent.name
        missing = [key for key in KEYS if key not in site]
        missing += [f"theme.{key}" for key in COLOURS if key not in site.get("theme", {})]
        if "night" in site:
            missing += [f"night.{key}" for key in COLOURS if key not in site["night"]]
        if missing:
            raise SiteError(f"{name}: [site] is missing {', '.join(missing)}")
        if not re.fullmatch(r"[a-z0-9-]+\.html", site["page"]):
            raise SiteError(f"{name}: page {site['page']!r} is not a name like {name}.html")
        roms.append(Rom(name, site))
    if not roms:
        raise SiteError("no roms/*/rom.toml has a [site] table")
    pages = [rom.site["page"] for rom in roms] + [page for page, *_ in RESEARCH]
    if len(set(pages)) != len(pages):
        raise SiteError(f"two pages have the same name: {', '.join(pages)}")
    return sorted(roms, key=lambda rom: (rom.site["order"], rom.name))


def _themed(page: str, rom: Rom, default: Rom) -> str:
    return page if rom is default else f"{page}?theme={rom.theme}"


def _menu(roms: list[Rom], here: Rom | None) -> str:
    """The ROM menu, a <details> so that it opens without JavaScript. Its links go to each
    ROM's own page; on the research pages (`here` is None) theme.js changes the look instead."""
    shown = here or roms[0]
    if here:
        name = html.escape(here.site["label"])
    else:  # every name, and the style sheet shows the one for the look
        name = "".join(
            f'<span class="only-{rom.theme}">{html.escape(rom.site["label"])}</span>'
            for rom in roms
        )
    items = []
    for rom in roms:
        current = f' aria-current="{"page" if here else "true"}"' if rom is shown else ""
        pick = "" if here else f' data-pick="{rom.theme}"'
        items.append(
            f'<li><a class="pick" href="{rom.site["page"]}"{pick}{current}>'
            f'<img src="{Path(rom.site["thumb"]).name}" width="64" height="48" alt="">'
            f"<span>{html.escape(rom.site['label'])}</span></a></li>"
        )
    return (
        f'<details class="menu"><summary>ROM: <b>{name}</b> <span aria-hidden="true">&#9662;</span>'
        f"</summary><ul>{''.join(items)}</ul></details>"
    )


def _nav(current: str, links: list[tuple[str, str, str]], menu: str) -> str:
    """`links` are (page name, href, text)."""
    parts = [
        f'<a href="{href}"{' aria-current="page"' if page == current else ""}>{text}</a>'
        for page, href, text in links
    ]
    return f'<nav aria-label="Pages">{"".join(parts)}{menu}</nav>'


def rom_page(rom: Rom, roms: list[Rom], words: str, size: tuple[int, int]) -> str:
    site, default = rom.site, roms[0]
    e = html.escape
    page, gif = site["page"], Path(site["gif"]).name
    preview = SITE_URL + Path(site["preview"]).name
    links = [(page, page, "The project")]
    links += [(file, _themed(file, rom, default), text) for file, text, _, _ in RESEARCH]
    meta = [("name", "description", site["summary"])]
    if "search" in site:
        meta.append(("name", "claude:search", site["search"]))
    meta += [
        ("property", "og:type", "website"),
        ("property", "og:title", site["title"]),
        ("property", "og:description", site["summary"]),
        ("property", "og:url", SITE_URL + ("" if page == "index.html" else page)),
        ("property", "og:image", preview),
        ("property", "og:image:width", "1200"),
        ("property", "og:image:height", "630"),
        ("property", "og:image:alt", site["preview_alt"]),
        ("name", "twitter:card", "summary_large_image"),
    ]
    image = f'<img src="{gif}" width="{size[0]}" height="{size[1]}" alt="{e(site["gif_alt"])}">'
    cards = "\n".join(
        f'<a class="card" href="{_themed(file, rom, default)}"><h3>{heading}</h3><p>{text}</p></a>'
        for file, _, heading, text in RESEARCH
    )
    head = "\n".join(f'<meta {kind}="{key}" content="{e(value)}">' for kind, key, value in meta)
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="{rom.theme}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(site["title"])}</title>
{head}
<link rel="stylesheet" href="{e(FONTS)}">
<link rel="stylesheet" href="style.css">
{LIGHT_SCRIPT if "night" in site else ""}</head>
<body>
{_nav(page, links, (LIGHT_BUTTON if "night" in site else "") + _menu(roms, rom))}
<main>
{words.replace("{{recording}}", image)}<h2>Read more</h2>
<div class="cards">
{cards}
</div>
</main>
{FOOTER}
<div class="floor" aria-hidden="true"></div>
</body>
</html>
"""


def research_page(file: str, source: str, roms: list[Rom]) -> str:
    """A page from docs/site/ with its {{theme}} and {{nav}} filled in. theme.js reads the list
    of looks from data-themes, the default first."""
    default = roms[0]
    links = [("index", default.site["page"], "The project")]
    links += [(name, name, text) for name, text, _, _ in RESEARCH]
    themes = " ".join(rom.theme for rom in roms)
    filled = source.replace(
        'data-theme="{{theme}}"', f'data-theme="{default.theme}" data-themes="{themes}"'
    )
    menu = _menu(roms, None)
    if any("night" in rom.site for rom in roms):  # the style sheet shows it for those looks
        menu = LIGHT_BUTTON + menu
        filled = filled.replace("</head>", LIGHT_SCRIPT + "</head>")
    return filled.replace("{{nav}}", _nav(file, links, menu))


def style_sheet(shared: str, roms: list[Rom], root: Path = ROOT) -> str:
    """The shared rules, then each ROM's colours and its own rules."""
    parts = [shared]
    for rom in roms:
        theme = rom.site["theme"]
        ink = theme["ink"].lstrip("#")
        shadow = ",".join(str(int(ink[i : i + 2], 16)) for i in (0, 2, 4))
        colours = "; ".join(f"--{key}:{theme[key]}" for key in COLOURS)
        parts.append(
            f"[data-theme={rom.theme}]{{{colours}; --shadow:rgba({shadow},.35)}}\n"
            # Words and links meant for one look only.
            f"html:not([data-theme={rom.theme}]) .only-{rom.theme}{{display:none}}\n"
        )
        if "night" in rom.site:
            colours = "; ".join(f"--{key}:{rom.site['night'][key]}" for key in COLOURS)
            look = f"[data-theme={rom.theme}]"
            parts.append(
                f"{look}[data-light=night]{{{colours}; --shadow:rgba(0,0,0,.5); color-scheme:dark}}\n"
                f"{look} .light:not([hidden]){{display:inline-block}}\n"
                f"{look} .light:not([hidden]) + .menu{{margin-left:0}}\n"
            )
        if "css" in rom.site:
            parts.append((root / rom.site["css"]).read_text())
    return "\n".join(parts)


def build(out: Path, root: Path = ROOT) -> None:
    """Write the site into `out`, which must be empty or not exist."""
    if out.exists() and any(out.iterdir()):
        raise SiteError(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    roms = load(root)
    pictures: dict[str, Path] = {}

    def picture(path: Path) -> None:
        if path.suffix.lower() not in (".gif", ".png"):
            raise SiteError(f"{path} is not a picture")
        if pictures.setdefault(path.name, path) != path:
            raise SiteError(f"two pictures are called {path.name}")

    for rom in roms:
        gif = root / rom.site["gif"]
        picture(gif)
        picture(root / rom.site["preview"])
        picture(root / rom.site["thumb"])
        if "css" in rom.site:
            css = root / rom.site["css"]
            for url in CSS_URL.findall(css.read_text()):
                picture(css.parent / url.strip("\"'"))
        with Image.open(gif) as image:
            size = image.size
        words_file = root / rom.site["words"]
        words = words_file.read_text()
        for name in WORDS_PICTURE.findall(words):  # pictures beside the words
            picture(words_file.parent / name)
        if "{{recording}}" not in words:
            raise SiteError(f"{rom.name}: the words have no {{{{recording}}}} for the GIF")
        (out / rom.site["page"]).write_text(rom_page(rom, roms, words, size))

    shared = root / "docs" / "site"
    for file, *_ in RESEARCH:
        (out / file).write_text(research_page(file, (shared / file).read_text(), roms))
    (out / "style.css").write_text(style_sheet((shared / "style.css").read_text(), roms, root))
    for script in ("theme.js", "light.js"):
        shutil.copyfile(shared / script, out / script)
    for name, path in pictures.items():
        shutil.copyfile(path, out / name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        build(args.output)
    except (SiteError, OSError) as error:
        print(f"mksite: {error}", file=sys.stderr)
        return 1
    print(f"Wrote the site to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
