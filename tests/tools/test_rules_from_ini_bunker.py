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


def test_missing_key_leaves_its_field_alone() -> None:
    """A missing key leaves its field alone and reports nothing."""
    rules = RULES.replace("BunkerROFMultiplier=2\n", "")
    assert rules != RULES
    actor_tree, _, summary = _import_with(LISTS + BONUSES, rules, _index())
    assert actor_tree == {
        "ttank": {"FirepowerMultiplier@bunkered": {"Modifier": "150"}},
    }
    assert summary.kept == []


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
