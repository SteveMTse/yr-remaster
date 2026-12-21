"""Tests of the estimate of the memory that a mod's art takes, on made-up art and YAML."""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

import art_memory
from art_builders import TmpTileSpec, diamond_widths, make_tmp
from art_memory import (
    MEBIBYTE,
    Tileset,
    read_tileset,
    sprite_memory,
    sprite_planes,
    sprite_sheet,
    table_rows,
    terrain_memory,
    tile_sizes,
)
from content_spec import ContentSpecError
from tmp_ts import TmpError

TILESET = """
General:
	Id: SNOW
	SheetSize: 512
Templates:
	Template@0:
		Images: clear.sno, cleara.sno
	Template@7:
		Images: clear.sno
		DepthImages: cliffd.sno
"""


def _tile(extra: tuple[int, int, int, int] = (0, 0, 0, 0)) -> TmpTileSpec:
    """A tile of 8 by 4 pixels, with an extra image at (x, y) of the template, of a width and a height."""
    diamond = bytes(sum(diamond_widths(8, 4)))
    image = bytes(extra[2] * extra[3])
    return TmpTileSpec(diamond, diamond, *extra, extra=image, extra_depth=image)


def test_a_tileset_is_read_with_its_files_in_order_and_without_depth_images() -> None:
    assert read_tileset(TILESET, "t.yaml") == Tileset("SNOW", 512, ("clear.sno", "cleara.sno", "clear.sno"))


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("\tSheetSize: 512\n", ""),
        ("SheetSize: 512", "SheetSize: large"),
        ("SheetSize: 512", "SheetSize:"),
        ("Images: clear.sno, cleara.sno\n\tTemplate@7:\n\t\tImages: clear.sno\n", "Id: 0\n"),
    ],
)
def test_a_tileset_that_cant_be_counted_is_refused(old: str, new: str) -> None:
    assert TILESET.count(old) == 1
    message = "t.yaml: it names no terrain, or no SheetSize under General"
    with pytest.raises(ContentSpecError, match=f"^{re.escape(message)}$"):
        read_tileset(TILESET.replace(old, new), "t.yaml")


def test_planes_are_counted_without_the_sheet_for_full_colour(tmp_path: pathlib.Path) -> None:
    for name in ("0.0.png", "0.1.png", "0.2.png", "0.3.png", "1.0.png", "2.png"):
        (tmp_path / name).write_bytes(b"")
    assert sprite_planes(tmp_path) == 5


@pytest.mark.parametrize(
    ("planes", "scale", "mebibytes"),
    [(1, 1, 16), (4, 1, 16), (5, 1, 32), (1, 2, 64), (4, 2, 64), (5, 2, 128), (5, 4, 512)],
)
def test_sprites_fill_as_many_sheets_at_every_scale(planes: int, scale: int, mebibytes: int) -> None:
    """Four planes share a sheet, which grows with the sprites."""
    assert sprite_memory(planes, scale, 2048) == mebibytes * MEBIBYTE


def test_smaller_sheets_of_sprites_take_less() -> None:
    assert sprite_memory(5, 2, 1024) == 2 * 16 * MEBIBYTE


@pytest.mark.parametrize(
    ("settings", "sheet"),
    [
        ("", 2048),
        ("SpriteSequenceFormat: Ours\n\tTilesetExtensions:\n\t\tSNOW: .sno\n", 2048),
        ("SpriteSequenceFormat: Ours\n\tBgraSheetSize: 512\n\tIndexedSheetSize: 4096\n", 4096),
    ],
)
def test_the_mod_says_how_large_its_sheets_are(settings: str, sheet: int) -> None:
    """As the engine reads it, which takes 2,048 for a mod that doesn't."""
    assert sprite_sheet(f"Metadata:\n\tVersion: 1\n{settings}", "mod.yaml") == sheet


@pytest.mark.parametrize("size", ["", "large", "-2048"])
def test_a_sheet_size_that_is_no_number_is_refused(size: str) -> None:
    with pytest.raises(ContentSpecError, match=r"mod\.yaml: IndexedSheetSize is not a number of texels"):
        sprite_sheet(f"SpriteSequenceFormat: Ours\n\tIndexedSheetSize: {size}\n", "mod.yaml")


def test_a_templates_tiles_have_the_size_of_all_they_draw_and_its_gaps_none() -> None:
    """The third tile stands at (8, 4), so its extra image begins three rows above it."""
    template = make_tmp(3, 1, 8, 4, [_tile(), None, _tile((8, 1, 8, 5))])
    assert tile_sizes(template) == [(8, 4), (0, 0), (8, 7)]


@pytest.mark.parametrize(("scale", "sheet"), [(1, 8), (2, 16)])
def test_tiles_share_their_sheets_with_their_depths(scale: int, sheet: int) -> None:
    """No two tiles of 5 by 5, nor a tile and its depths, fit a plane of a sheet of 8, and a sheet has four
    planes. At twice the size they fill as many sheets of 16."""
    sheets = [terrain_memory([(5, 5)] * tiles, scale, sheet) / (sheet**2 * 4) for tiles in (2, 3, 4, 5)]
    assert sheets == [1, 2, 2, 3]


def test_the_tile_for_missing_ones_is_on_the_last_sheet() -> None:
    """Two tiles and their depths fill a sheet of 8 whole, so it takes another."""
    assert terrain_memory([(7, 7)] * 2, 1, 8) == 2 * 256


