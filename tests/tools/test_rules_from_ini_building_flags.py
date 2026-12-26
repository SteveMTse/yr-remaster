"""Tests for the rows of tools/import/ini_mapping.toml that read what kind of building one is: who can take
it, what harms it, who comes out of it and who sees it (docs/design/importers.md, D-214), on small rules and
indexes of ours."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ini
import mission_rules as m
import rules_from_ini as r
from miniyaml import Node
from test_rules_from_ini import MAPPING, _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

SIDES = {"SideCrew@allies": "e1", "SideCrew@soviets": "e2", "SideCrew@yuri": "init", "SideCrew@china": "cne2"}
ENGINEERS = {
    "SideCrew@allies": "engineer",
    "SideCrew@soviets": "sengineer",
    "SideCrew@yuri": "yengineer",
    "SideCrew@china": "cnsengineer",
}

GENERAL = "[General]\nAlliedCrew=TDIVER\nEngineer=YENGINEER\n"
RULES = f"""{GENERAL}
[Countries]
0=TLAND

[TLAND]
Side=GDI

[InfantryTypes]
0=TDIVER

[TDIVER]

[BuildingTypes]
0=TYARD
1=THUT

[TYARD]
Capturable=yes
Immune=yes
Crewed=yes
RevealToAll=yes
Sight=9

[THUT]
Sight=2
"""


def _building(**traits: Any) -> dict[str, Any]:
    """One of our buildings with everything that the flags may take away."""
    ours: dict[str, Any] = {
        "BuildingCrew": _node(),
        "Capturable": _node(),
        "CaptureNotification": _node(),
        "RevealsShroud@all": _node(Range=_node("4c0")),
    }
    return _node(**{**ours, **traits})


def _player() -> dict[str, Any]:
    """Our player actor, with each side's crew as player.yaml gives it."""
    return _node(
        **{
            side: _node(
                Side=_node(side.partition("@")[2]),
                Crew=_node(crew),
                Engineer=_node(ENGINEERS[side]),
                Technician=_node("ctech"),
            )
            for side, crew in SIDES.items()
        }
    )


SOLDIERS = ("e1", "e2", "init", "engineer", "sengineer", "yengineer", "ctech", "tdiver")


def _index(**actors: Any) -> str:
    soldiers = {name: _node(Health=_node()) for name in SOLDIERS}
    return json.dumps({"actors": {**soldiers, "Player": _player(), **actors}, "weapons": {}})


def _tree_of(node: Node) -> dict[str, Any]:
    """The nodes under one, as the index writes them."""
    return {key: _index_node(child) for key, child in node.nodes.items()}


def _index_node(node: Node) -> dict[str, Any]:
    return _node(node.value, **_tree_of(node))


def _imported(
    rules: str, building: dict[str, Any] | None = None, **soldiers: Any
) -> tuple[dict[str, Any], r.ImportSummary]:
    """What the committed rows write for TYARD and THUT, which are alike of ours."""
    ours = _building() if building is None else building
    tree, _, summary = _import_with(COMMITTED, rules, _index(tyard=ours, thut=ours, **soldiers))
    return tree, summary


# --- the committed rows ---------------------------------------------------------


@pytest.mark.parametrize("flag", ["Capturable", "Crewed", "RevealToAll", "Overpowerable"])
def test_the_committed_flags_give_nothing_to_a_building_that_leaves_them_out(flag: str) -> None:
    (row,) = [row for row in MAPPING.removal_rows if row.ini == flag]
    assert (row.lists, row.removes_if, row.default) == ((), False, False)


def test_the_committed_crews_stand_for_every_side_of_ours() -> None:
    assert {row.ini: row.actors for row in MAPPING.crew_rows} == {
        "AlliedCrew": ("e1",),
        "SovietCrew": ("e2", "cne2"),
        "ThirdCrew": ("init",),
        "Engineer": ("engineer", "sengineer", "yengineer", "cnsengineer"),
        "Technician": ("ctech",),
    }


# --- what a flag gives and takes ------------------------------------------------


