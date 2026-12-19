"""Tests for the row of tools/import/rules_from_ini.py that gives an INI weapon's values to a weapon of ours,
on small rules and indexes of ours with made-up values."""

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

LISTS = 'actor_lists = ["VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n'

WEAPON_ROWS = """[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"

[[weapon]]
ini = "Range"
field = "Range"
conversion = "cells"

[[damage_warhead]]
ini = "Damage"
field = "Damage"
conversion = "integer"
"""

ROWS = """[[unit_weapon]]
actor = "tmagnet"
ini = "Primary"
weapon = "PullBeam"

[[unit_weapon]]
actor = "tmagnet"
ini = "Secondary"
weapon = "ShakeWave"

[[unit_weapon]]
actor = "tmagnet"
ini = "EliteSecondary"
weapon = "ShakeWaveE"
"""

MAPPING = LISTS + WEAPON_ROWS + ROWS

RULES = """[VehicleTypes]
1=TMAGNET

[TMAGNET]
Strength=200
Primary=TPULL
Secondary=TSHAKE

[TPULL]
ROF=40
Range=6
Damage=10
Warhead=TPULLWH

[TSHAKE]
ROF=90
Range=3
Damage=70
Warhead=TSHAKEWH

[TPULLWH]
Wall=no

[TSHAKEWH]
Wall=yes
"""


def _weapon() -> dict[str, Any]:
    """A weapon of ours with a reload, a reach and a damage warhead, with values the INI file has none of."""
    return _node(
        ReloadDelay=_node("50"),
        Range=_node("5c0"),
        **{"Warhead@1Dam": _node("SpreadDamage", Damage=_node("1"))},
    )


def _index(*weapons: str) -> str:
    """An index of ours with the magnet unit and the named weapons."""
    return json.dumps(
        {
            "actors": {"tmagnet": _node(Health=_node(HP=_node("100")))},
            "weapons": {name: _weapon() for name in weapons},
        }
    )


OURS = ("PullBeam", "ShakeWave", "ShakeWaveE")

# The values TPULL and TSHAKE give a weapon of ours.
PULLED = {"ReloadDelay": "40", "Range": "6c0", "Warhead@1Dam": ("SpreadDamage", {"Damage": "10"})}
SHAKEN = {"ReloadDelay": "90", "Range": "3c0", "Warhead@1Dam": ("SpreadDamage", {"Damage": "70"})}


def test_each_row_fills_its_weapon() -> None:
    """Each row gives the weapon of ours it names the values of the INI weapon its key names."""
    _, weapons, summary = _import_with(MAPPING, RULES, _index(*OURS))
    assert weapons["PullBeam"] == PULLED
    assert weapons["ShakeWave"] == SHAKEN
    assert "ShakeWaveE" not in weapons
    assert summary.unmatched_weapons == 0
    assert summary.unit_weapons == {"tpull": ("PullBeam",), "tshake": ("ShakeWave",)}
    assert summary.kept == [
        "[TMAGNET] EliteSecondary: missing, so ShakeWaveE keeps its values",
        "[TPULLWH] Verses: missing, so PullBeam keeps its hand-written Versus",
        "[TSHAKEWH] Verses: missing, so ShakeWave keeps its hand-written Versus",
    ]


def test_without_rows_nothing_is_filled() -> None:
    """Without the rows no weapon of ours is filled, and both INI weapons are unmatched."""
    _, weapons, summary = _import_with(LISTS + WEAPON_ROWS, RULES, _index(*OURS))
    assert weapons == {}
    assert summary.unmatched_weapons == 2


def test_a_missing_key_keeps_the_values() -> None:
    """A weapon of ours whose row's key the unit's section lacks keeps its own values."""
    rules = RULES.replace("Secondary=TSHAKE\n", "")
    assert rules != RULES
    _, weapons, summary = _import_with(MAPPING, rules, _index(*OURS))
    assert "ShakeWave" not in weapons
    assert weapons["PullBeam"] == PULLED
    assert summary.kept[0] == "[TMAGNET] Secondary: missing, so ShakeWave keeps its values"


