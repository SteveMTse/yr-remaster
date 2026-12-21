"""Tests for the rows of tools/import/rules_from_ini.py that make units immune to control, open buildings to
it, and give the psychic dominator its reach, timing and blast (D-059), on small rules and indexes of ours."""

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
from test_rules_from_ini import NO_SPREAD, _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

LISTS = (
    'actor_lists = ["InfantryTypes", "BuildingTypes"]\ndamage_warheads = ["SpreadDamage", "TargetDamage"]\n'
)
IMMUNITY = (
    '[[removal]]\nini = "ImmuneToPsionics"\nremoves_if = true\n'
    'traits = ["MindControllable", "Targetable@MC", "WithIdleOverlay@mindcontrol"]\n'
    'lists = ["InfantryTypes"]\n'
)
OPEN_BUILDINGS = (
    '[[flag_inherit]]\nini = "ImmuneToPsionics"\nlist = "BuildingTypes"\ninherits_if = false\n'
    'default = true\nkey = "Inherits@MC"\ntemplate = "^MindControllableBuilding"\n'
)
GENERAL = (
    '[[general]]\nini = "DominatorCaptureRange"\ntrait = "PsychicDominatorPower"\nfield = "CaptureRange"\n'
    'conversion = "cells"\n\n'
    '[[general]]\nini = "DominatorFireAtPercentage"\ntrait = "PsychicDominatorPower"\n'
    'field = "FirePercentage"\nconversion = "whole_percent"\n'
)
BLAST = '[[general_weapon]]\nprefix = "Dominator"\nweapon = "DominatorBlast"\n'
DAMAGE = '[[damage_warhead]]\nini = "Damage"\nfield = "Damage"\nconversion = "integer"\n'

CONTROLLABLE = {
    "MindControllable": _node(Condition=_node("controlled")),
    "Targetable@MC": _node(TargetTypes=_node("MindControl")),
    "WithIdleOverlay@mindcontrol": _node(Sequence=_node("mindcontrol")),
    "WithMindControlArc": _node(),
    "ExternalCondition@dominated": _node(Condition=_node("dominated")),
    "WithIdleOverlay@dominated": _node(Sequence=_node("mark")),
}

UNITS = """\
[InfantryTypes]
1=TPSYCHIC
2=TGRUNT
3=TSTUBBORN
4=TODD
5=TWALKER

[TPSYCHIC]
ImmuneToPsionics=yes

[TGRUNT]
Strength=143

[TSTUBBORN]
ImmuneToPsionics=no

[TODD]
ImmuneToPsionics=perhaps

[TWALKER]
ImmuneToPsionics=true
"""

BUILDINGS = """\
[BuildingTypes]
1=TOPEN
2=TSHUT
3=TPLAIN
4=TODDHUT
5=TGHOST
6=TNOACTOR

[InfantryTypes]
1=TOPENMAN

[TOPEN]
ImmuneToPsionics=no

[TSHUT]
ImmuneToPsionics=yes

[TPLAIN]
Strength=500

[TODDHUT]
ImmuneToPsionics=perhaps

[TNOACTOR]
ImmuneToPsionics=no

[TOPENMAN]
ImmuneToPsionics=no
"""

DOMINATOR = """\
[BuildingTypes]
1=TDOMINATOR

[TDOMINATOR]
SuperWeapon=TDominateSpecial

[TDominateSpecial]
RechargeTime=7.5

[General]
DominatorCaptureRange=4.5
DominatorFireAtPercentage=25
DominatorDamage=320
DominatorWarhead=TDOMWH

[TDOMWH]
Verses=10%,20%,30%,40%,50%,60%,70%,80%,90%,100%,5%
"""

TDOMWH_VERSES = {
    "None": "10", "Flak": "20", "Plate": "30", "Light": "40", "Medium": "50", "Heavy": "60",
    "Wood": "70", "Steel": "80", "Concrete": "90", "Drone": "100", "Rocket": "5",
}  # fmt: skip

BLAST_WARHEAD = {"Warhead@1Dam": _node("SpreadDamage", Damage=_node("100"), Versus=_node(Heavy=_node("50")))}


def _index(actors: dict[str, Any], weapons: dict[str, Any] | None = None) -> str:
    return json.dumps({"actors": actors, "weapons": weapons or {}})


