"""Tests for tools/fidelity/left_out.py: what our rules say where a section, written for the test, says
nothing."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from effective import EffectiveRules, EffectiveWeapon, FieldValue, LoadedObject, Members
from findings import Finding, Verdict
from ini import parse_ini
from left_out import left_out_keys
from miniyaml import Node
from rules_from_ini import load_mapping

MAPPING = load_mapping(
    """\
actor_lists = ["VehicleTypes", "BuildingTypes"]
damage_warheads = ["SpreadDamage", "TargetDamage"]

[[actor]]
ini = "Sight"
trait = "RevealsShroud"
field = "Range"
conversion = "cells"
default = "1"

[[actor]]
ini = "Storage"
trait = "StoresResources"
field = "Capacity"
conversion = "integer"
lists = ["VehicleTypes"]

[[actor]]
ini = "Image"
trait = "RenderVoxels"
field = "Image"
conversion = "actor_name"
actors = ["TTank"]

[[actor]]
ini = "OmniCrushResistant"
trait = "Crushable"
field = "CrushClasses"
conversion = "omni_crush_classes"
default = "no"

[[removal]]
ini = "Warpable"
traits = ["Erasable", "Targetable@erasable"]
lists = ["VehicleTypes"]

[[removal]]
ini = "Capturable"
traits = ["Capturable"]
default = false

[[weapon]]
ini = "Burst"
field = "Burst"
conversion = "integer"
default = "1"

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"

