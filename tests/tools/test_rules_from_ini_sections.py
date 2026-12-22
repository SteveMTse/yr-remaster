"""Tests for the import rows that read other sections than [General] (D-096, D-192): the psychic reveal's
camera, the genetic mutator's blast and the engine's own weapons, on small rules and indexes of ours."""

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

LISTS = (
    'actor_lists = ["InfantryTypes", "BuildingTypes"]\ndamage_warheads = ["SpreadDamage", "TargetDamage"]\n'
)
DAMAGE = '[[damage_warhead]]\nini = "Damage"\nfield = "Damage"\nconversion = "integer"\n'

REVEAL_FIELDS = 'ini = "TRevealRadius"\ntrait = "RevealsShroud"\nfield = "Range"\nconversion = "cells"\n'
REVEAL = '[[general]]\nsection = "CombatDamage"\nactor = "tcamera"\n' + REVEAL_FIELDS

SENSOR = """\
[BuildingTypes]
1=TSENSOR

[TSENSOR]
Strength=600

[CombatDamage]
TRevealRadius=7.5

[General]
TRevealRadius=3
"""

MUTATOR = (
    '[[general_weapon]]\nsection = "SpecialWeapons"\nprefix = "TMutate"\nweapon = "TMutateBlast"\n'
    'spread = true\nrequires_flag = "TMutateBlasts"\n'
)

MUTATION = """\
[General]
TMutateBlasts=yes

[SpecialWeapons]
TMutateWarhead=TMUTWH
TMutateDamage=777

[TMUTWH]
CellSpread=2.5
PercentAtMax=0.25
Verses=10%,20%,30%,40%,50%,60%,70%,80%,90%,100%,5%
"""

TMUTWH_VERSES = {
    "None": "10", "Flak": "20", "Plate": "30", "Light": "40", "Medium": "50", "Heavy": "60",
    "Wood": "70", "Steel": "80", "Concrete": "90", "Drone": "100", "Rocket": "5",
}  # fmt: skip

KEPT_MUTATOR = "TMutateBlast keeps its hand-written Range and Falloff"


def _sensor_index(**extra: Any) -> str:
    """The camera, which no list maps, and the sensor, which BuildingTypes maps: both reveal the shroud."""
    actors = {
        "tcamera": _node(RevealsShroud=_node(Range=_node("10c0"))),
        "tsensor": _node(RevealsShroud=_node(Range=_node("6c0"))),
        **extra,
    }
    return json.dumps({"actors": actors, "weapons": {}})


def _mutator_index() -> str:
    warhead = _node("SpreadDamage", Damage=_node("10000"), Range=_node("0, 1c0"), Falloff=_node("100, 50"))
    return json.dumps({"actors": {}, "weapons": {"TMutateBlast": _node(**{"Warhead@1Dam": warhead})}})


def _without(rules: str, line: str) -> str:
    assert rules.count(line + "\n") == 1
    return rules.replace(line + "\n", "")


def _mutator_warhead(weapon_tree: dict[str, Any]) -> dict[str, Any]:
    """The fields written to the blast's damage warhead, after checking that its type was kept."""
    warhead_type, fields = weapon_tree["TMutateBlast"]["Warhead@1Dam"]
    assert warhead_type == "SpreadDamage"
    return dict(fields)


# [[general]]: section and actor


def test_a_row_with_an_actor_sets_only_that_actor_from_its_section() -> None:
    actor_tree, _, summary = _import_with(LISTS + REVEAL, SENSOR, _sensor_index())
    assert actor_tree == {"tcamera": {"RevealsShroud": {"Range": "7c512"}}}
    assert (summary.values, summary.changed, summary.kept) == (1, 1, [])


def test_a_row_without_a_section_reads_general() -> None:
    mapping = LISTS + '[[general]]\nactor = "tcamera"\n' + REVEAL_FIELDS
    actor_tree, _, _ = _import_with(mapping, SENSOR, _sensor_index())
    assert actor_tree == {"tcamera": {"RevealsShroud": {"Range": "3c0"}}}


