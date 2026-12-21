"""Tests for the rows of tools/import/rules_from_ini.py that make soldiers' garrisons (M5c): which buildings
they occupy, how many of them, where they fire from and what they gain by it, through the committed table on
small rules of ours."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ini
import rules_from_ini as r
from test_rules_from_ini import _node, _plain

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = """\
[BuildingTypes]
1=THOUSE
2=TBUNKER
3=TSHED
4=TBARE
5=TODD
6=TGAP

[InfantryTypes]
1=TSOLDIER

[CombatDamage]
OccupyDamageMultiplier=1.5
OccupyROFMultiplier=2
OccupyWeaponRange=3

[TSOLDIER]
Occupier=yes

[THOUSE]
Image=THOUSEART
CanBeOccupied=yes
MaxNumberOccupants=2
ClickRepairable=no

[TBUNKER]
CanBeOccupied=yes
MaxNumberOccupants=4
ClickRepairable=yes

[TSHED]
CanBeOccupied=no
MaxNumberOccupants=3

[TBARE]
CanBeOccupied=yes

[TODD]
CanBeOccupied=yes
MaxNumberOccupants=2

[TGAP]
CanBeOccupied=yes
MaxNumberOccupants=3
"""

ART = """\
[THOUSEART]
Foundation=2x2
MuzzleFlash0=0,0
MuzzleFlash1=30,45
MuzzleFlash2=1,1

[TBUNKER]
Foundation=2x2
MuzzleFlash0=0,30

[TODD]
Foundation=2x2
MuzzleFlash0=left

[TGAP]
Foundation=2x2
MuzzleFlash1=0,30
"""

ACTORS = {
    "thouse": _node(RepairableBuilding=_node(), WithBuildingRepairDecoration=_node()),
    "tbunker": _node(
        **{"Inherits@garrison": _node("^Garrisonable")},
        Cargo=_node(MaxWeight=_node("9")),
        RepairableBuilding=_node(),
    ),
    "tshed": _node(),
    "tbare": _node(),
    "todd": _node(),
    "tgap": _node(),
    "tsoldier": _node(
        **{
            "FirepowerMultiplier@garrisoned": _node(Modifier=_node("100")),
            "ReloadDelayMultiplier@garrisoned": _node(Modifier=_node("100")),
        },
        Garrisoner=_node(Reach=_node("4c0")),
    ),
}


def _import(rules: str = RULES, art: str = ART) -> tuple[dict[str, Any], r.ImportSummary]:
    index = json.dumps({"actors": ACTORS, "weapons": {}})
    actors, weapons = r.index_from_json(index)
    tree, _, summary = r.import_with_art(
        ini.parse_ini(rules, "rulesmd.ini"),
        ini.parse_ini(art, "artmd.ini"),
        r.load_mapping(COMMITTED),
        actors=actors,
        weapons=weapons,
        string_keys=frozenset(),
        own=r.own_keys_from_json(index),
        drawn_from_art={},
    )
    return _plain(tree), summary


TREE, SUMMARY = _import()


def test_a_building_takes_the_template_then_its_room_and_ports() -> None:
    """Only the ports of the places it has count, in order. The template comes first, since a building's own
    fields come after what it inherits."""
    house = TREE["thouse"]
    assert house["Inherits@garrison"] == "^Garrisonable"
    assert house["Cargo"] == {"MaxWeight": "2"}
    assert house["AttackFromGarrison"] == {"PortOffsets": "-1448,0,2896, -724,724,0"}
    keys = list(house)
    assert keys.index("Inherits@garrison") < keys.index("Cargo") < keys.index("AttackFromGarrison")


def test_a_building_with_fewer_ports_than_places_takes_those() -> None:
    assert TREE["tbunker"]["Cargo"] == {"MaxWeight": "4"}
    assert TREE["tbunker"]["AttackFromGarrison"] == {"PortOffsets": "-1448,0,1448"}


def test_a_building_that_can_not_be_occupied_is_left_alone() -> None:
    assert not {"Inherits@garrison", "Cargo", "AttackFromGarrison"} & set(TREE.get("tshed", {}))
    assert ("tshed", "maxnumberoccupants") not in SUMMARY.used


def test_a_building_that_says_no_number_takes_no_one_in() -> None:
    """As the original reads a missing number."""
    assert TREE["tbare"]["Cargo"] == {"MaxWeight": "0"}
    assert "AttackFromGarrison" not in TREE["tbare"]


def test_a_port_that_is_no_position_is_reported() -> None:
    assert "AttackFromGarrison" not in TREE["todd"]
    reported = (
        "[TODD] MuzzleFlash0: expected a position such as -12,30, got 'left', so TODD's garrison fires from"
        " our own places"
    )
    assert reported in SUMMARY.kept


def test_ports_stop_at_the_first_gap() -> None:
    assert TREE["tgap"]["Cargo"] == {"MaxWeight": "3"}
    assert "AttackFromGarrison" not in TREE["tgap"]


def test_a_building_without_art_still_takes_soldiers_in() -> None:
    tree, summary = _import(art="[OTHER]\nFoundation=1x1\n")
    assert tree["thouse"]["Cargo"] == {"MaxWeight": "2"}
    assert "AttackFromGarrison" not in tree["thouse"]
    assert "[THOUSE]: no size or art to place its ports by, so ours stay" in summary.kept


def test_a_building_with_less_than_no_room_keeps_ours() -> None:
    tree, summary = _import(rules=RULES.replace("MaxNumberOccupants=2", "MaxNumberOccupants=-1", 1))
    assert "Cargo" not in tree["thouse"]
    assert "[THOUSE] MaxNumberOccupants=-1: no room, so ours stays" in summary.kept


def test_the_summary_counts_the_garrisons() -> None:
    assert SUMMARY.garrisons == 5


def test_every_soldier_takes_the_bonuses_and_the_reach() -> None:
    assert TREE["tsoldier"] == {
        "FirepowerMultiplier@garrisoned": {"Modifier": "150"},
        "ReloadDelayMultiplier@garrisoned": {"Modifier": "50"},
        "Garrisoner": {"Reach": "3c0"},
    }


def test_a_building_its_holder_may_not_repair_loses_the_repairs() -> None:
    assert "-RepairableBuilding" in TREE["thouse"]
    assert "-WithBuildingRepairDecoration" in TREE["thouse"]
    assert "-RepairableBuilding" not in TREE["tbunker"]


@pytest.mark.parametrize("key", ["ini", "list", "capacity", "cargo", "ports", "attack"])
def test_a_garrison_row_needs_every_key(key: str) -> None:
    row = {key: f'{key} = "X"' for key in ("ini", "capacity", "cargo", "ports", "attack")}
    row["list"] = 'list = "BuildingTypes"'
    del row[key]
    table = 'actor_lists = ["BuildingTypes"]\ndamage_warheads = ["TDamage"]\n[[garrison]]\n' + "\n".join(
        row.values()
    )
    with pytest.raises(r.RulesImportError, match=f"garrison row 1: missing {key}"):
        r.load_mapping(table)


def test_a_garrison_row_names_a_known_list() -> None:
    table = (
        'actor_lists = ["BuildingTypes"]\ndamage_warheads = ["TDamage"]\n[[garrison]]\n'
        'ini = "A"\nlist = "Houses"\ncapacity = "B"\ncargo = "C"\nports = "D"\nattack = "E"\n'
    )
    with pytest.raises(r.RulesImportError, match="garrison row 1"):
        r.load_mapping(table)
