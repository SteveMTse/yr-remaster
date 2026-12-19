"""Tests for the rows of tools/import/rules_from_ini.py that give a vehicle in a tank bunker its bonuses to
damage and rate of fire from [CombatDamage], on small rules and indexes of ours with made-up values."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import rules_from_ini as r
from content_spec import parse_miniyaml
from test_rules_from_ini import _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

LISTS = 'actor_lists = ["VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'

BONUSES = """
[[general]]
ini = "BunkerDamageMultiplier"
trait = "FirepowerMultiplier@bunkered"
field = "Modifier"
conversion = "percent"
section = "CombatDamage"

[[general]]
ini = "BunkerROFMultiplier"
trait = "ReloadDelayMultiplier@bunkered"
field = "Modifier"
conversion = "reciprocal_percent"
section = "CombatDamage"
"""

RULES = """[VehicleTypes]
1 = TTANK
2 = TMINER

[TTANK]
Strength=400

[TMINER]
Strength=400

[CombatDamage]
BunkerDamageMultiplier=1.5
BunkerROFMultiplier=2
"""

BUNKERED: dict[str, Any] = {
    "ttank": {
        "FirepowerMultiplier@bunkered": {"Modifier": "150"},
        "ReloadDelayMultiplier@bunkered": {"Modifier": "50"},
    },
}


def _index() -> str:
    """A vehicle with both bonuses' traits and a miner with neither."""
    return json.dumps(
        {
            "actors": {
                "ttank": _node(
                    **{
                        "FirepowerMultiplier@bunkered": _node(Modifier=_node("100")),
                        "ReloadDelayMultiplier@bunkered": _node(Modifier=_node("100")),
                    }
                ),
                "tminer": _node(Health=_node(HP=_node("1000"))),
            },
            "weapons": {},
        }
    )


def test_rows_set_the_bonuses_from_combat_damage() -> None:
    """The two rows set the vehicle's bonuses from [CombatDamage]."""
    actor_tree, _, summary = _import_with(LISTS + BONUSES, RULES, _index())
    assert actor_tree == BUNKERED
    assert summary.kept == []


def test_rows_without_section_read_general() -> None:
    """Rows without a section read [General], as before sections were added."""
    mapping = BONUSES.replace('section = "CombatDamage"\n', "")
    assert mapping != BONUSES
    rules = RULES.replace("[CombatDamage]", "[General]")
    assert rules != RULES
    actor_tree, _, summary = _import_with(LISTS + mapping, rules, _index())
    assert actor_tree == BUNKERED
    assert summary.kept == []


def test_rows_without_section_do_not_read_combat_damage() -> None:
    """Rows without a section don't read [CombatDamage], so they set nothing."""
    mapping = BONUSES.replace('section = "CombatDamage"\n', "")
    assert mapping != BONUSES
    actor_tree, _, summary = _import_with(LISTS + mapping, RULES, _index())
    assert actor_tree == {}
    assert summary.kept == [
        "[General]: missing, so every FirepowerMultiplier@bunkered keeps its hand-written Modifier",
        "[General]: missing, so every ReloadDelayMultiplier@bunkered keeps its hand-written Modifier",
    ]


def test_missing_section_keeps_both_fields() -> None:
    """Rules without [CombatDamage] keep both fields and report one message per row."""
    rules = RULES.replace("\n[CombatDamage]\nBunkerDamageMultiplier=1.5\nBunkerROFMultiplier=2\n", "")
    assert rules != RULES
    actor_tree, _, summary = _import_with(LISTS + BONUSES, rules, _index())
    assert actor_tree == {}
    assert summary.kept == [
        "[CombatDamage]: missing, so every FirepowerMultiplier@bunkered keeps its hand-written Modifier",
        "[CombatDamage]: missing, so every ReloadDelayMultiplier@bunkered keeps its hand-written Modifier",
    ]


