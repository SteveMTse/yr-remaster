"""Tests for the gas rows of tools/import/rules_from_ini.py: a gas weapon's puffs and the weapon they
pulse take the particle an animation of the art spawns (M4g), on small rules of ours."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import conversions
import rules_from_ini as r
from ini import parse_ini
from test_rules_from_ini import _node, _plain

MAPPING = """\
actor_lists = ["InfantryTypes"]
damage_warheads = ["CellDamage"]

[[damage_warhead]]
ini = "Damage"
field = "Damage"
conversion = "integer"

[[gas]]
animation = "[General] TPuffKey"
link = 1
weapon = "TCloud"
pulse = "TPuff"

[[gas]]
animation = "[General] TPuffKey"
link = 2
weapon = "TCloudLate"
pulse = "TPuffLate"
"""

ART = "[TPUFFANIM]\nSpawnsParticle=TGasA\nNumParticles=3\n"

# The rules key names the art's animation; the key and the animation have different names, so that a row read
# as the animation's own name would fail.
RULES = """\
[General]
WindDirection=2
TPuffKey=TPUFFANIM

[TGasA]
BehavesLike=Gas
Image=tpuffa
StartFrame=1
EndStateAI=8
StateAIAdvance=2
DeleteOnStateLimit=yes
MaxEC=30
MaxDC=6
WindEffect=1
Damage=7
Warhead=TGasWH
NextParticle=TGasB

[TGasB]
BehavesLike=Gas
Image=tpuffb
EndStateAI=4
StateAIAdvance=3
MaxEC=20
MaxDC=5
Damage=3
Warhead=TGasWH