def test_a_row_without_an_actor_sets_every_mapped_actor_with_the_trait_from_its_section() -> None:
    mapping = LISTS + '[[general]]\nsection = "CombatDamage"\n' + REVEAL_FIELDS
    actor_tree, _, _ = _import_with(mapping, SENSOR, _sensor_index())
    assert actor_tree == {"tsensor": {"RevealsShroud": {"Range": "7c512"}}}


def test_a_row_with_an_actor_and_a_trait_it_needs_sets_an_actor_that_has_both() -> None:
    mapping = LISTS + REVEAL.replace('actor = "tcamera"', 'actor = "tlens"') + 'with_trait = "Lens"\n'
    lens = _node(RevealsShroud=_node(Range=_node("10c0")), Lens=_node())
    actor_tree, _, summary = _import_with(mapping, SENSOR, _sensor_index(tlens=lens))
    assert actor_tree == {"tlens": {"RevealsShroud": {"Range": "7c512"}}}
    assert (summary.values, summary.changed, summary.kept) == (1, 1, [])


def test_a_row_with_an_actor_that_lacks_the_trait_it_needs_sets_nothing_and_says_so() -> None:
    mapping = LISTS + REVEAL + 'with_trait = "Lens"\n'
    actor_tree, _, summary = _import_with(mapping, SENSOR, _sensor_index())
    assert actor_tree == {}
    assert summary.kept == ["tcamera: no Lens, so [CombatDamage] TRevealRadius sets nothing"]


def test_a_missing_section_keeps_the_actor_hand_written_and_says_so() -> None:
    rules = SENSOR[: SENSOR.index("[CombatDamage]")]
    actor_tree, _, summary = _import_with(LISTS + REVEAL, rules, _sensor_index())
    assert actor_tree == {}
    assert summary.kept == [
        "[CombatDamage]: missing, so tcamera's RevealsShroud keeps its hand-written Range"
    ]


def test_a_missing_section_without_an_actor_keeps_every_trait_hand_written_and_says_so() -> None:
    mapping = LISTS + '[[general]]\nsection = "CombatDamage"\n' + REVEAL_FIELDS
    rules = SENSOR[: SENSOR.index("[CombatDamage]")]
    _, _, summary = _import_with(mapping, rules, _sensor_index())
    assert summary.kept == ["[CombatDamage]: missing, so every RevealsShroud keeps its hand-written Range"]


def test_a_missing_key_keeps_the_actor_hand_written_and_says_so() -> None:
    rules = SENSOR.replace("TRevealRadius=7.5", "TOther=7.5")
    actor_tree, _, summary = _import_with(LISTS + REVEAL, rules, _sensor_index())
    assert actor_tree == {}
    assert summary.kept == [
        "[CombatDamage] TRevealRadius: missing, so tcamera's RevealsShroud keeps its hand-written Range"
    ]


def test_an_actor_the_rules_lack_is_reported() -> None:
    mapping = LISTS + REVEAL.replace('actor = "tcamera"', 'actor = "tnothing"')
    actor_tree, _, summary = _import_with(mapping, SENSOR, _sensor_index())
    assert actor_tree == {}
    assert summary.kept == ["tnothing: no such actor, so [CombatDamage] TRevealRadius sets nothing"]


def test_an_actor_without_the_trait_is_reported() -> None:
    mapping = LISTS + REVEAL.replace('actor = "tcamera"', 'actor = "tbare"')
    actor_tree, _, summary = _import_with(mapping, SENSOR, _sensor_index(tbare=_node(Health=_node())))
    assert actor_tree == {}
    assert summary.kept == ["tbare: no RevealsShroud, so [CombatDamage] TRevealRadius sets nothing"]


def test_an_unreadable_value_is_kept_and_reported() -> None:
    rules = SENSOR.replace("TRevealRadius=7.5", "TRevealRadius=wide")
    actor_tree, _, summary = _import_with(LISTS + REVEAL, rules, _sensor_index())
    assert actor_tree == {}
    assert len(summary.kept) == 1
    assert summary.kept[0].startswith("[CombatDamage] TRevealRadius=wide: ")