def test_only_an_overpowerable_building_takes_a_troopers_charge() -> None:
    """TYARD says it is overpowerable and keeps its charge; THUT leaves the flag out and loses it (D-154)."""
    charge = {"ExternalCondition@CHARGED": _node(Condition=_node("charged"))}
    tree = _imported(RULES.replace("Sight=9\n", "Sight=9\nOverpowerable=yes\n"), _building(**charge))[0]
    assert "-ExternalCondition@CHARGED" not in tree.get("tyard", {})
    assert tree["thut"]["-ExternalCondition@CHARGED"] is None


def test_a_building_cleared_of_overpowering_loses_its_charge() -> None:
    charge = {"ExternalCondition@CHARGED": _node(Condition=_node("charged"))}
    tree = _imported(RULES.replace("Sight=9\n", "Sight=9\nOverpowerable=no\n"), _building(**charge))[0]
    assert tree["tyard"]["-ExternalCondition@CHARGED"] is None


def test_a_building_keeps_what_its_flags_give_it() -> None:
    """The templates are written where a flag asks for them, and what it reveals reaches as far as it sees."""
    yard = _imported(RULES)[0]["tyard"]
    assert yard["Inherits@capturable"] == "^CapturableBuilding"
    assert yard["Inherits@immune"] == "^ImmuneBuilding"
    assert yard["RevealsShroud@all"] == {"Range": "9c0"}
    assert not [key for key in yard if key.startswith("-")]


@pytest.mark.parametrize("value", ["no", "maybe", None])
def test_a_building_loses_what_its_flags_dont_give_it(value: str | None) -> None:
    """The original takes a flag left out, or one that it can't read, for a no."""
    flags = (
        "" if value is None else f"Capturable={value}\nImmune={value}\nCrewed={value}\nRevealToAll={value}\n"
    )
    hut = _imported(RULES.replace("[THUT]\n", f"[THUT]\n{flags}"))[0]["thut"]
    assert hut == dict.fromkeys(
        ["-Capturable", "-CaptureNotification", "-BuildingCrew", "-RevealsShroud@all"]
    )


def test_nothing_is_taken_from_a_building_that_has_none_of_it() -> None:
    assert "thut" not in _imported(RULES, _node(Health=_node()))[0]


# --- who comes out (D-155) ---------------------------------------------------------


def test_the_crew_that_the_game_names_stands_in_for_ours() -> None:
    """The first side's soldier is another here; the engineer named is one of ours, so each side keeps its
    own. A key that is missing changes nothing."""
    player = _imported(RULES)[0]["Player"]
    assert player == {"SideCrew@allies": {"Crew": "tdiver"}}


def test_only_the_side_crews_on_the_player_take_the_crew_that_the_game_names() -> None:
    """Another trait of the player's with a field of the same name keeps its own."""
    player = _player()
    player["nodes"]["PassengerCrew"] = _node(Crew=_node("e1"))
    tree = _imported(RULES, Player=player)[0]
    assert tree["Player"] == {"SideCrew@allies": {"Crew": "tdiver"}}


def test_one_type_may_crew_every_side_and_stand_for_every_engineer() -> None:
    crews = "AlliedCrew=TDIVER\nSovietCrew=TDIVER\nThirdCrew=TDIVER\nEngineer=TDIVER\nTechnician=TDIVER\n"
    player = _imported(RULES.replace(GENERAL, f"[General]\n{crews}"))[0]["Player"]
    assert player == {
        side: {"Crew": "tdiver", "Engineer": "tdiver", "Technician": "tdiver"} for side in SIDES
    }


def test_the_technician_that_the_game_names_serves_every_side() -> None:
    player = _imported(RULES.replace(GENERAL, "[General]\nTechnician=TDIVER\n"))[0]["Player"]
    assert player == {side: {"Technician": "tdiver"} for side in SIDES}


