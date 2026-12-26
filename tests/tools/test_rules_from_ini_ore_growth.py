"""Tests for the committed rows that import how ore grows (D-414) in tools/import/ini_mapping.toml."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ini
import rules_from_ini as r
from test_rules_from_ini import _node, _plain

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")


def _import_growth(general: str) -> tuple[dict[str, Any], list[str]]:
    """The committed table's import of a [General] section onto a world of ours that grows ore, and what it
    kept hand-written."""
    actors = {"World": _node(OreGrowth=_node(ResourceType=_node("Ore")))}
    index = json.dumps({"actors": actors, "weapons": {}})
    tree, _, summary = r.import_rules(
        ini.parse_ini("[General]\n" + general, "rulesmd.ini"),
        r.load_mapping(COMMITTED),
        *r.index_from_json(index),
        frozenset(),
        own=r.own_keys_from_json(index),
    )
    return _plain(tree), summary.kept


def test_a_scan_takes_the_growth_rate_in_ticks() -> None:
    tree, _ = _import_growth("GrowthRate=2\nTiberiumGrows=yes\nTiberiumSpreads=yes\n")
    assert tree["World"]["OreGrowth"] == {"ScanTicks": "3000", "Grows": "true", "Spreads": "true"}


def test_growth_and_spreading_can_be_turned_off() -> None:
    growth = _import_growth("GrowthRate=1\nTiberiumGrows=no\nTiberiumSpreads=no\n")[0]["World"]["OreGrowth"]
    assert growth["Grows"] == "false"
    assert growth["Spreads"] == "false"


def test_a_switch_that_is_neither_yes_nor_no_is_kept_hand_written_and_reported() -> None:
    tree, kept = _import_growth("TiberiumGrows=maybe\n")
    assert "Grows" not in tree.get("World", {}).get("OreGrowth", {})
    assert any("TiberiumGrows" in line and "neither yes nor no" in line for line in kept)


def test_a_growth_rate_under_a_tick_is_kept_hand_written_and_reported() -> None:
    tree, kept = _import_growth("GrowthRate=0\n")
    assert "ScanTicks" not in tree.get("World", {}).get("OreGrowth", {})
    assert any("GrowthRate" in line and "less than a tick" in line for line in kept)
