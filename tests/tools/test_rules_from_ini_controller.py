"""Tests for the [[controller]] and [[overload]] rows of tools/import/rules_from_ini.py (D-056, D-057), on
small rules and indexes of our own."""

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
from test_rules_from_ini import _import_with, _node

LISTS = 'actor_lists = ["InfantryTypes"]\ndamage_warheads = ["SpreadDamage", "TargetDamage"]\n'
CONTROLLER = '[[controller]]\nweapon = "Primary"\ntrait = "MindController"\ncondition = "counted"\n'
OVERLOAD = (
    '[[overload]]\nsection = "CombatDamage"\ncounts = "OverloadCount"\ndamages = "OverloadDamage"\n'
    'frames = "OverloadFrames"\ntrait = "ChangesHealth@OVERLOAD"\ndamage_types = "OverloadDeath"\n'
)

# Three levels: the first harms, the second does no harm, and the third harms with no upper bound.
LEVELS = "[CombatDamage]\nOverloadCount=2,5,8\nOverloadDamage=10,0,25\nOverloadFrames=15,20,30\n"
INFINITE = "Damage=1\nInfiniteMindControl=yes"


def _rules(weapon: str, extra: str = "") -> str:
    """One controller, TPSI, whose Primary is TCONTROL with the keys `weapon`; then `extra`."""
    return f"[InfantryTypes]\n1=TPSI\n\n[TPSI]\nPrimary=TCONTROL\n\n[TCONTROL]\n{weapon}\n\n{extra}"


def _index(controller: dict[str, Any] | None = None, **traits: dict[str, Any]) -> str:
    """An index whose one actor, tpsi, has `controller` as its MindController, by default one that names its
    controlling condition, and `traits`, by default one plain Armament."""
    if controller is None:
        controller = _node(ControllingCondition=_node("controlling"))
    others = traits or {"Armament": _node(Weapon=_node("control"))}
    return json.dumps({"actors": {"tpsi": _node(MindController=controller, **others)}, "weapons": {}})


def _import(
    weapon: str, extra: str = "", index: str | None = None, *, overload: bool = False
) -> tuple[dict[str, Any], r.ImportSummary]:
    """Import `_rules(weapon, extra)` with the controller row, and the overload row if `overload`."""
    mapping = LISTS + CONTROLLER + (OVERLOAD if overload else "")
    actor_tree, _, summary = _import_with(mapping, _rules(weapon, extra), index or _index())
    return actor_tree, summary


# How a controller holds units


@pytest.mark.parametrize(
    "weapon",
    [
        pytest.param("Damage=3", id="counted"),
        pytest.param(INFINITE, id="infinite"),
        pytest.param("InfiniteMindControl=yes", id="without-damage"),
    ],
)
def test_the_import_uses_both_keys_that_say_how_many_units_a_weapon_holds(weapon: str) -> None:
    """One without a Damage is reported, so its keys were taken into account too."""
    _, summary = _import(weapon)
    assert {("tcontrol", "damage"), ("tcontrol", "infinitemindcontrol")} <= summary.used


def test_a_controller_holds_as_many_units_as_its_weapons_damage_and_fires_only_with_room() -> None:
    actor_tree, summary = _import("Damage=3")
    assert actor_tree == {
        "tpsi": {
            "MindController": {"Capacity": "3", "DiscardOldest": "false"},
            "Armament": {"RequiresCondition": "controlling < 3"},
        }
    }
    assert (summary.controllers, summary.values, summary.kept) == (1, 3, [])


def test_a_controller_of_one_unit_lets_it_go_to_take_another_and_needs_no_gate() -> None:
    actor_tree, _ = _import("Damage=1")
    assert actor_tree == {"tpsi": {"MindController": {"Capacity": "1", "DiscardOldest": "true"}}}


def test_an_infinite_weapon_holds_any_number_whatever_its_damage() -> None:
    actor_tree, _ = _import("Damage=4\nInfiniteMindControl=yes")
    assert actor_tree == {"tpsi": {"MindController": {"Capacity": "0", "DiscardOldest": "false"}}}


def test_the_gate_keeps_the_condition_an_armament_already_requires() -> None:
    index = _index(Armament=_node(Weapon=_node("control"), RequiresCondition=_node("!empdisable")))
    actor_tree, _ = _import("Damage=3", index=index)
    assert actor_tree["tpsi"]["Armament"] == {"RequiresCondition": "(!empdisable) && controlling < 3"}


