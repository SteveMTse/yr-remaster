"""Tests for the rows of tools/import/rules_from_ini.py that set how a tractor beam lifts a vehicle from the
vehicle's own jumpjet keys, on small rules and indexes of ours with made-up values."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from test_rules_from_ini import _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

LISTS = 'actor_lists = ["InfantryTypes", "VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'

ROWS = """
[[actor]]
ini = "JumpjetHeight"
trait = "Tractable"
field = "LiftHeight"
conversion = "jumpjet_height"
lists = ["VehicleTypes"]

[[actor]]
ini = "JumpjetClimb"
trait = "Tractable"
field = "ClimbSpeed"
conversion = "climb_rate"
lists = ["VehicleTypes"]

[[actor]]
ini = "JumpjetCrash"
trait = "Tractable"
field = "CrashSpeed"
conversion = "lepton_rate"
lists = ["VehicleTypes"]

[[actor]]
ini = "JumpjetSpeed"
trait = "Tractable"
field = "DragSpeed"
conversion = "lepton_rate"
lists = ["VehicleTypes"]
"""

RULES = """
[InfantryTypes]
1 = TJUMPER

[VehicleTypes]
1 = TTANK
2 = TMINER
3 = TBOAT

[TJUMPER]
JumpjetHeight=600

[TTANK]
JumpjetHeight=400
JumpjetClimb=2.5
JumpjetCrash=3
JumpjetSpeed=10

[TMINER]
Strength=400

[TBOAT]
JumpjetHeight=300
"""

LIFTED: dict[str, Any] = {
    "ttank": {
        "Tractable": {
            "LiftHeight": "1600",
            "ClimbSpeed": "10",
            "CrashSpeed": "12",
            "DragSpeed": "40",
        }
    }
}


def _index() -> str:
    """Actors with and without the trait."""
    return json.dumps(
        {
            "actors": {
                "ttank": _node(Tractable=_node(LiftHeight=_node("2000"))),
                "tminer": _node(Tractable=_node(LiftHeight=_node("2000"))),
                "tjumper": _node(Tractable=_node(LiftHeight=_node("2000"))),
                "tboat": _node(Health=_node(HP=_node("1000"))),
            },
            "weapons": {},
        }
    )


def _rules(*replacements: tuple[str, str]) -> str:
    """The rules text with each replacement made, each of which must change it."""
    rules = RULES
    for old, new in replacements:
        replaced = rules.replace(old, new)
        assert replaced != rules
        rules = replaced
    return rules


def test_rows_set_the_lift_from_the_vehicle_s_keys() -> None:
    """Each row writes its key of the vehicle's own section, converted, into the vehicle's Tractable."""
    actor_tree, _, summary = _import_with(LISTS + ROWS, RULES, _index())
    assert actor_tree == LIFTED
    assert summary.kept == []


def test_a_vehicle_that_sets_no_key_keeps_its_own_values() -> None:
    """A vehicle whose section sets none of the keys keeps the values of its rules, ModEnc's defaults."""
    actor_tree, _, summary = _import_with(LISTS + ROWS, RULES, _index())
    assert "tminer" not in actor_tree
    assert summary.kept == []


def test_a_missing_key_leaves_its_field_alone() -> None:
    """A key the section doesn't set leaves its field to the rules, without a word; the others are written."""
    rules = _rules(("JumpjetCrash=3\n", ""))
    actor_tree, _, summary = _import_with(LISTS + ROWS, rules, _index())
    assert actor_tree["ttank"]["Tractable"] == {
        "LiftHeight": "1600",
        "ClimbSpeed": "10",
        "DragSpeed": "40",
    }
    assert summary.kept == []


def test_a_climb_too_slow_to_rise_is_kept_and_reported() -> None:
    """A climb that rounds to nothing would never lift the vehicle: the rules keep theirs, reported."""
    rules = _rules(("JumpjetClimb=2.5\n", "JumpjetClimb=0.1\n"))
    actor_tree, _, summary = _import_with(LISTS + ROWS, rules, _index())
    assert actor_tree["ttank"]["Tractable"] == {
        "LiftHeight": "1600",
        "CrashSpeed": "12",
        "DragSpeed": "40",
    }
    assert summary.kept == ["[TTANK] JumpjetClimb=0.1: a climb too slow to rise: '0.1'"]


def test_a_void_height_is_kept_and_reported() -> None:
    """A height ModEnc calls void leaves the rules' own, and the import says so."""
    rules = _rules(("JumpjetHeight=400\n", "JumpjetHeight=100\n"))
    actor_tree, _, summary = _import_with(LISTS + ROWS, rules, _index())
    assert actor_tree["ttank"]["Tractable"] == {
        "ClimbSpeed": "10",
        "CrashSpeed": "12",
        "DragSpeed": "40",
    }
    assert summary.kept == ["[TTANK] JumpjetHeight=100: a jumpjet height under 208 leptons: '100'"]


def test_a_height_of_208_leptons_is_written() -> None:
    """The lowest height that isn't void is written."""
    rules = _rules(("JumpjetHeight=400\n", "JumpjetHeight=208\n"))
    actor_tree, _, summary = _import_with(LISTS + ROWS, rules, _index())
    assert actor_tree["ttank"]["Tractable"]["LiftHeight"] == "832"
    assert summary.kept == []


def test_a_crash_and_a_drag_of_zero_are_written() -> None:
    """A vehicle may fall at its climb alone and hang where it rose, so zero is written for both."""
    rules = _rules(("JumpjetCrash=3\n", "JumpjetCrash=0\n"), ("JumpjetSpeed=10\n", "JumpjetSpeed=0\n"))
    actor_tree, _, summary = _import_with(LISTS + ROWS, rules, _index())
    assert actor_tree["ttank"]["Tractable"]["CrashSpeed"] == "0"
    assert actor_tree["ttank"]["Tractable"]["DragSpeed"] == "0"
    assert summary.kept == []


def test_fractional_rates_round_half_up() -> None:
    """A rate with a fraction is rounded half up, to nothing when it is that small."""
    rules = _rules(
        ("JumpjetClimb=2.5\n", "JumpjetClimb=2.625\n"), ("JumpjetSpeed=10\n", "JumpjetSpeed=0.1\n")
    )
    actor_tree, _, summary = _import_with(LISTS + ROWS, rules, _index())
    assert actor_tree["ttank"]["Tractable"]["ClimbSpeed"] == "11"
    assert actor_tree["ttank"]["Tractable"]["DragSpeed"] == "0"
    assert summary.kept == []


def test_only_vehicles_with_the_trait_are_read() -> None:
    """A vehicle without the trait and an infantry type with it are left alone: the rows read vehicles."""
    actor_tree, _, summary = _import_with(LISTS + ROWS, RULES, _index())
    assert "tboat" not in actor_tree
    assert "tjumper" not in actor_tree
    assert summary.kept == []


def test_committed_mapping_sets_the_lift() -> None:
    """The committed mapping has the four rows."""
    actor_tree, _, _ = _import_with(COMMITTED, RULES, _index())
    assert actor_tree["ttank"] == LIFTED["ttank"]
