"""Tests for the rows of tools/import/rules_from_ini.py that give the slave miner its slaves, their timing and
its search for ore, on small rules and indexes of ours with made-up values."""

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

LISTS = 'actor_lists = ["InfantryTypes", "VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'
SLAVE_SCAN = (
    '[[general]]\nini = "SlaveMinerSlaveScan"\ntrait = "Harvester"\nfield = "SearchFromProcRadius"\n'
    'conversion = "integer"\nwith_trait = "SlaveChild"\n'
)

RULES = """\
[InfantryTypes]
1=TSLAVE

[VehicleTypes]
1=TMINER
2=THARV

[TMINER]
Enslaves=TSLAVE
SlavesNumber=3
SlaveRegenRate=420
SlaveReloadRate=30

[TSLAVE]
Strength=100

[THARV]
Strength=1000

[General]
SlaveMinerLongScan=20
SlaveMinerShortScan=7
SlaveMinerSlaveScan=9
SlaveMinerScanCorrection=2
SlaveMinerKickFrameDelay=135
"""


def _index(stores: bool = False) -> str:
    """A miner, its slave, and a harvester that is no one's slave, with the traits the rows look for.

    With `stores`, the slave and the harvester have stores too.
    """
    store = {"StoresResources": _node(Capacity=_node("40"))} if stores else {}
    actors: dict[str, Any] = {
        "tminer": _node(SlaveMinerParent=_node(Actors=_node("tslave"), RespawnTicks=_node("150"))),
        "tslave": _node(Harvester=_node(SearchFromProcRadius=_node("24")), SlaveChild=_node(), **store),
        "tharv": _node(Harvester=_node(SearchFromProcRadius=_node("24")), **store),
    }
    return json.dumps({"actors": actors, "weapons": {}})


def test_a_general_row_with_a_trait_to_have_sets_only_the_actors_that_have_it() -> None:
    actor_tree, _, summary = _import_with(LISTS + SLAVE_SCAN, RULES, _index())
    assert actor_tree == {"tslave": {"Harvester": {"SearchFromProcRadius": "9"}}}
    assert (summary.values, summary.changed, summary.kept) == (1, 1, [])


def test_a_general_row_without_a_trait_to_have_sets_every_actor_with_its_trait() -> None:
    row = SLAVE_SCAN.replace('with_trait = "SlaveChild"\n', "")
    actor_tree, _, _ = _import_with(LISTS + row, RULES, _index())
    assert actor_tree == {
        "tslave": {"Harvester": {"SearchFromProcRadius": "9"}},
        "tharv": {"Harvester": {"SearchFromProcRadius": "9"}},
    }


def test_a_general_row_whose_trait_to_have_no_actor_has_sets_nothing() -> None:
    row = SLAVE_SCAN.replace('with_trait = "SlaveChild"', 'with_trait = "Grindable"')
    actor_tree, _, summary = _import_with(LISTS + row, RULES, _index())
    assert actor_tree == {}
    assert summary.kept == [
        "[General] SlaveMinerSlaveScan: no mapped actor has Harvester and Grindable, so it sets nothing"
    ]


def test_a_general_row_with_a_trait_not_to_have_sets_only_the_actors_without_it() -> None:
    row = SLAVE_SCAN.replace('with_trait = "SlaveChild"', 'without_trait = "SlaveChild"')
    actor_tree, _, summary = _import_with(LISTS + row, RULES, _index())
    assert actor_tree == {"tharv": {"Harvester": {"SearchFromProcRadius": "9"}}}
    assert (summary.values, summary.changed, summary.kept) == (1, 1, [])


def test_a_general_row_whose_every_actor_has_the_trait_not_to_have_sets_nothing() -> None:
    row = SLAVE_SCAN.replace('with_trait = "SlaveChild"', 'without_trait = "Harvester"')
    actor_tree, _, summary = _import_with(LISTS + row, RULES, _index())
    assert actor_tree == {}
    assert summary.kept == [
        "[General] SlaveMinerSlaveScan: no mapped actor has Harvester without Harvester, so it sets nothing"
    ]


