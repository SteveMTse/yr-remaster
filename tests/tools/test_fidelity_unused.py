"""Tests for tools/fidelity/unused.py: the import runs on rules written for the tests, and every key it
leaves unused must come out as a finding."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from findings import Finding, Verdict
from ini import parse_ini
from miniyaml import Node
from rules_from_ini import Mapping, import_rules, load_mapping
from unused import (
    ACTOR_SECTIONS,
    POWER_SECTIONS,
    WARHEAD_SECTIONS,
    WEAPON_SECTIONS,
    undiscounted,
    unused_keys,
)

LISTS = (
    'actor_lists = ["VehicleTypes", "BuildingTypes"]\ndamage_warheads = ["SpreadDamage", "TargetDamage"]\n'
)

WEAPON_ROWS = """\
harmless_warhead_flags = ["MindControl"]

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"

[[damage_warhead]]
ini = "Damage"
field = "Damage"
conversion = "integer"

[[warhead_field]]
ini = "Damage"
warhead = "Temporal"
field = "ErasePerTick"
conversion = "integer"

[[actor_weapon]]
ini = "Speed"
weapon = "Primary"
trait = "AttackLeap"
field = "Speed"
conversion = "leptons"

[[controller]]
weapon = "Primary"
trait = "MindController"
condition = "controlling"
"""


def branch(value: str | None = None, /, **children: Node) -> Node:
    return Node(value, dict(children))


def unused(
    ini: str, mapping: Mapping, actors: dict[str, Node], weapons: dict[str, Node] | None = None
) -> list[Finding]:
    """The findings for the keys that an import of these rules leaves unused."""
    rules = parse_ini(ini, "rulesmd.ini")
    weapons = weapons or {}
    _, _, summary = import_rules(rules, mapping, actors, weapons, frozenset())
    return unused_keys(
        rules,
        mapping,
        actors=actors,
        weapons=weapons,
        unit_weapons=summary.unit_weapons,
        used=summary.used,
    )


def unapplied(findings: list[Finding]) -> list[tuple[str, str, str]]:
    return [(f.subject, f.path, f.key) for f in findings if f.verdict is Verdict.UNAPPLIED]


def unmapped(findings: list[Finding]) -> list[tuple[str, str, int]]:
    return [(f.subject, f.key, f.count) for f in findings if f.verdict is Verdict.UNMAPPED]


def mapping_of(rows: str) -> Mapping:
    return load_mapping(LISTS + rows)


def test_a_key_that_reaches_our_rules_gives_no_finding() -> None:
    mapping = mapping_of(
        '[[actor]]\nini = "Strength"\ntrait = "Health"\nfield = "HP"\nconversion = "integer"\n'
    )
    ini = "[VehicleTypes]\n1=TTANK\n\n[TTANK]\nstrength=4\n"
    assert unused(ini, mapping, {"ttank": branch(Health=branch())}) == []


def test_a_key_whose_trait_the_actor_lacks_is_unapplied_with_its_value_private() -> None:
    mapping = mapping_of(
        '[[actor]]\nini = "Strength"\ntrait = "Health"\nfield = "HP"\nconversion = "integer"\n'
    )
    ini = "[VehicleTypes]\n1=TTANK\n\n[TTANK]\nStrength=4\n"
    assert unused(ini, mapping, {"ttank": branch()}) == [
        Finding(
            Verdict.UNAPPLIED,
            subject="ttank",
            path="Health.HP",
            key="Strength",
            original="4",
            source="[TTANK] Strength",
        )
    ]


def test_a_key_of_two_rows_is_unapplied_only_when_the_actor_has_the_trait_of_neither() -> None:
    mapping = mapping_of(
        '[[actor]]\nini = "Speed"\ntrait = "Mobile"\nfield = "Speed"\nconversion = "speed"\n\n'
        '[[actor]]\nini = "Speed"\ntrait = "BallisticMissile"\nfield = "Speed"\nconversion = "speed"\n'
    )
    ini = "[VehicleTypes]\n1=TTANK\n2=TBLOCK\n\n[TTANK]\nSpeed=4\n\n[TBLOCK]\nSpeed=4\n"
    findings = unused(ini, mapping, {"ttank": branch(Mobile=branch()), "tblock": branch()})
    assert unapplied(findings) == [("tblock", "Mobile.Speed or BallisticMissile.Speed", "Speed")]


def test_a_place_that_two_rows_send_a_key_to_is_named_once() -> None:
    mapping = mapping_of(
        '[[actor]]\nini = "Speed"\ntrait = "Mobile"\nfield = "Speed"\nconversion = "speed"\n'
        'lists = ["VehicleTypes"]\n\n'
        '[[actor]]\nini = "Speed"\ntrait = "Mobile"\nfield = "Speed"\nconversion = "integer"\n'
        'lists = ["BuildingTypes"]\n'
    )
    ini = "[VehicleTypes]\n1=TTANK\n\n[TTANK]\nSpeed=4\n"
    assert unapplied(unused(ini, mapping, {"ttank": branch()})) == [("ttank", "Mobile.Speed", "Speed")]


def test_a_key_whose_rows_take_other_lists_is_unapplied() -> None:
    mapping = mapping_of(
        '[[actor]]\nini = "Passengers"\ntrait = "Cargo"\nfield = "MaxWeight"\nconversion = "integer"\n'
        'lists = ["VehicleTypes"]\n'
    )
    ini = "[BuildingTypes]\n1=THALL\n\n[THALL]\nPassengers=4\n"
    findings = unused(ini, mapping, {"thall": branch(Cargo=branch())})
    assert unapplied(findings) == [("thall", "Cargo.MaxWeight", "Passengers")]


def test_a_key_whose_rows_are_for_other_actors_alone_is_unmapped() -> None:
    """A family of explanations covers it in every other section, as before the row came."""
    mapping = mapping_of(
        '[[actor]]\nini = "Image"\ntrait = "RenderVoxels"\nfield = "Image"\nconversion = "actor_name"\n'
        'actors = ["TPLANE"]\n'
    )
    ini = "[VehicleTypes]\n1=TTANK\n2=TPLANE\n\n[TTANK]\nImage=TLOOK\n\n[TPLANE]\nImage=TLOOK\n"
    actors = {"ttank": branch(RenderVoxels=branch()), "tplane": branch(RenderVoxels=branch())}
    findings = unused(ini, mapping, actors)
    assert (unapplied(findings), unmapped(findings)) == ([], [(ACTOR_SECTIONS, "Image", 1)])


def test_a_key_whose_row_is_for_some_actors_is_unapplied_where_one_of_them_lacks_its_place() -> None:
    """Such a row is still compared for its own actors: else a family of explanations would cover its
    failure."""
    mapping = mapping_of(
        '[[actor]]\nini = "Image"\ntrait = "RenderVoxels"\nfield = "Image"\nconversion = "actor_name"\n'
        'actors = ["TPLANE"]\n'
    )
    ini = "[VehicleTypes]\n1=TTANK\n2=TPLANE\n\n[TTANK]\nImage=TLOOK\n\n[TPLANE]\nImage=TLOOK\n"
    findings = unused(ini, mapping, {"ttank": branch(RenderVoxels=branch()), "tplane": branch()})
    assert (unapplied(findings), unmapped(findings)) == (
        [("tplane", "RenderVoxels.Image", "Image")],
        [(ACTOR_SECTIONS, "Image", 1)],
    )


SPAWNERS = (
    '[[spawner]]\ntrait = "TLauncherParent"\nfield = "Actors"\n\n'
    '[[spawner]]\ntrait = "TCarrierParent"\nfield = "Actors"\n'
)


def test_a_spawner_key_whose_actor_has_no_spawner_trait_is_unapplied() -> None:
    ini = (
        "[VehicleTypes]\n1=TBOAT\n2=TSHIP\n3=TDRONE\n\n[TBOAT]\nSpawns=TDRONE\nSpawnsNumber=3\n\n"
        "[TSHIP]\nSpawns=TDRONE\nSpawnsNumber=2\n"
    )
    actors = {"tboat": branch(), "tship": branch(TCarrierParent=branch()), "tdrone": branch()}
    path = "TLauncherParent.Actors or TCarrierParent.Actors"
    assert unapplied(unused(ini, mapping_of(SPAWNERS), actors)) == [
        ("tboat", path, "Spawns"),
        ("tboat", path, "SpawnsNumber"),
    ]


def test_a_spawner_key_without_the_other_is_unapplied() -> None:
    ini = "[VehicleTypes]\n1=TSHIP\n\n[TSHIP]\nSpawns=TDRONE\n"
    findings = unused(ini, mapping_of(SPAWNERS), {"tship": branch(TCarrierParent=branch())})
    assert [key for _, _, key in unapplied(findings)] == ["Spawns"]


OCCUPANTS = (
    '[[occupant_power]]\ncount = "Passengers"\namount = "ExtraPower"\ntrait = "Power@occupant"\n'
    'lists = ["BuildingTypes"]\n'
)


def test_the_occupants_keys_of_a_building_without_room_are_unapplied() -> None:
    ini = "[BuildingTypes]\n1=TPLANT\n\n[TPLANT]\nPassengers=4\nExtraPower=9\n"
    assert unapplied(unused(ini, mapping_of(OCCUPANTS), {"tplant": branch(Power=branch())})) == [
        ("tplant", "Cargo.MaxWeight", "Passengers"),
        ("tplant", "Power@occupant.Amount", "ExtraPower"),
    ]


REMOVAL = (
    '[[removal]]\nini = "Warpable"\ntraits = ["Erasable", "Targetable@erasable"]\nlists = ["VehicleTypes"]\n'
)


@pytest.mark.parametrize(
    "flag, traits, expected",
    [
        pytest.param("no", ("Erasable",), [], id="takes-it-away"),
        pytest.param("no", (), [], id="nothing-to-take-away"),
        pytest.param("yes", ("Erasable",), [], id="lets-it-keep-what-it-has"),
        pytest.param("yes", (), [("ttank", "Erasable", "Warpable")], id="lets-it-keep-what-it-lacks"),
        pytest.param(
            "yes",
            ("Targetable@erasable",),
            [("ttank", "Erasable", "Warpable")],
            id="has-only-what-comes-with-it",
        ),
    ],
)
def test_a_flag_that_leaves_an_ability_our_actor_lacks_is_unapplied(
    flag: str, traits: tuple[str, ...], expected: list[tuple[str, str, str]]
) -> None:
    ini = f"[VehicleTypes]\n1=TTANK\n\n[TTANK]\nWarpable={flag}\n"
    actor = branch(**{trait: branch() for trait in traits})
    assert unapplied(unused(ini, mapping_of(REMOVAL), {"ttank": actor})) == expected


POWERS = (
    '[[support_power]]\nini = "RechargeTime"\nfield = "ChargeInterval"\nconversion = "minutes"\n'
    'list = "BuildingTypes"\ntraits = ["NukePower", "ChronoshiftPower"]\n'
)


def test_a_power_whose_building_lacks_its_trait_is_unapplied_at_the_building_and_at_the_power() -> None:
    ini = (
        "[BuildingTypes]\n1=TSILO\n2=TSPHERE\n\n[TSILO]\nSuperWeapon=TNUKE\n\n[TSPHERE]\nSuperWeapon=TSHIFT\n\n"
        "[TNUKE]\nRechargeTime=5\nAction=Nuke\n\n[TSHIFT]\nRechargeTime=3\nAction=Chrono\n"
    )
    actors = {"tsilo": branch(**{"NukePower@big": branch()}), "tsphere": branch()}
    findings = unused(ini, mapping_of(POWERS), actors)
    assert unapplied(findings) == [
        ("tsphere", "NukePower or ChronoshiftPower", "SuperWeapon"),
        ("tsphere", "NukePower.ChargeInterval or ChronoshiftPower.ChargeInterval", "RechargeTime"),
    ]
    assert unmapped(findings) == [(POWER_SECTIONS, "Action", 2)]


def test_both_powers_of_a_building_with_two_are_unapplied() -> None:
    ini = (
        "[BuildingTypes]\n1=TSILO\n\n[TSILO]\nSuperWeapon=TNUKE\nSuperWeapon2=TSHIFT\n\n"
        "[TNUKE]\nRechargeTime=5\n\n[TSHIFT]\nRechargeTime=3\n"
    )
    findings = unused(ini, mapping_of(POWERS), {"tsilo": branch(NukePower=branch())})
    assert [(subject, key) for subject, _, key in unapplied(findings)] == [
        ("tsilo", "RechargeTime"),
        ("tsilo", "RechargeTime"),
    ]


def weapon(**warheads: str) -> Node:
    """A weapon of ours with a warhead of each type given, by the name after its `Warhead@`."""
    return branch(**{f"Warhead@{name}": branch(kind) for name, kind in warheads.items()})


DAMAGE = "SpreadDamage.Damage or TargetDamage.Damage or Temporal.ErasePerTick"
VERSUS = "SpreadDamage.Versus or TargetDamage.Versus"


@pytest.mark.parametrize(
    "ours, expected",
    [
        pytest.param(weapon(Dam="SpreadDamage"), [], id="one-damage-warhead"),
        pytest.param(
            weapon(Dam="SpreadDamage", More="TargetDamage"),
            [("tgun", DAMAGE, "Damage"), ("tgun", VERSUS, "Warhead"), ("tgun", VERSUS, "Verses")],
            id="two",
        ),
        pytest.param(
            weapon(Eff="CreateEffect"),
            [("tgun", DAMAGE, "Damage"), ("tgun", VERSUS, "Warhead"), ("tgun", VERSUS, "Verses")],
            id="none",
        ),
        pytest.param(
            weapon(Beam="Temporal"),
            [("tgun", VERSUS, "Warhead"), ("tgun", VERSUS, "Verses")],
            id="a-warhead-that-takes-the-damage-alone",
        ),
    ],
)
def test_a_damage_that_no_warhead_of_ours_takes_is_unapplied(
    ours: Node, expected: list[tuple[str, str, str]]
) -> None:
    ini = (
        "[TGUN]\nROF=9\nDamage=5\nWarhead=TAP\n\n[TAP]\nVerses=100%,90%,80%,70%,60%,50%,40%,30%,20%,10%,5%\n"
    )
    findings = unused(ini, mapping_of(WEAPON_ROWS), {}, {"tgun": ours})
    assert unapplied(findings) == expected


def test_a_warhead_that_one_weapon_of_ours_takes_is_still_unapplied_at_the_other() -> None:
    ini = (
        "[TGUN]\nROF=9\nDamage=5\nWarhead=TAP\n\n[TSHOT]\nROF=9\nDamage=5\nWarhead=TAP\n\n"
        "[TAP]\nVerses=100%,90%,80%,70%,60%,50%,40%,30%,20%,10%,5%\n"
    )
    weapons = {"tgun": weapon(Dam="SpreadDamage"), "tshot": weapon(Eff="CreateEffect")}
    findings = unused(ini, mapping_of(WEAPON_ROWS), {}, weapons)
    assert unapplied(findings) == [("tshot", DAMAGE, "Damage"), ("tshot", VERSUS, "Warhead")]


CONTROL_INI = (
    "[VehicleTypes]\n1=TMIND\n\n[TMIND]\nPrimary=THOLD\n\n"
    "[THOLD]\nROF=9\nDamage=3\nInfiniteMindControl=no\nSpeed=8\nWarhead=TMC\n\n[TMC]\nMindControl=yes\n"
)


def test_a_control_weapon_is_used_up_by_the_controller_it_belongs_to() -> None:
    weapons = {"thold": weapon(Dam="SpreadDamage")}
    findings = unused(
        CONTROL_INI, mapping_of(WEAPON_ROWS), {"tmind": branch(MindController=branch())}, weapons
    )
    assert unapplied(findings) == []


def test_a_control_weapon_whose_holder_controls_nothing_of_ours_is_unapplied() -> None:
    weapons = {"thold": weapon(Dam="SpreadDamage")}
    findings = unused(CONTROL_INI, mapping_of(WEAPON_ROWS), {"tmind": branch()}, weapons)
    assert unapplied(findings) == [
        ("thold", DAMAGE, "Damage"),
        ("thold", "MindController.Capacity", "InfiniteMindControl"),
    ]


def test_the_weapon_a_unit_fires_is_unmapped_even_where_the_import_reads_that_weapon() -> None:
    """The rows find a weapon by the unit's Primary, but whether our unit fires it is checked nowhere."""
    actors = {"tmind": branch(MindController=branch(), AttackLeap=branch())}
    findings = unused(CONTROL_INI, mapping_of(WEAPON_ROWS), actors, {"thold": weapon(Dam="SpreadDamage")})
    assert unmapped(findings) == [(ACTOR_SECTIONS, "Primary", 1)]