def _units_index() -> str:
    """Every soldier of UNITS can be controlled; TGRUNT lacks the overlay."""
    lacking = {key: node for key, node in CONTROLLABLE.items() if key != "WithIdleOverlay@mindcontrol"}
    return _index(
        {
            "tpsychic": _node(**CONTROLLABLE),
            "tgrunt": _node(**lacking),
            "tstubborn": _node(**CONTROLLABLE),
            "todd": _node(**CONTROLLABLE),
            "twalker": _node(**CONTROLLABLE),
        }
    )


def _buildings_index() -> str:
    """Each listed type but TNOACTOR has an actor and each but TGHOST a section; none is controllable."""
    names = ("topen", "tshut", "tplain", "toddhut", "tghost", "topenman")
    return _index(dict.fromkeys(names, _node(Health=_node(HP=_node("900")))))


def _dominator_index(**weapons: Any) -> str:
    """The dominator's building with its power, a building without one, and the blast weapon by default."""
    power = _node(ChargeInterval=_node("7500"), CaptureRange=_node("3c0"), FirePercentage=_node("50"))
    actors = {
        "tdominator": _node(PsychicDominatorPower=power),
        "tbystander": _node(Health=_node(HP=_node("900"))),
    }
    return _index(actors, weapons if weapons else {"DominatorBlast": _node(**BLAST_WARHEAD)})


def _without(rules: str, line: str) -> str:
    assert rules.count(line + "\n") == 1
    return rules.replace(line + "\n", "")


# Immunity: a [[removal]] row that removes when its flag is set


def test_a_unit_immune_to_psionics_loses_what_lets_it_be_controlled_and_keeps_its_arc() -> None:
    actor_tree, _, summary = _import_with(LISTS + IMMUNITY, UNITS, _units_index())
    removed = {"-MindControllable": None, "-Targetable@MC": None, "-WithIdleOverlay@mindcontrol": None}
    assert actor_tree == {"tpsychic": removed, "twalker": removed}
    assert (summary.values, summary.changed) == (6, 6)


def test_immunity_removes_only_the_traits_an_actor_has() -> None:
    rules = UNITS.replace("[TGRUNT]\nStrength=143", "[TGRUNT]\nImmuneToPsionics=yes")
    actor_tree, _, _ = _import_with(LISTS + IMMUNITY, rules, _units_index())
    assert actor_tree["tgrunt"] == {"-MindControllable": None, "-Targetable@MC": None}


def test_a_cleared_missing_or_unreadable_immunity_removes_nothing() -> None:
    actor_tree, _, _ = _import_with(LISTS + IMMUNITY, UNITS, _units_index())
    assert not {"tgrunt", "tstubborn", "todd"} & set(actor_tree)


def test_a_row_without_removes_if_still_removes_on_a_cleared_flag() -> None:
    cleared = (
        '[[removal]]\nini = "ImmuneToPsionics"\ntraits = ["WithMindControlArc"]\nlists = ["InfantryTypes"]\n'
    )
    actor_tree, _, _ = _import_with(LISTS + cleared, UNITS, _units_index())
    assert actor_tree == {"tstubborn": {"-WithMindControlArc": None}}


@pytest.mark.parametrize("value", ['"yes"', "1", "[true]"])
def test_a_removes_if_that_isnt_a_boolean_is_refused(value: str) -> None:
    row = (
        f'[[removal]]\nini = "ImmuneToPsionics"\nremoves_if = {value}\n'
        'traits = ["MindControllable"]\nlists = ["InfantryTypes"]\n'
    )
    with pytest.raises(
        r.RulesImportError, match=r"^mapping: removal row 1: removes_if must be true or false$"
    ):
        r.load_mapping(LISTS + row)


# Open buildings: a [[flag_inherit]] row


def test_a_building_its_rules_leave_open_inherits_the_controllable_template() -> None:
    actor_tree, _, summary = _import_with(LISTS + OPEN_BUILDINGS, BUILDINGS, _buildings_index())
    assert actor_tree == {"topen": {"Inherits@MC": "^MindControllableBuilding"}}
    assert (summary.inherited, summary.values, summary.changed) == (1, 1, 1)


def test_a_flag_inherit_row_uses_its_flag_whatever_it_says() -> None:
    """Else the rules diff would call the flag of each such building unread."""
    _, _, summary = _import_with(LISTS + OPEN_BUILDINGS, BUILDINGS, _buildings_index())
    flags = {section for section, key in summary.used if key == "immunetopsionics"}
    assert {"topen", "tshut", "toddhut"} <= flags
    assert "tnoactor" not in flags