def test_a_general_row_for_one_actor_with_a_trait_not_to_have_is_refused() -> None:
    row = SLAVE_SCAN.replace('with_trait = "SlaveChild"', 'without_trait = "SlaveChild"\nactor = "tharv"')
    with pytest.raises(
        r.RulesImportError, match=r"^mapping: general: SlaveMinerSlaveScan names both an actor and a trait"
    ):
        r.load_mapping(LISTS + row)


NOT_A_NAME = r"^mapping: general row 1: with_trait must be a non-empty string$"


@pytest.mark.parametrize("value", ['""', "1", '["SlaveChild"]'])
def test_a_general_row_whose_trait_to_have_isnt_a_name_is_refused(value: str) -> None:
    row = SLAVE_SCAN.replace('"SlaveChild"', value)
    with pytest.raises(r.RulesImportError, match=NOT_A_NAME):
        r.load_mapping(LISTS + row)


@pytest.mark.parametrize("value", ['""', "1", '["SlaveChild"]'])
def test_a_general_row_whose_trait_not_to_have_isnt_a_name_is_refused(value: str) -> None:
    row = SLAVE_SCAN.replace('with_trait = "SlaveChild"', f"without_trait = {value}")
    with pytest.raises(
        r.RulesImportError, match=r"^mapping: general row 1: without_trait must be a non-empty string$"
    ):
        r.load_mapping(LISTS + row)


def test_the_committed_mapping_gives_the_miner_its_slaves_timing_and_search() -> None:
    actor_tree, _, _ = _import_with(COMMITTED, RULES, _index())
    assert actor_tree["tminer"] == {
        "SlaveMinerParent": {
            "Actors": "tslave, tslave, tslave",
            "RespawnTicks": "420",
            "ReloadDelay": "30",
            "LongScan": "20",
            "ShortScan": "7",
            "ScanCorrection": "2",
            "KickDelay": "135",
        }
    }
    assert actor_tree["tslave"] == {"Harvester": {"SearchFromProcRadius": "9"}}
    assert "tharv" not in actor_tree


def test_the_committed_mapping_gives_a_harvester_that_is_no_slave_the_harvesters_search() -> None:
    rules = RULES + "TiberiumShortScan=5\nTiberiumLongScan=40\n"
    actor_tree, _, _ = _import_with(COMMITTED, rules, _index())
    assert actor_tree["tharv"] == {
        "Harvester": {"SearchFromHarvesterRadius": "5", "SearchFromProcRadius": "40"}
    }
    assert actor_tree["tslave"] == {"Harvester": {"SearchFromProcRadius": "9"}}


def test_the_committed_mapping_gives_a_slave_and_a_harvester_their_loads() -> None:
    """Each trip pays what the original's does only if each carries what its Storage says."""
    rules = RULES.replace("[TSLAVE]\n", "[TSLAVE]\nStorage=5\n").replace("[THARV]\n", "[THARV]\nStorage=12\n")
    actor_tree, _, _ = _import_with(COMMITTED, rules, _index(stores=True))
    assert actor_tree["tslave"]["StoresResources"] == {"Capacity": "5"}
    assert actor_tree["tharv"] == {"StoresResources": {"Capacity": "12"}}


def test_the_committed_mapping_keeps_a_negative_kick_delay_out() -> None:
    rules = RULES.replace("SlaveMinerKickFrameDelay=135", "SlaveMinerKickFrameDelay=-1")
    actor_tree, _, summary = _import_with(COMMITTED, rules, _index())
    assert "KickDelay" not in actor_tree["tminer"]["SlaveMinerParent"]
    assert any(line.startswith("[General] SlaveMinerKickFrameDelay=-1: ") for line in summary.kept)
