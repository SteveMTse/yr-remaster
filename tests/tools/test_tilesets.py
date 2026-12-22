"""Tests for tools/import/tilesets.py, on small theaters of ours and an engine that says what we tell it."""

from __future__ import annotations

import pathlib
import re
import struct
import subprocess
import sys
from collections.abc import Mapping
from types import MappingProxyType

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import output_paths
import tilesets

UPSTREAM = (
    "General:\n\tName: Old\n\tId: OLD\n\tExtensions: .old, .shp\n\tSheetSize: 16\n\n"
    "Terrain:\n\tTerrainType@Clear:\n\t\tType: Clear\n\nTemplates:\n\tTemplate@1:\n\t\tId: 1\n"
)
NEW = tilesets.Theater("new.yaml", "Brand New", "NEW", "new.ini", "nwx", "old.yaml")
LISTED = "\n\tTemplate@4:\n\t\tId: 4\n"
SAID = f"General:\n\tName: x\n\nTerrain:\n\nTemplates:{LISTED}"


def test_the_ground_is_upstreams_under_the_theaters_own_name() -> None:
    assert tilesets.ground(UPSTREAM, NEW) == (
        "General:\n\tName: Brand New\n\tId: NEW\n\tExtensions: .nwx, .shp\n\tSheetSize: 16\n\n"
        "Terrain:\n\tTerrainType@Clear:\n\t\tType: Clear\n\n"
    )


@pytest.mark.parametrize("missing", ["Name", "Id", "Extensions"])
def test_an_upstream_tileset_without_a_key_we_change_is_refused(missing: str) -> None:
    text = UPSTREAM.replace(f"\t{missing}: ", "\tOther: ", 1)

    with pytest.raises(tilesets.TilesetError, match=f"old.yaml has no {missing}"):
        tilesets.ground(text, NEW)


def test_an_upstream_tileset_without_pieces_is_refused() -> None:
    with pytest.raises(tilesets.TilesetError, match=r"old.yaml has no Templates:"):
        tilesets.ground(UPSTREAM.replace("Templates:", "Other:"), NEW)


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("TilesInSet=12", "TilesInSet=12"),
        ("TilesInSet = o", "TilesInSet = 0"),
        ("tilesinset=1x ; a note", "tilesinset=1 ; a note"),
        ("TilesInSet=", "TilesInSet=0"),
        ("TilesInSet = 3 ; o", "TilesInSet = 3 ; o"),
        ("SetName = o", "SetName = o"),
    ],
)
def test_a_count_is_the_digits_that_it_begins_with_or_0(line: str, expected: str) -> None:
    text = f"[TileSet0001]\n{line}\nFileName = a\n"

    assert tilesets.with_plain_counts(text) == f"[TileSet0001]\n{expected}\nFileName = a\n"


class Engine:
    """Stands for the engine: its importer says `said`, and it extracts `pictures`. Keeps what the file held
    that the importer was given."""

    def __init__(self, said: str = SAID, pictures: Mapping[str, bytes] = MappingProxyType({})) -> None:
        self.said = said
        self.pictures = pictures
        self.commands: list[list[str]] = []
        self.read: list[str] = []

    def __call__(
        self, command: list[str], cwd: pathlib.Path | None = None, **_: object
    ) -> subprocess.CompletedProcess[str]:
        if "--extract" in command:
            assert cwd is not None
            for name in command[command.index("--extract") + 1 :]:
                (cwd / name).write_bytes(self.pictures[name])
            return subprocess.CompletedProcess(command, 0, "", "")

        at = command.index("--tileset-import")
        self.commands.append(command[at:])
        self.read.append(pathlib.Path(command[at + 1]).read_text(encoding="utf-8"))
        return subprocess.CompletedProcess(command, 0, self.said, "")


def test_the_engine_reads_the_corrected_list_and_the_original_stays(tmp_path: pathlib.Path) -> None:
    (tmp_path / "new.ini").write_text("TilesInSet = o\n", encoding="utf-8")
    engine = Engine()

    listed = tilesets.pieces(NEW, tmp_path, "dotnet", engine)

    assert listed == f"Templates:{LISTED}"
    assert engine.read == ["TilesInSet = 0\n"]
    assert engine.commands[0][2:] == ["nwx", "NEW"]
    assert [path.name for path in tmp_path.iterdir()] == ["new.ini"], "nothing is left behind"
    assert (tmp_path / "new.ini").read_text(encoding="utf-8") == "TilesInSet = o\n"