def test_a_key_naming_no_weapon() -> None:
    """A weapon of ours whose row's key names no INI weapon keeps its own values."""
    rules = RULES.replace("Secondary=TSHAKE", "Secondary=TNONE")
    assert rules != RULES
    _, weapons, summary = _import_with(MAPPING, rules, _index(*OURS))
    assert "ShakeWave" not in weapons
    assert summary.kept[0] == ("[TMAGNET] Secondary=TNONE: no such weapon, so ShakeWave keeps its values")


def test_our_rules_without_the_weapon() -> None:
    """A row naming a weapon our rules lack is reported, and the other rows still fill theirs."""
    _, weapons, summary = _import_with(MAPPING, RULES, _index("PullBeam", "ShakeWaveE"))
    assert summary.kept[0] == "[[unit_weapon]] tmagnet Secondary: our rules have no weapon ShakeWave"
    assert weapons["PullBeam"] == PULLED


def test_a_unit_that_is_not_listed() -> None:
    """A unit the INI file's lists don't name fills none of the weapons its rows name."""
    rules = RULES.replace("1=TMAGNET", "1=TOTHER")
    assert rules != RULES
    _, weapons, summary = _import_with(MAPPING, rules, _index(*OURS))
    assert weapons == {}
    assert summary.kept == [
        "[[unit_weapon]] tmagnet Primary: no listed actor of ours, so PullBeam keeps its values",
        "[[unit_weapon]] tmagnet Secondary: no listed actor of ours, so ShakeWave keeps its values",
        "[[unit_weapon]] tmagnet EliteSecondary: no listed actor of ours, so ShakeWaveE keeps its values",
    ]


def test_a_namesake_fills_by_name() -> None:
    """A weapon of ours with a namesake in the INI file takes the namesake's values, not its row's."""
    rules = RULES + "\n[PULLBEAM]\nROF=25\nRange=2\nDamage=5\nWarhead=TPULLWH\n"
    assert rules != RULES
    _, weapons, summary = _import_with(MAPPING, rules, _index(*OURS))
    assert weapons["PullBeam"] == {
        "ReloadDelay": "25",
        "Range": "2c0",
        "Warhead@1Dam": ("SpreadDamage", {"Damage": "5"}),
    }
    assert summary.kept[0] == (
        "[TMAGNET] Primary: PullBeam has a namesake in the INI file, which fills it instead"
    )


def test_one_ini_weapon_fills_two_of_ours() -> None:
    """Two keys naming one INI weapon give its values to both weapons of ours their rows name."""
    mapping = MAPPING + '[[unit_weapon]]\nactor = "tmagnet"\nini = "ElitePrimary"\nweapon = "PullBeamE"\n'
    rules = RULES.replace("Primary=TPULL\n", "Primary=TPULL\nElitePrimary=TPULL\n")
    assert rules != RULES
    _, weapons, _ = _import_with(mapping, rules, _index(*OURS, "PullBeamE"))
    assert weapons["PullBeam"] == PULLED
    assert weapons["PullBeamE"] == PULLED


def test_a_weapon_matched_by_name_and_by_a_row() -> None:
    """An INI weapon fills both the weapon of ours with its name and the one a row names."""
    _, weapons, _ = _import_with(MAPPING, RULES, _index(*OURS, "TPull"))
    assert weapons["PullBeam"] == PULLED
    assert weapons["TPull"] == PULLED


def test_load_mapping_reads_the_rows() -> None:
    """The mapping table reads each row, in order."""
    rows = r.load_mapping(MAPPING).unit_weapon_rows
    assert rows == (
        r.UnitWeaponRow("tmagnet", "Primary", "PullBeam"),
        r.UnitWeaponRow("tmagnet", "Secondary", "ShakeWave"),
        r.UnitWeaponRow("tmagnet", "EliteSecondary", "ShakeWaveE"),
    )


@pytest.mark.parametrize(
    ("mapping", "message"),
    [
        (LISTS + WEAPON_ROWS + ROWS.replace('ini = "Primary"\n', "", 1), "missing ini"),
        (
            MAPPING + '[[unit_weapon]]\nactor = "tmagnet"\nini = "ElitePrimary"\nweapon = "pullbeam"\n',
            "unit_weapon row 4: pullbeam is filled by an earlier row",
        ),
    ],
)
def test_load_mapping_refuses_a_bad_row(mapping: str, message: str) -> None:
    """A row without its key, or a second row for one weapon of ours, is refused."""
    assert mapping != MAPPING
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(mapping)