def test_a_crew_that_we_dont_have_leaves_ours_and_is_told() -> None:
    tree, summary = _imported(RULES.replace("AlliedCrew=TDIVER", "AlliedCrew=TROBOT"))
    assert "Player" not in tree
    assert "[General] AlliedCrew: TROBOT is no actor of ours, so our crews stay" in summary.kept


def test_rules_without_a_general_section_leave_our_crews() -> None:
    assert "Player" not in _imported(RULES.replace(GENERAL, ""))[0]


def test_a_crew_of_ours_leaves_the_player_as_it_is() -> None:
    assert "Player" not in _imported(RULES.replace(GENERAL, "[General]\nAlliedCrew=E1\nThirdCrew=INIT\n"))[0]


@pytest.mark.parametrize(
    ("key", "sides"),
    [
        ("AlliedSurvivorDivisor", ["SideCrew@allies"]),
        ("SovietSurvivorDivisor", ["SideCrew@soviets", "SideCrew@china"]),
        ("ThirdSurvivorDivisor", ["SideCrew@yuri"]),
    ],
)
def test_each_side_counts_its_crew_by_its_own_divisor(key: str, sides: list[str]) -> None:
    """China's crew, the Soviet side's twin, is counted by the Soviet divisor (docs/design/china-side.md)."""
    player = _imported(RULES.replace(GENERAL, f"[General]\n{key}=321\n"))[0]["Player"]
    assert player == {side: {"SurvivorDivisor": "321"} for side in sides}


def test_a_building_counts_its_crew_from_the_refund_that_selling_it_pays() -> None:
    """THUT has no crew, so it has no count to make either."""
    tree = _imported(RULES.replace(GENERAL, "[General]\nRefundPercent=40%\n"))[0]
    assert tree["tyard"]["BuildingCrew"] == {"RefundPercent": "40"}
    assert "-BuildingCrew" in tree["thut"]
    assert "BuildingCrew" not in tree["thut"]


def test_selling_pays_the_share_that_the_crew_is_counted_from() -> None:
    """One key for both, so the cash and the crew can't disagree."""
    tree = _imported(RULES.replace(GENERAL, "[General]\nRefundPercent=40%\n"), _building(Sellable=_node()))[0]
    assert tree["tyard"]["Sellable"] == {"RefundPercent": "40"}
    assert tree["tyard"]["BuildingCrew"] == {"RefundPercent": "40"}


@pytest.mark.parametrize(
    ("factory", "chance"),
    [("BuildingType", "25"), ("buildingtype", "25"), ("UnitType", "0"), ("InfantryType", "0")],
)
def test_a_building_that_builds_buildings_may_let_an_engineer_out(factory: str, chance: str) -> None:
    tree = _imported(RULES.replace("Sight=9\n", f"Sight=9\nFactory={factory}\n"))[0]
    assert tree["tyard"]["BuildingCrew"] == {"EngineerChance": chance}


def test_a_building_without_a_crew_gets_no_engineer_chance_back() -> None:
    """The removal wins: the chance's row must not give back the trait that `Crewed` took."""
    tree = _imported(RULES.replace("Sight=2\n", "Sight=2\nFactory=BuildingType\n"))[0]
    assert "-BuildingCrew" in tree["thut"]
    assert "BuildingCrew" not in tree["thut"]


def test_a_building_that_builds_nothing_keeps_no_engineer() -> None:
    assert "BuildingCrew" not in _imported(RULES)[0]["tyard"]


# --- a mission's map ----------------------------------------------------------------


def _changed_by_a_map(rules: str) -> m.OwnRules:
    """What a map with these rules of its own changes of RULES, by the committed rows."""
    index = _index(tyard=_building(), thut=_building())
    actors, weapons = r.index_from_json(index)
    book = m.RuleBook(
        ini.parse_ini(RULES, "rules.ini"), r.load_mapping(COMMITTED), actors, weapons, {}, frozenset()
    )
    mission = ini.parse_ini(rules, "a.map")
    dump = {
        "own-rules": [section.name for section in mission.sections()],
        "basic": {"Player": "Us"},
        "houses": {"Us": {"country": "TLAND", "tech-level": 3}},
        "triggers": {},
    }
    return m.own_rules(book, mission, dump)


