"""Tests for the rows of tools/import/rules_from_ini.py that mark the buildings the floating disc's
drain targets, and what it does to them and takes from their owners (M4g), through the committed table on
small rules of ours."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import rules_from_ini as r
from test_rules_from_ini import _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = """\
[BuildingTypes]
1=TREFINERY
2=TPLANT
3=TSHED
4=TBARE
5=TBUNKER
6=TPLAIN
7=TMINE

[VehicleTypes]
1=TROVER

[CombatDamage]
DrainMoneyAmount=7
DrainMoneyFrameDelay=45

[TREFINERY]
Drainable=yes
ResourceDestination=yes
Power=-40

[TPLANT]
Drainable=yes
Power=150

[TSHED]
Drainable=yes
Power=0

[TBARE]
Drainable=yes

[TBUNKER]
Drainable=yes
Power=-10

[TPLAIN]
Drainable=no
Power=100

[TMINE]
ResourceDestination=yes
Power=-20

[TROVER]
Drainable=yes
"""

INDEX = json.dumps(
    {
        "actors": {
            name: _node(Health=_node(HP=_node("900")))
            for name in ("trefinery", "tplant", "tshed", "tbare", "tbunker", "tplain", "tmine", "trover")
        },
        "weapons": {},
    }
)

ACTORS, _, SUMMARY = _import_with(COMMITTED, RULES, INDEX)


def test_drainable_refinery_takes_the_template_then_the_money() -> None:
    assert ACTORS["trefinery"] == {
        "Inherits@drainable": "^Drainable",
        "Drainable": {"CashAmount": "7", "CashInterval": "45"},
    }
    assert list(ACTORS["trefinery"]) == ["Inherits@drainable", "Drainable"]


@pytest.mark.parametrize("name", ["tplant", "tshed", "tbare"])
def test_drainable_building_with_power_not_negative_goes_out_of_power(name: str) -> None:
    assert ACTORS[name] == {"Inherits@drainable": "^Drainable", "Drainable": {"PowerOutage": "true"}}


def test_drainable_building_that_is_neither_goes_without_power_itself() -> None:
    """A building that uses power and is no refinery gives its owner's enemy neither: while it is drained it
    has the condition of a base low on power, alone."""
    assert ACTORS["tbunker"] == {"Inherits@drainable": "^Drainable", "Drainable": {"Condition": "lowpower"}}


@pytest.mark.parametrize("name", ["tplain", "tmine"])
def test_building_that_is_not_drainable_is_left_alone(name: str) -> None:
    assert name not in ACTORS


def test_drainable_vehicle_is_left_alone() -> None:
    assert "trover" not in ACTORS


def test_summary_counts_the_drainable_buildings() -> None:
    assert SUMMARY.drains == 5


def test_what_a_drain_reads_of_a_building_counts_as_used() -> None:
    """The faithfulness harness finds a key that no row read: what tells a drained refinery from a power plant
    is read of the drainable buildings that give it, and of no other."""
    keys = {(section, key) for section, key in SUMMARY.used if key in ("resourcedestination", "power")}
    assert ("trefinery", "resourcedestination") in keys
    assert ("tplant", "power") in keys
    assert not {"tplain", "tmine", "trover"} & {section for section, _ in keys}
    assert ("tplant", "resourcedestination") not in keys


def test_without_combat_damage_the_refinery_takes_no_money() -> None:
    """Nor does it go without power in its place: it is still a refinery."""
    old = "[CombatDamage]\nDrainMoneyAmount=7\nDrainMoneyFrameDelay=45\n"
    assert old in RULES
    actors, _, summary = _import_with(COMMITTED, RULES.replace(old, ""), INDEX)
    assert "Drainable" not in actors["trefinery"]
    reported = "[CombatDamage]: missing, so trefinery's Drainable drains no money"
    assert [note for note in summary.kept if "trefinery" in note] == [reported]


def test_a_missing_amount_of_money_is_reported() -> None:
    old = "DrainMoneyAmount=7\n"
    assert old in RULES
    actors, _, summary = _import_with(COMMITTED, RULES.replace(old, ""), INDEX)
    assert actors["trefinery"]["Drainable"] == {"CashInterval": "45"}
    reported = "[CombatDamage] DrainMoneyAmount: missing, so trefinery's Drainable drains no money"
    assert [note for note in summary.kept if "trefinery" in note] == [reported]


def test_money_amount_that_is_not_a_whole_number_is_left_out() -> None:
    old = "DrainMoneyAmount=7"
    assert old in RULES
    actors, _, summary = _import_with(COMMITTED, RULES.replace(old, "DrainMoneyAmount=lots"), INDEX)
    assert actors["trefinery"]["Drainable"] == {"CashInterval": "45"}
    assert any("DrainMoneyAmount" in note for note in summary.kept)


@pytest.mark.parametrize(
    "money",
    [
        "DrainMoneyAmount=7\n",
        "DrainMoneyAmount=7\nDrainMoneyFrameDelay=0\n",
        "DrainMoneyAmount=7\nDrainMoneyFrameDelay=soon\n",
        "DrainMoneyAmount=-7\nDrainMoneyFrameDelay=45\n",
    ],
)
def test_money_the_trait_refuses_is_left_out(money: str) -> None:
    """The trait refuses an amount below 0, or one above 0 without an interval of a tick or more, so the
    refinery pays nothing and the summary says why."""
    old = "DrainMoneyAmount=7\nDrainMoneyFrameDelay=45\n"
    assert old in RULES
    actors, _, summary = _import_with(COMMITTED, RULES.replace(old, money), INDEX)
    assert "CashAmount" not in actors["trefinery"].get("Drainable", {})
    assert sum(1 for note in summary.kept if note.startswith("[CombatDamage] DrainMoneyAmount")) == 1


@pytest.mark.parametrize(
    ("money", "drainable"),
    [
        ("DrainMoneyAmount=0\n", {"CashAmount": "0"}),
        ("DrainMoneyAmount=0\nDrainMoneyFrameDelay=0\n", {"CashAmount": "0", "CashInterval": "0"}),
        ("DrainMoneyAmount=7\nDrainMoneyFrameDelay=1\n", {"CashAmount": "7", "CashInterval": "1"}),
    ],
)
def test_money_the_trait_takes_is_written(money: str, drainable: dict[str, str]) -> None:
    """The edges of what the trait takes: an amount of 0 needs no interval, and one above 0 takes an interval
    of a single tick, so neither is left out or reported."""
    old = "DrainMoneyAmount=7\nDrainMoneyFrameDelay=45\n"
    assert old in RULES
    actors, _, summary = _import_with(COMMITTED, RULES.replace(old, money), INDEX)
    assert actors["trefinery"]["Drainable"] == drainable
    assert not any(note.startswith("[CombatDamage] DrainMoneyAmount") for note in summary.kept)


def test_power_that_is_not_a_whole_number_gives_no_mode() -> None:
    """Whether the building gives its power or goes without it can't be told, so the drain does nothing to it,
    and the summary says why."""
    old = "Power=150"
    assert old in RULES
    actors, _, summary = _import_with(COMMITTED, RULES.replace(old, "Power=much"), INDEX)
    assert actors["tplant"] == {"Inherits@drainable": "^Drainable"}
    assert any("Power" in note for note in summary.kept)


def test_a_drain_row_naming_an_unknown_list_is_refused() -> None:
    old = 'list = "BuildingTypes"\ntrait = "Drainable"'
    assert old in COMMITTED
    with pytest.raises(r.RulesImportError, match=r"^mapping: drain row 1: .*\bTankTypes\b"):
        _import_with(COMMITTED.replace(old, 'list = "TankTypes"\ntrait = "Drainable"'), RULES, INDEX)