[TGasWH]
Verses=100%,90%,80%,70%,60%,50%,40%,30%,20%,10%,0%
"""

VERSUS: dict[str, str] = {
    "None": "100",
    "Flak": "90",
    "Plate": "80",
    "Light": "70",
    "Medium": "60",
    "Heavy": "50",
    "Wood": "40",
    "Steel": "30",
    "Concrete": "20",
    "Drone": "10",
    "Rocket": "0",
}

WEAPONS: dict[str, Any] = {
    "TCloud": _node(
        **{
            "Warhead@2Gas": _node(
                "SpawnGas", Count=_node("4"), Lifetime=_node("80"), PulseInterval=_node("10")
            )
        }
    ),
    "TCloudLate": _node(
        **{"Warhead@1Gas": _node("SpawnGas", Lifetime=_node("40"), PulseInterval=_node("10"))}
    ),
    "TPuff": _node(**{"Warhead@1Dam": _node("CellDamage", Damage=_node("10"))}),
    "TPuffLate": _node(**{"Warhead@1Dam": _node("CellDamage", Damage=_node("10"))}),
}


def _import(
    rules: str = RULES, weapons: dict[str, Any] | None = None, art: str = ART
) -> tuple[dict[str, Any], r.ImportSummary]:
    text = json.dumps({"actors": {}, "weapons": weapons if weapons is not None else WEAPONS})
    _, index_weapons = r.index_from_json(text)
    tree: dict[str, Any] = {}
    summary = r.ImportSummary()
    r.import_gas(
        parse_ini(rules, "rulesmd.ini"),
        parse_ini(art, "artmd.ini"),
        r.load_mapping(MAPPING),
        index_weapons,
        tree=tree,
        summary=summary,
        string_keys=frozenset(),
    )
    return _plain(tree), summary


def test_spawned_particle_fills_the_gas_warhead() -> None:
    tree, _ = _import()
    assert tree["TCloud"]["Warhead@2Gas"] == (
        "SpawnGas",
        {
            "Lifetime": "30",
            "PulseInterval": "6",
            "MaxLifetime": "14",
            "Count": "3",
            "Wind": conversions.gas_wind("2", "1"),
        },
    )


def test_particle_left_behind_fills_the_late_gas_warhead() -> None:
    tree, _ = _import()
    assert tree["TCloudLate"]["Warhead@1Gas"] == (
        "SpawnGas",
        {
            "Lifetime": "20",
            "PulseInterval": "5",
            "MaxLifetime": "0",
        },
    )


def test_without_a_wind_effect_the_summary_keeps_a_note() -> None:
    _, summary = _import()
    notes = [note for note in summary.kept if note.startswith("[TGasB]")]
    assert len(notes) == 1


def test_each_pulse_takes_its_particles_damage_and_verses() -> None:
    tree, _ = _import()
    assert tree["TPuff"]["Warhead@1Dam"] == ("CellDamage", {"Damage": "7", "Versus": VERSUS})
    assert tree["TPuffLate"]["Warhead@1Dam"] == ("CellDamage", {"Damage": "3", "Versus": VERSUS})


def test_both_rows_are_counted() -> None:
    _, summary = _import()
    assert summary.gases == 2
    assert summary.weapons == 4


def test_names_are_matched_ignoring_case() -> None:
    tree, _ = _import(weapons={key.upper(): value for key, value in WEAPONS.items()})
    assert "TCLOUD" in tree
    assert "TCloud" not in tree


@pytest.mark.parametrize(("missing", "row"), [("TCloudLate", "TCloudLate"), ("TPuff", "TCloud")])
def test_a_row_whose_weapon_is_missing_is_reported(missing: str, row: str) -> None:
    """Both weapons of a row are ours. With one missing the row fills neither, and the import says so, since
    the gas would otherwise keep its hand-written numbers and nobody would hear of it."""
    weapons = {key: value for key, value in WEAPONS.items() if key != missing}
    tree, summary = _import(weapons=weapons)
    assert set(tree) == {"TCloud", "TPuff", "TCloudLate", "TPuffLate"} - {row, row.replace("Cloud", "Puff")}
    reported = [entry for entry in summary.kept if entry.startswith("[[gas]]")]
    assert reported == [f"[[gas]] {row}: our rules have no weapon {missing}"]
    assert summary.unmatched_weapons == 0
    assert (summary.gases, summary.weapons) == (1, 2)


def test_a_row_whose_animation_is_no_rules_key_is_refused() -> None:
    """A gas row names its animation by the rules key that names it, never by the animation's own name."""
    mapping = MAPPING.replace('animation = "[General] TPuffKey"', 'animation = "TPUFFANIM"', 1)
    with pytest.raises(
        r.RulesImportError,
        match=r"^mapping: gas row 1: animation: expected a rules key as \[Section\] Key, found 'TPUFFANIM'$",
    ):
        r.load_mapping(mapping)


@pytest.mark.parametrize("link", ["0", "3", "true", '"1"', "1.0"])
def test_a_row_whose_link_is_neither_particle_is_refused(link: str) -> None:
    """A gas row's link is 1, the particle its animation spawns, or 2, the one that particle leaves behind:
    TOML's booleans, strings and floats are refused, though Python takes a boolean and 1.0 for 1."""
    mapping = MAPPING.replace("link = 1", f"link = {link}", 1)
    with pytest.raises(r.RulesImportError, match=r"^mapping: gas row 1: link must be 1 or 2$"):
        r.load_mapping(mapping)


def test_gas_weapon_with_two_spawn_gas_warheads_is_refused() -> None:
    nodes = {**WEAPONS["TCloud"]["nodes"], "Warhead@3Gas": _node("SpawnGas")}
    weapons = {**WEAPONS, "TCloud": {**WEAPONS["TCloud"], "nodes": nodes}}
    with pytest.raises(r.RulesImportError, match="expected one SpawnGas warhead, found 2"):
        _import(weapons=weapons)


@pytest.mark.parametrize("art", ["[TPUFFANIM]\nNumParticles=3\n", "[TOTHER]\nNumParticles=3\n"])
def test_gas_animation_that_cannot_be_followed_is_refused(art: str) -> None:
    with pytest.raises(r.RulesImportError, match=r"^gas TCloud: "):
        _import(art=art)