@pytest.mark.parametrize("key", ["section", "actor"])
def test_a_section_or_actor_that_isnt_text_is_refused(key: str) -> None:
    mapping = LISTS + f"[[general]]\n{key} = 3\n" + REVEAL_FIELDS
    with pytest.raises(r.RulesImportError, match=f"{key} must be a non-empty string"):
        r.load_mapping(mapping)


# [[general_weapon]]: section, fixed_damage, spread and requires_flag


def test_the_weapon_takes_its_warheads_spread_falloff_and_verses_from_the_section_named() -> None:
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, MUTATION, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {
        "Damage": "777",
        "Range": "0, 2c512",
        "Falloff": "100, 25",
        "Versus": TMUTWH_VERSES,
    }
    assert (summary.weapons, summary.kept) == (1, [])


def test_a_section_without_the_weapons_damage_keeps_it_and_says_so() -> None:
    rules = _without(MUTATION, "TMutateDamage=777")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {
        "Range": "0, 2c512",
        "Falloff": "100, 25",
        "Versus": TMUTWH_VERSES,
    }
    assert summary.kept == [
        "[SpecialWeapons] TMutateDamage: missing, so TMutateBlast keeps its hand-written Damage"
    ]


def test_a_damage_that_the_engine_fixes_is_neither_read_nor_missed() -> None:
    mapping = LISTS + DAMAGE + MUTATOR + "fixed_damage = true\n"
    for rules in (MUTATION, _without(MUTATION, "TMutateDamage=777")):
        _, weapon_tree, summary = _import_with(mapping, rules, _mutator_index())
        assert _mutator_warhead(weapon_tree) == {
            "Range": "0, 2c512",
            "Falloff": "100, 25",
            "Versus": TMUTWH_VERSES,
        }
        assert summary.kept == []


def test_a_row_without_spread_takes_only_the_verses() -> None:
    mapping = LISTS + DAMAGE + MUTATOR.replace("spread = true\n", "")
    _, weapon_tree, _ = _import_with(mapping, MUTATION, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {"Damage": "777", "Versus": TMUTWH_VERSES}


def test_a_warhead_without_a_spread_keeps_its_range_and_falloff_and_says_so() -> None:
    rules = _without(MUTATION, "CellSpread=2.5")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {"Damage": "777", "Versus": TMUTWH_VERSES}
    assert summary.kept == [f"[TMUTWH] CellSpread: missing, so {KEPT_MUTATOR}"]


def test_a_warhead_without_verses_keeps_its_versus_and_says_so() -> None:
    rules = _without(MUTATION, "Verses=10%,20%,30%,40%,50%,60%,70%,80%,90%,100%,5%")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {"Damage": "777", "Range": "0, 2c512", "Falloff": "100, 25"}
    assert summary.kept == ["[TMUTWH] Verses: missing, so TMutateBlast keeps its hand-written Versus"]


def test_a_warhead_without_a_section_keeps_what_it_would_give_and_says_so() -> None:
    rules = MUTATION[: MUTATION.index("[TMUTWH]")]
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {"Damage": "777"}
    assert summary.kept == [
        "[TMUTWH]: missing, so TMutateBlast keeps its hand-written Versus",
        f"[TMUTWH]: missing, so {KEPT_MUTATOR}",
    ]


@pytest.mark.parametrize(
    ("row", "fields"),
    [(MUTATOR, "Versus, Range and Falloff"), (_without(MUTATOR, "spread = true"), "Versus")],
)
def test_a_weapon_whose_warhead_has_no_name_keeps_it_hand_written_and_says_so(row: str, fields: str) -> None:
    rules = MUTATION.replace("TMutateWarhead=TMUTWH", "TOtherWarhead=TMUTWH")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + row, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {"Damage": "777"}
    assert summary.kept == [f"TMutateBlast: the files name no warhead, so it keeps its hand-written {fields}"]


def test_a_warhead_without_a_share_at_its_edge_does_full_damage_there() -> None:
    rules = _without(MUTATION, "PercentAtMax=0.25")
    _, weapon_tree, _ = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree)["Falloff"] == "100, 100"