def test_a_map_gives_a_building_what_the_games_rules_dont() -> None:
    """Each trait comes back as our own rules have it, with what the map says of it."""
    flags = "Capturable=yes\nImmune=yes\nCrewed=yes\nRevealToAll=yes\n"
    own = _changed_by_a_map(f"[THUT]\n{flags}Sight=5\n")
    hut = _building()["nodes"]
    assert own.left_out == []
    assert _tree_of(own.actors["thut"]) == {
        **hut,
        "RevealsShroud@all": {"nodes": {"Range": {"value": "5c0"}}},
        "Inherits@capturable": {"value": "^CapturableBuilding"},
        "Inherits@immune": {"value": "^ImmuneBuilding"},
    }


def test_a_map_takes_from_a_building_what_the_games_rules_give_it() -> None:
    own = _changed_by_a_map("[TYARD]\nCapturable=no\nCrewed=no\nRevealToAll=no\n")
    assert own.left_out == []
    assert own.actors["tyard"].nodes.keys() == {
        "-Capturable",
        "-CaptureNotification",
        "-BuildingCrew",
        "-RevealsShroud@all",
    }


def test_a_map_names_another_soldier_for_the_crews() -> None:
    own = _changed_by_a_map("[General]\nThirdCrew=TDIVER\n")
    assert own.left_out == []
    assert _tree_of(own.actors["Player"]) == {"SideCrew@yuri": {"nodes": {"Crew": {"value": "tdiver"}}}}


def test_a_map_counts_a_sides_crew_by_a_divisor_of_its_own() -> None:
    own = _changed_by_a_map("[General]\nSovietSurvivorDivisor=321\n")
    assert own.left_out == []
    divisor = {"SurvivorDivisor": {"value": "321"}}
    assert _tree_of(own.actors["Player"]) == {
        "SideCrew@soviets": {"nodes": divisor},
        "SideCrew@china": {"nodes": divisor},
    }


def test_a_map_that_goes_back_to_our_soldiers_goes_back_to_our_crew() -> None:
    own = _changed_by_a_map("[General]\nAlliedCrew=E1\n")
    assert own.left_out == []
    assert _tree_of(own.actors["Player"]) == _player()["nodes"]


# --- tables that can't be read ----------------------------------------------------


@pytest.mark.parametrize(
    ("table", "message"),
    [
        ('[[crew]]\nini = "A"\n', r"^mapping: crew row 1: missing actors$"),
        ('[[crew]]\nini = "A"\nactors = []\n', r"^mapping: crew row 1: actors must be a non-empty"),
        ('[[crew]]\nini = "A"\nactors = ["b"]\ntrait = "T"\n', r"^mapping: crew row 1: unknown trait$"),
        (
            '[[removal]]\nini = "A"\ntraits = ["T"]\ndefault = "no"\n',
            r"^mapping: removal row 1: default must be true or false",
        ),
        (
            '[[removal]]\nini = "A"\ntraits = ["T"]\n',
            r"^mapping: removal row 1: needs lists or a default",
        ),
    ],
)
def test_a_table_that_cant_be_read_is_refused(table: str, message: str) -> None:
    lists = 'actor_lists = ["BuildingTypes"]\ndamage_warheads = ["SpreadDamage"]\n'
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(lists + table)


@pytest.mark.parametrize(
    ("text", "default", "removes"),
    [
        pytest.param(None, False, True, id="left-out-means-no"),
        pytest.param("maybe", False, True, id="unreadable-means-no"),
        pytest.param("yes", False, False, id="set"),
        pytest.param(None, True, False, id="left-out-means-yes"),
        pytest.param(None, None, False, id="left-out-says-nothing"),
    ],
)
def test_a_flag_left_out_says_what_its_row_does(
    text: str | None, default: bool | None, removes: bool
) -> None:
    row = r.RemovalRow("Flag", ("Ability",), default=default)
    assert row.removes(None if text is None else ini.IniValue(text, 1)) is removes