def test_gas_particle_that_is_not_gas_is_refused() -> None:
    old = "BehavesLike=Gas\nImage=tpuffa"
    assert old in RULES
    rules = RULES.replace(old, "BehavesLike=Smoke\nImage=tpuffa")
    with pytest.raises(r.RulesImportError, match=r"^gas TCloud: "):
        _import(rules=rules)


def test_gas_wind_effect_too_strong_is_refused() -> None:
    old = "WindEffect=1"
    assert old in RULES
    rules = RULES.replace(old, f"WindEffect={conversions.MAX_WIND_EFFECT + 1}")
    with pytest.raises(r.RulesImportError, match="WindEffect"):
        _import(rules=rules)


def test_gas_without_wind_direction_gets_no_wind() -> None:
    old = "WindDirection=2"
    assert old in RULES
    rules = RULES.replace(old, "Rocks=2")
    tree, _ = _import(rules=rules)
    assert "Wind" not in tree["TCloud"]["Warhead@2Gas"][1]
    assert "Wind" not in tree["TCloudLate"]["Warhead@1Gas"][1]


def test_gas_pulse_without_damage_warhead_takes_nothing() -> None:
    pulse = {**WEAPONS["TPuff"], "nodes": {"Warhead@1Eff": _node("CreateEffect")}}
    weapons = {**WEAPONS, "TPuff": pulse}
    tree, summary = _import(weapons=weapons)
    assert "TPuff" not in tree
    assert summary.without_one_damage_warhead == 1
    assert tree["TCloud"]["Warhead@2Gas"][0] == "SpawnGas"


# The rows of a puff's life and pulse, each as the fixture gives it, with the warhead field it fills.
LIFE_ROWS = [("MaxEC=30", "Lifetime"), ("MaxDC=6", "PulseInterval")]


@pytest.mark.parametrize(("old", "field"), LIFE_ROWS)
def test_a_puff_life_or_pulse_below_a_tick_is_left_out_and_reported(old: str, field: str) -> None:
    key = old.partition("=")[0]
    assert old in RULES
    tree, summary = _import(rules=RULES.replace(old, f"{key}=0"))
    assert field not in tree["TCloud"]["Warhead@2Gas"][1]
    assert sum(note.startswith(f"[TGasA] {key}=0:") for note in summary.kept) == 1


@pytest.mark.parametrize(("old", "field"), LIFE_ROWS)
def test_a_puff_life_or_pulse_of_a_tick_is_written(old: str, field: str) -> None:
    key = old.partition("=")[0]
    assert old in RULES
    tree, summary = _import(rules=RULES.replace(old, f"{key}=1"))
    assert tree["TCloud"]["Warhead@2Gas"][1][field] == "1"
    assert not any(note.startswith(f"[TGasA] {key}") for note in summary.kept)


@pytest.mark.parametrize(("old", "field"), LIFE_ROWS)
def test_a_puff_life_or_pulse_the_particle_leaves_out_is_the_weapons_own(old: str, field: str) -> None:
    key = old.partition("=")[0]
    assert f"{old}\n" in RULES
    tree, summary = _import(rules=RULES.replace(f"{old}\n", ""))
    assert field not in tree["TCloud"]["Warhead@2Gas"][1]
    assert not any(note.startswith(f"[TGasA] {key}") for note in summary.kept)


def test_a_wind_direction_out_of_range_is_refused_as_the_wind_direction() -> None:
    old = "WindDirection=2"
    assert old in RULES
    with pytest.raises(r.RulesImportError, match=r"^\[General\] WindDirection: "):
        _import(rules=RULES.replace(old, "WindDirection=99"))


def test_a_wind_effect_out_of_range_is_refused_as_the_particles_wind_effect() -> None:
    old = "WindEffect=1"
    assert old in RULES
    with pytest.raises(r.RulesImportError, match=r"^\[TGasA\] WindEffect: "):
        _import(rules=RULES.replace(old, f"WindEffect={conversions.MAX_WIND_EFFECT + 1}"))