def test_a_share_written_as_a_percentage_is_read_as_one() -> None:
    rules = MUTATION.replace("PercentAtMax=0.25", "PercentAtMax=40%")
    _, weapon_tree, _ = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree)["Falloff"] == "100, 40"


def test_a_spread_of_no_cells_is_kept_and_reported() -> None:
    rules = MUTATION.replace("CellSpread=2.5", "CellSpread=0")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {"Damage": "777", "Versus": TMUTWH_VERSES}
    assert summary.kept == [f"[TMUTWH] CellSpread=0: no spread, so {KEPT_MUTATOR}"]


@pytest.mark.parametrize(
    ("line", "bad"), [("CellSpread=2.5", "CellSpread=wide"), ("PercentAtMax=0.25", "PercentAtMax=most")]
)
def test_an_unreadable_spread_or_share_keeps_both_and_is_reported(line: str, bad: str) -> None:
    _, weapon_tree, summary = _import_with(
        LISTS + DAMAGE + MUTATOR, MUTATION.replace(line, bad), _mutator_index()
    )
    assert _mutator_warhead(weapon_tree) == {"Damage": "777", "Versus": TMUTWH_VERSES}
    assert len(summary.kept) == 1
    assert summary.kept[0].startswith(f"[TMUTWH] {bad}: ")


def test_a_flag_that_chooses_another_mode_keeps_the_weapon_and_says_so() -> None:
    rules = MUTATION.replace("TMutateBlasts=yes", "TMutateBlasts=no")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert weapon_tree == {}
    assert summary.kept == [
        "[General] TMutateBlasts=no: the files choose a mode that TMutateBlast doesn't play, "
        "so it keeps its hand-written values"
    ]


def test_a_missing_flag_keeps_the_weapon_and_says_so() -> None:
    rules = _without(MUTATION, "TMutateBlasts=yes")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert weapon_tree == {}
    assert summary.kept == [
        "[General] TMutateBlasts: missing, so the files choose no mode and "
        "TMutateBlast keeps its hand-written values"
    ]


def test_rules_without_a_general_section_keep_the_weapon_and_say_so() -> None:
    rules = _without(_without(MUTATION, "TMutateBlasts=yes"), "[General]")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert weapon_tree == {}
    assert summary.kept == [
        "[General] TMutateBlasts: missing, so the files choose no mode and "
        "TMutateBlast keeps its hand-written values"
    ]


def test_a_flag_that_is_not_a_boolean_keeps_the_weapon_and_says_so() -> None:
    rules = MUTATION.replace("TMutateBlasts=yes", "TMutateBlasts=maybe")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert weapon_tree == {}
    assert summary.kept == [
        "[General] TMutateBlasts=maybe: not a boolean, so the files choose no mode and "
        "TMutateBlast keeps its hand-written values"
    ]


def test_a_flag_whose_value_has_a_space_and_a_capital_imports_the_weapon() -> None:
    rules = MUTATION.replace("TMutateBlasts=yes", "TMutateBlasts= Yes")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree)["Range"] == "0, 2c512"
    assert summary.kept == []


def test_a_row_without_a_requires_flag_imports_whatever_general_holds() -> None:
    rules = MUTATION.replace("TMutateBlasts=yes", "TMutateBlasts=no")
    row = _without(MUTATOR, 'requires_flag = "TMutateBlasts"')
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + row, rules, _mutator_index())
    assert _mutator_warhead(weapon_tree)["Range"] == "0, 2c512"
    assert summary.kept == []


def test_a_missing_section_keeps_the_weapon_and_says_so() -> None:
    rules = MUTATION.replace("[SpecialWeapons]\nTMutateWarhead=TMUTWH\nTMutateDamage=777\n", "")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + MUTATOR, rules, _mutator_index())
    assert weapon_tree == {}
    assert summary.kept == [
        "[SpecialWeapons]: missing, so TMutateBlast keeps its hand-written damage and Versus"
    ]


