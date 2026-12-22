"""Tests for tools/import/civilian_buildings.py, on small buildings of ours."""

from __future__ import annotations

import pathlib
import sys
import tomllib
from dataclasses import replace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import civilian_buildings as c
import ini
import miniyaml
import output_paths
import shp
from miniyaml import Node

LIST = """
one_picture = ["cabarn", "casign"]
[theaters]
cahut = "tan"
[animations]
cabarn = "cgbarn_a.shp"
[templates]
casign = "^Sign"
"""

RULES = ini.parse_ini(
    "[CABARN]\nLeaveRubble=yes\n[CASIGN]\nX=1\n[CAHUT]\nImage=CASHED\nLeaveRubble=no\n", "rules.ini"
)
ART = ini.parse_ini(
    """[CABARN]
Foundation=2x3
Height=4
ActiveAnim=CABARN_A
ActiveAnimDamaged=CABARN_AD
[CABARN_A]
LoopStart=0
LoopEnd=5
[CABARN_AD]
LoopStart=6
LoopEnd=9
[CASIGN]
Foundation=1x1
[CASHED]
Foundation=1x2
Height=2.5
""",
    "art.ini",
)
COUNTS = {
    "cgbarn.shp": 8,
    "cgbarn_a.shp": 10,
    "cgsign.shp": 2,
    "ctshed.shp": 6,
    "cashed.shp": 6,
    "cnshed.shp": 6,
}


def _listed(name: str) -> c.CivilianBuilding:
    return next(one for one in c.load_list(LIST, RULES) if one.type == name)


def _values(node: Node) -> dict[str, str | None]:
    """The fields of a node by name, without what lies under them."""
    return {name: child.value for name, child in node.nodes.items()}


# --- the list -----------------------------------------------------------------


def test_the_list_gives_each_building_with_its_files_by_type() -> None:
    assert c.load_list(LIST, RULES) == [
        c.CivilianBuilding("cabarn", "cabarn", "g", "cgbarn_a.shp"),
        c.CivilianBuilding("cahut", "cashed", "tan"),
        c.CivilianBuilding("casign", "casign", "g", None, "^Sign"),
    ]
    assert c.files(c.load_list(LIST, RULES)) == [
        "cgbarn.shp",
        "ctshed.shp",
        "cashed.shp",
        "cnshed.shp",
        "cgsign.shp",
        "cgbarn_a.shp",
    ]


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('cahut = "tan"', 'cahut = "tax"', "cahut: 'tax' are no theaters' letters"),
        ('cahut = "tan"', 'cahut = ""', "cahut: '' are no theaters' letters"),
        ('cahut = "tan"', 'cahut = "tan"\ncabarn = "t"', "a type is listed twice"),
        ('["cabarn", ', '["cabarn", "cabarn", ', "a type is listed twice"),
        ('cabarn = "cgbarn_a.shp"', 'cabin = "x.shp"', "animations: cabin isn't listed"),
        ("[templates]", "[pictures]", "no 'templates'"),
        ("[templates]", "[more]\n[templates]", "unknown more"),
        ('["cabarn", ', '["cabarn", "cabin", ', "cabin: rules.ini has no section cabin"),
        ("one_picture = [", "one_picture = ", "list: "),
        ('["cabarn", "casign"]', '"cabarn"', "one_picture is no list of names"),
        ('["cabarn", "casign"]', '["cabarn", 1]', "one_picture is no list of names"),
        ('cahut = "tan"', "cahut = 1", "theaters is no table of names"),
        ("[templates]\n", "[[templates]]\n", "templates is no table of names"),
    ],
)
def test_a_list_with_a_mistake_is_refused(old: str, new: str, message: str) -> None:
    assert old in LIST

    with pytest.raises(c.CivilianBuildingError, match=message):
        c.load_list(LIST.replace(old, new, 1), RULES)


