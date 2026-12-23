"""Tests for the factory plant's discounts of each kind (docs/design/discounts.md).

On small rules and indexes of ours with made-up values.
"""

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

TRAIT = "ProductionCostMultiplier@industrialplant"

MAPPING = """actor_lists = ["BuildingTypes", "InfantryTypes"]
damage_warheads = []

[[cost_bonus]]
ini = "InfantryCostBonus"
list = "InfantryTypes"
trait = "ProductionCostMultiplier@industrialplant"
field = "Multiplier"
conversion = "percent"

[[cost_bonus]]
ini = "BuildingsCostBonus"
list = "BuildingTypes"
combat_tab = false
trait = "ProductionCostMultiplier@industrialplant"
field = "Multiplier"
conversion = "percent"

[[cost_bonus]]
ini = "DefensesCostBonus"
list = "BuildingTypes"
combat_tab = true
trait = "ProductionCostMultiplier@industrialplant"
field = "Multiplier"
conversion = "percent"
"""

RULES = """[BuildingTypes]
1=TPLANT
2=TBARRACKS
3=TTOWER
4=TCHURCH
5=TFENCE

[InfantryTypes]
1=TINF

[TPLANT]
FactoryPlant=yes
InfantryCostBonus=.9
BuildingsCostBonus=.8
DefensesCostBonus=.7

[TBARRACKS]
BuildCat=Infrastructure

[TTOWER]
BuildCat=Combat

[TFENCE]
BuildCat= combat
"""


def _buildable(**traits: dict[str, Any]) -> dict[str, Any]:
    """An actor of ours that a player can build, with these traits besides."""
    return _node(Buildable=_node(Queue=_node("Anything")), **traits)


def _discounted() -> dict[str, Any]:
    """A buildable actor of ours with the plant's multiplier."""
    return _buildable(**{TRAIT: _node(Multiplier=_node("100"))})


def _import(rules: str = RULES, /, **actors: dict[str, Any]) -> tuple[dict[str, Any], r.ImportSummary]:
    index = json.dumps({"actors": actors, "weapons": {}})
    written, _, summary = _import_with(MAPPING, rules, index)
    return written, summary


def _multiplier(written: dict[str, Any], actor: str) -> str | None:
    value: str | None = written.get(actor, {}).get(TRAIT, {}).get("Multiplier")
    return value


def test_each_kind_takes_its_own_discount() -> None:
    written, summary = _import(tinf=_discounted(), tbarracks=_discounted(), ttower=_discounted())
    assert _multiplier(written, "tinf") == "90"
    assert _multiplier(written, "tbarracks") == "80"
    assert _multiplier(written, "ttower") == "70"
    assert summary.undiscounted == []


@pytest.mark.parametrize(
    ("actor", "expected"),
    [("ttower", "70"), ("tfence", "70"), ("tbarracks", "80"), ("tchurch", "80")],
)
def test_a_building_takes_the_discount_of_its_tab(actor: str, expected: str) -> None:
    """A BuildCat of Combat, in any case, is the combat tab; another one, or none, is the other tab."""
    written, _ = _import(**{actor: _discounted()})
    assert _multiplier(written, actor) == expected


def test_the_import_records_that_it_read_a_buildings_tab() -> None:
    _, summary = _import(ttower=_discounted(), tbarracks=_discounted())
    assert {("ttower", "buildcat"), ("tbarracks", "buildcat")} <= summary.used


def test_a_type_nobody_builds_takes_no_discount_and_is_not_reported() -> None:
    plain = _node(**{TRAIT: _node(Multiplier=_node("100"))})
    written, summary = _import(tinf=plain, tbarracks=_node(), ttower=_node(Health=_node()))
    assert written == {}
    assert summary.undiscounted == []


def test_a_buildable_type_without_the_multiplier_is_reported() -> None:
    _, summary = _import(tbarracks=_buildable(), tinf=_buildable())
    assert summary.undiscounted == ["tinf", "tbarracks"]


def test_a_kind_the_plant_gives_no_discount_keeps_its_multiplier() -> None:
    written, _ = _import(RULES.replace("DefensesCostBonus=.7\n", ""), ttower=_discounted())
    assert "ttower" not in written


def test_a_type_that_two_rows_would_discount_is_an_error() -> None:
    rules = RULES.replace("[InfantryTypes]\n1=TINF\n", "[InfantryTypes]\n1=TINF\n2=TBARRACKS\n")
    with pytest.raises(r.RulesImportError, match="TBARRACKS is already discounted by InfantryCostBonus"):
        _import(rules, tbarracks=_discounted())


def test_combat_tab_must_be_true_or_false() -> None:
    with pytest.raises(r.RulesImportError, match="combat_tab"):
        r.load_mapping(MAPPING.replace("combat_tab = true", 'combat_tab = "yes"'))
