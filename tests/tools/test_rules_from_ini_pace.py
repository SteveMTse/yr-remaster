"""Tests for the rows of tools/import/rules_from_ini.py that say how long things take to build (D-144) and
how much low power slows it (D-411), through the committed table on small rules of ours."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ini
import rules_from_ini as r
from test_rules_from_ini import _node, _plain

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = """\
[VehicleTypes]
1=TSLOW
2=TPLAIN

[General]
BuildSpeed=.5
MultipleFactory=.9
LowPowerPenaltyModifier=2
MinLowPowerProductionSpeed=.4
MaxLowPowerProductionSpeed=.9

[TSLOW]
BuildTimeMultiplier=2.5

[TPLAIN]
Strength=10
"""


def _import(player: dict[str, Any]) -> tuple[dict[str, Any], r.ImportSummary]:
    actors = {"Player": player, "tslow": _node(Buildable=_node()), "tplain": _node(Buildable=_node())}
    index = json.dumps({"actors": actors, "weapons": {}})
    tree, _, summary = r.import_rules(
        ini.parse_ini(RULES, "rulesmd.ini"),
        r.load_mapping(COMMITTED),
        *r.index_from_json(index),
        frozenset(),
        own=r.own_keys_from_json(index),
    )
    return _plain(tree), summary


def test_every_queue_takes_the_games_pace() -> None:
    imported, _ = _import(
        _node(**{"ClassicProductionQueue@Ship": _node(), "ClassicProductionQueue@Infantry": _node()})
    )

    pace = {
        "BuildDurationModifier": "75",
        "BuildTimeSpeedReduction": "100, 90, 81, 73, 66, 59, 53",
    }
    assert imported["Player"] == {
        "ClassicProductionQueue@Ship": pace,
        "ClassicProductionQueue@Infantry": pace,
    }


def test_low_power_takes_the_games_three_numbers_and_leaves_the_queues_alone() -> None:
    imported, _ = _import(_node(LowPowerProduction=_node(), **{"ClassicProductionQueue@Ship": _node()}))

    assert imported["Player"]["LowPowerProduction"] == {
        "PenaltyModifier": "200",
        "MinimumSpeed": "40",
        "MaximumSpeed": "90",
    }
    assert "LowPowerModifier" not in imported["Player"]["ClassicProductionQueue@Ship"]


def test_a_type_with_a_factor_takes_its_multiple_and_one_without_keeps_the_engines() -> None:
    imported, _ = _import(_node())

    assert imported["tslow"]["Buildable"] == {"BuildDurationModifier": "150"}
    assert "tplain" not in imported


def test_a_player_without_a_queue_is_reported() -> None:
    _, summary = _import(_node())

    assert "Player: no ClassicProductionQueue@*, so [General] BuildSpeed sets nothing" in summary.kept


def test_every_instance_of_a_trait_needs_the_actor_that_has_them() -> None:
    row = """
actor_lists = []
damage_warheads = []
actor = []
weapon = []
damage_warhead = []

[[general]]
ini = "BuildSpeed"
trait = "ClassicProductionQueue@*"
field = "BuildDurationModifier"
conversion = "integer"
"""
    with pytest.raises(r.RulesImportError, match=r"ClassicProductionQueue@\* without the actor"):
        r.load_mapping(row)
