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

SALES = ("SpawnActorsOnSell@allies", "SpawnActorsOnSell@soviets", "SpawnActorsOnSell@yuri")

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
    crews: dict[str, Any] = {
        SALES[0]: _node(ActorTypes=_node("e1, e1, engineer")),
        SALES[1]: _node(ActorTypes=_node("e2, e2")),
        SALES[2]: _node(ActorTypes=_node("init")),
        "SpawnSurvivors": _node(Actors=_node("e1, sengineer")),
    }
    others: dict[str, Any] = {
        "Capturable": _node(),
        "CaptureNotification": _node(),
        "RevealsShroud@all": _node(Range=_node("4c0")),
    }
    return _node(**{**crews, **others, **traits})


PRICES = {
    "e1": 130,
    "e2": 70,
    "init": 170,
    "engineer": 330,
    "sengineer": 330,
    "yengineer": 330,
    "tdiver": 260,
}


def _index(**actors: Any) -> str:
    soldiers = {name: _node(Valued=_node(Cost=_node(str(price)))) for name, price in PRICES.items()}
    return json.dumps({"actors": {**soldiers, **actors}, "weapons": {}})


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
        "SovietCrew": ("e2",),
        "ThirdCrew": ("init",),
        "Engineer": ("engineer", "sengineer", "yengineer"),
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
        [
            "-Capturable",
            "-CaptureNotification",
            *(f"-{sale}" for sale in SALES),
            "-SpawnSurvivors",
            "-RevealsShroud@all",
        ]
    )


def test_nothing_is_taken_from_a_building_that_has_none_of_it() -> None:
    assert "thut" not in _imported(RULES, _node(Health=_node()))[0]


# --- who comes out ---------------------------------------------------------------


def test_the_crew_that_the_game_names_comes_out_as_often_as_ours() -> None:
    """The first side's soldier is another here, and the engineer one of those that stand for him. A key that
    is missing changes nothing."""
    yard = _imported(RULES)[0]["tyard"]
    assert yard[SALES[0]]["ActorTypes"] == "tdiver, tdiver, engineer"
    assert yard["SpawnSurvivors"] == {"Actors": "tdiver, sengineer"}
    assert not {SALES[1], SALES[2]} & yard.keys()


def test_one_type_may_crew_every_side_and_stand_for_every_engineer() -> None:
    crews = "AlliedCrew=TDIVER\nSovietCrew=TDIVER\nThirdCrew=TDIVER\nEngineer=TDIVER\n"
    rules = RULES.replace(GENERAL, f"[General]\n{crews}")
    yard = _imported(rules)[0]["tyard"]
    assert [yard[sale]["ActorTypes"] for sale in SALES] == [
        "tdiver, tdiver, tdiver",
        "tdiver, tdiver",
        "tdiver",
    ]
    assert yard["SpawnSurvivors"] == {"Actors": "tdiver, tdiver"}


def _left_by_a_sale(price: int, share: str, soldier: int) -> int:
    """How many of one kind leave a whole building of that price, bought with a percentage of it."""
    return int(share) * price // 100 // soldier


@pytest.mark.parametrize("share", [None, "25"], ids=["the-engines-share", "a-share-of-ours"])
@pytest.mark.parametrize("ours", ["e1", "e2", "init"])
@pytest.mark.parametrize("cost", [65, 260, 1000])
def test_as_many_leave_a_sold_building_whatever_another_soldier_costs(
    share: str | None, ours: str, cost: int
) -> None:
    """Or one more, as the share is a whole percentage and rounded up."""
    crews = "[General]\nAlliedCrew=TDIVER\nSovietCrew=TDIVER\nThirdCrew=TDIVER\n"
    rules = RULES.replace(GENERAL, crews).replace("[TDIVER]\n", f"[TDIVER]\nCost={cost}\n")
    shares = {} if share is None else {"ValuePercent": _node(share)}
    building = _building(**{SALES[0]: _node(ActorTypes=_node(f"{ours}, {ours}"), **shares)})

    sale = _imported(rules, building)[0]["tyard"][SALES[0]]

    assert sale["ActorTypes"] == "tdiver, tdiver"
    more = {
        _left_by_a_sale(price, sale["ValuePercent"], cost)
        - _left_by_a_sale(price, share or "40", PRICES[ours])
        for price in range(100, 4100, 100)
    }
    assert more <= {0, 1}