def test_a_weapons_speed_is_unmapped_unless_a_leaper_takes_it() -> None:
    findings = unused(
        CONTROL_INI,
        mapping_of(WEAPON_ROWS),
        {"tmind": branch(MindController=branch())},
        {"thold": weapon(Dam="SpreadDamage")},
    )
    assert (WEAPON_SECTIONS, "Speed", 1) in unmapped(findings)


def test_unmapped_keys_are_counted_across_each_kinds_sections_in_any_case() -> None:
    ini = (
        "[VehicleTypes]\n1=TTANK\n\n[BuildingTypes]\n1=THALL\n\n"
        "[TTANK]\nExplodes=no\nBib=no\n\n[THALL]\nexplodes=yes\n\n[TOTHER]\nExplodes=no\n\n"
        "[TGUN]\nROF=9\nProjectile=TSHELL\nWarhead=TAP\n\n[TSTONE]\nROF=9\nBright=yes\n\n"
        "[TLONE]\nROF=9\nLobber=yes\nWarhead=TFAR\n\n[TAP]\nWall=yes\n\n[TFAR]\nRocker=yes\n"
    )
    # TSTONE has no Warhead key, so it is no weapon's section, though a weapon of ours has its name; TLONE and
    # its warhead are a weapon of the game's that we lack.
    weapons = {"tgun": weapon(Dam="SpreadDamage"), "tstone": weapon(Dam="SpreadDamage")}
    findings = unused(ini, mapping_of(WEAPON_ROWS), {"ttank": branch(), "thall": branch()}, weapons)
    assert unmapped(findings) == [
        (ACTOR_SECTIONS, "Bib", 1),
        (ACTOR_SECTIONS, "Explodes", 2),
        (WEAPON_SECTIONS, "Projectile", 1),
        (WARHEAD_SECTIONS, "Wall", 1),
    ]


