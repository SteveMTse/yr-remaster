"""Tests for tools/fidelity/rules_diff.py: the whole diff on rules written for the tests, and the types, the
weapons and the values that nothing could be compared for."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from effective import EffectiveRules, EffectiveWeapon, LoadedObject
from findings import Finding, Verdict
from ini import parse_ini
from miniyaml import Node
from rules_diff import diff_rules, unconverted, unmatched_types, unmatched_weapons
from rules_from_ini import load_mapping
from unused import ACTOR_SECTIONS

MAPPING = load_mapping(
    """\
actor_lists = ["InfantryTypes", "BuildingTypes"]
damage_warheads = ["SpreadDamage"]

[[actor]]
ini = "Strength"
trait = "Health"
field = "HP"
conversion = "integer"

[[actor]]
ini = "Speed"
trait = "Mobile"
field = "Speed"
conversion = "speed"
lists = ["InfantryTypes"]

[[actor]]
ini = "Sight"
trait = "RevealsShroud"
field = "Range"
conversion = "cells"
default = "1"

[[cost_bonus]]
ini = "TBonus"
list = "InfantryTypes"
trait = "TDiscount"
field = "Multiplier"
conversion = "percent"

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"

[[weapon]]
ini = "Range"
field = "Range"
conversion = "cells"