def test_the_committed_list_can_be_read() -> None:
    text = c.LIST.read_text(encoding="utf-8")
    parsed = tomllib.loads(text)
    types = [*parsed["one_picture"], *parsed["theaters"]]
    listed = c.load_list(text, ini.parse_ini("".join(f"[{name}]\nX=1\n" for name in types), "rules.ini"))

    assert listed
    names = c.files(listed)
    assert len(names) == len(set(names))


# --- the actors ---------------------------------------------------------------


def test_a_building_has_its_arts_size_and_height_and_leaves_its_rubble() -> None:
    tree = c.actors(_listed("cabarn"), RULES, ART, 4)

    assert list(tree) == ["cabarn", "cabarn.rubble"]
    nodes = tree["cabarn"].nodes
    assert nodes["Inherits"].value == "^CivBuilding"
    assert _values(nodes["Building"]) == {"Dimensions": "2,3", "Footprint": "xx xx xx"}
    assert _values(nodes["HitShape"].nodes["Type"]) == {
        "TopLeft": "-1024, -1536",
        "BottomRight": "1024, 1536",
    }
    assert _values(nodes["IsometricSelectable"]) == {"Height": "60"}
    assert _values(nodes["WithIdleOverlay@active"]) == {"Sequence": "idle-active"}
    assert _values(nodes["SpawnActorOnDeath"]) == {"Actor": "cabarn.rubble"}

    rubble = tree["cabarn.rubble"].nodes
    assert rubble["Inherits"].value == "^Rubble"
    assert _values(rubble["Building"]) == {"Dimensions": "2,3", "Footprint": "== == =="}
    assert _values(rubble["RenderSprites"]) == {"Image": "cabarn"}


@pytest.mark.parametrize(("name", "pictures"), [("cabarn", 3), ("cahut", 4), ("casign", 4)])
def test_no_rubble_without_a_picture_of_it_or_the_rules_word(name: str, pictures: int) -> None:
    tree = c.actors(_listed(name), RULES, ART, pictures)

    assert list(tree) == [name]
    assert "SpawnActorOnDeath" not in tree[name].nodes


def test_a_building_of_another_template_without_height_or_animation() -> None:
    nodes = c.actors(_listed("casign"), RULES, ART, 1)["casign"].nodes

    assert nodes["Inherits"].value == "^Sign"
    assert not {"IsometricSelectable", "WithIdleOverlay@active"} & nodes.keys()


def test_a_building_drawn_as_another_has_that_ones_size_and_its_own_image() -> None:
    nodes = c.actors(_listed("cahut"), RULES, ART, 3)["cahut"].nodes

    assert _values(nodes["Building"])["Dimensions"] == "1,2"
    assert _values(nodes["IsometricSelectable"]) == {"Height": "37"}
    assert _values(nodes["RenderSprites"]) == {"Image": "cahut"}


# --- the sequences ------------------------------------------------------------


def test_the_pictures_of_a_building_that_falls_to_rubble() -> None:
    nodes = c.sequences(_listed("cabarn"), ART, COUNTS)["cabarn"].nodes

    stills = {name: _values(nodes[name]) for name in ("idle", "damaged-idle", "rubble")}
    assert stills == {
        "idle": {"Filename": "cgbarn.shp", "Start": "0", "ShadowStart": "4"},
        "damaged-idle": {"Filename": "cgbarn.shp", "Start": "1", "ShadowStart": "5"},
        "rubble": {"Filename": "cgbarn.shp", "Start": "3", "ShadowStart": "7"},
    }
    assert _values(nodes["Defaults"]) == {"Offset": "15, -37, 37"}


def test_the_animations_of_a_whole_and_a_damaged_building_play_from_one_file() -> None:
    nodes = c.sequences(_listed("cabarn"), ART, COUNTS)["cabarn"].nodes

    assert _values(nodes["idle-active"]) == {
        "Filename": "cgbarn_a.shp",
        "Start": "0",
        "Length": "5",
        "Tick": "40",
    }
    assert _values(nodes["damaged-idle-active"]) == {
        "Filename": "cgbarn_a.shp",
        "Start": "6",
        "Length": "3",
        "Tick": "40",
    }