def test_a_key_spelled_twice_in_one_section_counts_once() -> None:
    ini = "[VehicleTypes]\n1=TTANK\n\n[TTANK]\nBib=no\nbib=no\n"
    assert unmapped(unused(ini, mapping_of(WEAPON_ROWS), {"ttank": branch()})) == [(ACTOR_SECTIONS, "Bib", 1)]


def test_a_weapons_own_key_is_unapplied_when_the_record_lacks_it() -> None:
    rules = parse_ini("[TGUN]\nROF=9\nWarhead=TAP\n", "rulesmd.ini")
    findings = unused_keys(
        rules,
        mapping_of(WEAPON_ROWS),
        actors={},
        weapons={"tgun": weapon(Dam="SpreadDamage")},
        unit_weapons={},
        used={("tgun", "warhead")},
    )
    assert unapplied(findings) == [("tgun", "ReloadDelay", "ROF")]


def test_a_weapon_section_that_only_its_case_tells_from_another_is_not_answered_for() -> None:
    """The first of the two fills our weapon, and the import says that it doesn't read the other."""
    ini = "[TGun]\nROF=9\nWarhead=TAP\n\n[TGUN]\nAreaFire=yes\nWarhead=TAP\n\n[TAP]\nWall=yes\n"
    findings = unused(ini, mapping_of(WEAPON_ROWS), {}, {"tgun": weapon(Dam="SpreadDamage")})
    assert unmapped(findings) == [(WARHEAD_SECTIONS, "Wall", 1)]