[[gas]]
animation = "[General] TGas"
link = 1
weapon = "TCloud"
pulse = "TPuff"
"""
)


def leaf(value: str) -> Node:
    return Node(value, {})


def branch(value: str | None = None, /, **children: Node) -> Node:
    return Node(value, dict(children))


def test_a_type_without_an_actor_is_unmatched() -> None:
    rules = parse_ini("[InfantryTypes]\n1=TSOLDIER\n2=TGHOST\n\n[BuildingTypes]\n1=TWALL\n")
    findings = unmatched_types(rules, MAPPING, {"tsoldier": branch(), "TWALL": branch()})
    assert findings == [Finding(Verdict.UNMATCHED, subject="TGHOST")]


def test_a_weapon_without_a_weapon_of_ours_is_unmatched() -> None:
    rules = parse_ini("[TGUN]\nWarhead=AP\n\n[AP]\nVerses=100%\n\n[TSOLDIER]\nStrength=1\n")
    assert [(f.verdict, f.subject, f.key) for f in unmatched_weapons(rules, {}, {})] == [
        (Verdict.UNMATCHED, "TGUN", "Warhead")
    ]
    assert unmatched_weapons(rules, {"tgun": branch()}, {}) == []


def test_a_weapon_that_fills_one_of_ours_under_another_name_is_matched() -> None:
    rules = parse_ini("[TSHAKE]\nWarhead=AP\n\n[TPULL]\nWarhead=AP\n\n[AP]\nVerses=100%\n")
    findings = unmatched_weapons(rules, {"ShakeWave": branch()}, {"tshake": ("ShakeWave",)})
    assert [f.subject for f in findings] == ["TPULL"]


@pytest.mark.parametrize(
    "entry, subject, key",
    [
        pytest.param("[TPET] Speed=x: not a number", "TPET", "Speed", id="a-key-with-its-value"),
        pytest.param("[TPET] Foundation: missing, so ...", "TPET", "Foundation", id="a-key-left-out"),
        pytest.param("[General]: missing, so ...", "General", "", id="a-section-left-out"),
        pytest.param("[TPET] art section TART: missing, so ...", "TPET", "", id="prose-after-a-section"),
        pytest.param("thall: its Exit@1 would lie on ...", "thall", "", id="an-actor-of-ours"),
        pytest.param("[[gas]] TCloud: our rules have no ...", "TCloud", "", id="a-row-for-a-weapon"),
        pytest.param("[[unit_weapon]] tpet Primary: no ...", "tpet", "", id="a-row-for-an-actors-weapon"),
        pytest.param("prose alone", "", "", id="prose-that-names-nothing"),
    ],
)
def test_a_kept_entry_is_unconverted_with_its_text_private(entry: str, subject: str, key: str) -> None:
    assert unconverted([entry]) == [Finding(Verdict.UNCONVERTED, subject=subject, key=key, source=entry)]


def test_diff_rules_runs_the_import_and_every_check() -> None:
    """One finding at least of every check the diff makes, so that none can be left out."""
    game_rules = parse_ini(
        "[InfantryTypes]\n1=TSOLDIER\n2=TGHOST\n\n[BuildingTypes]\n1=TWALL\n2=TPLANT\n3=THALL\n\n"
        "[TSOLDIER]\nStrength=100\nSpeed=4\nExplodes=no\nSight=3\n\n"
        "[TWALL]\nStrength=200\n\n[TPLANT]\nStrength=x\nSpeed=2\nFactoryPlant=yes\nTBonus=.5\n\n"
        "[THALL]\nImage=THALLART\n\n"
        "[TGUN]\nROF=20\nWarhead=TAP\n\n[TAP]\nVerses=100%\n\n[TCANNON]\nROF=30\nWarhead=TAP\n",
        "rulesmd.ini",
    )
    actors = {
        "tsoldier": branch(Health=branch(), Mobile=branch(), RevealsShroud=branch(), Buildable=branch()),
        "twall": branch(Health=branch(), RevealsShroud=branch()),
        "tplant": branch(Health=branch()),
        "thall": branch(Building=branch(), Health=branch()),
    }
    effective = EffectiveRules(
        actors={
            "tsoldier": {
                "Buildable": {"Prerequisites": "barracks"},
                "Health": {"HP": "100"},
                "Mobile": {"Speed": "1"},
                "RevealsShroud": {"Range": "3c0"},
            },
            "twall": {"Health": {"HP": "150"}, "RevealsShroud": {"Range": "5c0"}},
            "tplant": {"Health": {"HP": "1"}},
            "thall": {"Building": {"Dimensions": "2,2", "Footprint": "x"}, "Health": {"HP": "300"}},
        },
        weapons={
            "tgun": EffectiveWeapon(
                fields={"ReloadDelay": "20", "Range": "6c0"},
                warheads={"Warhead@1Eff": LoadedObject("CreateEffect", {})},
            )
        },
    )
    # With the import merged in, two of them keep a value that it gave to what they inherit.
    inherited_health = {**actors, "thall": branch(Building=branch(), Health=branch(HP=leaf("300")))}
    inherited_range = branch(Range=leaf("6c0"), **{"Warhead@1Eff": branch("CreateEffect")})
    findings = diff_rules(
        game_rules,
        parse_ini("[THALLART]\nFoundation=2x2\n", "artmd.ini"),
        MAPPING,
        actors=actors,
        weapons={"tgun": branch(**{"Warhead@1Eff": branch("CreateEffect")})},
        loaded_actors=inherited_health,
        loaded_weapons={"tgun": inherited_range},
        effective=effective,
        string_keys=frozenset(),
        drawn_from_art={},
        own={},
    )
    assert [(f.verdict, f.subject, f.path, f.key) for f in findings] == [
        (Verdict.MATCH, "tsoldier", "Health.HP", ""),
        (Verdict.OVERRIDDEN, "tsoldier", "Mobile.Speed", ""),
        (Verdict.MATCH, "tsoldier", "RevealsShroud.Range", ""),
        (Verdict.OVERRIDDEN, "twall", "Health.HP", ""),
        (Verdict.OVERRIDDEN, "thall", "Building.Footprint", ""),
        (Verdict.MATCH, "thall", "Building.Dimensions", ""),
        (Verdict.MATCH, "tgun", "ReloadDelay", ""),
        (Verdict.OVERRIDDEN, "tsoldier", "Buildable.Prerequisites", ""),
        (Verdict.MATCH, "twall", "Buildable.Prerequisites", ""),
        (Verdict.MATCH, "tplant", "Buildable.Prerequisites", ""),
        (Verdict.MATCH, "thall", "Buildable.Prerequisites", ""),
        (Verdict.LEFT_OUT, "twall", "RevealsShroud.Range", "Sight"),
        (Verdict.LEFT_OUT, "thall", "Health.HP", "Strength"),
        (Verdict.LEFT_OUT, "tgun", "Range", "Range"),
        (Verdict.UNAPPLIED, "tplant", "Mobile.Speed", "Speed"),
        (Verdict.UNAPPLIED, "tgun", "SpreadDamage.Versus", "Warhead"),
        (Verdict.UNAPPLIED, "tgun", "SpreadDamage.Versus", "Verses"),
        (Verdict.UNMAPPED, ACTOR_SECTIONS, "", "Explodes"),
        (Verdict.UNMAPPED, ACTOR_SECTIONS, "", "Image"),
        (Verdict.UNAPPLIED, "tsoldier", "TDiscount.Multiplier", ""),
        (Verdict.UNMATCHED, "TGHOST", "", ""),
        (Verdict.UNMATCHED, "TCANNON", "", "Warhead"),
        (Verdict.UNCONVERTED, "TPLANT", "", "Strength"),
        (Verdict.UNCONVERTED, "TCloud", "", ""),
    ]


GATTLING_ROWS = """\
actor_lists = ["InfantryTypes"]
damage_warheads = ["SpreadDamage"]

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "integer"

[[weapon]]
ini = "Range"
field = "Range"
conversion = "cells"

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