def test_a_building_names_its_file_in_each_theater_that_has_one_and_the_first_for_the_rest() -> None:
    nodes = c.sequences(_listed("cahut"), ART, COUNTS)["cahut"].nodes

    for name in ("idle", "damaged-idle"):
        assert nodes[name].nodes["Filename"].value == "ctshed.shp"
        assert _values(nodes[name].nodes["TilesetFilenames"]) == {
            "TEMPERATE": "ctshed.shp",
            "SNOW": "cashed.shp",
            "NEWURBAN": "cnshed.shp",
        }
    assert "-rubble" in nodes
    assert "rubble" not in nodes


def test_each_theater_has_the_letter_of_the_original() -> None:
    one = replace(_listed("cahut"), letters="taundl")
    counts = {f"c{letter}shed.shp": 6 for letter in one.letters}

    files = c.sequences(one, ART, counts)["cahut"].nodes["idle"].nodes["TilesetFilenames"]
    assert _values(files) == {
        "TEMPERATE": "ctshed.shp",
        "SNOW": "cashed.shp",
        "URBAN": "cushed.shp",
        "NEWURBAN": "cnshed.shp",
        "DESERT": "cdshed.shp",
        "LUNAR": "clshed.shp",
    }


def test_a_building_with_one_picture_shows_it_when_damaged_too() -> None:
    nodes = c.sequences(_listed("casign"), ART, COUNTS)["casign"].nodes

    assert _values(nodes["idle"]) == _values(nodes["damaged-idle"])
    assert _values(nodes["idle"]) == {"Filename": "cgsign.shp", "Start": "0", "ShadowStart": "1"}


@pytest.mark.parametrize("frames", [0, 5])
def test_pictures_without_their_shadows_are_refused(frames: int) -> None:
    with pytest.raises(c.CivilianBuildingError, match=r"cahut: ctshed.shp hasn't a shadow for each"):
        c.sequences(_listed("cahut"), ART, {**COUNTS, "ctshed.shp": frames})


def test_a_theaters_picture_with_other_frames_than_the_first_is_left_out() -> None:
    one = _listed("cahut")

    assert c.with_fitting_pictures(one, COUNTS) == (one, [])
    fitting, odd = c.with_fitting_pictures(one, {**COUNTS, "cashed.shp": 8})
    assert (fitting.letters, odd) == ("tn", ["cashed.shp"])


def test_an_animation_that_the_art_rules_lack_is_refused() -> None:
    one = replace(_listed("casign"), animation="cgsign_a.shp")

    with pytest.raises(
        c.CivilianBuildingError, match=r"casign: the art rules have no animation for cgsign_a"
    ):
        c.sequences(one, ART, {**COUNTS, "cgsign_a.shp": 4})


@pytest.mark.parametrize("height", ["tall", "nan", "inf"])
def test_a_height_that_is_no_number_is_refused(height: str) -> None:
    art = ini.parse_ini(f"[CASIGN]\nFoundation=1x1\nHeight={height}\n", "art.ini")

    with pytest.raises(c.CivilianBuildingError, match=f"casign: Height: {height} is no number"):
        c.actors(_listed("casign"), RULES, art, 1)


@pytest.mark.parametrize("name", ["cabarn", "cahut", "casign"])
def test_what_is_made_can_be_written(name: str) -> None:
    tree = {**c.actors(_listed(name), RULES, ART, 4), **c.sequences(_listed(name), ART, COUNTS)}

    assert miniyaml.render(tree, c.HEADER).startswith(c.HEADER)


# --- the command --------------------------------------------------------------


