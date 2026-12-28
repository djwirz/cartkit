"""Tests for tools/mksite.py: what it writes (docs/roms-spec.md section 6). How the looks
appear is judged by eye."""

import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

import pytest

import mksite

ROMS = mksite.load()
# Addresses that have been shared; they must keep working.
OLD = ["index.html", "mower.html", "art.html", "cartridge.html"]


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if key in ("href", "src") or (key == "content" and value.startswith(mksite.SITE_URL)):
                self.found.append(value)


def local_files(page: Path) -> set[str]:
    links = Links()
    links.feed(page.read_text())
    names = set()
    for link in links.found:
        link = link.removeprefix(mksite.SITE_URL) or "index.html"
        if "://" not in link and not link.startswith("#"):
            names.add(re.split("[?#]", link)[0])
    return names


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("site") / "out"
    mksite.build(out)
    return out


def test_old_addresses_are_there(site: Path) -> None:
    for page in OLD:
        assert (site / page).is_file(), page


@pytest.mark.parametrize("rom", ROMS, ids=lambda rom: rom.name)
def test_each_rom_has_its_own_page(site: Path, rom: mksite.Rom) -> None:
    page = (site / rom.site["page"]).read_text()
    assert f'data-theme="{rom.theme}"' in page
    assert f"<title>{rom.site['title']}</title>" in page
    assert Path(rom.site["gif"]).name in local_files(site / rom.site["page"])


@pytest.mark.parametrize("page", OLD + sorted({r.site["page"] for r in ROMS} - set(OLD)))
def test_every_page_has_a_menu_of_every_rom(site: Path, page: str) -> None:
    text = (site / page).read_text()
    menu = re.search(r'<details class="menu">.*?</details>', text).group()
    assert re.findall(r'href="([^"]+)"', menu) == [rom.site["page"] for rom in ROMS]
    for rom in ROMS:
        assert rom.site["label"] in menu
        assert f'src="{Path(rom.site["thumb"]).name}"' in menu


@pytest.mark.parametrize("page", [file for file, *_ in mksite.RESEARCH])
def test_research_pages_list_the_looks_for_the_script(site: Path, page: str) -> None:
    themes = " ".join(rom.theme for rom in ROMS)
    assert f'data-themes="{themes}"' in (site / page).read_text()


@pytest.mark.parametrize("file", ["theme.js", "light.js"])
def test_the_scripts_name_no_rom(site: Path, file: str) -> None:
    script = (site / file).read_text()
    for rom in ROMS:
        assert not re.search(rf"\b({rom.name}|{rom.theme})\b", script), rom.name


def test_no_file_that_a_page_or_the_style_sheet_names_is_missing(site: Path) -> None:
    named = set().union(*(local_files(page) for page in site.glob("*.html")))
    named |= set(mksite.CSS_URL.findall((site / "style.css").read_text()))
    assert not {name for name in named if not (site / name).is_file()}


def test_no_placeholder_is_left(site: Path) -> None:
    for page in site.glob("*.html"):
        assert "{{" not in page.read_text(), page.name


def test_no_rom_or_symbol_file_is_published(site: Path) -> None:
    assert {path.suffix for path in site.iterdir()} <= {".html", ".css", ".js", ".gif", ".png"}


@pytest.mark.parametrize("rom", [r for r in ROMS if "css" in r.site], ids=lambda rom: rom.name)
def test_a_roms_css_only_touches_its_own_look(rom: mksite.Rom) -> None:
    # One style sheet holds every look, so an unscoped rule would leak into the others.
    css = re.sub(r"/\*.*?\*/", "", (mksite.ROOT / rom.site["css"]).read_text(), flags=re.DOTALL)
    css = re.sub(r"@keyframes [\w-]+\{(?:[^{}]*\{[^{}]*\})*\}", "", css)
    css = re.sub(r"@media[^{]*\{", "", css)
    for selectors in re.findall(r"([^{}]+)\{[^{}]*\}", css):
        for selector in selectors.split(","):
            assert selector.strip().startswith(f"[data-theme={rom.theme}]"), selector


@pytest.mark.parametrize("rom", [r for r in ROMS if "css" in r.site], ids=lambda rom: rom.name)
def test_every_rule_in_a_roms_css_names_its_property(rom: mksite.Rom) -> None:
    # A browser silently drops a declaration it cannot read, and the look loses a piece.
    css = re.sub(r"/\*.*?\*/", "", (mksite.ROOT / rom.site["css"]).read_text(), flags=re.DOTALL)
    for block in re.findall(r"\{([^{}]*)\}", css):
        for declaration in filter(str.strip, block.split(";")):
            assert re.match(r"\s*-{0,2}[a-zA-Z][\w-]*\s*:", declaration), declaration


def luminance(colour: str) -> float:
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


@pytest.mark.parametrize("rom", ROMS, ids=lambda rom: rom.name)
def test_text_colours_are_readable(rom: mksite.Rom) -> None:
    pairs = [("ink", "paper"), ("ink", "card"), ("soft", "card"), ("link", "card")]
    for theme in (rom.site[key] for key in ("theme", "night") if key in rom.site):
        for text, background in pairs:
            low, high = sorted((luminance(theme[text]), luminance(theme[background])))
            assert (high + 0.05) / (low + 0.05) >= 4.5, f"{text} on {background}"


@pytest.mark.parametrize("rom", ROMS, ids=lambda rom: rom.name)
def test_only_a_look_with_a_night_gets_the_button(site: Path, rom: mksite.Rom) -> None:
    page = (site / rom.site["page"]).read_text()
    style = (site / "style.css").read_text()
    has_night = "night" in rom.site
    assert (mksite.LIGHT_BUTTON in page) == has_night
    assert ("light.js" in local_files(site / rom.site["page"])) == has_night
    assert (f"[data-theme={rom.theme}][data-light=night]{{" in style) == has_night
    assert (f"[data-theme={rom.theme}] .light:not([hidden])" in style) == has_night


def test_the_pictures_beside_the_words_are_published(site: Path) -> None:
    for rom in ROMS:
        words = (mksite.ROOT / rom.site["words"]).read_text()
        for name in mksite.WORDS_PICTURE.findall(words):
            assert (site / name).is_file(), name


def test_output_folder_must_be_empty(tmp_path: Path) -> None:
    (tmp_path / "kept.txt").write_text("mine")
    with pytest.raises(mksite.SiteError, match="not empty"):
        mksite.build(tmp_path)


def test_a_manifest_missing_a_key_is_named(tmp_path: Path) -> None:
    shutil.copytree(mksite.ROOT / "roms" / "mow", tmp_path / "roms" / "mow")
    manifest = tmp_path / "roms" / "mow" / "rom.toml"
    manifest.write_text(manifest.read_text().replace("gif_alt ", "other "))
    with pytest.raises(mksite.SiteError, match="mow.*gif_alt"):
        mksite.load(tmp_path)
