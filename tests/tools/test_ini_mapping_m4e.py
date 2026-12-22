"""The rows the committed mapping table gives M4e's mechanics: genetic mutation, the brute and the psychic
sensor (docs/design/genetic-mutation.md, docs/design/brute.md, docs/design/psychic-reveal.md)."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import rules_from_ini as r

MAPPING = r.load_mapping(
    (pathlib.Path(__file__).resolve().parents[2] / "tools" / "import" / "ini_mapping.toml").read_text(
        encoding="utf-8"
    )
)


def test_a_soldier_called_not_human_inherits_the_template_that_says_so() -> None:
    row = r.FlagInheritRow("NotHuman", "InfantryTypes", True, False, "Inherits@nothuman", "^NotHuman")
    assert row in MAPPING.flag_inherit_rows


def test_a_soldier_vehicles_cant_crush_inherits_the_template_that_says_so() -> None:
    row = r.FlagInheritRow("Crushable", "InfantryTypes", False, True, "Inherits@uncrushable", "^Uncrushable")
    assert row in MAPPING.flag_inherit_rows


def test_a_soldier_that_resists_the_battle_fortress_inherits_the_template_that_says_so() -> None:
    row = r.FlagInheritRow(
        "OmniCrushResistant",
        "InfantryTypes",
        True,
        False,
        "Inherits@omnicrushresistant",
        "^OmniCrushResistant",
    )
    assert row in MAPPING.flag_inherit_rows


def test_a_unit_looks_as_far_for_an_enemy_as_its_guard_range_says() -> None:
    assert r.Row("GuardRange", "ScanRadius", "guard_range", "AutoTarget") in MAPPING.actor_rows


def test_no_removal_row_takes_crushability() -> None:
    assert all("Crushable" not in row.traits for row in MAPPING.removal_rows)


def test_the_mutators_blast_is_imported_in_explosion_mode_only() -> None:
    row = r.GeneralWeaponRow(
        "MutateExplosion",
        "MutateExplosion",
        section="SpecialWeapons",
        fixed_damage=True,
        requires_flag="MutateExplosion",
    )
    assert row in MAPPING.general_weapon_rows


def test_ivans_bomb_goes_off_as_the_combat_damage_section_says() -> None:
    for weapon in ("IvanBomber", "IvanBomberE"):
        assert r.GeneralWeaponRow("Ivan", weapon, section="CombatDamage") in MAPPING.general_weapon_rows


def test_the_lightning_storm_takes_its_bolt_from_the_general_section() -> None:
    assert r.GeneralWeaponRow("Lightning", "LightningStorm") in MAPPING.general_weapon_rows


def test_the_reveals_camera_sees_as_far_as_the_combat_damage_section_says() -> None:
    row = r.GeneralRow(
        "PsychicRevealRadius",
        "RevealsShroud",
        "Range",
        "cells",
        section="CombatDamage",
        actor="camera.psychicreveal",
    )
    assert row in MAPPING.general_rows


def test_the_sensor_takes_its_reach_from_its_section() -> None:
    assert r.Row("PsychicDetectionRadius", "Range", "cells", "RevealsAttackOrders") in MAPPING.actor_rows
    assert r.Row("SensorsSight", "Range", "cells", "DetectCloaked", ("BuildingTypes",)) in MAPPING.actor_rows


def test_the_mutators_and_the_reveals_powers_take_their_charge_and_name() -> None:
    for row in MAPPING.power_rows:
        assert {"DetonateWeaponPower", "SpawnActorPower"} <= set(row.traits)