UNIT_WEAPON = """\
[[unit_weapon]]
actor = "tmagnet"
ini = "Secondary"
weapon = "ShakeWave"
"""


def test_a_weapon_filled_under_a_name_of_ours_is_answered_for() -> None:
    """The keys that the row's import leaves unused are findings about the weapon of ours it fills, and the
    key with which the unit names the weapon is used."""
    ini = (
        "[VehicleTypes]\n1=TMAGNET\n\n[TMAGNET]\nPrimary=TPULL\nSecondary=TSHAKE\n\n"
        "[TSHAKE]\nROF=30\nAreaFire=yes\nWarhead=TAP\n\n[TAP]\nVerses=100%\nWall=yes\n"
    )
    waves = {"ShakeWave": weapon()}
    findings = unused(ini, mapping_of(WEAPON_ROWS + UNIT_WEAPON), {"tmagnet": branch()}, waves)
    assert unapplied(findings) == [("ShakeWave", VERSUS, "Warhead"), ("ShakeWave", VERSUS, "Verses")]
    assert unmapped(findings) == [
        (ACTOR_SECTIONS, "Primary", 1),
        (WEAPON_SECTIONS, "AreaFire", 1),
        (WARHEAD_SECTIONS, "Wall", 1),
    ]


def test_a_section_two_types_share_counts_once() -> None:
    ini = (
        "[BuildingTypes]\n1=TSILO\n2=TTWIN\n\n[TSILO]\nSuperWeapon=TNUKE\n\n[TTWIN]\nSuperWeapon=TNUKE\n\n"
        "[TNUKE]\nRechargeTime=5\nAction=Nuke\n"
    )
    actors = {"tsilo": branch(NukePower=branch()), "ttwin": branch(NukePower=branch())}
    assert unmapped(unused(ini, mapping_of(POWERS), actors)) == [(POWER_SECTIONS, "Action", 1)]


