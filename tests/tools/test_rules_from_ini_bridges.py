"""Tests for the committed rows that import the strength of a high bridge's sections (D-415) in
tools/import/ini_mapping.toml."""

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
SECTIONS = ("bridge1", "bridge2", "bridgb1", "bridgb2")


def _import_strength(strength: str) -> tuple[dict[str, Any], list[str]]:
    """The committed table's import of a bridge strength onto our four sections, and what it kept
    hand-written."""
    actors = {name: _node(Health=_node(HP=_node("1"))) for name in SECTIONS}
    index = json.dumps({"actors": actors, "weapons": {}})
    tree, _, summary = r.import_rules(
        ini.parse_ini(f"[CombatDamage]\nBridgeStrength={strength}\n", "rulesmd.ini"),
        r.load_mapping(COMMITTED),
        *r.index_from_json(index),
        frozenset(),
        own=r.own_keys_from_json(index),
    )
    return _plain(tree), summary.kept


def test_every_section_takes_the_bridges_strength_as_its_health() -> None:
    tree, _ = _import_strength("1234")
    assert {name: tree[name]["Health"]["HP"] for name in SECTIONS} == dict.fromkeys(SECTIONS, "1234")


def test_a_strength_of_none_is_kept_hand_written_and_reported() -> None:
    tree, kept = _import_strength("0")
    assert all(name not in tree for name in SECTIONS)
    assert any("BridgeStrength" in line for line in kept)