[[damage_warhead]]
ini = "Damage"
field = "Damage"
conversion = "integer"
"""
)

Traits = dict[str, dict[str, FieldValue]]


def node(value: str | None = None, /, **children: Node) -> Node:
    return Node(value, dict(children))


def left_out_of_a_tank(
    section: str, ours: Traits, *, loaded: dict[str, Node], by_hand: dict[str, Node] | None = None
) -> list[Finding]:
    """The findings for a vehicle whose section reads `section`; its flag takes its ability away, so that
    leaves none. `loaded` is what our rules set with the import merged in, and `by_hand` without it, the same
    unless given."""
    rules = parse_ini(f"[VehicleTypes]\n1=TTANK\n\n[TTANK]\nWarpable=no\n{section}", "rulesmd.ini")
    return left_out_keys(
        rules,
        MAPPING,
        actors={"TTank": node(**(loaded if by_hand is None else by_hand))},
        weapons={},
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors={"TTank": node(**loaded)},
        loaded_weapons={},
        effective=EffectiveRules(actors={"ttank": ours}, weapons={}),
    )


def test_a_value_where_the_section_says_nothing_compares_with_the_default() -> None:
    ours: Traits = {"RevealsShroud": {"Range": "6c0"}}
    assert left_out_of_a_tank("", ours, loaded={"RevealsShroud": node(Range=node("6c0"))}) == [
        Finding(
            Verdict.LEFT_OUT,
            subject="TTank",
            path="RevealsShroud.Range",
            key="Sight",
            ours="6c0",
            original="1c0",
            source="[TTANK] Sight: left out",
        )
    ]


def test_the_default_matches_whoever_set_it() -> None:
    ours: Traits = {"RevealsShroud": {"Range": "1024"}}
    for trait in (node(), node(Range=node("1024"))):
        findings = left_out_of_a_tank("", ours, loaded={"RevealsShroud": trait})
        assert [(f.verdict, f.path) for f in findings] == [(Verdict.MATCH, "RevealsShroud.Range")]


def test_the_engines_own_default_is_compared_too() -> None:
    """A field that neither side sets still differs when the engine's default is not the original's."""
    ours: Traits = {"RevealsShroud": {"Range": "0"}}
    findings = left_out_of_a_tank("", ours, loaded={"RevealsShroud": node()})
    assert [f.verdict for f in findings] == [Verdict.LEFT_OUT]


def test_a_default_that_names_a_set_compares_its_members() -> None:
    ours: Traits = {"Crushable": {"CrushClasses": Members(frozenset({"omnicrushable", "vehicle"}))}}
    findings = left_out_of_a_tank("", ours, loaded={"Crushable": node()})
    assert [f.verdict for f in findings] == [Verdict.MATCH]


def test_without_a_default_only_a_value_that_our_rules_set_is_a_finding() -> None:
    ours: Traits = {"StoresResources": {"Capacity": "9"}}
    assert left_out_of_a_tank("", ours, loaded={"StoresResources": node()}) == []
    findings = left_out_of_a_tank("", ours, loaded={"StoresResources": node(Capacity=node("9"))})
    assert findings == [
        Finding(
            Verdict.LEFT_OUT,
            subject="TTank",
            path="StoresResources.Capacity",
            key="Storage",
            ours="9",
            source="[TTANK] Storage: left out",
        )
    ]


def test_a_value_that_the_import_gave_the_inherited_type_is_a_finding() -> None:
    """Our hand-written rules set none of it, so only the rules with the import merged in show it (D-083)."""
    findings = left_out_of_a_tank(
        "",
        {"StoresResources": {"Capacity": "9"}},
        loaded={"StoresResources": node(Capacity=node("9"))},
        by_hand={"StoresResources": node()},
    )
    assert [(f.verdict, f.key, f.ours) for f in findings] == [(Verdict.LEFT_OUT, "Storage", "9")]


def test_a_key_the_section_has_is_the_imports() -> None:
    ours: Traits = {"RevealsShroud": {"Range": "6c0"}, "StoresResources": {"Capacity": "9"}}
    loaded = {"RevealsShroud": node(Range=node("6c0")), "StoresResources": node(Capacity=node("9"))}
    assert left_out_of_a_tank("sight=3\nStorage=4\n", ours, loaded=loaded) == []


def test_a_field_that_the_import_wrote_from_another_key_is_not_compared() -> None:
    """The comparison of what the import writes answers for it, with a default as without one."""
    rules = parse_ini(
        "[VehicleTypes]\n1=TTANK\n\n[TTANK]\nArmor=none\n\n[TGUN]\nWarhead=TAP\n", "rulesmd.ini"
    )
    tank = node(RevealsShroud=node(Range=node("6c0")), StoresResources=node(Capacity=node("9")))
    gun = node(Burst=node("3"), ReloadDelay=node("7"))
    ours: Traits = {"RevealsShroud": {"Range": "6c0"}, "StoresResources": {"Capacity": "9"}}

    def findings(
        imported_actors: dict[str, Node], imported_weapons: dict[str, Node]
    ) -> list[tuple[str, str]]:
        found = left_out_keys(
            rules,
            MAPPING,
            actors={"ttank": node()},
            weapons={"tgun": node()},
            unit_weapons={},
            imported_actors=imported_actors,
            imported_weapons=imported_weapons,
            loaded_actors={"ttank": tank},
            loaded_weapons={"tgun": gun},
            effective=EffectiveRules(
                actors={"ttank": ours},
                weapons={"tgun": EffectiveWeapon({"Burst": "3", "ReloadDelay": "7"}, {})},
            ),
        )
        return [(f.subject, f.path) for f in found if f.key != "Warpable"]

    assert findings({}, {}) == [
        ("ttank", "RevealsShroud.Range"),
        ("ttank", "StoresResources.Capacity"),
        ("tgun", "Burst"),
        ("tgun", "ReloadDelay"),
    ]
    assert findings({"ttank": tank}, {"tgun": gun}) == []
    assert findings({"ttank": node(RevealsShroud=node())}, {"tgun": node(Burst=node("3"))}) == [
        ("ttank", "RevealsShroud.Range"),
        ("ttank", "StoresResources.Capacity"),
        ("tgun", "ReloadDelay"),
    ]


def test_a_trait_the_actor_lacks_has_nothing_to_compare() -> None:
    assert left_out_of_a_tank("", {}, loaded={}) == []


def test_a_row_is_compared_for_its_own_lists_alone() -> None:
    rules = parse_ini("[BuildingTypes]\n1=THALL\n\n[THALL]\nArmor=none\n", "rulesmd.ini")
    actors = {"thall": node(StoresResources=node(Capacity=node("9")))}
    findings = left_out_keys(
        rules,
        MAPPING,
        actors=actors,
        weapons={},
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors=actors,
        loaded_weapons={},
        effective=EffectiveRules(actors={"thall": {"StoresResources": {"Capacity": "9"}}}, weapons={}),
    )
    assert findings == []


def test_a_row_for_some_actors_is_compared_for_those_alone() -> None:
    """The tank's look is our own where its section names none; a building's is no business of the row."""
    looks = {"RenderVoxels": node(Image=node("tlook"))}
    tank = left_out_of_a_tank("", {"RenderVoxels": {"Image": "tlook"}}, loaded=looks)
    assert [(finding.verdict, finding.key) for finding in tank] == [(Verdict.LEFT_OUT, "Image")]
    rules = parse_ini("[BuildingTypes]\n1=THALL\n\n[THALL]\nArmor=none\n", "rulesmd.ini")
    actors = {"thall": node(**looks)}
    findings = left_out_keys(
        rules,
        MAPPING,
        actors=actors,
        weapons={},
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors=actors,
        loaded_weapons={},
        effective=EffectiveRules(actors={"thall": {"RenderVoxels": {"Image": "tlook"}}}, weapons={}),
    )
    assert findings == []


@pytest.mark.parametrize(
    "type_list, ours, expected",
    [
        pytest.param(
            "VehicleTypes", {"Erasable": {}}, [(Verdict.MATCH, "", "present")], id="has-the-ability"
        ),
        pytest.param("VehicleTypes", {}, [(Verdict.LEFT_OUT, "Warpable", "absent")], id="lacks-it"),
        pytest.param(
            "VehicleTypes",
            {"Targetable@erasable": {}},
            [(Verdict.LEFT_OUT, "Warpable", "absent")],
            id="has-only-what-comes-with-it",
        ),
        pytest.param("BuildingTypes", {}, [], id="a-list-without-the-ability"),
    ],
)
def test_a_missing_flag_leaves_a_type_its_ability(
    type_list: str, ours: Traits, expected: list[tuple[Verdict, str, str]]
) -> None:
    rules = parse_ini(f"[{type_list}]\n1=TTANK\n\n[TTANK]\nArmor=none\n", "rulesmd.ini")
    findings = left_out_keys(
        rules,
        MAPPING,
        actors={"ttank": node()},
        weapons={},
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors={"ttank": node()},
        loaded_weapons={},
        effective=EffectiveRules(actors={"ttank": ours}, weapons={}),
    )
    assert [(f.verdict, f.key, f.ours) for f in findings] == expected
    assert all((f.subject, f.path, f.original) == ("ttank", "Erasable", "present") for f in findings)


@pytest.mark.parametrize(
    "flag, ability",
    [
        pytest.param("Warpable=no", "Erasable", id="it-says-so"),
        pytest.param(
            "Warpable=no\nCapturable=no", "Capturable", id="it-says-so-though-the-row-has-a-default"
        ),
        pytest.param("Warpable=no", "Capturable", id="left-out-it-says-so-by-the-rows-default"),
    ],
)
def test_a_flag_that_takes_an_ability_away_asks_nothing_of_the_actor_without_it(
    flag: str, ability: str
) -> None:
    """The comparison of what the import writes judges the removal itself."""
    rules = parse_ini(f"[VehicleTypes]\n1=TTANK\n\n[TTANK]\n{flag}\n", "rulesmd.ini")
    findings = left_out_keys(
        rules,
        MAPPING,
        actors={"ttank": node(**{ability: node()})},
        weapons={},
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors={"ttank": node()},
        loaded_weapons={},
        effective=EffectiveRules(actors={"ttank": {}}, weapons={}),
    )
    assert findings == []


@pytest.mark.parametrize("type_list", ["VehicleTypes", "BuildingTypes"])
@pytest.mark.parametrize(
    "by_hand, ours, expected",
    [
        pytest.param({"Erasable": node()}, {"Erasable": {}}, [(Verdict.MATCH, "", "")], id="has-it"),
        pytest.param(
            {"Erasable": node()},
            {},
            [(Verdict.LOST, "Warpable", "[TTANK] Warpable=yes")],
            id="loses-it-with-the-type-it-inherits",
        ),
        pytest.param({}, {}, [], id="never-had-it-so-the-flag-is-unused"),
    ],
)
def test_a_flag_that_keeps_an_ability_is_compared_too(
    type_list: str, by_hand: dict[str, Node], ours: Traits, expected: list[tuple[Verdict, str, str]]
) -> None:
    """A removal that the import writes for a type reaches the types that inherit it, whatever their own
    sections say (D-083). The row's lists say nothing here: a section's word counts for a type of any list."""
    rules = parse_ini(f"[{type_list}]\n1=TTANK\n\n[TTANK]\nWarpable=yes\n", "rulesmd.ini")
    findings = left_out_keys(
        rules,
        MAPPING,
        actors={"ttank": node(**by_hand)},
        weapons={},
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors={"ttank": node()},
        loaded_weapons={},
        effective=EffectiveRules(actors={"ttank": ours}, weapons={}),
    )
    assert [(f.verdict, f.key, f.source) for f in findings] == expected
    assert all((f.subject, f.path, f.original) == ("ttank", "Erasable", "present") for f in findings)


def test_an_actor_or_weapon_the_engine_lacks_is_the_comparisons_to_report() -> None:
    rules = parse_ini(
        "[VehicleTypes]\n1=TTANK\n\n[TTANK]\nArmor=none\n\n[TGUN]\nWarhead=TAP\n", "rulesmd.ini"
    )
    actors, weapons = {"ttank": node(RevealsShroud=node())}, {"tgun": node()}
    findings = left_out_keys(
        rules,
        MAPPING,
        actors=actors,
        weapons=weapons,
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors=actors,
        loaded_weapons=weapons,
        effective=EffectiveRules(actors={}, weapons={}),
    )
    assert findings == []


def test_a_weapons_fields_and_its_one_damage_warheads_compare() -> None:
    rules = parse_ini("[TGUN]\nROF=9\nWarhead=TAP\n", "rulesmd.ini")
    ours = EffectiveWeapon(
        fields={"Burst": "2"}, warheads={"Warhead@1Dam": LoadedObject("SpreadDamage", {"Damage": "5"})}
    )
    weapons = {"TGun": node(**{"Warhead@1Dam": node("SpreadDamage", Damage=node("5"))})}
    findings = left_out_keys(
        rules,
        MAPPING,
        actors={},
        weapons=weapons,
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors={},
        loaded_weapons=weapons,
        effective=EffectiveRules(actors={}, weapons={"tgun": ours}),
    )
    assert [(f.verdict, f.subject, f.path, f.key) for f in findings] == [
        (Verdict.LEFT_OUT, "TGun", "Burst", "Burst"),
        (Verdict.LEFT_OUT, "TGun", "Warhead@1Dam.Damage", "Damage"),
    ]


@pytest.mark.parametrize("is_set", [True, False])
def test_a_weapons_field_without_a_default_is_a_finding_only_when_our_rules_set_it(is_set: bool) -> None:
    """Whether by hand or, as here, in the import alone, which gave it to the weapon this one inherits."""
    rules = parse_ini("[TGUN]\nBurst=1\nWarhead=TAP\n", "rulesmd.ini")
    findings = left_out_keys(
        rules,
        MAPPING,
        actors={},
        weapons={"tgun": node()},
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors={},
        loaded_weapons={"tgun": node(ReloadDelay=node("9")) if is_set else node()},
        effective=EffectiveRules(
            actors={}, weapons={"tgun": EffectiveWeapon(fields={"ReloadDelay": "9"}, warheads={})}
        ),
    )
    assert [(f.path, f.key, f.ours) for f in findings] == ([("ReloadDelay", "ROF", "9")] if is_set else [])


def test_the_damage_of_a_weapon_with_two_damage_warheads_is_not_compared() -> None:
    rules = parse_ini("[TGUN]\nROF=9\nBurst=1\nWarhead=TAP\n", "rulesmd.ini")
    warheads = {"Warhead@1Dam": node("SpreadDamage", Damage=node("5")), "Warhead@2Dam": node("TargetDamage")}
    loaded: dict[str, LoadedObject] = {
        "Warhead@1Dam": LoadedObject("SpreadDamage", {"Damage": "5"}),
        "Warhead@2Dam": LoadedObject("TargetDamage", {"Damage": "0"}),
    }
    weapons = {"tgun": node(**warheads)}
    findings = left_out_keys(
        rules,
        MAPPING,
        actors={},
        weapons=weapons,
        unit_weapons={},
        imported_actors={},
        imported_weapons={},
        loaded_actors={},
        loaded_weapons=weapons,
        effective=EffectiveRules(actors={}, weapons={"tgun": EffectiveWeapon(fields={}, warheads=loaded)}),
    )
    assert findings == []


def test_a_weapon_filled_under_a_name_of_ours_is_asked_too() -> None:
    """The magnet's wave, which a [[unit_weapon]] row fills from [TSHAKE], whose section leaves ROF out."""
    rules = parse_ini("[TSHAKE]\nBurst=1\nWarhead=TAP\n", "rulesmd.ini")
    waves = {"ShakeWave": node(ReloadDelay=node("9"))}
    ours = EffectiveWeapon(fields={"ReloadDelay": "9"}, warheads={})
    findings = left_out_keys(
        rules,
        MAPPING,
        actors={},
        weapons=waves,
        unit_weapons={"tshake": ("ShakeWave",)},
        imported_actors={},
        imported_weapons={},
        loaded_actors={},
        loaded_weapons=waves,
        effective=EffectiveRules(actors={}, weapons={"shakewave": ours}),
    )
    assert [(f.verdict, f.subject, f.key) for f in findings] == [(Verdict.LEFT_OUT, "ShakeWave", "ROF")]