def test_a_flag_read_as_the_default_gives_the_template_when_the_default_is_the_rows_value() -> None:
    row = OPEN_BUILDINGS.replace("default = true", "default = false")
    actor_tree, _, summary = _import_with(LISTS + row, BUILDINGS, _buildings_index())
    assert set(actor_tree) == {"topen", "tplain", "toddhut"}
    assert summary.inherited == 3


def test_a_type_of_another_list_takes_no_template() -> None:
    row = OPEN_BUILDINGS.replace('list = "BuildingTypes"', 'list = "InfantryTypes"')
    actor_tree, _, _ = _import_with(LISTS + row, BUILDINGS, _buildings_index())
    assert actor_tree == {"topenman": {"Inherits@MC": "^MindControllableBuilding"}}


def _heir_index(heir: str) -> str:
    """The index of the buildings, in which `heir` inherits the open one through a template."""
    index = json.loads(_buildings_index())
    health = ["Health", None]
    own = {"topen": [health], "^Mid": [["Inherits", "topen"]], heir: [["Inherits", "^Mid"], health]}
    return json.dumps({**index, "own": own})


def test_a_template_that_reaches_a_type_whose_own_flag_asks_for_none_is_reported() -> None:
    actor_tree, _, summary = _import_with(LISTS + OPEN_BUILDINGS, BUILDINGS, _heir_index("tshut"))
    assert actor_tree == _import_with(LISTS + OPEN_BUILDINGS, BUILDINGS, _buildings_index())[0]
    assert summary.kept == [
        "[TSHUT] ImmuneToPsionics: tshut takes ^MindControllableBuilding from topen,"
        " which the import can't undo"
    ]


def test_a_type_without_a_section_takes_the_template_of_the_one_it_inherits() -> None:
    actor_tree, _, summary = _import_with(LISTS + OPEN_BUILDINGS, BUILDINGS, _heir_index("tghost"))
    assert actor_tree == _import_with(LISTS + OPEN_BUILDINGS, BUILDINGS, _buildings_index())[0]
    assert summary.kept == []


def test_the_template_is_written_as_the_engine_reads_an_inherit() -> None:
    actors, weapons = r.index_from_json(_buildings_index())
    rules = ini.parse_ini(BUILDINGS, "rulesmd.ini")
    actor_tree, _, _ = r.import_rules(
        rules, r.load_mapping(LISTS + OPEN_BUILDINGS), actors, weapons, frozenset()
    )
    assert "\ntopen:\n\tInherits@MC: ^MindControllableBuilding\n" in r.render(actor_tree)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('list = "BuildingTypes"', 'list = "AircraftTypes"', "AircraftTypes"),
        ("inherits_if = false", 'inherits_if = "no"', "inherits_if must be true or false"),
        ("default = true", "default = 1", "default must be true or false"),
        ('key = "Inherits@MC"\n', "", "missing key"),
    ],
)
def test_a_flag_inherit_row_that_cant_be_read_is_refused(old: str, new: str, message: str) -> None:
    with pytest.raises(r.RulesImportError, match=r"^mapping: flag_inherit row 1: ") as error:
        r.load_mapping(LISTS + OPEN_BUILDINGS.replace(old, new))
    assert message in str(error.value)


# The dominator's reach and timing: [[general]] rows


def test_the_dominator_power_takes_its_reach_and_timing_from_general() -> None:
    actor_tree, _, summary = _import_with(LISTS + GENERAL, DOMINATOR, _dominator_index())
    assert actor_tree == {
        "tdominator": {"PsychicDominatorPower": {"CaptureRange": "4c512", "FirePercentage": "25"}}
    }
    assert (summary.values, summary.changed, summary.kept) == (2, 2, [])


def test_a_mapped_actor_without_the_power_takes_nothing_from_general() -> None:
    rules = (
        DOMINATOR.replace("1=TDOMINATOR\n", "1=TDOMINATOR\n2=TBYSTANDER\n") + "\n[TBYSTANDER]\nStrength=900\n"
    )
    actor_tree, _, summary = _import_with(LISTS + GENERAL, rules, _dominator_index())
    assert actor_tree == {
        "tdominator": {"PsychicDominatorPower": {"CaptureRange": "4c512", "FirePercentage": "25"}}
    }
    assert (summary.values, summary.changed, summary.kept) == (2, 2, [])


