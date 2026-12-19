"""Tests for tools/fidelity/compare.py, on trees and rules written for the tests."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

import compare
from effective import EffectiveRules, EffectiveWeapon, FieldValue, LoadedObject, Members
from findings import Finding, Verdict
from miniyaml import Node, Tree


def leaf(value: str) -> Node:
    return Node(value, {})


def tree(**actors: Node) -> Tree:
    return dict(actors)


def branch(value: str | None = None, /, **children: Node) -> Node:
    return Node(value, dict(children))


def rules(**actors: dict[str, dict[str, FieldValue]]) -> EffectiveRules:
    return EffectiveRules(actors=actors, weapons={})


def verdicts(findings: list[Finding]) -> list[tuple[Verdict, str, str]]:
    return [(f.verdict, f.subject, f.path) for f in findings]


def test_equal_values_match_and_keep_both_values_private() -> None:
    findings = compare.diff_actor_tree(
        tree(tsoldier=branch(Health=branch(HP=leaf("100")))), rules(tsoldier={"Health": {"HP": "100"}})
    )
    assert findings == [
        Finding(Verdict.MATCH, subject="tsoldier", path="Health.HP", ours="100", original="100")
    ]


def test_values_compare_in_canonical_form() -> None:
    findings = compare.diff_actor_tree(
        tree(tsoldier=branch(RevealsShroud=branch(Range=leaf("1024")))),
        rules(tsoldier={"RevealsShroud": {"Range": "1c0"}}),
    )
    assert verdicts(findings) == [(Verdict.MATCH, "tsoldier", "RevealsShroud.Range")]


def test_a_changed_value_is_overridden() -> None:
    findings = compare.diff_actor_tree(
        tree(tsoldier=branch(Health=branch(HP=leaf("100")))), rules(tsoldier={"Health": {"HP": "90"}})
    )
    assert findings == [
        Finding(Verdict.OVERRIDDEN, subject="tsoldier", path="Health.HP", ours="90", original="100")
    ]


def test_actor_names_compare_lowercased() -> None:
    findings = compare.diff_actor_tree(
        tree(TSOLDIER=branch(Health=branch(HP=leaf("1")))), rules(tsoldier={"Health": {"HP": "1"}})
    )
    assert verdicts(findings) == [(Verdict.MATCH, "TSOLDIER", "Health.HP")]


def test_a_missing_actor_trait_or_field_is_lost() -> None:
    imported = tree(
        gone=branch(Health=branch(HP=leaf("1"))),
        tsoldier=branch(Mobile=branch(Speed=leaf("5")), Health=branch(HP=leaf("1"), Shield=leaf("2"))),
    )
    findings = compare.diff_actor_tree(imported, rules(tsoldier={"Health": {"HP": "1"}}))
    assert verdicts(findings) == [
        (Verdict.LOST, "gone", ""),
        (Verdict.LOST, "tsoldier", "Mobile"),
        (Verdict.MATCH, "tsoldier", "Health.HP"),
        (Verdict.LOST, "tsoldier", "Health.Shield"),
    ]


def test_a_removal_matches_only_when_the_trait_is_gone() -> None:
    imported = tree(tsoldier=branch(**{"-Crushable": branch(), "-Targetable@ground": branch()}))
    findings = compare.diff_actor_tree(imported, rules(tsoldier={"Crushable": {}}))
    assert verdicts(findings) == [
        (Verdict.OVERRIDDEN, "tsoldier", "-Crushable"),
        (Verdict.MATCH, "tsoldier", "-Targetable@ground"),
    ]
    assert [(f.ours, f.original) for f in findings] == [("present", "removed"), ("absent", "removed")]


def test_inheritances_are_not_compared() -> None:
    imported = tree(tsoldier=branch(**{"Inherits@crew": leaf("^Crew")}))
    assert compare.diff_actor_tree(imported, rules(tsoldier={})) == []


def test_a_dictionary_compares_entry_by_entry() -> None:
    imported = tree(
        tsoldier=branch(Thing=branch(Versus=branch(Heavy=leaf("50"), Wood=leaf("25"), Steel=leaf("5"))))
    )
    findings = compare.diff_actor_tree(
        imported, rules(tsoldier={"Thing": {"Versus": {"Heavy": "50", "Wood": "30"}}})
    )
    assert verdicts(findings) == [
        (Verdict.MATCH, "tsoldier", "Thing.Versus.Heavy"),
        (Verdict.OVERRIDDEN, "tsoldier", "Thing.Versus.Wood"),
        (Verdict.LOST, "tsoldier", "Thing.Versus.Steel"),
    ]


def test_a_loaded_object_compares_its_type_and_fields() -> None:
    shape = LoadedObject("Rectangle", {"TopLeft": "-512,-512"})
    imported = tree(tsoldier=branch(HitShape=branch(Type=branch("Rectangle", TopLeft=leaf("-512, -512")))))
    findings = compare.diff_actor_tree(imported, rules(tsoldier={"HitShape": {"Type": shape}}))
    assert verdicts(findings) == [
        (Verdict.MATCH, "tsoldier", "HitShape.Type"),
        (Verdict.MATCH, "tsoldier", "HitShape.Type.TopLeft"),
    ]


@pytest.mark.parametrize(
    "imported, verdict",
    [
        pytest.param("wheel, infantry", Verdict.MATCH, id="any-order"),
        pytest.param("infantry", Verdict.OVERRIDDEN, id="a-member-missing"),
        pytest.param("infantry, wheel, tank", Verdict.OVERRIDDEN, id="a-member-more"),
    ],
)
def test_a_set_compares_its_members_in_any_order(imported: str, verdict: Verdict) -> None:
    findings = compare.diff_actor_tree(
        tree(tsoldier=branch(Crushable=branch(CrushClasses=leaf(imported)))),
        rules(tsoldier={"Crushable": {"CrushClasses": Members(frozenset({"infantry", "wheel"}))}}),
    )
    assert verdicts(findings) == [(verdict, "tsoldier", "Crushable.CrushClasses")]
    assert [f.ours for f in findings] == ["infantry, wheel"]


def test_an_empty_set_matches_an_empty_list() -> None:
    findings = compare.diff_actor_tree(
        tree(tsoldier=branch(Crushable=branch(CrushClasses=leaf("")))),
        rules(tsoldier={"Crushable": {"CrushClasses": Members(frozenset())}}),
    )
    assert verdicts(findings) == [(Verdict.MATCH, "tsoldier", "Crushable.CrushClasses")]


def test_a_dictionary_where_the_import_writes_text_is_overridden() -> None:
    findings = compare.diff_actor_tree(
        tree(tsoldier=branch(Thing=branch(Versus=leaf("50")))),
        rules(tsoldier={"Thing": {"Versus": {"Heavy": "50"}}}),
    )
    assert [(f.verdict, f.path, f.ours) for f in findings] == [
        (Verdict.OVERRIDDEN, "Thing.Versus", "{dictionary}")
    ]


def test_a_weapon_field_the_engine_lacks_is_lost() -> None:
    effective = EffectiveRules(actors={}, weapons={"tgun": EffectiveWeapon(fields={}, warheads={})})
    findings = compare.diff_weapon_tree(tree(TGun=branch(ReloadDelay=leaf("20"))), effective)
    assert verdicts(findings) == [(Verdict.LOST, "TGun", "ReloadDelay")]


def test_children_of_a_plain_value_are_lost() -> None:
    imported = tree(tsoldier=branch(Health=branch(HP=branch("1", Extra=leaf("2")))))
    findings = compare.diff_actor_tree(imported, rules(tsoldier={"Health": {"HP": "1"}}))
    assert verdicts(findings) == [
        (Verdict.MATCH, "tsoldier", "Health.HP"),
        (Verdict.LOST, "tsoldier", "Health.HP.Extra"),
    ]


def test_weapons_compare_fields_warheads_and_removals() -> None:
    effective = EffectiveRules(
        actors={},
        weapons={
            "tgun": EffectiveWeapon(
                fields={"ReloadDelay": "20", "Burst": "1"},
                warheads={"Warhead@1Dam": LoadedObject("SpreadDamage", {"Damage": "5"})},
            )
        },
    )
    imported = tree(
        TGun=branch(
            ReloadDelay=leaf("20"),
            Burst=leaf("2"),
            **{
                "Warhead@1Dam": branch("SpreadDamage", Damage=leaf("5")),
                "Warhead@2Eff": branch("CreateEffect"),
                "-Warhead@1Dam": branch(),
                "-Warhead@3Old": branch(),
            },
        )
    )
    findings = compare.diff_weapon_tree(imported, effective)
    assert verdicts(findings) == [
        (Verdict.MATCH, "TGun", "ReloadDelay"),
        (Verdict.OVERRIDDEN, "TGun", "Burst"),
        (Verdict.MATCH, "TGun", "Warhead@1Dam"),
        (Verdict.MATCH, "TGun", "Warhead@1Dam.Damage"),
        (Verdict.LOST, "TGun", "Warhead@2Eff"),
        (Verdict.OVERRIDDEN, "TGun", "-Warhead@1Dam"),
        (Verdict.MATCH, "TGun", "-Warhead@3Old"),
    ]


def test_a_warhead_the_import_gives_no_type_compares_its_fields_alone() -> None:
    warhead = LoadedObject("SpreadDamage", {"Damage": "5"})
    effective = EffectiveRules(
        actors={}, weapons={"tgun": EffectiveWeapon(fields={}, warheads={"Warhead@1Dam": warhead})}
    )
    imported = tree(TGun=branch(**{"Warhead@1Dam": branch(Damage=leaf("5"))}))
    assert verdicts(compare.diff_weapon_tree(imported, effective)) == [
        (Verdict.MATCH, "TGun", "Warhead@1Dam.Damage")
    ]


def test_a_weapon_field_removal_is_not_compared() -> None:
    effective = EffectiveRules(
        actors={}, weapons={"tgun": EffectiveWeapon(fields={"Burst": "1"}, warheads={})}
    )
    assert compare.diff_weapon_tree(tree(TGun=branch(**{"-Burst": branch()})), effective) == []


def test_a_weapon_the_engine_lacks_is_lost() -> None:
    effective = EffectiveRules(actors={}, weapons={})
    assert verdicts(compare.diff_weapon_tree(tree(TGun=branch(ReloadDelay=leaf("20"))), effective)) == [
        (Verdict.LOST, "TGun", "")
    ]


def test_a_weapon_inheritance_is_not_compared() -> None:
    effective = EffectiveRules(actors={}, weapons={"tgun": EffectiveWeapon(fields={}, warheads={})})
    assert compare.diff_weapon_tree(tree(TGun=branch(Inherits=leaf("^TBase"))), effective) == []