def test_only_the_armaments_the_controller_names_are_gated() -> None:
    """Armament@pri has no Name, so it is `primary`, which ArmamentNames leaves out."""
    controller = _node(ControllingCondition=_node("controlling"), ArmamentNames=_node("secondary, tertiary"))
    index = _index(
        controller,
        **{
            "Armament@pri": _node(Weapon=_node("gun")),
            "Armament@sec": _node(Weapon=_node("control"), Name=_node("secondary")),
            "Armament@ter": _node(Weapon=_node("control"), Name=_node("tertiary")),
        },
    )
    actor_tree, _ = _import("Damage=3", index=index)
    gated = {key for key, node in actor_tree["tpsi"].items() if key.startswith("Armament")}
    assert gated == {"Armament@sec", "Armament@ter"}


def test_an_actor_without_the_trait_is_left_alone() -> None:
    rules = "[InfantryTypes]\n1=TPLAIN\n\n[TPLAIN]\nPrimary=TCONTROL\n\n[TCONTROL]\nDamage=3\n"
    actors = {"tplain": _node(Armament=_node(Weapon=_node("control")))}
    actor_tree, _, summary = _import_with(
        LISTS + CONTROLLER, rules, json.dumps({"actors": actors, "weapons": {}})
    )
    assert actor_tree == {}
    assert (summary.controllers, summary.kept, summary.used) == (0, [], set())


@pytest.mark.parametrize(
    ("entry", "kept"),
    [
        (
            "Primary=TNOWHERE",
            "[TLOST] Primary=TNOWHERE: no such section, so tlost keeps its controller's capacity",
        ),
        ("Secondary=TCONTROL", "[TLOST] Primary: missing, so tlost keeps its controller's capacity"),
    ],
)
def test_a_controller_whose_weapon_is_missing_keeps_its_capacity_and_says_so(entry: str, kept: str) -> None:
    rules = f"[InfantryTypes]\n1=TLOST\n\n[TLOST]\n{entry}\n\n[TCONTROL]\nDamage=3\n"
    actors = {
        "tlost": _node(MindController=_node(ControllingCondition=_node("controlling")), Armament=_node())
    }
    actor_tree, _, summary = _import_with(
        LISTS + CONTROLLER, rules, json.dumps({"actors": actors, "weapons": {}})
    )
    assert actor_tree == {}
    assert (summary.controllers, summary.kept) == (0, [kept])


def test_a_weapon_without_damage_leaves_the_capacity_hand_written() -> None:
    actor_tree, summary = _import("Range=4")
    assert actor_tree == {}
    assert summary.kept == ["[TCONTROL] Damage: missing, so tpsi keeps its controller's capacity"]


@pytest.mark.parametrize("damage", ["0", "-2", "lots"])
def test_a_damage_that_could_hold_no_unit_leaves_the_capacity_hand_written(damage: str) -> None:
    actor_tree, summary = _import(f"Damage={damage}")
    assert actor_tree == {}
    assert len(summary.kept) == 1
    assert summary.kept[0].startswith(f"[TCONTROL] Damage={damage}: ")


def test_a_controller_whose_rules_name_no_counting_condition_counts_with_the_rows() -> None:
    actor_tree, summary = _import("Damage=3", index=_index(_node()))
    assert actor_tree == {
        "tpsi": {
            "MindController": {"Capacity": "3", "DiscardOldest": "false", "ControllingCondition": "counted"},
            "Armament": {"RequiresCondition": "counted < 3"},
        }
    }
    assert (summary.values, summary.changed, summary.kept) == (4, 4, [])


def test_a_controller_that_needs_no_gate_takes_no_counting_condition() -> None:
    actor_tree, _ = _import("Damage=1", index=_index(_node()))
    assert actor_tree == {"tpsi": {"MindController": {"Capacity": "1", "DiscardOldest": "true"}}}


def test_a_controller_row_with_a_key_of_another_kind_is_refused() -> None:
    with pytest.raises(r.RulesImportError, match="controller"):
        r.load_mapping(LISTS + CONTROLLER + 'field = "Capacity"\n')


# The overload