@pytest.mark.parametrize("fire_at", ["0.4", "150"])
def test_a_fire_percentage_that_is_no_whole_percentage_is_kept_and_reported(fire_at: str) -> None:
    rules = DOMINATOR.replace("DominatorFireAtPercentage=25", f"DominatorFireAtPercentage={fire_at}")
    actor_tree, _, summary = _import_with(LISTS + GENERAL, rules, _dominator_index())
    assert actor_tree == {"tdominator": {"PsychicDominatorPower": {"CaptureRange": "4c512"}}}
    assert len(summary.kept) == 1
    assert summary.kept[0].startswith(f"[General] DominatorFireAtPercentage={fire_at}: ")


def test_a_missing_general_key_leaves_its_field_hand_written_and_says_so() -> None:
    rules = _without(DOMINATOR, "DominatorCaptureRange=4.5")
    actor_tree, _, summary = _import_with(LISTS + GENERAL, rules, _dominator_index())
    assert actor_tree == {"tdominator": {"PsychicDominatorPower": {"FirePercentage": "25"}}}
    assert summary.kept == [
        "[General] DominatorCaptureRange: missing, so every PsychicDominatorPower keeps its hand-written "
        "CaptureRange"
    ]


def test_an_unreadable_general_key_is_kept_and_reported() -> None:
    rules = DOMINATOR.replace("DominatorCaptureRange=4.5", "DominatorCaptureRange=far")
    actor_tree, _, summary = _import_with(LISTS + GENERAL, rules, _dominator_index())
    assert "CaptureRange" not in actor_tree["tdominator"]["PsychicDominatorPower"]
    assert len(summary.kept) == 1
    assert summary.kept[0].startswith("[General] DominatorCaptureRange=far: ")


def test_rules_without_general_keep_every_power_field_hand_written() -> None:
    rules = DOMINATOR[: DOMINATOR.index("[General]")]
    actor_tree, _, summary = _import_with(LISTS + GENERAL, rules, _dominator_index())
    assert actor_tree == {}
    assert summary.kept == [
        "[General]: missing, so every PsychicDominatorPower keeps its hand-written CaptureRange",
        "[General]: missing, so every PsychicDominatorPower keeps its hand-written FirePercentage",
    ]


# The dominator's blast: a [[general_weapon]] row


def test_the_blast_takes_its_damage_and_its_warheads_verses_from_general() -> None:
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + BLAST, DOMINATOR, _dominator_index())
    assert weapon_tree == {
        "DominatorBlast": {"Warhead@1Dam": ("SpreadDamage", {"Damage": "320", "Versus": TDOMWH_VERSES})}
    }
    assert (summary.weapons, summary.unmatched_weapons) == (1, 0)


def test_a_section_with_the_blasts_name_fills_its_reload_and_not_its_warhead() -> None:
    """Crazy Ivan's weapon has such a section, whose damage is his death's and not his bomb's."""
    reload = '[[weapon]]\nini = "ROF"\nfield = "ReloadDelay"\nconversion = "frames"\n'
    rules = DOMINATOR + "\n[DominatorBlast]\nROF=45\nDamage=7\nWarhead=TPLACE\n\n[TPLACE]\nVerses=0%\n"
    index = _dominator_index(DominatorBlast=_node(ReloadDelay=_node("9"), **BLAST_WARHEAD))
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + BLAST + reload, rules, index)
    assert weapon_tree == {
        "DominatorBlast": {
            "ReloadDelay": "45",
            "Warhead@1Dam": ("SpreadDamage", {"Damage": "320", "Versus": TDOMWH_VERSES}),
        }
    }
    assert summary.kept == []


def test_ivans_bomb_and_his_death_each_do_their_own_damage() -> None:
    """By the committed mapping table."""
    rules = (
        "[InfantryTypes]\n1=IVAN\n[IVAN]\nPrimary=IvanBomber\n[IvanBomber]\nDamage=22\nWarhead=TPLACE\n"
        "[TPLACE]\nSpread=1\n[CombatDamage]\nIvanDamage=11\nIvanWarhead=TDOMWH\n" + DOMINATOR
    )
    weapons = {name: _node(**BLAST_WARHEAD) for name in ("IvanBomber", "IvanBomberE", "IvanDeath")}
    mapping = (r.REPO_ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")
    _, weapon_tree, _ = _import_with(mapping, rules, _index({"ivan": _node()}, weapons))
    bomb = {"Damage": "11", "Versus": TDOMWH_VERSES, **NO_SPREAD}
    for name in ("IvanBomber", "IvanBomberE"):
        assert weapon_tree[name]["Warhead@1Dam"] == ("SpreadDamage", bomb)
    assert weapon_tree["IvanDeath"]["Warhead@1Dam"] == ("SpreadDamage", {"Damage": "22", **NO_SPREAD})


def test_a_blast_whose_warhead_general_doesnt_name_keeps_its_versus_and_says_so() -> None:
    rules = _without(DOMINATOR, "DominatorWarhead=TDOMWH")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + BLAST, rules, _dominator_index())
    assert weapon_tree == {"DominatorBlast": {"Warhead@1Dam": ("SpreadDamage", {"Damage": "320"})}}
    assert summary.kept == ["DominatorBlast: the files name no warhead, so it keeps its hand-written blast"]