def test_tiles_are_packed_in_their_own_order() -> None:
    """A tile and its depths fill a row of a plane of 8 by 8. A low row and a high one fill a plane, so seven
    of each in turn fill seven, and two sheets. Seven low rows alone take four planes, and all but the first
    of the high rows after them one each, which takes a third sheet."""
    low, high = (3, 2), (3, 4)
    assert terrain_memory([low, high] * 7, 1, 8) == 2 * 256
    assert terrain_memory([low] * 7 + [high] * 7, 1, 8) == 3 * 256


def test_a_tileset_has_a_row_for_its_sprites_and_one_for_its_terrain() -> None:
    assert table_rows(Tileset("SNOW", 1024, ("a.sno",)), 5, 2048, [(250, 250)] * 10) == [
        "| SNOW | sprites | 32 MiB | 128 MiB | 512 MiB |",
        "| SNOW | terrain | 4 MiB | 8 MiB | 20 MiB |",
    ]


# Command line ----------------------------------------------------------------


class Utility:
    """Stands in for subprocess.run: extracts the files that it has, and writes a file for each plane of a
    tileset's sprites, as the engine's utility does."""

    def __init__(self, files: dict[str, bytes], planes: dict[str, int]) -> None:
        self.files = files
        self.planes = planes

    def __call__(self, command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        folder = pathlib.Path(kwargs["cwd"])
        name, *arguments = command[3:]
        if name == "--extract":
            written = {file: self.files[file] for file in arguments if file in self.files}
        else:
            assert name == "--dump-sequence-sheets"
            palette, tileset = arguments
            assert pathlib.Path(palette).stat().st_size == 768
            written = {f"{plane // 4}.{plane % 4}.png": b"" for plane in range(self.planes[tileset])}
        for file, data in written.items():
            (folder / file).write_bytes(data)
        return subprocess.CompletedProcess(command, 0, "", "")


@pytest.fixture
def repo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A repository with a built engine and one mod of two tilesets."""
    monkeypatch.setattr(art_memory, "REPO_ROOT", tmp_path)
    tile = make_tmp(1, 1, 8, 4, [_tile()])
    files = dict.fromkeys(("clear.sno", "cleara.sno", "clear.urb"), tile)
    monkeypatch.setattr(subprocess, "run", Utility(files, {"SNOW": 5, "URBAN": 4}))
    texts = {
        "mod.yaml": "TileSets:\n\tours|snow.yaml\n\tours|urban.yaml\n"
        "SpriteSequenceFormat: Ours\n\tIndexedSheetSize: 1024\n",
        "snow.yaml": TILESET,
        "urban.yaml": TILESET.replace("SNOW", "URBAN").replace("clear.sno, cleara.sno", "clear.urb"),
    }
    (tmp_path / "mods" / "ours").mkdir(parents=True)
    for name, text in texts.items():
        (tmp_path / "mods" / "ours" / name).write_text(text, encoding="utf-8")
    utility = tmp_path / "engine" / "bin" / "OpenRA.Utility.dll"
    utility.parent.mkdir(parents=True)
    utility.write_bytes(b"")
    return tmp_path


def test_the_command_prints_a_table_and_leaves_no_art_behind(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert art_memory.main(["--mod", "ours"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "| Tileset | Art | x1 | x2 | x4 |",
        "|---|---|---:|---:|---:|",
        "| SNOW | sprites | 8 MiB | 32 MiB | 128 MiB |",
        "| SNOW | terrain | 1 MiB | 1 MiB | 1 MiB |",
        "| URBAN | sprites | 4 MiB | 16 MiB | 64 MiB |",
        "| URBAN | terrain | 1 MiB | 1 MiB | 1 MiB |",
    ]
    assert list((repo / "generated").iterdir()) == []


@pytest.mark.parametrize(
    ("file", "text", "message"),
    [
        ("mod.yaml", "Sequences:\n", "mod.yaml: TileSets lists no file"),
        ("snow.yaml", TILESET.replace("512", "none"), "snow.yaml: it names no terrain, or no SheetSize"),
        ("snow.yaml", TILESET.replace("clear.sno", "lost.sno"), "the engine utility did not write lost.sno"),
        ("snow.yaml", TILESET.replace("512", "32"), "a 32x16 frame does not fit a 32x32 sheet"),
    ],
)
def test_art_that_cant_be_counted_is_an_error(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], file: str, text: str, message: str
) -> None:
    (repo / "mods" / "ours" / file).write_text(text, encoding="utf-8")
    assert art_memory.main(["--mod", "ours"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("art_memory: ")
    assert message in captured.err


@pytest.mark.parametrize("file", ["mod.yaml", "snow.yaml"])
def test_a_file_that_is_not_utf8_is_named(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], file: str
) -> None:
    path = repo / "mods" / "ours" / file
    path.write_bytes(b"\xff")
    assert art_memory.main(["--mod", "ours"]) == 1
    assert capsys.readouterr().err == f"art_memory: {path}: not UTF-8 text, at byte 0\n"


@pytest.mark.usefixtures("repo")
def test_terrain_in_another_format_is_an_error(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    files = dict.fromkeys(("clear.sno", "cleara.sno", "clear.urb"), b"\x89PNG\r\n\x1a\n")
    monkeypatch.setattr(subprocess, "run", Utility(files, {"SNOW": 1, "URBAN": 1}))
    with pytest.raises(TmpError) as refused:
        tile_sizes(files["clear.sno"])
    assert art_memory.main(["--mod", "ours"]) == 1
    assert capsys.readouterr().err == f"art_memory: clear.sno: {refused.value}\n"


def test_the_engine_must_be_built(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "engine" / "bin" / "OpenRA.Utility.dll").unlink()
    assert art_memory.main(["--mod", "ours"]) == 2
    assert capsys.readouterr().err == "art_memory: the engine is not built; run make first\n"
