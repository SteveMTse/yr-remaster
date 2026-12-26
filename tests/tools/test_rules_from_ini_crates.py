"""Tests for the skirmish crate's rows of tools/import/rules_from_ini.py (D-413): the `[[flagged_types]]` row
kind on a small table, and the committed table's crate rows, on small rules of ours with made-up values."""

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
from test_rules_from_ini import _import_with, _node, _plain

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

GIFT = "GiveRandomUnitCrateAction@unit"

FLAGGED_MAPPING = f"""actor_lists = ["VehicleTypes"]
damage_warheads = []

[[flagged_types]]
ini = "CrateGoodie"
list = "VehicleTypes"
actor = "tcrate"
trait = "{GIFT}"
field = "Units"
"""

FLAGGED_RULES = """[VehicleTypes]
1=TTRUCK
2=TTANK
3=TJEEP
4=TBIKE
5=TBUGGY

[TTRUCK]
CrateGoodie=yes

[TTANK]
Strength=300

[TJEEP]
CrateGoodie=no

[TBIKE]
CrateGoodie=yes

[TBUGGY]
CrateGoodie=yes
"""


def _flagged_index(crate: dict[str, Any] | None = None) -> str:
    """Our actors: every vehicle but the bike, and a crate that gives one of a list."""
    vehicles = dict.fromkeys(("ttruck", "ttank", "tjeep", "tbuggy"), _node(Mobile=_node()))
    gift = _node(**{GIFT: _node(Units=_node("ttank"))})
    return json.dumps({"actors": {**vehicles, "tcrate": gift if crate is None else crate}, "weapons": {}})


def test_the_crate_gives_the_flagged_vehicles_in_the_lists_order() -> None:
    actor_tree, _, _ = _import_with(FLAGGED_MAPPING, FLAGGED_RULES, _flagged_index())

    assert actor_tree["tcrate"] == {GIFT: {"Units": "ttruck, tbuggy"}}


def test_a_flagged_type_without_an_actor_of_ours_is_left_out_and_reported() -> None:
    _, _, summary = _import_with(FLAGGED_MAPPING, FLAGGED_RULES, _flagged_index())

    assert any(line.startswith("[TBIKE] CrateGoodie: no actor of ours") for line in summary.kept)


def test_a_list_that_flags_none_of_our_actors_sets_nothing() -> None:
    rules = FLAGGED_RULES.replace("CrateGoodie=yes", "CrateGoodie=no")

    actor_tree, _, summary = _import_with(FLAGGED_MAPPING, rules, _flagged_index())

    assert "tcrate" not in actor_tree
    assert any("flags none of our actors" in line for line in summary.kept)


def test_a_crate_without_the_trait_takes_nothing() -> None:
    actor_tree, _, summary = _import_with(
        FLAGGED_MAPPING, FLAGGED_RULES, _flagged_index(_node(Crate=_node()))
    )

    assert "tcrate" not in actor_tree
    assert any(f"tcrate has no {GIFT}" in line for line in summary.kept)


def test_a_row_over_a_list_the_table_doesnt_know_is_refused() -> None:
    with pytest.raises(r.RulesImportError, match="ShipTypes"):
        r.load_mapping(FLAGGED_MAPPING.replace('list = "VehicleTypes"', 'list = "ShipTypes"'))


def test_a_row_without_a_key_it_needs_is_refused() -> None:
    with pytest.raises(r.RulesImportError):
        r.load_mapping(FLAGGED_MAPPING.replace('field = "Units"\n', ""))


CRATE_RULES = """[VehicleTypes]
1=TTANK

[TTANK]
CrateGoodie=yes

[Powerups]
Armor=11,armor,yes,1.5
Firepower=12,firepower,yes,2.0
Speed=13,speed,no,1.2
Veteran=14,veteran,yes,1
HealBase=15,heal,yes
Money=16,money,yes,900
Reveal=17,reveal,yes
Unit=0,unit,no

[CrateRules]
CrateMinimum=2
CrateMaximum=5
CrateRegen=3
CrateRadius=2.5
"""

CRATE_TRAITS = (
    "GiveCashCrateAction@money",
    "RevealMapCrateAction",
    "GrantConditionAroundCrateAction@armor",
    "GrantConditionAroundCrateAction@firepower",
    "GrantConditionAroundCrateAction@speed",
    "LevelUpAroundCrateAction@veteran",
    "HealActorsCrateAction@healbase",
    GIFT,
)


def _import_crate() -> dict[str, Any]:
    """The committed table's import of the crate rules onto a crate and a world of ours."""
    crate = _node(**{trait: _node(SelectionShares=_node("10")) for trait in CRATE_TRAITS})
    actors = {
        "crate": crate,
        "ttank": _node(Mobile=_node()),
        "World": _node(CrateSpawner=_node(Minimum=_node("1"))),
    }
    index = json.dumps({"actors": actors, "weapons": {}})
    tree, _, _ = r.import_rules(
        ini.parse_ini(CRATE_RULES, "rulesmd.ini"),
        r.load_mapping(COMMITTED),
        *r.index_from_json(index),
        frozenset(),
        own=r.own_keys_from_json(index),
    )
    return _plain(tree)


def test_each_powerup_gives_its_share() -> None:
    crate = _import_crate()["crate"]

    shares = [crate[trait]["SelectionShares"] for trait in CRATE_TRAITS]
    assert shares == ["16", "17", "11", "12", "13", "14", "15", "0"]


def test_the_money_powerup_gives_its_sum() -> None:
    assert _import_crate()["crate"]["GiveCashCrateAction@money"]["Amount"] == "900"


def test_the_gifts_around_the_crate_reach_its_radius() -> None:
    crate = _import_crate()["crate"]

    for trait in CRATE_TRAITS[2:6]:
        assert crate[trait]["Range"] == "2c512", trait


def test_the_crate_gives_the_vehicles_marked_as_goodies() -> None:
    assert _import_crate()["crate"][GIFT]["Units"] == "ttank"


def test_the_spawner_keeps_the_crates_count_and_brings_one_back_in_time() -> None:
    spawner = _import_crate()["World"]["CrateSpawner"]

    assert spawner == {"Minimum": "2", "Maximum": "5", "SpawnInterval": "4500"}