def test_an_overload_row_whose_trait_names_no_instance_is_refused() -> None:
    """Its levels are numbered after the trait, and `ChangesHealth2` would name no trait the engine knows."""
    overload = OVERLOAD.replace('"ChangesHealth@OVERLOAD"', '"ChangesHealth"')
    with pytest.raises(
        r.RulesImportError, match=r"^mapping: overload row 1: trait must name a trait instance"
    ):
        r.load_mapping(LISTS + CONTROLLER + overload)


def test_an_infinite_controller_takes_a_trait_for_each_overload_level_that_harms() -> None:
    """The second level does no harm, so the third becomes the second trait, with no upper bound."""
    actor_tree, summary = _import(INFINITE, LEVELS, overload=True)
    common = {"StartIfBelow": "200", "DamageTypes": "OverloadDeath"}
    assert actor_tree == {
        "tpsi": {
            "MindController": {"Capacity": "0", "DiscardOldest": "false"},
            "ChangesHealth@OVERLOAD1": {
                "Step": "-10",
                "Delay": "15",
                **common,
                "RequiresCondition": "controlling > 0 && controlling <= 2",
            },
            "ChangesHealth@OVERLOAD2": {
                "Step": "-25",
                "Delay": "30",
                **common,
                "RequiresCondition": "controlling > 5",
            },
        }
    }
    assert (summary.controllers, summary.overloads, summary.kept) == (1, 1, [])


def test_an_overload_level_is_written_as_the_engine_reads_one() -> None:
    actors, weapons = r.index_from_json(_index())
    actor_tree, _, _ = r.import_rules(
        ini.parse_ini(_rules(INFINITE, LEVELS), "rulesmd.ini"),
        r.load_mapping(LISTS + CONTROLLER + OVERLOAD),
        actors,
        weapons,
        frozenset(),
    )
    assert "\n\tChangesHealth@OVERLOAD2:\n\t\tStep: -25\n\t\tDelay: 30\n" in r.render(actor_tree)


def test_no_overload_is_read_without_a_controller_that_holds_any_number() -> None:
    actor_tree, summary = _import("Damage=3", overload=True)
    assert set(actor_tree["tpsi"]) == {"MindController", "Armament"}
    assert (summary.overloads, summary.kept) == (0, [])


@pytest.mark.parametrize(
    "lists",
    [
        "OverloadCount=2,5\nOverloadDamage=10\nOverloadFrames=15,30",
        "OverloadCount=2,x\nOverloadDamage=10,25\nOverloadFrames=15,30",
        "OverloadCount=5,2\nOverloadDamage=10,25\nOverloadFrames=15,30",
        "OverloadCount=2,5\nOverloadDamage=10,-25\nOverloadFrames=15,30",
    ],
)
def test_lists_that_would_harm_at_the_wrong_counts_or_heal_stop_the_import(lists: str) -> None:
    with pytest.raises(r.RulesImportError, match=r"^\[CombatDamage\] overload: "):
        _import(INFINITE, f"[CombatDamage]\n{lists}\n", overload=True)


def test_a_missing_list_leaves_the_controller_without_overload() -> None:
    actor_tree, summary = _import(
        INFINITE, "[CombatDamage]\nOverloadCount=2,5\nOverloadFrames=15,30\n", overload=True
    )
    assert set(actor_tree["tpsi"]) == {"MindController"}
    assert summary.kept == ["[CombatDamage] OverloadDamage: missing, so tpsi take no overload damage"]


def test_a_missing_section_leaves_the_controller_without_overload() -> None:
    actor_tree, summary = _import(INFINITE, overload=True)
    assert set(actor_tree["tpsi"]) == {"MindController"}
    assert summary.kept == ["[CombatDamage]: missing, so tpsi take no overload damage"]


def test_an_infinite_controller_whose_rules_name_no_counting_condition_counts_with_the_rows() -> None:
    actor_tree, summary = _import(INFINITE, LEVELS, _index(_node()), overload=True)
    assert actor_tree["tpsi"]["MindController"]["ControllingCondition"] == "counted"
    assert actor_tree["tpsi"]["ChangesHealth@OVERLOAD1"]["RequiresCondition"] == "counted > 0 && counted <= 2"
    assert actor_tree["tpsi"]["ChangesHealth@OVERLOAD2"]["RequiresCondition"] == "counted > 5"
    assert (summary.overloads, summary.kept) == (1, [])


