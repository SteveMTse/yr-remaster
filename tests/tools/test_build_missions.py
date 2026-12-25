"""Tests for tools/import/build_missions.py: its list, a mission's texts, its bounds and its rules, and a
whole mission made from a game of ours, whose engine only writes down what it is told."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
from collections.abc import Sequence
from typing import Any, cast

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import build_missions as b
import mission_data
from csf_to_fluent import fluent_key
from ini import IniError, IniFile, parse_ini
from miniyaml import Node, Tree
from mission_map import Texts
from mission_sounds import SoundLists, animation_sounds
from test_csf import _table
from test_mission_map_to_rules import MAP, RULES
from triggers_dump import EXPANSION

MISSION = b.Mission(id="harvest", map="fieldmd.map", side="Allied")
NAMES = "[FIELDMD.MAP]\nUIName=Name:Field\nBriefing=Brief:Field\n"


def listed(*missions: tuple[str, str]) -> str:
    """A list of missions, each an id and a side."""
    rows = (f'[[mission]]\nid = "{id_}"\nmap = "{id_}.map"\nside = "{side}"\n' for id_, side in missions)
    return "\n".join(rows)


def sources(names: str = NAMES, **strings: str) -> b.Sources:
    """The sources as far as a mission's texts come out of them."""
    unread = cast(Any, None)
    table = {key.replace("_", ":"): text for key, text in strings.items()}
    return b.Sources(
        book=unread,
        strings=table,
        sounds=unread,
        speeches=unread,
        themes=unread,
        names=parse_ini(names, "names.ini"),
        art=unread,
    )


def dump(*rectangles: list[int], action: str = "resize-view") -> dict[str, Any]:
    """A dump with a trigger for each part of the map that one lets the player see."""
    actions = [[{"action": "win"}, {"action": action, "rectangle": rectangle}] for rectangle in rectangles]
    return {"triggers": {str(number): {"actions": row} for number, row in enumerate(actions)}}


def test_the_list_keeps_its_order() -> None:
    assert b.load_list(listed(("second", "Yuri"), ("first", "Allied"))) == [
        b.Mission("second", "second.map", "Yuri"),
        b.Mission("first", "first.map", "Allied"),
    ]


@pytest.mark.parametrize(
    ("missions", "message"),
    [
        pytest.param([("one", "Allied"), ("one", "Yuri")], "two missions of one id", id="an id twice"),
        pytest.param([("one", "Purple")], "one: no announcer is of the side Purple", id="no such side"),
    ],
)
def test_a_wrong_list_is_refused(missions: list[tuple[str, str]], message: str) -> None:
    with pytest.raises(b.BuildError, match=message):
        b.load_list(listed(*missions))


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("mission = ", id="no TOML"),
        pytest.param('[[mission]]\nid = "one"\n', id="no map"),
        pytest.param("# none\n", id="no missions"),
        pytest.param(listed(("one", "Allied")).replace("side", "sied"), id="a wrong key"),
    ],
)
def test_a_list_that_cant_be_read_is_refused(text: str) -> None:
    with pytest.raises(b.BuildError, match="the list of missions can't be read"):
        b.load_list(text)


def test_every_mission_of_ours_has_its_own_part() -> None:
    """The mission's folder in git names its goals, without which the engine would end it at once."""
    missions = b.load_list(b.LIST.read_text(encoding="utf-8"))
    assert missions
    for mission in missions:
        assert mission.map.endswith(".map")
        assert (b.OURS / mission.id / "mission.yaml").is_file(), mission.id


def test_the_menu_has_every_mission_in_the_lists_order() -> None:
    missions = b.load_list(b.LIST.read_text(encoding="utf-8"))
    menu = (b.REPO_ROOT / "mods/yr/missions.yaml").read_text(encoding="utf-8").splitlines()
    assert [line.strip("\t:") for line in menu if line.startswith("\t")] == [
        mission.id for mission in missions
    ]


