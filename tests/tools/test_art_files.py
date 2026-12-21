"""Tests of the list of the art files that a mod's sequences and tilesets name, on made-up YAML."""

from __future__ import annotations

import json
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

import art_files
from art_files import ArtUse, by_file, mod_files, sequence_uses, tileset_uses
from content_spec import ContentSpecError

SEQUENCES = """
^Walker:
	idle:
		Filename: walker.shp
trooper:
	Inherits: ^Walker
	Inherits@swim: ^Swimmer
	Defaults:
		Filename: trooper.shp
		TilesetFilenames:
			SNOW: troopersn.shp
			URBAN: trooperub.shp
	-idle:
	run:
		Start: 8
	die:
		Combine:
			first:
				Filename: die.shp
				Length: 2
			second:
				TilesetFilenames:
					SNOW: diesn.shp
	shadow:
		Filename: shadow.shp
		DepthSprite: depth.shp
	flat:
		DepthSprite:
"""

TILESET = """
General:
	Name: Snow
	Id: SNOW
Templates:
	Template@0:
		Id: 0
		Images: clear01.sno, clear01a.sno
	Template@7:
		Images: cliff.sno
		DepthImages: cliffd.sno
"""


def test_every_file_a_sequence_names_is_listed_where_it_stands() -> None:
    assert sequence_uses(SEQUENCES, "s.yaml") == [
        ArtUse("walker.shp", "^Walker.idle", None, "sprite"),
        ArtUse("trooper.shp", "trooper.Defaults", None, "sprite"),
        ArtUse("troopersn.shp", "trooper.Defaults", "SNOW", "sprite"),
        ArtUse("trooperub.shp", "trooper.Defaults", "URBAN", "sprite"),
        ArtUse("die.shp", "trooper.die", None, "sprite"),
        ArtUse("diesn.shp", "trooper.die", "SNOW", "sprite"),
        ArtUse("shadow.shp", "trooper.shadow", None, "sprite"),
        ArtUse("depth.shp", "trooper.shadow", None, "depth"),
    ]


def test_every_file_a_template_names_is_listed_with_its_tileset() -> None:
    assert tileset_uses(TILESET, "t.yaml") == [
        ArtUse("clear01.sno", "Template@0", "SNOW", "terrain"),
        ArtUse("clear01a.sno", "Template@0", "SNOW", "terrain"),
        ArtUse("cliff.sno", "Template@7", "SNOW", "terrain"),
        ArtUse("cliffd.sno", "Template@7", "SNOW", "depth"),
    ]


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("Start: 8", "FilenamePattern: run{0}.shp", "s.yaml:15: FilenamePattern is not supported"),
        ("Length: 2", "TilesetFilenamesPattern: x", "s.yaml:20: TilesetFilenamesPattern is not supported"),
        ("Filename: trooper.shp", "Filename:", "s.yaml:9: Filename names no file"),
        ("SNOW: troopersn.shp", "SNOW:", "s.yaml:11: SNOW names no file"),
    ],
)
def test_a_sequence_it_cant_list_is_refused(old: str, new: str, message: str) -> None:
    assert SEQUENCES.count(old) == 1
    with pytest.raises(ContentSpecError, match=f"^{re.escape(message)}$"):
        sequence_uses(SEQUENCES.replace(old, new), "s.yaml")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("	Id: SNOW\n", "", "t.yaml: no tileset Id under General"),
        ("	Id: SNOW\n", "	Id:\n", "t.yaml: no tileset Id under General"),
        ("General:", "Generals:", "t.yaml: no tileset Id under General"),
        ("clear01.sno, ", "clear01.sno,, ", "t.yaml:8: Images names no file"),
        ("DepthImages: cliffd.sno", "DepthImages:", "t.yaml:11: DepthImages names no file"),
    ],
)
def test_a_tileset_it_cant_list_is_refused(old: str, new: str, message: str) -> None:
    assert TILESET.count(old) == 1
    with pytest.raises(ContentSpecError, match=f"^{re.escape(message)}$"):
        tileset_uses(TILESET.replace(old, new), "t.yaml")


