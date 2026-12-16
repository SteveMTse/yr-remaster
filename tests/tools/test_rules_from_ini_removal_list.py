"""Tests for the `list` key of tools/import/rules_from_ini.py's [[removal]] rows, which limits a row to the
types of one list: the brute's crushability is a soldier's flag that buildings set too (D-092). Small rules
and indexes of ours."""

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

LISTS = (
    'actor_lists = ["InfantryTypes", "BuildingTypes"]\ndamage_warheads = ["SpreadDamage", "TargetDamage"]\n'
)
SOLDIERS_ONLY = '[[removal]]\nini = "Crushable"\nlist = "InfantryTypes"\ntraits = ["Crushable"]\n'
EVERY_TYPE = '[[removal]]\nini = "Crushable"\ntraits = ["Crushable"]\n'
REMOVED = {"-Crushable": None}

TYPES = """\
[InfantryTypes]
1=TSTURDY
2=TSOFT
3=tlower

[BuildingTypes]
1=TWALL

[TSTURDY]
Crushable=no

[TSOFT]
Crushable=yes

[TLOWER]
Crushable=no

[TWALL]
Crushable=no
"""


def _index() -> str:
    """Every type has an actor of ours that can be crushed."""
    crushable = _node(Crushable=_node(CrushClasses=_node("infantry")))
    actors: dict[str, Any] = dict.fromkeys(("tsturdy", "tsoft", "tlower", "twall"), crushable)
    return json.dumps({"actors": actors, "weapons": {}})


def test_a_row_with_a_list_removes_only_from_that_lists_types() -> None:
    actor_tree, _, summary = _import_with(LISTS + SOLDIERS_ONLY, TYPES, _index())
    assert actor_tree == {"tsturdy": REMOVED, "tlower": REMOVED}
    assert (summary.values, summary.changed) == (2, 2)


def test_a_row_without_a_list_removes_from_every_mapped_type() -> None:
    actor_tree, _, _ = _import_with(LISTS + EVERY_TYPE, TYPES, _index())
    assert actor_tree == {"tsturdy": REMOVED, "tlower": REMOVED, "twall": REMOVED}


def test_a_list_the_rules_lack_removes_nothing() -> None:
    row = SOLDIERS_ONLY.replace('"InfantryTypes"', '"VehicleTypes"')
    actor_tree, _, summary = _import_with(LISTS + row, TYPES, _index())
    assert actor_tree == {}
    assert summary.kept == []


def test_two_rows_on_one_flag_each_keep_to_their_list() -> None:
    buildings = '[[removal]]\nini = "Crushable"\nlist = "BuildingTypes"\ntraits = ["Crushable"]\n'
    actor_tree, _, _ = _import_with(LISTS + SOLDIERS_ONLY + buildings, TYPES, _index())
    assert actor_tree == {"tsturdy": REMOVED, "tlower": REMOVED, "twall": REMOVED}


@pytest.mark.parametrize("value", ['""', "1", '["InfantryTypes"]'])
def test_a_list_that_isnt_a_name_is_refused(value: str) -> None:
    row = SOLDIERS_ONLY.replace('"InfantryTypes"', value)
    refusal = r"^mapping: removal row 1: list must be a non-empty string$"
    with pytest.raises(r.RulesImportError, match=refusal):
        r.load_mapping(LISTS + row)


def test_the_mapping_reads_the_list() -> None:
    mapping = r.load_mapping(LISTS + SOLDIERS_ONLY + EVERY_TYPE)
    assert mapping.removal_rows == (
        r.RemovalRow("Crushable", ("Crushable",), list="InfantryTypes"),
        r.RemovalRow("Crushable", ("Crushable",)),
    )
