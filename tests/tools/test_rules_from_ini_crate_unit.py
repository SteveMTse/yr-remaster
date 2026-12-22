"""Tests of what a mission's crate with a unit gives (D-213): a `[[general_types]]` row of
tools/import/rules_from_ini.py with a section and an actor of its own, through the committed table."""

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

COMMITTED = (pathlib.Path(r.__file__).parent / "ini_mapping.toml").read_text(encoding="utf-8")
RULES = "[VehicleTypes]\n1=TCART\n\n[TCART]\nSpeed=4\n\n[CrateRules]\nUnitCrateType=TCART\n"

# TBOX is a crate too, and none that the row names.
GIVES = _node(GiveUnitCrateAction=_node(Units=_node("ttank")))
ACTORS = {"tcart": _node(), "ttank": _node(), "tbox": GIVES, "crate.unit": GIVES}


def _import(rules: str = RULES, actors: dict[str, Any] | None = None) -> tuple[dict[str, Any], list[str]]:
    index = json.dumps({"actors": ACTORS if actors is None else actors, "weapons": {}})
    tree, _, summary = _import_with(COMMITTED, rules, index)
    return tree, summary.kept


def test_the_crate_gives_the_unit_that_the_rules_name() -> None:
    assert _import()[0] == {"crate.unit": {"GiveUnitCrateAction": {"Units": "tcart"}}}


@pytest.mark.parametrize(
    ("unit", "lines"),
    [
        pytest.param("none", [], id="the word for no unit"),
        pytest.param(
            "TGONE",
            ["[CrateRules] UnitCrateType: TGONE left out of GiveUnitCrateAction, no actor of ours"],
            id="one that ours lack",
        ),
    ],
)
def test_the_crate_keeps_its_own_unit_where_the_rules_name_none(unit: str, lines: list[str]) -> None:
    tree, kept = _import(RULES.replace("UnitCrateType=TCART", f"UnitCrateType={unit}"))
    assert tree == {}
    assert [line for line in kept if "UnitCrateType" in line] == [
        *lines,
        "[CrateRules] UnitCrateType: gives none of our actors, so GiveUnitCrateAction keeps its Units",
    ]


@pytest.mark.parametrize(
    "actors",
    [
        pytest.param({"tcart": _node(), "tbox": GIVES}, id="no such actor"),
        pytest.param({"tcart": _node(), "tbox": GIVES, "crate.unit": _node()}, id="without the trait"),
    ],
)
def test_no_other_crate_takes_the_unit(actors: dict[str, Any]) -> None:
    tree, kept = _import(actors=actors)
    assert tree == {}
    assert "[CrateRules] UnitCrateType: crate.unit has no GiveUnitCrateAction, so it sets nothing" in kept


def test_rules_without_the_section_leave_the_crate_alone() -> None:
    tree, kept = _import(RULES.replace("[CrateRules]", "[Other]"))
    assert tree == {}
    assert "[CrateRules]: missing, so the lists of types that it gives stay hand-written" in kept