def test_missions_are_made_only_of_real_imports() -> None:
    makefile = (b.REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "\nmissions: check-imports\n" in makefile


def test_a_missions_texts_are_one_line_each() -> None:
    """A map.yaml has no other lines, and the engine makes new ones of these two characters."""
    texts = b.texts_of(MISSION, sources(name_field=" Harvest ", brief_field="Reap.\r\nSow.\nRest.\n"))
    assert texts == Texts("Harvest", "Reap.\\nSow.\\nRest.")


def test_a_map_without_texts_is_refused() -> None:
    with pytest.raises(b.BuildError, match=r"names\.ini has no fieldmd\.map"):
        b.texts_of(MISSION, sources("[OTHER.MAP]\nUIName=Name:Field\n"))
    with pytest.raises(IniError, match="Briefing"):
        b.texts_of(MISSION, sources("[FIELDMD.MAP]\nUIName=Name:Field\n", name_field="Harvest"))
    with pytest.raises(b.BuildError, match="the string table has no Brief:Field"):
        b.texts_of(MISSION, sources(name_field="Harvest"))


FIRST = [10, 20, 100, 80]
TEXTS = Texts("Harvest", "Reap.")


@pytest.mark.parametrize(
    ("rectangles", "whole"),
    [
        pytest.param([], FIRST, id="none"),
        pytest.param([[20, 30, 10, 10]], FIRST, id="inside"),
        pytest.param([[60, 5, 90, 20]], [10, 5, 140, 95], id="over the top and the right"),
        pytest.param([[0, 30, 20, 20], [50, 90, 10, 60]], [0, 20, 110, 130], id="several"),
    ],
)
def test_the_map_holds_every_part_that_the_player_gets_to_see(
    rectangles: list[list[int]], whole: list[int]
) -> None:
    map_ = parse_ini("[Map]\nLocalSize=10,20,100,80\n", "map")
    assert b.seen_parts(map_, dump(*rectangles)) == (FIRST, whole)


def test_other_actions_have_no_say_in_what_is_seen() -> None:
    map_ = parse_ini("[Map]\nLocalSize=10,20,100,80\n", "map")
    assert b.seen_parts(map_, dump([0, 0, 500, 500], action="reveal")) == (FIRST, FIRST)


def test_a_size_may_have_blanks_between_its_numbers() -> None:
    map_ = parse_ini("[Map]\nLocalSize=10, 20 ,100 , 80\n", "map")
    assert b.seen_parts(map_, dump()) == (FIRST, FIRST)


def test_a_map_without_a_size_is_refused() -> None:
    with pytest.raises(b.BuildError, match=r"no \[Map\]"):
        b.seen_parts(parse_ini("[Basic]\nPlayer=Hero\n", "map"), dump())


def test_the_maps_rules_hold_the_briefing_beside_what_it_changes() -> None:
    own = {"World": Node(None, {"Weather": Node(None, {})}), "barn": Node(None, {})}
    tree = b.map_rules(
        own, {"MissionTeams": Node(None, {})}, TEXTS, {}, music=None, has_radar=False, basic={}
    )
    assert list(tree) == ["World", "barn"]
    assert list(tree["World"].nodes) == ["Weather", "MissionTeams", "MissionData"]
    assert tree["World"].nodes["MissionData"].nodes["Briefing"].value == "Reap."
    assert list(own["World"].nodes) == ["Weather"], "what the caller holds stays as it was"


def test_the_maps_rules_say_what_is_seen_and_heard_at_first_and_who_has_radar() -> None:
    own = {"Player": Node(None, {"MissionTechLevels": Node(None, {})})}
    view: Tree = {"HomeWaypoint": Node("7", {})}
    tree = b.map_rules(own, {}, TEXTS, view, music="marchgo", has_radar=True, basic={})
    assert tree["World"].nodes["MissionView"].nodes == view
    assert tree["World"].nodes["MusicPlaylist"].nodes == {"StartingMusic": Node("marchgo", {})}
    assert list(tree["Player"].nodes) == ["MissionTechLevels", "ProvidesRadar"]


def test_the_maps_rules_hold_the_films_where_each_plays() -> None:
    basic = {
        "Brief": "bfilm",
        "Intro": " sfilm ",
        "Lose": "lfilm",
        "Win": "wfilm",
        "PostScore": "pfilm",
        "Action": "a",
    }
    tree = b.map_rules({}, {}, TEXTS, {}, music=None, has_radar=False, basic=basic)
    data = {field: node.value for field, node in tree["World"].nodes["MissionData"].nodes.items()}
    assert data == {
        "Briefing": "Reap.",
        "BriefingVideo": "bfilm.bik",
        "StartVideo": "sfilm.bik",
        "LossVideo": "lfilm.bik",
    }
    films = tree["World"].nodes["MissionFilms"].nodes
    assert {field: node.value for field, node in films.items()} == {
        "Win": "wfilm.bik",
        "PostScore": "pfilm.bik",
    }


def test_a_film_is_named_in_lower_case_as_the_engines_list_spells_films() -> None:
    basic = {"Brief": "BFilm", "Win": "WFILM"}
    tree = b.map_rules({}, {}, TEXTS, {}, music=None, has_radar=False, basic=basic)
    assert tree["World"].nodes["MissionData"].nodes["BriefingVideo"].value == "bfilm.bik"
    assert tree["World"].nodes["MissionFilms"].nodes["Win"].value == "wfilm.bik"


@pytest.mark.parametrize("none", ["<none>", "<None>", "none", "", "  "])
def test_a_key_that_names_no_film_plays_none(none: str) -> None:
    basic = {"Brief": none, "Win": none, "PostScore": none}
    tree = b.map_rules({}, {}, TEXTS, {}, music=None, has_radar=False, basic=basic)
    assert list(tree["World"].nodes["MissionData"].nodes) == ["Briefing"]
    assert "MissionFilms" not in tree["World"].nodes


def test_either_film_after_a_win_plays_without_the_other() -> None:
    tree = b.map_rules({}, {}, TEXTS, {}, music=None, has_radar=False, basic={"PostScore": "pfilm"})
    assert list(tree["World"].nodes["MissionFilms"].nodes) == ["PostScore"]


@pytest.mark.parametrize(
    ("whole", "home", "view", "told"),
    [
        pytest.param(FIRST, None, {}, [], id="nothing"),
        pytest.param([0, 0, 200, 200], None, {"Bounds": "11, 56, 100, 162"}, [], id="a part"),
        pytest.param(FIRST, "7", {"HomeWaypoint": "7"}, [], id="a start"),
        pytest.param(FIRST, "8", {}, ["the view's start: there is no waypoint 8"], id="one the map lacks"),
    ],
)
def test_what_the_player_sees_at_first(
    whole: list[int], home: str | None, view: dict[str, str], told: list[str]
) -> None:
    basic = {} if home is None else {"HomeCell": home}
    tree, lines = b.view_of({"basic": basic, "waypoints": {"7": [3, 4]}}, FIRST, whole)
    assert ({field: node.value for field, node in tree.items()}, lines) == (view, told)


@pytest.mark.parametrize("size", ["a,b,c,d", "1,2,3", "1,2,3,4,5", "-1,2,3,4"])
def test_a_map_whose_first_view_is_no_rectangle_is_refused(size: str) -> None:
    with pytest.raises(b.BuildError, match=f"the map's LocalSize, {size}, isn't"):
        b.seen_parts(parse_ini(f"[Map]\nLocalSize={size}\n", "field.map"), dump())


MAPPING = """
actor_lists = ["VehicleTypes"]
damage_warheads = ["SpreadDamage"]

[[actor]]
ini = "Strength"
trait = "Health"
field = "HP"
conversion = "integer"

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"
"""
NUMBERS = """[General]
RevealTriggerRadius=5
Stray=3
[AI]
TeamDelays=30,40,50
TotalAITeamCap=4,3,2
MaximumAIDefensiveTeams=2,1,0
AITriggerSuccessWeightDelta=6
AITriggerFailureWeightDelta=-7
AITriggerTrackRecordCoefficient=.5
AIMinorSuperReadyPercent=.75
DissolveUnfilledTeamDelay=600
"""
LAND = """[Colors]
TBlue=170,255,255
TRed=0,255,255
[Blueland]
Side=GDI
[Redland]
Side=Nod
[TTANK]
Strength=50
Primary=TGun
[TGun]
ROF=20
Warhead=TShell
[TShell]
Verses=100%
"""
OWN_RULES = """[TTANK]
Strength=70
"""
OWN_WEAPONS = """[TGun]
ROF=30
Warhead=TShell
"""
# The art rules, which give an animation no sound: the extraction refuses an empty file.
ART = "[TBOOM]\nRate=300\n"
THEMES = "[Themes]\n1=TWaltz\n2=Marching\n[TWaltz]\nSound=TWaltz01\nNormal=no\n[Marching]\nSound=MarchGo\n"
LEAF: dict[str, Any] = {"value": "", "nodes": {}}
INDEX = {
    "actors": {"ttank": {"value": "", "nodes": {"Health": LEAF}}},
    "weapons": {"TGun": {"value": "", "nodes": {"ReloadDelay": {"value": "1", "nodes": {}}}}},
}


class Game:
    """The engine's utility over a game with one mission: it hands out files and notes what it imports."""

    def __init__(self, added: str = "") -> None:
        self.imported: list[str] = []
        self.lost = "\0"  # what of its frame the engine drops
        self.files: dict[str, str | bytes] = {
            "fieldmd.map": MAP.replace("[Map]\n", "[Map]\nLocalSize=2,4,30,40\n") + OWN_RULES + added,
            "missionmd.ini": NAMES,
            "soundmd.ini": "[THorn]\nSounds=horn\n",
            "evamd.ini": "[DialogList]\n",
            "thememd.ini": THEMES,
            "artmd.ini": ART,
        }

    def __call__(
        self, command: Sequence[str], *, cwd: pathlib.Path | None = None, **_: object
    ) -> subprocess.CompletedProcess[str]:
        said = ""
        name, *arguments = command[command.index("yr") + 1 :]
        if name == "--extract":
            assert cwd is not None
            for file in arguments:
                (cwd / file).write_text(str(self.files[file]), encoding="utf-8")
        elif name == "--rules-json":
            said = json.dumps(INDEX)
        else:
            assert name == "--import-mission"
            _map, frame, folder = arguments
            assert (pathlib.Path(folder) / "triggers.yaml").is_file(), "the engine checks the map's rules"
            # The engine keeps no comments.
            made = (
                pathlib.Path(frame).read_text(encoding="utf-8").removeprefix(b.HEADER).replace(self.lost, "")
            )
            made += "\nActors:\n\tStructure0: tbarn\n\t\tOwner: Neutral\n"
            (pathlib.Path(folder) / "map.yaml").write_text(made, encoding="utf-8")
            self.imported.append(folder)
            said = "left out 2 TBARN\n"
        return subprocess.CompletedProcess(command, 0, said, "")


@pytest.fixture
def repo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A checkout with a list of one mission, our part of it, and what the import of the rules extracted."""
    files = {
        "tools/import/ini_mapping.toml": MAPPING,
        "tools/import/missions.toml": listed(("harvest", "Allied")).replace("harvest.map", "fieldmd.map"),
        "mods/yr/missions/harvest/mission.yaml": "World:\n",
        "generated/extract/rulesmd.ini": RULES + LAND + NUMBERS,
        "generated/extract/artmd.ini": "",
        "generated/extract/aimd.ini": "",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    labels = {"Name:Field": "Harvest", "Name:Meadow": "Meadow", "Brief:Field": "Reap."}
    table = _table([(label, [(text, None)]) for label, text in labels.items()])
    (tmp_path / "generated/extract/ra2md.csf").write_bytes(table)
    monkeypatch.setattr(b, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(b, "LIST", tmp_path / "tools/import/missions.toml")
    monkeypatch.setattr(b, "OURS", tmp_path / "mods/yr/missions")
    monkeypatch.setattr(b, "CAMPAIGN", tmp_path / "mods/yr/maps/campaign")
    monkeypatch.setattr(b, "GENERATED", tmp_path / "generated")
    return tmp_path


def test_a_mission_is_made_whole_and_put_in_place(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    game = Game()
    assert b.main([], run=game) == 0, capsys.readouterr().err
    place = repo / "mods/yr/maps/campaign/harvest"
    assert sorted(path.name for path in place.iterdir()) == [
        "map.yaml",
        "mission.yaml",
        "rules.yaml",
        "triggers.yaml",
    ]
    assert (place / "map.yaml").read_text(encoding="utf-8").startswith(b.HEADER)
    rules = (place / "rules.yaml").read_text(encoding="utf-8")
    assert rules.startswith(b.HEADER)
    assert "\t\tHP: 70\n" in rules
    assert "\t\tBriefing: Reap.\n" in rules
    frame = (repo / "generated/missions/harvest/frame.yaml").read_text(encoding="utf-8")
    assert "Title: Harvest\n" in frame
    said = capsys.readouterr().out
    assert "harvest: left out 2 TBARN\n" in said, "what the engine leaves out"
    assert "harvest: trigger 01000003" in said, "what the triggers leave out"


def with_the_first_game(repo: pathlib.Path) -> Game:
    """The game, with a second mission, which is of the first game: its own files say less than the
    expansion's."""
    game = Game()
    field = (
        str(game.files["fieldmd.map"]).replace(OWN_RULES, "").replace("[Basic]\n", "[Basic]\nTheme=TPolka\n")
    )
    game.files |= {
        "field.map": field,
        "mission.ini": NAMES.replace("FIELDMD", "FIELD").replace("Name:Field", "Name:Meadow"),
        "sound.ini": "[THorn]\nSounds=oldhorn\n",
        "eva.ini": "[DialogList]\n",
        "theme.ini": "[Themes]\n1=TPolka\n[TPolka]\nSound=TPolka01\n",
        "art.ini": ART,
    }
    listing = listed(("harvest", "Allied"), ("meadow", "Allied"))
    listing = listing.replace("harvest.map", "fieldmd.map").replace("meadow.map", "field.map")
    first = (LAND + NUMBERS).replace("Strength=50", "Strength=44").replace("Stray=3", "Stray=8")
    for path, text in {
        "tools/import/missions.toml": listing,
        "mods/yr/missions/meadow/mission.yaml": "World:\n",
        "generated/extract/rules.ini": RULES + first.replace("ROF=20\n", ""),
        "generated/extract/art.ini": "",
        "generated/extract/ai.ini": "",
    }.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text, encoding="utf-8")
    return game


