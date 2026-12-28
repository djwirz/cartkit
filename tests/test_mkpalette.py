"""Unit tests for tools/mkpalette.py."""

from pathlib import Path

import pytest

import mkpalette
from mkpalette import PaletteError


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "palettes.toml"
    path.write_text(text)
    return path


def test_one_of_each_is_padded_to_32_bytes(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "background = [[0x21, 0x16, 0x27, 0x18]]\nsprite = [[0x21, 0x30, 0x11, 0x2A]]\n",
    )
    data = mkpalette.build(path)
    assert len(data) == 32
    assert data[:16] == bytes([0x21, 0x16, 0x27, 0x18] * 4)
    assert data[16:] == bytes([0x21, 0x30, 0x11, 0x2A] * 4)


def test_second_palette_is_kept_and_rest_copy_the_first(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "background = [[1, 2, 3, 4], [5, 6, 7, 8]]\nsprite = [[9, 10, 11, 12]]\n",
    )
    data = mkpalette.build(path)
    assert data[:16] == bytes([1, 2, 3, 4, 5, 6, 7, 8, 1, 2, 3, 4, 1, 2, 3, 4])


def test_night_sets_get_their_own_labels_and_are_optional(tmp_path: Path) -> None:
    plain = "background = [[1, 2, 3, 4]]\nsprite = [[5, 6, 7, 8]]\n"
    path = write(tmp_path, plain)
    assert mkpalette.build_others(path) == {}
    before = mkpalette.to_include(mkpalette.build(path))
    path = write(tmp_path, plain + "night = [[9, 10, 11, 12]]\n")
    others = mkpalette.build_others(path)
    assert others == {"night": bytes([9, 10, 11, 12] * 4)}
    text = mkpalette.to_include(mkpalette.build(path), others)
    assert text.startswith(before)
    assert "palette_night:" in text[len(before) :]
    assert "palette_dusk" not in text


def test_include_text_has_label_and_bytes(tmp_path: Path) -> None:
    path = write(tmp_path, "background = [[1, 2, 3, 4]]\nsprite = [[5, 6, 7, 8]]\n")
    text = mkpalette.to_include(mkpalette.build(path))
    assert "palette:" in text
    assert text.count(".byte") == 8
    assert ".byte $01, $02, $03, $04  ; background 0" in text
    assert ".byte $05, $06, $07, $08  ; sprite 0" in text


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("background = [[0x40, 0, 0, 0]]\nsprite = [[0, 0, 0, 0]]\n", "outside 0x00-0x3F"),
        ("background = [[0, 0, 0, 0, 0]]\nsprite = [[0, 0, 0, 0]]\n", "must have 4 colours"),
        ("background = [[0, 0, 0, 0]] \n", "'sprite' must be a list"),
        ("background = [[0, 0, 0, 0]]\nsprite = []\n", "'sprite' must be a list"),
        (
            (
                "background = [[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]]\nsprite = [[0,0,0,0]]\n"
            ),
            "at most 4",
        ),
        ('background = [["a", 0, 0, 0]]\nsprite = [[0, 0, 0, 0]]\n', "not a number"),
    ],
)
def test_rejects_bad_files(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(PaletteError, match=message):
        mkpalette.build(write(tmp_path, text))


def test_cli_reports_errors(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    path = write(tmp_path, "background = [[0x40, 0, 0, 0]]\nsprite = [[0, 0, 0, 0]]\n")
    out = tmp_path / "palette.inc"
    assert mkpalette.main([str(path), "-o", str(out)]) == 1
    assert "mkpalette:" in capsys.readouterr().err
    assert not out.exists()


def test_cli_reports_invalid_toml(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    path = write(tmp_path, "background = [[")
    assert mkpalette.main([str(path), "-o", str(tmp_path / "palette.inc")]) == 1
    assert "mkpalette:" in capsys.readouterr().err