@pytest.mark.parametrize(("key", "value", "message"), [
    ("spread", '"yes"', "spread must be true or false"),
    ("fixed_damage", "1", "fixed_damage must be true or false"),
    ("requires_flag", "1", "requires_flag must be a non-empty string"),
    ("section", '""', "section must be a non-empty string"),
])  # fmt: skip
def test_a_general_weapon_row_that_cant_be_read_is_refused(key: str, value: str, message: str) -> None:
    mapping = (
        LISTS + '[[general_weapon]]\nprefix = "TMutate"\nweapon = "TMutateBlast"\n' + f"{key} = {value}\n"
    )
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(mapping)


# [[engine_weapon]]

ENGINE_BLAST = '[[engine_weapon]]\nweapon = "TMutateBlast"\nwarhead = "TMUTWH"\n'


def test_an_engines_weapon_takes_its_warheads_verses_spread_and_falloff_and_keeps_its_damage() -> None:
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + ENGINE_BLAST, MUTATION, _mutator_index())
    assert _mutator_warhead(weapon_tree) == {
        "Range": "0, 2c512",
        "Falloff": "100, 25",
        "Versus": TMUTWH_VERSES,
    }
    assert (summary.weapons, summary.kept) == (1, [])


def test_an_engines_weapon_without_its_warheads_section_is_kept_and_said_so() -> None:
    rules = MUTATION[: MUTATION.index("[TMUTWH]")]
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + ENGINE_BLAST, rules, _mutator_index())
    assert weapon_tree == {}
    assert summary.kept == [
        "[TMUTWH]: missing, so TMutateBlast keeps its hand-written Versus",
        f"[TMUTWH]: missing, so {KEPT_MUTATOR}",
    ]


def test_an_engines_weapon_that_our_rules_lack_is_reported() -> None:
    mapping = LISTS + DAMAGE + ENGINE_BLAST.replace("TMutateBlast", "TOtherBlast")
    _, weapon_tree, summary = _import_with(mapping, MUTATION, _mutator_index())
    assert (weapon_tree, summary.weapons) == ({}, 0)
    assert summary.kept == ["[[engine_weapon]] TOtherBlast: our rules have no weapon TOtherBlast"]


def test_an_engines_weapon_with_two_damage_warheads_keeps_both() -> None:
    warhead = _node("SpreadDamage", Damage=_node("10000"))
    blast = _node(**{"Warhead@1Dam": warhead, "Warhead@2Dam": warhead})
    index = json.dumps({"actors": {}, "weapons": {"TMutateBlast": blast}})
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + ENGINE_BLAST, MUTATION, index)
    assert (weapon_tree, summary.without_one_damage_warhead) == ({}, 1)


@pytest.mark.parametrize(
    ("line", "missing"), [('weapon = "TMutateBlast"', "weapon"), ('warhead = "TMUTWH"', "warhead")]
)
def test_an_engine_weapon_row_needs_a_weapon_and_a_warhead(line: str, missing: str) -> None:
    with pytest.raises(r.RulesImportError, match=f"engine_weapon row 1: missing {missing}$"):
        r.load_mapping(LISTS + _without(ENGINE_BLAST, line))


# The committed table

COMMITTED = (pathlib.Path(__file__).resolve().parents[2] / "tools" / "import" / "ini_mapping.toml").read_text(
    encoding="utf-8"
)

SENSORS = """\
[BuildingTypes]
1=TSENSOR

[VehicleTypes]
1=TSUB

[TSENSOR]
SensorsSight=9

[TSUB]
SensorsSight=9
"""


def test_the_committed_table_gives_only_buildings_their_sensors_range() -> None:
    sensors = _node(DetectCloaked=_node(Range=_node("5c0")))
    index = json.dumps({"actors": {"tsensor": sensors, "tsub": sensors}, "weapons": {}})
    actor_tree, _, _ = _import_with(COMMITTED, SENSORS, index)
    assert actor_tree["tsensor"] == {"DetectCloaked": {"Range": "9c0"}}
    assert "tsub" not in actor_tree