def test_a_mission_of_the_first_games_is_made_of_that_games_files(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The expansion's say everything otherwise, but for what the first game's say nothing of."""
    assert b.main([], run=with_the_first_game(repo)) == 0, capsys.readouterr().err
    told = ("Files:", "HP:", "StartingMusic:", "StrayDistance:", "Title:")
    made = {}
    for mission in ("harvest", "meadow"):
        place = repo / "mods/yr/maps/campaign" / mission
        files = [
            place / "rules.yaml",
            place / "triggers.yaml",
            repo / f"generated/missions/{mission}/frame.yaml",
        ]
        lines = [line.strip() for file in files for line in file.read_text(encoding="utf-8").splitlines()]
        made[mission] = sorted(line for line in lines if line.startswith(told))
    assert made == {
        "harvest": ["Files: horn.wav", "HP: 70", "StrayDistance: 3c0", "Title: Harvest"],
        "meadow": [
            "Files: oldhorn.wav",
            "HP: 44",
            "StartingMusic: tpolka01",
            "StrayDistance: 8c0",
            "Title: Meadow",
        ],
    }


def test_only_the_missions_that_are_named_are_made(repo: pathlib.Path) -> None:
    listing = repo / "tools/import/missions.toml"
    listing.write_text(
        listing.read_text(encoding="utf-8")
        + '[[mission]]\nid = "sowing"\nmap = "other.map"\nside = "Yuri"\n',
        encoding="utf-8",
    )
    game = Game()
    assert b.main(["harvest"], run=game) == 0
    assert game.imported == [str(repo / "generated/missions/harvest/map")]


def test_a_mission_goes_by_the_rules_as_its_map_changes_them(repo: pathlib.Path) -> None:
    assert b.main([], run=Game("[General]\nStray=9\n[Colors]\nTBlue=0,255,255\n")) == 0
    rules = (repo / "mods/yr/maps/campaign/harvest/rules.yaml").read_text(encoding="utf-8")
    assert "\t\tStrayDistance: 9c0\n" in rules
    frame = (repo / "generated/missions/harvest/frame.yaml").read_text(encoding="utf-8")
    assert "Color: FF0000\n" in frame
    assert "Color: 0000FF\n" not in frame


def test_a_mission_plays_the_films_its_map_names(repo: pathlib.Path) -> None:
    game = Game()
    game.files["fieldmd.map"] = str(game.files["fieldmd.map"]).replace(
        "[Basic]\n", "[Basic]\nBrief=bfilm\nWin=wfilm\nPostScore=<none>\n"
    )
    assert b.main([], run=game) == 0
    rules = (repo / "mods/yr/maps/campaign/harvest/rules.yaml").read_text(encoding="utf-8")
    assert "\t\tBriefingVideo: bfilm.bik\n" in rules
    assert "\tMissionFilms:\n\t\tWin: wfilm.bik\n" in rules
    assert "PostScore" not in rules


@pytest.mark.parametrize(
    ("line", "has_radar"), [("", False), ("FreeRadar=no\n", False), ("FreeRadar=yes\n", True)]
)
def test_a_mission_may_give_its_player_the_radar(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], line: str, has_radar: bool
) -> None:
    game = Game()
    game.files["fieldmd.map"] = str(game.files["fieldmd.map"]).replace(
        "[Basic]\n", f"[Basic]\n{line}HomeCell=99\n"
    )
    assert b.main([], run=game) == 0
    rules = (repo / "mods/yr/maps/campaign/harvest/rules.yaml").read_text(encoding="utf-8")
    assert ("\tProvidesRadar:\n" in rules) == has_radar
    assert "harvest: the view's start: there is no waypoint 99\n" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("line", "music", "told"),
    [
        pytest.param("Theme=marching\n", ["\t\tStartingMusic: marchgo"], [], id="a track"),
        pytest.param("Theme=TWaltz\n", ["\t\tStartingMusic: twaltz01"], [], id="a hidden one"),
        pytest.param(
            "Theme=Polka\n",
            [],
            ["harvest: the music at the start: thememd.ini has no theme Polka"],
            id="one that the list doesn't have",
        ),
        pytest.param("Theme=No theme\n", [], [], id="the maps' word for none"),
        pytest.param("", [], [], id="no word"),
    ],
)
def test_a_mission_may_begin_with_a_track(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], line: str, music: list[str], told: list[str]
) -> None:
    game = Game()
    game.files["fieldmd.map"] = str(game.files["fieldmd.map"]).replace("[Basic]\n", f"[Basic]\n{line}")
    assert b.main([], run=game) == 0
    rules = (repo / "mods/yr/maps/campaign/harvest/rules.yaml").read_text(encoding="utf-8").splitlines()
    assert [line for line in rules if "Music" in line and "MusicPlaylist" not in line] == music
    assert [line for line in capsys.readouterr().out.splitlines() if "music" in line] == told


def test_a_trigger_plays_a_track_of_the_games_list(repo: pathlib.Path) -> None:
    assert b.main([], run=Game()) == 0
    triggers = (repo / "mods/yr/maps/campaign/harvest/triggers.yaml").read_text(encoding="utf-8")
    assert "\t\t\t\t\t\t\t\tMusic: twaltz01\n" in triggers


def test_the_player_sees_a_part_at_first_and_the_map_holds_the_whole(
    repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(b, "seen_parts", lambda *_: ([2, 4, 30, 40], [0, 0, 50, 60]))
    assert b.main([], run=Game()) == 0
    rules = (repo / "mods/yr/maps/campaign/harvest/rules.yaml").read_text(encoding="utf-8")
    assert f"\tMissionView:\n\t\tBounds: {mission_data.map_bounds(2, 4, 30, 40)}\n" in rules
    frame = (repo / "generated/missions/harvest/frame.yaml").read_text(encoding="utf-8")
    assert f"Bounds: {mission_data.map_bounds(0, 0, 50, 60)}\n" in frame


@pytest.mark.usefixtures("repo")
def test_the_announcer_is_of_the_missions_side(monkeypatch: pytest.MonkeyPatch) -> None:
    sides = []

    def lists(sounds: IniFile, speeches: IniFile, themes: IniFile, side: str, art: IniFile) -> SoundLists:
        sides.append(side)
        return SoundLists(sounds, speeches, themes, side, art)

    monkeypatch.setattr(b, "SoundLists", lists)
    assert b.main([], run=Game()) == 0
    assert sides == ["Allied"]


def test_a_mission_s_animations_sound_as_the_art_of_its_game_says(
    repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    starts: list[list[str]] = []

    def lists(sounds: IniFile, speeches: IniFile, themes: IniFile, side: str, art: IniFile) -> SoundLists:
        starts.append(animation_sounds(art, "TBOOM"))
        return SoundLists(sounds, speeches, themes, side, art)

    game = with_the_first_game(repo)
    game.files |= {"artmd.ini": "[TBOOM]\nStartSound=TNew\n", "art.ini": "[TBOOM]\nStartSound=TOld\n"}
    monkeypatch.setattr(b, "SoundLists", lists)
    assert b.main([], run=game) == 0
    assert starts == [["TNew"], ["TOld"]]


def test_a_house_plans_no_building_that_neither_the_game_nor_the_map_describes(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The game lists the power plant that a house of the map plans, and says nothing more of it."""
    plan = repo / "mods/yr/maps/campaign/harvest/triggers.yaml"
    assert b.main([], run=Game()) == 0
    told = capsys.readouterr().out
    assert "harvest: house Red Base, planned building 0: no rules describe TPOWER\n" in told
    assert "\t0: tpower\n" not in plan.read_text(encoding="utf-8")
    assert b.main([], run=Game("[TPOWER]\nPower=10\n")) == 0
    assert "planned building" not in capsys.readouterr().out
    assert "\t0: tpower\n" in plan.read_text(encoding="utf-8")


@pytest.mark.usefixtures("repo")
def test_the_book_of_rules_holds_our_own_keys_and_the_strings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(INDEX, "own", {"ttank": [["Health", "^Tank"]]})
    book = b.read_sources([MISSION], "dotnet", Game())[EXPANSION].book
    assert book.own == {"ttank": (("Health", "^Tank"),)}
    assert book.string_keys == {fluent_key(name) for name in ("Name:Field", "Name:Meadow", "Brief:Field")}


def test_a_map_that_lost_a_part_of_its_frame_is_refused(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    game = Game()
    game.lost = "FluentMessages: yr|fluent/campaign.ftl\n"
    assert b.main([], run=game) == 1
    assert "error: harvest: the map lacks FluentMessages" in capsys.readouterr().err
    assert not (repo / "mods/yr/maps/campaign").exists()


@pytest.mark.usefixtures("repo")
def test_what_the_map_changes_and_nothing_of_ours_reads_is_told(capsys: pytest.CaptureFixture[str]) -> None:
    assert b.main([], run=Game("[TTANK]\nSmell=bad\n")) == 0
    assert "harvest: rules: [TTANK]: nothing of ours reads Smell\n" in capsys.readouterr().out


def test_the_last_mission_comes_back_if_the_new_one_cant_take_its_place(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, target = tmp_path / "map", tmp_path / "place"
    for path, text in ((folder, "new"), (target, "old")):
        path.mkdir()
        (path / "map.yaml").write_text(text, encoding="utf-8")
    rename = pathlib.Path.rename

    def refuse(self: pathlib.Path, to: pathlib.Path) -> pathlib.Path:
        if self.name == "fresh":
            raise OSError("Directory not empty")
        return rename(self, to)

    monkeypatch.setattr(pathlib.Path, "rename", refuse)
    with pytest.raises(OSError, match="not empty"):
        b.put_in_place(folder, target)
    assert (target / "map.yaml").read_text(encoding="utf-8") == "old"


def test_a_map_that_changes_a_weapon_has_a_file_of_them(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert b.main([], run=Game(OWN_WEAPONS)) == 0, capsys.readouterr().err
    weapons = (repo / "mods/yr/maps/campaign/harvest/weapons.yaml").read_text(encoding="utf-8")
    assert "TGun:\n\tReloadDelay: 30\n" in weapons
    frame = (repo / "generated/missions/harvest/frame.yaml").read_text(encoding="utf-8")
    assert "Weapons: weapons.yaml\n" in frame


def test_a_mission_takes_the_place_of_the_last_one_whole(repo: pathlib.Path) -> None:
    """Neither what was in place nor what an earlier run left behind stays."""
    stale = [repo / "mods/yr/maps/campaign/harvest", repo / "generated/missions/harvest/map"]
    stale += [repo / "generated/missions/harvest" / name for name in ("fresh", "last")]
    for folder in stale:
        folder.mkdir(parents=True)
        (folder / "old.yaml").write_text("old\n", encoding="utf-8")
    assert b.main([], run=Game()) == 0
    assert (stale[0] / "map.yaml").is_file()
    assert not list(repo.rglob("old.yaml"))
    assert sorted(path.name for path in (repo / "generated/missions/harvest").iterdir()) == [
        "frame.yaml",
        "map",
    ]


def test_the_last_mission_stays_while_the_new_one_is_copied(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(*_: object) -> None:
        raise OSError("No space left on device")

    target = tmp_path / "place"
    target.mkdir()
    (target / "old.yaml").write_text("old\n", encoding="utf-8")
    monkeypatch.setattr(shutil, "copytree", full)
    with pytest.raises(OSError, match="No space left"):
        b.put_in_place(tmp_path / "map", target)
    assert (target / "old.yaml").is_file()


def test_a_mission_may_be_made_without_what_nothing_of_ours_plays(
    repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(mission_data, "MISSIONS", repo / "nothing")
    assert b.main(["--allow-missing"], run=Game()) == 0, capsys.readouterr().err
    triggers = (repo / "mods/yr/maps/campaign/harvest/triggers.yaml").read_text(encoding="utf-8")
    assert "NotPlayed" in triggers


def test_only_a_mission_made_without_what_is_missing_drops_the_tags_of_what_it_lacks(
    repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without the switch they stay for the lint to report: a finished mission lacks none."""
    carried = "\t\t\t\tActors: Unit99, Structure0\n"
    convert = mission_data.convert

    def convert_with_carriers(*given: Any) -> mission_data.MissionRules:
        rules = convert(*given)
        tags = rules.tree["World"].nodes["MissionTriggers"].nodes["Tags"].nodes
        next(iter(tags.values())).nodes["Actors"] = Node("Unit99, Structure0", {})
        return rules

    monkeypatch.setattr(mission_data, "convert", convert_with_carriers)
    triggers = repo / "mods/yr/maps/campaign/harvest/triggers.yaml"
    assert b.main([], run=Game()) == 0
    assert carried in triggers.read_text(encoding="utf-8")
    assert "the map lacks" not in capsys.readouterr().out

    assert b.main(["--allow-missing"], run=Game()) == 0
    assert carried.replace("Unit99, ", "") in triggers.read_text(encoding="utf-8")
    assert ": the map lacks its Unit99\n" in capsys.readouterr().out


def test_a_list_with_a_mistake_makes_nothing(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "tools/import/missions.toml").write_text("mission = \n", encoding="utf-8")
    assert b.main([], run=Game()) == 1
    assert "error: the list of missions can't be read" in capsys.readouterr().err


def test_a_dry_run_puts_nothing_in_place(repo: pathlib.Path) -> None:
    game = Game()
    assert b.main(["harvest", "--dry-run"], run=game) == 0
    assert game.imported == [str(repo / "generated/missions/harvest/map")]
    assert not (repo / "mods/yr/maps").exists()


def test_a_mission_that_cant_be_made_leaves_the_last_good_one(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    place = repo / "mods/yr/maps/campaign/harvest"
    place.mkdir(parents=True)
    (repo / "mods/yr/missions/harvest/mission.yaml").unlink()
    assert b.main([], run=Game()) == 1
    assert place.is_dir()
    assert "error: harvest: mods/yr/missions/harvest has no mission.yaml" in capsys.readouterr().err


@pytest.mark.usefixtures("repo")
def test_a_mission_that_the_list_lacks_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as caught:
        b.main(["sowing"], run=Game())
    assert caught.value.code == 2
