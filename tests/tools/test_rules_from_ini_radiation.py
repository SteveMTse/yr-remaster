"""Tests for the import of the original's radiation (docs/design/radiation.md, D-157): the layer's numbers,
the warhead that harms a unit on it, each weapon's own radiation and the types immune to it, on small rules of
ours."""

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

RULES = """[Radiation]
RadDurationMultiple=3
RadApplicationDelay=12
RadLevelMax=640
RadLevelDelay=70
RadLevelFactor=0.35
RadSiteWarhead=TSITE

[TSITE]
Verses=10%,20%,30%,40%,50%,60%,70%,80%,90%,100%,5%

[InfantryTypes]
0=TSOLDIER
1=TMUTANT

[TSOLDIER]

[TMUTANT]
ImmuneToRadiation=yes

[TBEAM]
Damage=40
RadLevel=180
Warhead=TBEAMWH

[TBEAMWH]
CellSpread=2.9
Verses=100%,100%,100%,100%,100%,100%,100%,100%,100%,100%,100%

[TCLEAN]
Damage=40
Warhead=TBEAMWH
"""


def _actors() -> dict[str, Any]:
    takes = _node(DamagedByRadiation=_node(Weapon=_node("RadSite")), Health=_node())
    return {"World": _node(RadiationLayer=_node()), "tsoldier": takes, "tmutant": takes}


def _weapons() -> dict[str, Any]:
    beam = _node(**{"Warhead@1Dam": _node("SpreadDamage", Damage=_node("10"))})
    return {
        "RadSite": _node(**{"Warhead@1Dam": _node("TargetDamage", Damage=_node("100"))}),
        "TBEAM": beam,
        "TCLEAN": beam,
    }


def _imported(rules: str = RULES) -> tuple[dict[str, Any], dict[str, Any], r.ImportSummary]:
    return _import_with(COMMITTED, rules, json.dumps({"actors": _actors(), "weapons": _weapons()}))


def test_the_layer_takes_the_sections_numbers() -> None:
    """Delays are frames, which are ticks, and the share each level harms a whole percentage."""
    actors, _, _ = _imported()
    assert actors["World"]["RadiationLayer"] == {
        "DurationMultiple": "3",
        "LevelDelay": "70",
        "LevelMax": "640",
        "ApplicationDelay": "12",
        "LevelFactor": "35",
    }


def test_a_share_that_a_percentage_cant_hold_is_kept_out_and_said() -> None:
    actors, _, summary = _imported(RULES.replace("RadLevelFactor=0.35", "RadLevelFactor=0.355"))
    assert "LevelFactor" not in actors["World"]["RadiationLayer"]
    assert any(entry.startswith("[Radiation] RadLevelFactor=0.355") for entry in summary.kept)


def test_the_site_weapon_takes_its_warheads_versus() -> None:
    _, weapons, _ = _imported()
    kind, damage = weapons["RadSite"]["Warhead@1Dam"]
    assert kind == "TargetDamage"
    assert "Damage" not in damage
    assert (damage["Versus"]["None"], damage["Versus"]["Rocket"]) == ("10", "5")


def test_a_weapon_that_leaves_radiation_gets_a_warhead_for_it() -> None:
    """Its warhead's spread counts in whole cells, the fraction dropped."""
    _, weapons, _ = _imported()
    assert weapons["TBEAM"][r.RADIATION_WARHEAD] == ("CreateRadiation", {"Level": "180", "Spread": "2"})


@pytest.mark.parametrize("level", ["RadLevel=0", "RadLevel=-5", ""])
def test_a_weapon_without_radiation_gets_none(level: str) -> None:
    _, weapons, _ = _imported(RULES.replace("RadLevel=180", level))
    assert r.RADIATION_WARHEAD not in weapons.get("TBEAM", {})


def test_a_weapon_that_leaves_none_in_its_section_gets_none() -> None:
    _, weapons, _ = _imported()
    assert r.RADIATION_WARHEAD not in weapons.get("TCLEAN", {})


@pytest.mark.parametrize("spread", ["CellSpread=0.9", ""])
def test_radiation_that_reaches_less_than_a_cell_is_left_out_and_said(spread: str) -> None:
    _, weapons, summary = _imported(RULES.replace("CellSpread=2.9", spread))
    assert r.RADIATION_WARHEAD not in weapons.get("TBEAM", {})
    assert (
        "[TBEAM] RadLevel: its warhead reaches less than a cell, so TBEAM leaves no radiation" in summary.kept
    )


def test_radiation_that_reaches_further_than_the_layer_counts_is_left_out_and_said() -> None:
    _, weapons, summary = _imported(RULES.replace("CellSpread=2.9", "CellSpread=33"))
    assert r.RADIATION_WARHEAD not in weapons.get("TBEAM", {})
    assert (
        "[TBEAM] RadLevel: its warhead reaches more than 32 cells, so TBEAM leaves no radiation"
        in summary.kept
    )


def test_a_level_that_isnt_a_number_is_kept_out_and_said() -> None:
    _, weapons, summary = _imported(RULES.replace("RadLevel=180", "RadLevel=lots"))
    assert r.RADIATION_WARHEAD not in weapons.get("TBEAM", {})
    assert any(entry.startswith("[TBEAM] RadLevel=lots") for entry in summary.kept)


def test_a_type_immune_to_radiation_takes_none() -> None:
    """Only the immune type loses the trait; one whose section says nothing keeps it."""
    actors, _, _ = _imported()
    assert actors["tmutant"] == {"-DamagedByRadiation": None}
    assert "-DamagedByRadiation" not in actors.get("tsoldier", {})