GATTLING = """\
[[gattling]]
flag = "IsGattling"
stages = "WeaponStages"
rate_up = "RateUp"
rate_down = "RateDown"
stage_end = "Stage"
elite_stage_end = "EliteStage"
weapon = "Weapon"
elite_weapon = "EliteWeapon"
trait = "Gattling"
ground = "Armament@primary"
air = "Armament@antiair"
elite_ground = "Armament@elite"
elite_air = "Armament@antiair-elite"
"""
GATTLING_INI = (
    "[VehicleTypes]\n1=TSPIN\n\n[TSPIN]\nIsGattling=yes\nWeaponStages=1\nRateUp=2\nRateDown=3\nStage1=10\n"
    "EliteStage1=8\nWeapon1=TGUN\nEliteWeapon1=TGUN\n\n[TGUN]\nROF=9\nWarhead=TAP\n\n[TAP]\n"
)


def spinning(**armaments: str) -> Node:
    """A gattling of ours that its rules promote, with the stand-in armaments given, each by its weapon."""
    trait = branch(Condition=branch("spin"), Stages=branch("100"), EliteCondition=branch("elite"))
    stand_ins = {f"Armament@{name}": branch(Weapon=branch(weapon)) for name, weapon in armaments.items()}
    return branch(Gattling=trait, **stand_ins)