def _write(path: pathlib.Path, text: str) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_a_mods_files_are_found_in_the_mod_that_each_names(tmp_path: pathlib.Path) -> None:
    _write(
        tmp_path / "ours" / "mod.yaml",
        "Rules:\n\tours|r.yaml\nSequences:\n\tbase|s/a.yaml\n\tours|s/b.yaml\n",
    )
    assert mod_files(tmp_path, "ours", "Sequences") == [
        tmp_path / "base/s/a.yaml",
        tmp_path / "ours/s/b.yaml",
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("Sequences:\n\tsequences/a.yaml\n", "mod.yaml:2: sequences/a.yaml names no mod"),
        ("Rules:\n\tours|r.yaml\n", "mod.yaml: Sequences lists no file"),
    ],
)
def test_a_mod_that_lists_no_files_is_refused(tmp_path: pathlib.Path, text: str, message: str) -> None:
    _write(tmp_path / "ours" / "mod.yaml", text)
    with pytest.raises(ContentSpecError, match=f"{re.escape(message)}$"):
        mod_files(tmp_path, "ours", "Sequences")


def test_uses_are_grouped_by_file_in_order() -> None:
    first, second, other = (
        ArtUse(n, w, None, "sprite") for n, w in (("b.shp", "x"), ("b.shp", "y"), ("a.shp", "z"))
    )
    grouped = by_file([first, other, second])
    assert list(grouped.items()) == [("a.shp", [other]), ("b.shp", [first, second])]


def test_two_spellings_of_one_file_are_refused() -> None:
    uses = [ArtUse("Tank.shp", "x", None, "sprite"), ArtUse("tank.shp", "y", None, "sprite")]
    with pytest.raises(ContentSpecError, match=r"^Tank\.shp and tank\.shp are one file in two spellings$"):
        by_file(uses)


@pytest.fixture
def mod(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A repository that holds one mod, with the sequences and the tileset above."""
    monkeypatch.setattr(art_files, "REPO_ROOT", tmp_path)
    folder = tmp_path / "mods" / "ours"
    _write(folder / "mod.yaml", "Sequences:\n\tours|s.yaml\nTileSets:\n\tours|t.yaml\n")
    _write(folder / "s.yaml", SEQUENCES)
    _write(folder / "t.yaml", TILESET)
    return folder


def test_the_command_writes_the_list_and_counts_each_file_once(
    mod: pathlib.Path, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(mod / "s.yaml", SEQUENCES + "other:\n\tidle:\n\t\tFilename: walker.shp\n")
    out = tmp_path / "generated" / "art" / "files.json"
    assert art_files.main(["--mod", "ours", "--out", str(out)]) == 0
    assert capsys.readouterr().out == "12 files: 7 sprite, 3 terrain, 2 depth\n"
    listed = json.loads(out.read_text(encoding="utf-8"))
    assert listed[0] == {"file": "clear01.sno", "where": "Template@0", "tileset": "SNOW", "kind": "terrain"}
    assert [use["where"] for use in listed if use["file"] == "walker.shp"] == ["^Walker.idle", "other.idle"]
    assert len(listed) == 13


def test_the_command_refuses_to_write_where_git_could_track_it(
    mod: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert art_files.main(["--mod", "ours", "--out", str(mod / "files.json")]) == 2
    assert "importers write only under generated/" in capsys.readouterr().err
    assert not (mod / "files.json").exists()


def test_the_command_says_what_it_cant_read(
    mod: pathlib.Path, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated" / "art" / "files.json"
    _write(mod / "s.yaml", SEQUENCES.replace("Start: 8", "FilenamePattern: x"))
    assert art_files.main(["--mod", "ours", "--out", str(out)]) == 1
    assert "s.yaml:15: FilenamePattern is not supported" in capsys.readouterr().err
    (mod / "t.yaml").unlink()
    _write(mod / "s.yaml", SEQUENCES)
    assert art_files.main(["--mod", "ours", "--out", str(out)]) == 1
    assert "t.yaml" in capsys.readouterr().err
    for file in ("s.yaml", "mod.yaml"):
        (mod / file).write_bytes(b"\xff")
        assert art_files.main(["--mod", "ours", "--out", str(out)]) == 1
        assert capsys.readouterr().err == f"{mod / file}: not UTF-8 text, at byte 0\n"
    assert not out.exists()
