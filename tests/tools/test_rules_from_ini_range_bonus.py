"""Tests for the row of tools/import/rules_from_ini.py that gives a vehicle in a tank bunker its extra
reach, on small rules and indexes of ours with made-up values."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import conversions as c
import rules_from_ini as r
from test_rules_from_ini import _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

LISTS = 'actor_lists = ["VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'

ROW = """[[range_bonus]]
section = "CombatDamage"
ini = "BunkerWeaponRangeBonus"
weapon_keys = ["Primary", "Weapon1"]
trait = "RangeMultiplier@bunkered"
field = "Modifier"
"""

RULES = """[VehicleTypes]
1 = TTANK
2 = TPRISM
3 = TJEEP

[TTANK]
Strength=400
Primary=TCANNON

[TPRISM]
Strength=400
Weapon1=TBEAM

[TJEEP]
Strength=400
Primary=TMG

[TCANNON]
Range=5.25

[TBEAM]
Range=7.5

[TMG]
Range=4

[CombatDamage]
BunkerDamageMultiplier=1.5
BunkerWeaponRangeBonus=3
"""


def _index() -> str:
    """An index of ours with two vehicles that have the trait and a jeep that doesn't."""
    bunkered = {"RangeMultiplier@bunkered": _node(Modifier=_node("100"))}
    return json.dumps(
        {
            "actors": {
                "ttank": _node(Health=_node(HP=_node("100")), **bunkered),
                "tprism": _node(Health=_node(HP=_node("100")), **bunkered),
                "tjeep": _node(Health=_node(HP=_node("100"))),
            },
            "weapons": {},
        }
    )


def _modifier(actors: dict[str, Any], actor_key: str) -> str | None:
    """The Modifier the import wrote for the actor's bonus to reach, or None when it wrote none."""
    value: str | None = actors.get(actor_key, {}).get("RangeMultiplier@bunkered", {}).get("Modifier")
    return value


def test_bunkered_weapons_get_the_percentage() -> None:
    """Each vehicle with the trait gets the percentage of its first weapon's reach that adds the bonus."""
    actors, _, summary = _import_with(LISTS + ROW, RULES, _index())
    assert _modifier(actors, "ttank") == "157"
    assert _modifier(actors, "tprism") == "140"
    assert _modifier(actors, "tjeep") is None
    assert summary.kept == []


def test_missing_section_keeps_the_hand_written_modifier() -> None:
    """Without the section every actor with the trait keeps its hand-written Modifier."""
    rules = RULES.replace("[CombatDamage]\nBunkerDamageMultiplier=1.5\nBunkerWeaponRangeBonus=3\n", "")
    assert rules != RULES
    actors, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert actors == {}
    assert summary.kept == [
        "[CombatDamage]: missing, so every RangeMultiplier@bunkered keeps its hand-written Modifier"
    ]


def test_missing_bonus_key_is_reported() -> None:
    """A section without the bonus key sets nothing, and the import says so."""
    rules = RULES.replace("BunkerWeaponRangeBonus=3\n", "")
    assert rules != RULES
    actors, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert actors == {}
    assert summary.kept == [
        "[CombatDamage] BunkerWeaponRangeBonus: missing, so every RangeMultiplier@bunkered"
        " keeps its hand-written Modifier"
    ]


def test_a_bonus_whose_trait_no_actor_has_is_reported() -> None:
    """A row whose trait no actor has, as when our rules rename it, sets nothing, and the import says so."""
    row = ROW.replace("RangeMultiplier@bunkered", "RangeMultiplier@inside")
    assert row != ROW
    actors, _, summary = _import_with(LISTS + row, RULES, _index())
    assert actors == {}
    assert summary.kept == [
        "[CombatDamage] BunkerWeaponRangeBonus: no mapped actor has RangeMultiplier@inside,"
        " so it sets nothing"
    ]


def test_bonus_that_is_not_a_reach() -> None:
    """A bonus that isn't a number of cells is reported and keeps the hand-written Modifier."""
    rules = RULES.replace("BunkerWeaponRangeBonus=3", "BunkerWeaponRangeBonus=x")
    assert rules != RULES
    actors, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert actors == {}
    assert summary.kept == ["[CombatDamage] BunkerWeaponRangeBonus=x: not a reach bonus in cells: 'x'"]


def test_vehicle_without_any_weapon_key() -> None:
    """A vehicle whose section has none of the weapon keys keeps its hand-written Modifier."""
    rules = RULES.replace("[TTANK]\nStrength=400\nPrimary=TCANNON\n", "[TTANK]\nStrength=400\n")
    assert rules != RULES
    actors, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert _modifier(actors, "ttank") is None
    assert _modifier(actors, "tprism") == "140"
    assert summary.kept == [
        "[TTANK]: no Primary or Weapon1, so its RangeMultiplier@bunkered keeps its hand-written Modifier"
    ]


def test_weapon_without_a_range() -> None:
    """A weapon without a Range leaves the vehicle's Modifier hand-written."""
    rules = RULES.replace("[TCANNON]\nRange=5.25\n", "[TCANNON]\n")
    assert rules != RULES
    actors, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert _modifier(actors, "ttank") is None
    assert summary.kept == [
        "[TCANNON]: no Range, so [TTANK] keeps its hand-written RangeMultiplier@bunkered Modifier"
    ]


def test_weapon_with_no_reach() -> None:
    """A weapon whose reach is zero has no percentage to write."""
    rules = RULES.replace("Range=5.25", "Range=0")
    assert rules != RULES
    actors, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert _modifier(actors, "ttank") is None
    assert summary.kept == ["[TCANNON] Range=0: not a reach above zero: '0'"]


@pytest.mark.parametrize(
    ("reach", "bonus", "expected"),
    [
        ("5.25", "3", 157),
        ("7.5", "3", 140),
        ("8", "3", 138),
        ("3", "0", 100),
        ("6", "1.5", 125),
        ("4", "0.25", 106),
    ],
)
def test_range_bonus_percent(reach: str, bonus: str, expected: int) -> None:
    """The percentage of a reach that adds the bonus to it, rounded half up."""
    assert c.range_bonus_percent(reach, c.reach_bonus(bonus)) == expected


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('weapon_keys = ["Primary", "Weapon1"]', "weapon_keys = []", "weapon_keys must be"),
        ('trait = "RangeMultiplier@bunkered"', 'trait = ""', "trait must be"),
    ],
)
def test_load_mapping_refuses_a_bad_row(old: str, new: str, message: str) -> None:
    """A row with no weapon key or an empty trait is refused."""
    assert old in ROW
    row = ROW.replace(old, new)
    assert row != ROW
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(LISTS + row)


def test_committed_mapping_gives_the_bunkered_reach() -> None:
    """The committed mapping carries the row, so both bunkered vehicles get their percentage."""
    actors, _, _ = _import_with(COMMITTED, RULES, _index())
    assert _modifier(actors, "ttank") == "157"
    assert _modifier(actors, "tprism") == "140"