def unused_of_gattling(ini: str, ours: Node) -> list[Finding]:
    weapons = {"tgun": weapon(Dam="SpreadDamage")}
    return unused(ini, mapping_of(WEAPON_ROWS + GATTLING), {"tspin": ours}, weapons)


def test_a_gattlings_keys_are_used_up_by_the_trait_and_its_stand_ins() -> None:
    findings = unused_of_gattling(GATTLING_INI, spinning(primary="tgun", elite="tgun"))
    assert (unapplied(findings), unmapped(findings)) == ([], [])


def test_a_stage_weapon_without_a_stand_in_of_ours_is_unmapped() -> None:
    """Other units name their weapons with the same keys, so these belong to the weapons' family."""
    findings = unused_of_gattling(GATTLING_INI, spinning(primary="tgun"))
    assert (unapplied(findings), unmapped(findings)) == ([], [(ACTOR_SECTIONS, "EliteWeapon1", 1)])


def test_a_gattling_whose_actor_lacks_the_trait_is_unapplied_at_each_of_its_fields() -> None:
    """The import reports the flag itself, so that one counts as used."""
    findings = unused_of_gattling(GATTLING_INI, branch())
    assert unapplied(findings) == [
        ("tspin", "Gattling.Stages", "WeaponStages"),
        ("tspin", "Gattling.RateUp", "RateUp"),
        ("tspin", "Gattling.RateDown", "RateDown"),
        ("tspin", "Gattling.Stages", "Stage1"),
        ("tspin", "Gattling.EliteStages", "EliteStage1"),
    ]
    assert unmapped(findings) == [(ACTOR_SECTIONS, "EliteWeapon1", 1), (ACTOR_SECTIONS, "Weapon1", 1)]