def test_missing_key_is_reported() -> None:
    """A missing key leaves its field alone, and the import says so."""
    rules = RULES.replace("BunkerROFMultiplier=2\n", "")
    assert rules != RULES
    actor_tree, _, summary = _import_with(LISTS + BONUSES, rules, _index())
    assert actor_tree == {
        "ttank": {"FirepowerMultiplier@bunkered": {"Modifier": "150"}},
    }
    assert summary.kept == [
        "[CombatDamage] BunkerROFMultiplier: missing, so every ReloadDelayMultiplier@bunkered"
        " keeps its hand-written Modifier"
    ]


def test_a_bonus_whose_trait_no_actor_has_is_reported() -> None:
    """A row whose trait no actor has, as when our rules rename it, sets nothing, and the import says so."""
    mapping = BONUSES.replace("FirepowerMultiplier@bunkered", "FirepowerMultiplier@inside")
    assert mapping != BONUSES
    actor_tree, _, summary = _import_with(LISTS + mapping, RULES, _index())
    assert actor_tree == {"ttank": {"ReloadDelayMultiplier@bunkered": {"Modifier": "50"}}}
    assert summary.kept == [
        "[CombatDamage] BunkerDamageMultiplier: no mapped actor has FirepowerMultiplier@inside,"
        " so it sets nothing"
    ]


def test_zero_multiplier_is_kept_and_reported() -> None:
    """A rate multiplier of 0 is reported and leaves its field alone; the damage bonus is still set."""
    rules = RULES.replace("BunkerROFMultiplier=2", "BunkerROFMultiplier=0")
    assert rules != RULES
    actor_tree, _, summary = _import_with(LISTS + BONUSES, rules, _index())
    assert actor_tree == {
        "ttank": {"FirepowerMultiplier@bunkered": {"Modifier": "150"}},
    }
    assert summary.kept == [
        "[CombatDamage] BunkerROFMultiplier=0: not a multiplier above zero: '0'",
    ]


@pytest.mark.parametrize("section", ['""', "1", '["CombatDamage"]'])
def test_bad_section_is_refused(section: str) -> None:
    """A section that isn't a non-empty string is refused when the mapping is read."""
    row = BONUSES.replace('section = "CombatDamage"', f"section = {section}", 1)
    assert row != BONUSES
    refused = r"^mapping: general row 1: section must be a non-empty string$"
    with pytest.raises(r.RulesImportError, match=refused):
        r.load_mapping(LISTS + row)


def test_committed_mapping_gives_ttank_the_bonuses() -> None:
    """The committed mapping reads both bonuses from [CombatDamage]."""
    actor_tree, _, _ = _import_with(COMMITTED, RULES, _index())
    assert actor_tree["ttank"] == BUNKERED["ttank"]


def test_the_committed_rows_name_the_traits_of_our_bunkerable_vehicles() -> None:
    """Each trait and field that the rows set or take away for a tank bunker is in our ^Bunkerable, so that a
    trait renamed there can't leave its row without an effect."""
    rules = (ROOT / "mods" / "yr" / "rules" / "bunker.yaml").read_text(encoding="utf-8")
    template = next(node for node in parse_miniyaml(rules, "bunker.yaml") if node.key == "^Bunkerable")
    ours = {trait.key: {field.key for field in trait.children} for trait in template.children}

    mapping = r.load_mapping(COMMITTED)
    bonuses = [row for row in mapping.general_rows if row.trait.endswith("@bunkered")]
    assert {row.ini for row in bonuses} == {"BunkerDamageMultiplier", "BunkerROFMultiplier"}
    assert [row.ini for row in mapping.range_bonus_rows] == ["BunkerWeaponRangeBonus"]
    written = [(row.trait, row.field) for row in bonuses]
    written += [(row.trait, row.field) for row in mapping.range_bonus_rows]
    assert all(field in ours[trait] for trait, field in written)
    removal = next(row for row in mapping.removal_rows if row.ini == "Bunkerable")
    assert set(removal.traits) == set(ours)