@pytest.fixture
def game(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A repository of our own with the files of one building; returns its extract folder."""
    extracted = tmp_path / "generated" / "extract"
    extracted.mkdir(parents=True)
    (extracted / "rulesmd.ini").write_text("[CASIGN]\nX=1\n", encoding="utf-8")
    (extracted / "artmd.ini").write_text("[CASIGN]\nFoundation=1x1\n", encoding="utf-8")
    (extracted / "cgsign.shp").write_bytes(b"")
    text = 'one_picture = ["casign"]\n' + "".join(f"[{table}]\n" for table in ("theaters", *c.OTHER_TABLES))
    (tmp_path / "list.toml").write_text(text, encoding="utf-8")
    mod = tmp_path / "mods" / "yr"
    for name, value in (
        ("REPO_ROOT", tmp_path),
        ("LIST", tmp_path / "list.toml"),
        ("EXTRACTED", extracted),
        ("RULES_OUTPUT", mod / "rules" / "imported" / "civilians.yaml"),
        ("SEQUENCES_OUTPUT", mod / "sequences" / "imported" / "civilians.yaml"),
    ):
        monkeypatch.setattr(c, name, value)
    monkeypatch.setattr(shp, "frame_count", lambda _data: 2)
    return extracted


@pytest.mark.usefixtures("game")
def test_main_writes_the_actors_and_the_sequences(capsys: pytest.CaptureFixture[str]) -> None:
    assert c.main([]) == 0

    for path in (c.RULES_OUTPUT, c.SEQUENCES_OUTPUT):
        assert path.read_text(encoding="utf-8").startswith(f"{c.HEADER}\ncasign:\n")
    assert capsys.readouterr().out == (f"wrote {c.RULES_OUTPUT}: 1\nwrote {c.SEQUENCES_OUTPUT}: 1\n")


def test_main_tells_which_pictures_it_leaves_out(
    game: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    text = 'one_picture = []\n[theaters]\ncasign = "ta"\n[animations]\n[templates]\n'
    c.LIST.write_text(text, encoding="utf-8")
    (game / "ctsign.shp").write_bytes(b"12")
    (game / "casign.shp").write_bytes(b"1234")
    monkeypatch.setattr(shp, "frame_count", len)

    assert c.main([]) == 0

    assert "casign: left out casign.shp, which hasn't the first picture's frames\n" in capsys.readouterr().out
    assert "SNOW" not in c.SEQUENCES_OUTPUT.read_text(encoding="utf-8")


@pytest.mark.usefixtures("game")
def test_a_dry_run_writes_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    assert c.main(["--dry-run"]) == 0

    assert not c.RULES_OUTPUT.exists()
    assert not c.SEQUENCES_OUTPUT.exists()
    assert capsys.readouterr().out.startswith("would write ")


@pytest.mark.parametrize(
    ("file", "text", "message"),
    [
        ("artmd.ini", "[X]\nY=1\n", "casign: artmd.ini has no section casign"),
        ("artmd.ini", "[CASIGN]\nY=1\n", "has no Foundation"),
        ("artmd.ini", "[CASIGN]\nFoundation=Custom\n", "casign: Foundation: a custom foundation"),
        ("rulesmd.ini", "[X]\nY=1\n", "casign: rulesmd.ini has no section casign"),
    ],
)
def test_a_building_the_games_files_lack_is_a_message(
    game: pathlib.Path, capsys: pytest.CaptureFixture[str], file: str, text: str, message: str
) -> None:
    (game / file).write_text(text, encoding="utf-8")

    assert c.main([]) == 1

    said = capsys.readouterr().err
    assert said.startswith("civilian_buildings: ")
    assert message in said
    assert not c.RULES_OUTPUT.exists()


def test_the_outputs_are_somewhere_importers_may_write() -> None:
    for path in (c.RULES_OUTPUT, c.SEQUENCES_OUTPUT):
        output_paths.check_output_path(path, c.REPO_ROOT)