def test_a_blast_whose_damage_general_lacks_keeps_its_damage_and_says_so() -> None:
    rules = _without(DOMINATOR, "DominatorDamage=320")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + BLAST, rules, _dominator_index())
    assert weapon_tree == {"DominatorBlast": {"Warhead@1Dam": ("SpreadDamage", {"Versus": TDOMWH_VERSES})}}
    assert summary.kept == [
        "[General] DominatorDamage: missing, so DominatorBlast keeps its hand-written Damage"
    ]


def test_a_blast_whose_warhead_has_no_section_keeps_its_versus_and_says_so() -> None:
    rules = DOMINATOR.replace("DominatorWarhead=TDOMWH", "DominatorWarhead=TNOWHERE")
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + BLAST, rules, _dominator_index())
    assert weapon_tree == {"DominatorBlast": {"Warhead@1Dam": ("SpreadDamage", {"Damage": "320"})}}
    assert summary.kept == ["[TNOWHERE]: missing, so DominatorBlast keeps its hand-written Versus"]


def test_a_blast_weapon_the_mod_lacks_is_counted_unmatched() -> None:
    index = _dominator_index(Other=_node(**BLAST_WARHEAD))
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + BLAST, DOMINATOR, index)
    assert weapon_tree == {}
    assert (summary.weapons, summary.unmatched_weapons) == (0, 1)


def test_a_blast_with_two_damage_warheads_keeps_its_damage() -> None:
    warheads = {"Warhead@a": _node("SpreadDamage"), "Warhead@b": _node("TargetDamage")}
    index = _dominator_index(DominatorBlast=_node(**warheads))
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + BLAST, DOMINATOR, index)
    assert weapon_tree == {}
    assert summary.without_one_damage_warhead == 1


def test_rules_without_general_keep_the_blast_hand_written() -> None:
    rules = DOMINATOR[: DOMINATOR.index("[General]")]
    _, weapon_tree, summary = _import_with(LISTS + DAMAGE + BLAST, rules, _dominator_index())
    assert weapon_tree == {}
    assert summary.kept == ["[General]: missing, so DominatorBlast keeps its hand-written damage and Versus"]


# The committed table


def test_the_committed_table_imports_the_dominators_power_reach_timing_and_blast() -> None:
    actor_tree, weapon_tree, _ = _import_with(COMMITTED, DOMINATOR, _dominator_index())
    assert actor_tree["tdominator"] == {
        "PsychicDominatorPower": {"ChargeInterval": "11250", "CaptureRange": "4c512", "FirePercentage": "25"}
    }
    assert weapon_tree["DominatorBlast"]["Warhead@1Dam"] == (
        "SpreadDamage",
        {"Damage": "320", "Versus": TDOMWH_VERSES, **NO_SPREAD},
    )


def test_the_committed_table_makes_immune_units_uncontrollable_and_open_buildings_controllable() -> None:
    rules = UNITS.replace(
        "[InfantryTypes]", "[BuildingTypes]\n1=TOPEN\n\n[TOPEN]\nImmuneToPsionics=no\n\n[InfantryTypes]"
    )
    index = json.loads(_units_index())
    index["actors"]["topen"] = _node(Health=_node(HP=_node("900")))
    actor_tree, _, _ = _import_with(COMMITTED, rules, json.dumps(index))
    assert actor_tree["tpsychic"] == {
        "-MindControllable": None,
        "-Targetable@MC": None,
        "-WithIdleOverlay@mindcontrol": None,
        "-ExternalCondition@dominated": None,
        "-WithIdleOverlay@dominated": None,
    }
    assert actor_tree["topen"] == {"Inherits@MC": "^MindControllableBuilding"}
