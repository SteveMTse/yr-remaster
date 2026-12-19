"""Tests for the row of tools/import/ini_mapping.toml that takes the build area away from a building whose
section clears BaseNormal (docs/design/yuri-side.md), on small rules and indexes of ours."""

from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import rules_from_ini as r
from test_rules_from_ini import MAPPING, _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = (
    "[BuildingTypes]\n0=TDEFENCE\n1=TFACTORY\n2=TPLAIN\n3=TODD\n4=TWALL\n\n"
    "[TDEFENCE]\nBaseNormal=no\n\n"
    "[TFACTORY]\nBaseNormal=yes\n\n"
    "[TPLAIN]\nImage=TPLAIN\n\n"
    "[TODD]\nBaseNormal=maybe\n\n"
    "[TWALL]\nBaseNormal=no\n"
)

INDEX = json.dumps(
    {
        "actors": {
            "tdefence": _node(GivesBuildableArea=_node()),
            "tfactory": _node(GivesBuildableArea=_node()),
            "tplain": _node(GivesBuildableArea=_node()),
            "todd": _node(GivesBuildableArea=_node()),
            "twall": _node(LineBuildNode=_node()),
        },
        "weapons": {},
    }
)


def test_the_committed_table_has_the_build_area_row() -> None:
    """BaseNormal reads as true unless a section clears it, so the row removes on false, the default."""
    row = r.RemovalRow("BaseNormal", ("GivesBuildableArea",), ("BuildingTypes",))
    assert row in MAPPING.removal_rows


def test_a_building_that_clears_base_normal_gives_no_build_area() -> None:
    """A section that clears BaseNormal no longer counts as base, so its actor loses the trait."""
    actor_tree, _, _ = _import_with(COMMITTED, RULES, INDEX)
    assert actor_tree["tdefence"] == {"-GivesBuildableArea": None}


def test_a_set_missing_or_unreadable_flag_keeps_the_build_area() -> None:
    """Only a readable false removes: true, a missing key and a value that isn't a boolean all keep it."""
    actor_tree, _, _ = _import_with(COMMITTED, RULES, INDEX)
    assert not {"tfactory", "tplain", "todd"} & actor_tree.keys()


def test_no_removal_is_written_for_a_building_without_build_area() -> None:
    """Removing a trait an actor lacks would fail to load, so a wall that clears the flag gets nothing."""
    actor_tree, _, _ = _import_with(COMMITTED, RULES, INDEX)
    assert "twall" not in actor_tree