def test_the_share_goes_by_what_the_whole_crew_costs() -> None:
    sale = _imported(RULES)[0]["tyard"][SALES[0]]
    assert sale == {"ActorTypes": "tdiver, tdiver, engineer", "ValuePercent": "58"}


@pytest.mark.parametrize("ours", [PRICES["tdiver"], None])
def test_the_share_stays_where_the_prices_say_nothing_else(ours: int | None) -> None:
    """Our soldier costs what the other does, or has no price to go by."""
    soldier = _node() if ours is None else _node(Valued=_node(Cost=_node(str(ours))))
    building = _building(**{SALES[0]: _node(ActorTypes=_node("e1"))})
    assert _imported(RULES, building, e1=soldier)[0]["tyard"][SALES[0]] == {"ActorTypes": "tdiver"}


def test_a_crew_that_we_dont_have_leaves_ours_and_is_told() -> None:
    tree, summary = _imported(RULES.replace("AlliedCrew=TDIVER", "AlliedCrew=TROBOT"))
    assert not {*SALES, "SpawnSurvivors"} & tree["tyard"].keys()
    assert "[General] AlliedCrew: TROBOT is no actor of ours, so our crews stay" in summary.kept


def test_a_crew_without_a_price_leaves_ours_and_is_told() -> None:
    """The engine would have as many of them leave a sold building as its place holds."""
    tree, summary = _imported(RULES.replace("AlliedCrew=TDIVER", "AlliedCrew=TROBOT"), trobot=_node())
    assert not {*SALES, "SpawnSurvivors"} & tree["tyard"].keys()
    assert (
        "[General] AlliedCrew: TROBOT has no price, so a sold building would leave one on each of its cells;"
        " our crews stay"
    ) in summary.kept


def test_rules_without_a_general_section_leave_our_crews() -> None:
    rules = RULES.replace(GENERAL, "")
    assert not {*SALES, "SpawnSurvivors"} & _imported(rules)[0]["tyard"].keys()


def test_a_trait_that_names_no_crew_stays_as_it_is() -> None:
    building = _node(**{SALES[0]: _node(Factions=_node("america")), "Health": _node()})
    assert SALES[0] not in _imported(RULES, building)[0]["tyard"]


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
    crew = {"ActorTypes": {"value": "tdiver, tdiver, engineer"}, "ValuePercent": {"value": "58"}}
    assert own.left_out == []
    assert _tree_of(own.actors["thut"]) == {
        **hut,
        SALES[0]: {"nodes": crew},
        "SpawnSurvivors": {"nodes": {"Actors": {"value": "tdiver, sengineer"}}},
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
        *(f"-{sale}" for sale in SALES),
        "-SpawnSurvivors",
        "-RevealsShroud@all",
    }


def test_a_map_names_another_soldier_for_the_crews() -> None:
    own = _changed_by_a_map("[General]\nThirdCrew=TDIVER\n")
    assert own.left_out == []
    crew = {"ActorTypes": {"value": "tdiver"}, "ValuePercent": {"value": "62"}}
    assert _tree_of(own.actors["tyard"]) == {SALES[2]: {"nodes": crew}}


def test_a_map_that_goes_back_to_our_soldiers_goes_back_to_our_share() -> None:
    own = _changed_by_a_map("[General]\nAlliedCrew=E1\n")
    assert own.left_out == []
    assert _tree_of(own.actors["tyard"]) == {
        SALES[0]: {"nodes": {"ActorTypes": {"value": "e1, e1, engineer"}, "-ValuePercent": {}}},
        "SpawnSurvivors": {"nodes": {"Actors": {"value": "e1, sengineer"}}},
    }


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