def test_an_infinite_controller_without_harmful_levels_takes_no_counting_condition() -> None:
    levels = LEVELS.replace("OverloadDamage=10,0,25", "OverloadDamage=0,0,0")
    actor_tree, _ = _import(INFINITE, levels, _index(_node()), overload=True)
    assert actor_tree == {"tpsi": {"MindController": {"Capacity": "0", "DiscardOldest": "false"}}}


# A control weapon's warhead does no harm


WEAPON_ROWS = (
    '[[weapon]]\nini = "ROF"\nfield = "ReloadDelay"\nconversion = "frames"\n\n'
    '[[weapon]]\nini = "Range"\nfield = "Range"\nconversion = "cells"\n\n'
    '[[damage_warhead]]\nini = "Damage"\nfield = "Damage"\nconversion = "integer"\n'
)
HARMLESS = 'harmless_warhead_flags = ["MindControl"]\n'
CONTROL_WEAPON = """\
[TCONTROL]
Damage=3
ROF=50
Range=6
Warhead=TPSIWH

[TPSIWH]
MindControl=yes
Verses=0%,10%,20%,30%,40%,50%,60%,70%,80%,90%,100%
"""
CONTROL_INDEX = json.dumps(
    {
        "actors": {},
        "weapons": {"TCONTROL": _node(**{"Warhead@1Dam": _node("TargetDamage", Damage=_node("0"))})},
    }
)


def _import_weapon(mapping: str, rules: str = CONTROL_WEAPON) -> tuple[dict[str, Any], r.ImportSummary]:
    _, weapon_tree, summary = _import_with(LISTS + mapping, rules, CONTROL_INDEX)
    return weapon_tree, summary


def test_a_control_weapons_warhead_keeps_its_damage_and_versus_while_the_weapon_takes_its_rows() -> None:
    weapon_tree, summary = _import_weapon(HARMLESS + WEAPON_ROWS)
    assert weapon_tree == {"TCONTROL": {"ReloadDelay": "50", "Range": "6c0"}}
    assert (summary.weapons, summary.without_one_damage_warhead, summary.kept) == (1, 0, [])


@pytest.mark.parametrize("flag", ["MindControl=no", "MindControl=perhaps", "Bright=yes"])
def test_a_warhead_that_doesnt_set_the_flag_harms_with_its_weapons_damage(flag: str) -> None:
    weapon_tree, _ = _import_weapon(HARMLESS + WEAPON_ROWS, CONTROL_WEAPON.replace("MindControl=yes", flag))
    assert weapon_tree["TCONTROL"]["Warhead@1Dam"][1]["Damage"] == "3"


def test_a_table_without_harmless_flags_imports_every_warheads_damage() -> None:
    weapon_tree, _ = _import_weapon(WEAPON_ROWS)
    assert weapon_tree["TCONTROL"]["Warhead@1Dam"][1]["Damage"] == "3"


def test_a_weapon_whose_warhead_has_no_section_isnt_taken_for_harmless() -> None:
    rules = CONTROL_WEAPON[: CONTROL_WEAPON.index("[TPSIWH]")]
    weapon_tree, _ = _import_weapon(HARMLESS + WEAPON_ROWS, rules)
    assert weapon_tree["TCONTROL"]["Warhead@1Dam"] == ("TargetDamage", {"Damage": "3"})


@pytest.mark.parametrize("value", ['"MindControl"', "[1]", '[""]'])
def test_harmless_flags_that_arent_a_list_of_names_are_refused(value: str) -> None:
    with pytest.raises(r.RulesImportError, match=r"^mapping: harmless_warhead_flags "):
        r.load_mapping(LISTS + f"harmless_warhead_flags = {value}\n")


def test_two_overload_rows_write_the_counting_condition_once() -> None:
    surge = OVERLOAD.replace('trait = "ChangesHealth@OVERLOAD"', 'trait = "ChangesHealth@SURGE"')
    actor_tree, _, summary = _import_with(
        LISTS + CONTROLLER + OVERLOAD + surge, _rules(INFINITE, LEVELS), _index(_node())
    )
    assert actor_tree["tpsi"]["MindController"]["ControllingCondition"] == "counted"
    assert {"ChangesHealth@OVERLOAD2", "ChangesHealth@SURGE2"} <= set(actor_tree["tpsi"])
    assert (summary.overloads, summary.values) == (2, 3 + 2 * 2 * 5)
