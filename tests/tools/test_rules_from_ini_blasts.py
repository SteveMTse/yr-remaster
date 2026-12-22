"""Tests for what tools/import/rules_from_ini.py makes of a weapon's prone share and of the shots it throws
from where it hits (docs/design/blasts.md), on small rules and indexes of ours with made-up values."""

from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import conversions as c
import rules_from_ini as r
from test_rules_from_ini import _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = r.load_mapping((ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8"))

DAMAGE = """actor_lists = []
damage_warheads = ["SpreadDamage"]

[[damage_warhead]]
ini = "Damage"
field = "Damage"
conversion = "integer"
"""

# The share a soldier takes lying down


def _damage_types(prone: str, ours: str | None) -> tuple[Any, list[str]]:
    """What the import makes of our weapon's damage types, `ours`, and what it says it kept."""
    warhead = _node("SpreadDamage", Damage=_node("1"))
    if ours is not None:
        warhead["nodes"]["DamageTypes"] = _node(ours)
    index = json.dumps({"actors": {}, "weapons": {"TGun": _node(**{"Warhead@1Dam": warhead})}})
    rules = f"[TGun]\nDamage=5\nWarhead=TWH\n\n[TWH]\nVerses={','.join(['100%'] * 11)}\n{prone}"
    _, weapons, summary = _import_with(DAMAGE, rules, index)
    return weapons["TGun"]["Warhead@1Dam"][1].get("DamageTypes"), summary.kept


@pytest.mark.parametrize(
    ("prone", "ours", "expected"),
    [
        (
            "ProneDamage=30%\n",
            "Prone70Percent, TriggerProne, FlameDeath",
            "Prone30Percent, TriggerProne, FlameDeath",
        ),
        ("ProneDamage=.4\n", "TriggerProne, Prone70Percent", "Prone40Percent, TriggerProne"),
        ("ProneDamage=150%\n", "TriggerProne", "Prone150Percent, TriggerProne"),
        ("ProneDamage=60%\n", None, "Prone60Percent"),
        ("", "Prone70Percent, TriggerProne", "Prone100Percent, TriggerProne"),
        ("", "TriggerProne", None),
        ("", None, None),
    ],
)
def test_the_prone_share_is_the_damage_type_that_soldiers_know(
    prone: str, ours: str | None, expected: str
) -> None:
    """The files' share takes the place of ours; a warhead that names none does its whole damage."""
    assert _damage_types(prone, ours) == (expected, [])


@pytest.mark.parametrize("prone", ["55%", "-10%", "210%", "half"])
def test_a_share_that_no_damage_type_is_for_is_kept_and_reported(prone: str) -> None:
    damage_types, kept = _damage_types(f"ProneDamage={prone}\n", "Prone70Percent")
    assert damage_types is None
    assert len(kept) == 1
    assert kept[0].startswith(f"[TWH] ProneDamage={prone}: ")


def test_our_soldiers_know_every_damage_type_that_the_import_can_give() -> None:
    """One that they didn't know would do its whole damage without a word."""
    defaults = (ROOT / "mods" / "yr" / "rules" / "defaults.yaml").read_text(encoding="utf-8")
    known = dict(re.findall(r"^\t\t\t(Prone\d+Percent): (\d+)$", defaults, re.MULTILINE))
    shares = range(0, c.MOST_PRONE_SHARE + 1, c.PRONE_STEP)
    assert known == {c.prone_type(f"{share}%"): str(share) for share in shares}


def test_a_spread_is_one_from_where_two_soldiers_in_a_cell_stand_apart() -> None:
    """The least that reaches from one to the other falls off, and is measured from where they stand."""
    index = {"actors": {}, "weapons": {"TGun": _node(**{"Warhead@1Dam": _node("SpreadDamage")})}}
    rules = "[TGun]\nDamage=5\nWarhead=TWH\n\n[TWH]\nCellSpread=0.36\nPercentAtMax=.4\n"
    mapping = DAMAGE.replace("\n\n", '\nspread_warheads = ["SpreadDamage"]\n\n', 1)
    _, weapons, _ = _import_with(mapping, rules, json.dumps(index))
    warhead = weapons["TGun"]["Warhead@1Dam"][1]
    assert (warhead["Range"], warhead["Falloff"]) == ("0, 0c368", "100, 40")
    assert warhead["DamageCalculationType"] == "ClosestTargetablePosition"


def test_a_warhead_that_spreads_and_does_no_damage_is_refused() -> None:
    with pytest.raises(r.RulesImportError, match="spread_warheads not in damage_warheads: Berserk"):
        r.load_mapping(DAMAGE.replace("\n\n", '\nspread_warheads = ["Berserk", "SpreadDamage"]\n\n', 1))


# Shots thrown from where a weapon hits

SHRAPNEL = (
    DAMAGE
    + """
[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"

[[shrapnel]]
weapon = "TBeam"
thrown = "TShard"

[[shrapnel]]
weapon = "TShard"
thrown = "TSplinter"
"""
)

BREAKING = """[TBeam]
ROF=60
Warhead=TNone
Projectile=TBeamShot

[TBeamShot]
ShrapnelWeapon=TFirst
ShrapnelCount=7

[TFirst]
ROF=33
Warhead=TNone
Projectile=TFirstShot

[TFirstShot]
ShrapnelWeapon=TSecond
ShrapnelCount=2

[TSecond]
ROF=44
Warhead=TNone
Projectile=TPlain

[TPlain]
Speed=9
"""


def _thrower(count: str = "1") -> dict[str, Any]:
    return _node(ReloadDelay=_node("1"), **{"Warhead@Shrapnel": _node("Shrapnel", Count=_node(count))})


OURS = {"TBeam": _thrower(), "TShard": _thrower(), "TSplinter": _node(ReloadDelay=_node("1"))}


def _broken(rules: str, weapons: dict[str, Any] | None = None) -> tuple[Any, r.ImportSummary]:
    index = json.dumps({"actors": {}, "weapons": OURS if weapons is None else weapons})
    _, weapon_tree, summary = _import_with(SHRAPNEL, rules, index)
    return weapon_tree, summary


def _count(count: str) -> dict[str, Any]:
    return {"Warhead@Shrapnel": ("Shrapnel", {"Count": count})}


def test_what_a_weapon_throws_is_filled_by_the_weapon_its_projectile_names() -> None:
    """A row's thrower may be what an earlier row fills."""
    weapons, summary = _broken(BREAKING)
    assert weapons == {
        "TBeam": {"ReloadDelay": "60", **_count("7")},
        "TShard": {"ReloadDelay": "33", **_count("2")},
        "TSplinter": {"ReloadDelay": "44"},
    }
    assert summary.kept == []


def test_two_weapons_may_throw_the_same() -> None:
    mapping = SHRAPNEL.replace('weapon = "TShard"', 'weapon = "TOther"')
    rules = BREAKING.replace("[TFirst]", "[TOther]\nROF=70\nWarhead=TNone\nProjectile=TBeamShot\n\n[TFirst]")
    mapping = mapping.replace('thrown = "TSplinter"', 'thrown = "TShard"')
    index = json.dumps({"actors": {}, "weapons": {**OURS, "TOther": _thrower()}})
    _, weapons, summary = _import_with(mapping, rules, index)
    assert weapons["TOther"] == {"ReloadDelay": "70", **_count("7")}
    assert weapons["TShard"]["ReloadDelay"] == "33"
    assert summary.kept == []


def test_a_weapon_that_two_throwers_fill_differently_keeps_the_first() -> None:
    mapping = SHRAPNEL.replace('weapon = "TShard"', 'weapon = "TOther"').replace(
        'thrown = "TSplinter"', 'thrown = "TShard"'
    )
    rules = BREAKING.replace("[TFirst]", "[TOther]\nWarhead=TNone\nProjectile=TFirstShot\n\n[TFirst]")
    index = json.dumps({"actors": {}, "weapons": {**OURS, "TOther": _thrower()}})
    _, weapons, summary = _import_with(mapping, rules, index)
    assert weapons["TShard"]["ReloadDelay"] == "33"
    assert summary.kept == ["[[shrapnel]] TOther: TShard is filled by [TFirst], not by [TSecond]"]


@pytest.mark.parametrize(
    "gone", ["Projectile=TFirstShot\n", "ShrapnelWeapon=TSecond\n", "[TSecond]\nROF=44\nWarhead=TNone\n"]
)
def test_a_thrower_whose_files_name_nothing_thrown_leaves_it_as_it_is(gone: str) -> None:
    rules = BREAKING.replace(gone, "")
    assert rules != BREAKING
    weapons, summary = _broken(rules)
    assert "TSplinter" not in weapons
    message = "[[shrapnel]] TShard: the files have nothing that it throws, so TSplinter keeps its values"
    assert message in summary.kept


@pytest.mark.parametrize("missing", ["TShard", "TSplinter"])
def test_a_weapon_that_our_rules_lack_is_reported(missing: str) -> None:
    _, summary = _broken(BREAKING, {name: node for name, node in OURS.items() if name != missing})
    assert f"[[shrapnel]] TShard: our rules have no weapon {missing}" in summary.kept


def test_a_projectile_without_a_count_keeps_ours_and_says_so() -> None:
    weapons, summary = _broken(BREAKING.replace("ShrapnelCount=7\n", ""))
    assert weapons["TBeam"] == {"ReloadDelay": "60"}
    assert summary.kept == ["[TBeam]: its projectile says nothing of shrapnel, so TBeam keeps its count"]


@pytest.mark.parametrize("count", ["0", "-1", "many"])
def test_a_count_below_one_is_kept_and_reported(count: str) -> None:
    """The original has rules of its own for them, which ours doesn't have."""
    weapons, summary = _broken(BREAKING.replace("ShrapnelCount=7", f"ShrapnelCount={count}"))
    assert weapons["TBeam"] == {"ReloadDelay": "60"}
    assert len(summary.kept) == 1
    assert summary.kept[0].startswith(f"[TBeamShot] ShrapnelCount={count}: ")


def test_a_thrower_with_two_rows_is_refused() -> None:
    twice = SHRAPNEL + '\n[[shrapnel]]\nweapon = "tbeam"\nthrown = "TShard"\n'
    with pytest.raises(r.RulesImportError, match="tbeam has an earlier row"):
        r.load_mapping(twice)


def test_the_committed_rows_are_the_prism_and_elite_tesla_weapons() -> None:
    assert COMMITTED.shrapnel_rows == (
        r.ShrapnelRow("Comet", "PrismShard"),
        r.ShrapnelRow("SuperComet", "PrismShardE"),
        r.ShrapnelRow("PrismShardE", "PrismShard"),
        r.ShrapnelRow("ElectricBoltE", "TeslaLeap"),
        r.ShrapnelRow("TankBoltE", "TeslaLeap"),
    )


@pytest.mark.parametrize("weapon", ["ApocExplode", "KirovExplode", "DerrickExplode"])
def test_the_committed_table_fills_what_goes_off_when_its_carrier_dies(weapon: str) -> None:
    assert weapon in {row.weapon for row in COMMITTED.unit_weapon_rows}