@pytest.mark.parametrize("said", ["General:\n", "General:\n\nTemplates:\n"])
def test_a_theater_without_pieces_is_refused(tmp_path: pathlib.Path, said: str) -> None:
    (tmp_path / "new.ini").write_text("", encoding="utf-8")

    with pytest.raises(tilesets.TilesetError, match=r"new.ini: the engine found no pieces"):
        tilesets.pieces(NEW, tmp_path, "dotnet", Engine(said))


def picture(wide: int, high: int) -> bytes:
    return struct.pack("<4I", wide, high, 60, 30)


def piece(*images: str) -> str:
    return f"\tTemplate@4:\n\t\tImages: {', '.join(images)}\n\t\tSize: 2, 3\n"


def test_a_piece_without_a_tile_is_left_out() -> None:
    """The engine lists such a piece with an empty list of tiles, and can't read its picture."""
    whole = piece("a01.nwx") + "\t\tTiles:\n\t\t\t0: Clear\n\t\t\t\tMinColor: 0A0B0C\n"
    bare = piece("b01.nwx").replace("@4", "@5") + "\t\tTiles:\n"

    for listed in (whole + bare + whole, bare + whole + whole, whole + whole + bare):
        assert tilesets.without_bare_pieces(listed) == (whole + whole, ["b01.nwx"])


def test_a_picture_of_another_size_than_its_piece_is_left_out(tmp_path: pathlib.Path) -> None:
    listed = (
        piece("a01.nwx") + piece("b01.nwx", "b01a.nwx", "b01b.nwx", "b01c.nwx") + piece("c01.nwx", "c01a.nwx")
    )
    engine = Engine(
        pictures={
            "b01.nwx": picture(2, 3),
            "b01a.nwx": picture(2, 2),
            "b01b.nwx": picture(2, 3),
            "b01c.nwx": picture(3, 2),
            "c01.nwx": picture(1, 1),
            "c01a.nwx": picture(1, 1),
        }
    )

    fitting, unfit = tilesets.with_fitting_pictures(listed, tmp_path / "scratch", "dotnet", engine)

    assert fitting == piece("a01.nwx") + piece("b01.nwx", "b01b.nwx") + piece("c01.nwx", "c01a.nwx")
    assert unfit == ["b01a.nwx", "b01c.nwx"]


def test_pieces_with_one_picture_each_need_no_look_at_it(tmp_path: pathlib.Path) -> None:
    listed = piece("a01.nwx") + piece("b01.nwx")

    assert tilesets.with_fitting_pictures(listed, tmp_path, "dotnet", Engine()) == (listed, [])


def test_a_picture_without_a_size_is_refused(tmp_path: pathlib.Path) -> None:
    engine = Engine(pictures={"b01.nwx": picture(2, 3), "b01a.nwx": b"\2\0\0\0"})

    with pytest.raises(tilesets.TilesetError, match=r"b01a.nwx is no picture of a piece"):
        tilesets.with_fitting_pictures(piece("b01.nwx", "b01a.nwx"), tmp_path / "scratch", "dotnet", engine)


def test_every_theater_has_an_id_a_file_and_an_upstream_ground_of_its_own() -> None:
    for name in ("file", "id", "ini", "extension"):
        values = [getattr(theater, name) for theater in tilesets.THEATERS]
        assert len(set(values)) == len(values), name
    for theater in tilesets.THEATERS:
        assert (tilesets.UPSTREAM / theater.ground).is_file(), theater.name


def test_a_placeholder_has_upstreams_pieces_only_for_upstreams_theaters() -> None:
    texts = {path.name: text for path, text in tilesets.placeholders().items()}

    assert set(texts) == {theater.file for theater in tilesets.THEATERS}
    for theater in tilesets.THEATERS:
        assert f"\tId: {theater.id}\n" in texts[theater.file]
        assert ("Template@" in texts[theater.file]) == (theater.file == theater.ground), theater.name