def test_a_weapon_the_import_makes_counts_as_ours() -> None:
    """A gattling's stage weapon that our rules lack inherits its stand-in's: it isn't unmatched, and the
    range it keeps from the stand-in, which its section leaves out, is found."""
    game_rules = parse_ini(
        "[InfantryTypes]\n1=TSPIN\n\n[TSPIN]\nIsGattling=yes\nWeaponStages=1\nStage1=10\nWeapon1=TSTAGE\n\n"
        "[TSTAGE]\nROF=20\nWarhead=TAP\n\n[TOTHER]\nROF=30\nWarhead=TAP\n\n[TAP]\n",
        "rulesmd.ini",
    )
    trait = branch(Condition=leaf("spin"), Stages=leaf("100"), RateUp=leaf("1"), RateDown=leaf("1"))
    stand_in = {"Armament@primary": branch(Weapon=leaf("tstandin"))}
    actors = {"tspin": branch(Gattling=trait, **stand_in)}
    weapons = {"tstandin": branch(Range=leaf("6c0"))}
    stage_armament = {"Weapon": "tstage", "RequiresCondition": "spin == 0"}
    effective = EffectiveRules(
        actors={"tspin": {"Gattling": {"Stages": "10"}, "Armament@primary-1": dict(stage_armament)}},
        weapons={"tstage": EffectiveWeapon(fields={"ReloadDelay": "20", "Range": "6c0"}, warheads={})},
    )
    findings = diff_rules(
        game_rules,
        parse_ini("", "artmd.ini"),
        load_mapping(GATTLING_ROWS),
        actors=actors,
        weapons=weapons,
        loaded_actors=actors,
        loaded_weapons={**weapons, "TSTAGE": branch(Range=leaf("6c0"), ReloadDelay=leaf("20"))},
        effective=effective,
        string_keys=frozenset(),
        drawn_from_art={},
        own={},
    )
    of_weapons = [f for f in findings if f.subject in ("TSTAGE", "TOTHER")]
    assert [(f.verdict, f.subject, f.path, f.key) for f in of_weapons] == [
        (Verdict.MATCH, "TSTAGE", "ReloadDelay", ""),
        (Verdict.LEFT_OUT, "TSTAGE", "Range", "Range"),
        (Verdict.UNAPPLIED, "TSTAGE", "SpreadDamage.Versus", "Warhead"),
        (Verdict.UNMATCHED, "TOTHER", "", "Warhead"),
    ]


def test_a_field_that_two_keys_fill_is_compared_with_the_one_that_is_there() -> None:
    """The other key, which the section leaves out, says nothing of it, whatever its default."""
    mapping = load_mapping(
        'actor_lists = ["VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n\n'
        '[[actor]]\nini = "TSeats"\ntrait = "Cargo"\nfield = "MaxWeight"\nconversion = "integer"\n\n'
        '[[actor]]\nini = "TBeds"\ntrait = "Cargo"\nfield = "MaxWeight"\nconversion = "integer"\n'
        'default = "0"\n\n'
        '[[weapon]]\nini = "TPause"\nfield = "ReloadDelay"\nconversion = "integer"\n\n'
        '[[weapon]]\nini = "TWait"\nfield = "ReloadDelay"\nconversion = "integer"\ndefault = "0"\n'
    )
    findings = diff_rules(
        parse_ini(
            "[VehicleTypes]\n1=TBUS\n\n[TBUS]\nTSeats=4\n\n[TGUN]\nTPause=33\nWarhead=TAP\n\n[TAP]\n",
            "rulesmd.ini",
        ),
        parse_ini("", "artmd.ini"),
        mapping,
        actors={"tbus": branch(Cargo=branch())},
        weapons={"tgun": branch()},
        loaded_actors={"tbus": branch(Cargo=branch(MaxWeight=leaf("4")))},
        loaded_weapons={"tgun": branch(ReloadDelay=leaf("33"))},
        effective=EffectiveRules(
            actors={"tbus": {"Cargo": {"MaxWeight": "4"}}},
            weapons={"tgun": EffectiveWeapon(fields={"ReloadDelay": "33"}, warheads={})},
        ),
        string_keys=frozenset(),
        drawn_from_art={},
        own={},
    )
    assert [(f.verdict, f.path) for f in findings if f.path in ("Cargo.MaxWeight", "ReloadDelay")] == [
        (Verdict.MATCH, "Cargo.MaxWeight"),
        (Verdict.MATCH, "ReloadDelay"),
    ]


def test_a_removal_our_actor_inherits_is_compared_where_the_import_writes_it() -> None:
    """The import writes no removal for a trait that the actor has lost already (D-103)."""
    mapping = load_mapping(
        'actor_lists = ["BuildingTypes"]\ndamage_warheads = ["SpreadDamage"]\n\n'
        '[[removal]]\nini = "BaseNormal"\ntraits = ["GivesArea"]\nlists = ["BuildingTypes"]\n'
    )
    actors = {name: branch(GivesArea=branch()) for name in ("tbase", "tyard")}
    findings = diff_rules(
        parse_ini("[BuildingTypes]\n1=TBASE\n2=TYARD\n\n[TBASE]\nBaseNormal=no\n\n[TYARD]\nBaseNormal=no\n"),
        parse_ini("", "artmd.ini"),
        mapping,
        actors=actors,
        weapons={},
        loaded_actors={name: branch() for name in actors},
        loaded_weapons={},
        effective=EffectiveRules(actors={name: {} for name in actors}, weapons={}),
        string_keys=frozenset(),
        drawn_from_art={},
        own={"tbase": (("GivesArea", None),), "tyard": (("Inherits", "tbase"),)},
    )
    assert [finding for finding in findings if finding.path != "Buildable.Prerequisites"] == [
        Finding(Verdict.MATCH, subject="tbase", path="-GivesArea", ours="absent", original="removed")
    ]