def test_a_numbered_key_that_a_row_reads_for_other_actors_alone_is_still_the_gattlings() -> None:
    """A row for some actors doesn't hide where the key's number sends it in the other actors' sections."""
    row = (
        '[[actor]]\nini = "Stage1"\ntrait = "TOther"\nfield = "Stage"\nconversion = "integer"\n'
        'actors = ["TOTHER"]\n'
    )
    weapons = {"tgun": weapon(Dam="SpreadDamage")}
    findings = unused(GATTLING_INI, mapping_of(WEAPON_ROWS + GATTLING + row), {"tspin": branch()}, weapons)
    assert ("tspin", "Gattling.Stages", "Stage1") in unapplied(findings)


@pytest.mark.parametrize(
    "ours, expected",
    [
        pytest.param(branch(), [], id="nor-do-our-rules"),
        pytest.param(spinning(primary="tgun"), [("tspin", "Gattling", "IsGattling")], id="but-our-rules-do"),
    ],
)
def test_a_section_that_calls_its_type_no_gattling(ours: Node, expected: list[tuple[str, str, str]]) -> None:
    ini = "[VehicleTypes]\n1=TSPIN\n\n[TSPIN]\nIsGattling=no\n"
    assert unapplied(unused_of_gattling(ini, ours)) == expected


DISCOUNT = (
    '[[cost_bonus]]\nini = "UnitsCostBonus"\nlist = "VehicleTypes"\n'
    'trait = "ProductionCostMultiplier@plant"\nfield = "Multiplier"\nconversion = "percent"\n'
)
INHERITANCE = (
    '[[flag_inherit]]\nini = "ImmuneToPsionics"\nlist = "VehicleTypes"\ninherits_if = false\n'
    'default = false\nkey = "Inherits@MC"\ntemplate = "^TControllable"\n'
)


@pytest.mark.parametrize(
    "rows, entry, path",
    [
        pytest.param(
            DISCOUNT,
            "UnitsCostBonus=.6",
            "ProductionCostMultiplier@plant.Multiplier",
            id="a-discount-of-a-building-that-is-no-factory-plant",
        ),
        pytest.param(
            INHERITANCE, "ImmuneToPsionics=no", "^TControllable", id="an-inheritance-of-another-lists-types"
        ),
    ],
)
def test_a_key_whose_row_passes_its_type_over_is_unapplied(rows: str, entry: str, path: str) -> None:
    ini = f"[BuildingTypes]\n1=THALL\n\n[THALL]\n{entry}\n"
    assert unapplied(unused(ini, mapping_of(rows), {"thall": branch()})) == [
        ("thall", path, entry.partition("=")[0])
    ]


def test_a_type_the_plants_discount_without_its_trait_is_unapplied() -> None:
    mapping = mapping_of(DISCOUNT)
    assert [(f.verdict, f.subject, f.path, f.source) for f in undiscounted(mapping, ["ttank"])] == [
        (
            Verdict.UNAPPLIED,
            "ttank",
            "ProductionCostMultiplier@plant.Multiplier",
            "the factory plants' discount",
        )
    ]