@pytest.fixture
def theaters(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A repository of our own with one theater; returns the file that its import writes."""
    upstream, extracted = tmp_path / "upstream", tmp_path / "generated" / "extract"
    upstream.mkdir()
    extracted.mkdir(parents=True)
    (upstream / "old.yaml").write_text(UPSTREAM, encoding="utf-8")
    (extracted / "new.ini").write_text("", encoding="utf-8")
    output = tmp_path / "mods" / "yr" / "tilesets" / "imported"
    for name, value in (
        ("REPO_ROOT", tmp_path),
        ("UPSTREAM", upstream),
        ("EXTRACTED", extracted),
        ("OUTPUT", output),
        ("THEATERS", (NEW,)),
    ):
        monkeypatch.setattr(tilesets, name, value)
    return output / "new.yaml"


def test_main_writes_each_theater(theaters: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert tilesets.main([], Engine()) == 0

    assert theaters.read_text(encoding="utf-8") == (
        f"{tilesets.HEADER}{tilesets.ground(UPSTREAM, NEW)}Templates:{LISTED}"
    )
    assert capsys.readouterr().out == f"wrote {theaters}\n"


def test_main_says_which_pictures_it_left_out(
    theaters: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bare = piece("c01.nwx") + "\t\tTiles:\n"
    engine = Engine(
        f"General:\n\nTemplates:\n{piece('b01.nwx', 'b01a.nwx')}{bare}",
        {"b01.nwx": picture(2, 3), "b01a.nwx": picture(2, 2)},
    )

    assert tilesets.main([], engine) == 0

    assert theaters.read_text(encoding="utf-8").endswith(f"Templates:\n{piece('b01.nwx')}")
    assert capsys.readouterr().out == (
        "Brand New: left out c01.nwx, a piece without a tile\n"
        f"Brand New: left out b01a.nwx, which hasn't the size of its piece\nwrote {theaters}\n"
    )


def test_a_dry_run_writes_nothing(theaters: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert tilesets.main(["--dry-run"], Engine()) == 0

    assert not theaters.exists()
    assert capsys.readouterr().out == f"would write {theaters}\n"


def test_a_failure_is_a_message_and_writes_nothing(
    theaters: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert tilesets.main([], Engine("")) == 1

    assert not theaters.exists()
    assert capsys.readouterr().err == "tilesets: new.ini: the engine found no pieces\n"


def test_the_output_is_somewhere_importers_may_write() -> None:
    for theater in tilesets.THEATERS:
        output_paths.check_output_path(tilesets.OUTPUT / theater.file, tilesets.REPO_ROOT)


def test_only_the_snowy_theater_lies_on_snow() -> None:
    assert {theater.name: theater.ground for theater in tilesets.THEATERS} == {
        "Snow": "snow.yaml",
        **dict.fromkeys(("Urban", "New Urban", "Desert", "Lunar"), "urban.yaml"),
    }


def test_each_new_theater_has_palettes_of_its_own_files() -> None:
    """The original names a palette's file by the extension of the theater's pieces."""
    path = tilesets.REPO_ROOT / "mods" / "yr" / "rules" / "theaters.yaml"
    pattern = (
        r"PaletteFromFile@\w+-(\w+):\n\t\tName: (\w+)\n\t\tTileset: (\w+)\n\t\tFilename: ([a-z]+)\.pal\n"
    )
    found = re.findall(pattern, path.read_text(encoding="utf-8"))

    kinds = {"terrain": "iso", "player": "unit", "city": "lib", "liberty": "lib"}
    new = [theater for theater in tilesets.THEATERS if theater.name in ("New Urban", "Desert", "Lunar")]
    assert found == [
        (kind, kind, theater.id, prefix + theater.extension)
        for theater in new
        for kind, prefix in kinds.items()
    ]


def test_a_palette_made_from_a_theaters_comes_after_all_of_theirs() -> None:
    """The engine makes them in the order of the rules, and a map in a new theater starts only if its palettes
    are there before those that are made from them."""
    rules = tilesets.REPO_ROOT / "mods"
    upstream = (rules / "ra2" / "rules" / "palettes.yaml").read_text(encoding="utf-8")
    ours = (rules / "yr" / "rules" / "theaters.yaml").read_text(encoding="utf-8")
    derived = re.compile(
        r"^\t((?:PaletteFromPaletteWithAlpha|ColorPickerPalette)@\S+):\n((?:\t\t.*\n)+)", re.MULTILINE
    )
    named = {
        body: name
        for name, body in derived.findall(upstream)
        if re.search("Base.*: (terrain|player)\n", body)
    }
    assert len(named) == 2

    last = ours.rindex("\t\tTileset: ")
    for body, name in named.items():
        assert f"\t-{name}:\n" in ours[last:]
        assert body in [found for _, found in derived.findall(ours[last:])], name
