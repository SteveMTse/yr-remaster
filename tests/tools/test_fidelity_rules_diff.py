"""Tests for tools/fidelity/rules_diff.py, on trees, rules and INI text written for the tests."""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

import rules_diff as d
from effective import EffectiveRules, EffectiveWeapon, FieldValue, LoadedObject, Members
from findings import Finding, Verdict
from ini import parse_ini
from miniyaml import Node, Tree
from rules_from_ini import ACTOR_KEYS_READ_BY_NAME, WEAPON_KEYS_READ_BY_NAME, load_mapping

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

[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "frames"
"""
)

RULES = parse_ini(
    """\
[InfantryTypes]
1=TSOLDIER
2=TGHOST

[BuildingTypes]
1=TWALL

[TSOLDIER]
Strength=100
Speed=4
Image=TSOLDIER
Explodes=no

[TWALL]
Strength=200
Speed=1
image=TWALL

[TGUN]
ROF=20
Damage=5
Warhead=TAP
Projectile=Invisible

[TSTONE]
ROF=30
Projectile=Invisible
""",
    "rulesmd.ini",
)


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
    findings = d.diff_actor_tree(
        tree(tsoldier=branch(Health=branch(HP=leaf("100")))), rules(tsoldier={"Health": {"HP": "100"}})
    )
    assert findings == [
        Finding(Verdict.MATCH, subject="tsoldier", path="Health.HP", ours="100", original="100")
    ]


def test_values_compare_in_canonical_form() -> None:
    findings = d.diff_actor_tree(
        tree(tsoldier=branch(RevealsShroud=branch(Range=leaf("1024")))),
        rules(tsoldier={"RevealsShroud": {"Range": "1c0"}}),
    )
    assert verdicts(findings) == [(Verdict.MATCH, "tsoldier", "RevealsShroud.Range")]


def test_a_changed_value_is_overridden() -> None:
    findings = d.diff_actor_tree(
        tree(tsoldier=branch(Health=branch(HP=leaf("100")))), rules(tsoldier={"Health": {"HP": "90"}})
    )
    assert findings == [
        Finding(Verdict.OVERRIDDEN, subject="tsoldier", path="Health.HP", ours="90", original="100")
    ]


def test_actor_names_compare_lowercased() -> None:
    findings = d.diff_actor_tree(
        tree(TSOLDIER=branch(Health=branch(HP=leaf("1")))), rules(tsoldier={"Health": {"HP": "1"}})
    )
    assert verdicts(findings) == [(Verdict.MATCH, "TSOLDIER", "Health.HP")]


def test_a_missing_actor_trait_or_field_is_lost() -> None:
    imported = tree(
        gone=branch(Health=branch(HP=leaf("1"))),
        tsoldier=branch(Mobile=branch(Speed=leaf("5")), Health=branch(HP=leaf("1"), Shield=leaf("2"))),
    )
    findings = d.diff_actor_tree(imported, rules(tsoldier={"Health": {"HP": "1"}}))
    assert verdicts(findings) == [
        (Verdict.LOST, "gone", ""),
        (Verdict.LOST, "tsoldier", "Mobile"),
        (Verdict.MATCH, "tsoldier", "Health.HP"),
        (Verdict.LOST, "tsoldier", "Health.Shield"),
    ]


def test_a_removal_matches_only_when_the_trait_is_gone() -> None:
    imported = tree(tsoldier=branch(**{"-Crushable": branch(), "-Targetable@ground": branch()}))
    findings = d.diff_actor_tree(imported, rules(tsoldier={"Crushable": {}}))
    assert verdicts(findings) == [
        (Verdict.OVERRIDDEN, "tsoldier", "-Crushable"),
        (Verdict.MATCH, "tsoldier", "-Targetable@ground"),
    ]
    assert (findings[0].ours, findings[0].original) == ("present", "removed")


def test_inheritances_are_not_compared() -> None:
    imported = tree(tsoldier=branch(**{"Inherits@crew": leaf("^Crew")}))
    assert d.diff_actor_tree(imported, rules(tsoldier={})) == []


def test_a_dictionary_compares_entry_by_entry() -> None:
    imported = tree(
        tsoldier=branch(Thing=branch(Versus=branch(Heavy=leaf("50"), Wood=leaf("25"), Steel=leaf("5"))))
    )
    findings = d.diff_actor_tree(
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
    findings = d.diff_actor_tree(imported, rules(tsoldier={"HitShape": {"Type": shape}}))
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
    findings = d.diff_actor_tree(
        tree(tsoldier=branch(Crushable=branch(CrushClasses=leaf(imported)))),
        rules(tsoldier={"Crushable": {"CrushClasses": Members(frozenset({"infantry", "wheel"}))}}),
    )
    assert verdicts(findings) == [(verdict, "tsoldier", "Crushable.CrushClasses")]


def test_an_empty_set_matches_an_empty_list() -> None:
    findings = d.diff_actor_tree(
        tree(tsoldier=branch(Crushable=branch(CrushClasses=leaf("")))),
        rules(tsoldier={"Crushable": {"CrushClasses": Members(frozenset())}}),
    )
    assert verdicts(findings) == [(Verdict.MATCH, "tsoldier", "Crushable.CrushClasses")]


def test_a_dictionary_where_the_import_writes_text_is_overridden() -> None:
    findings = d.diff_actor_tree(
        tree(tsoldier=branch(Thing=branch(Versus=leaf("50")))),
        rules(tsoldier={"Thing": {"Versus": {"Heavy": "50"}}}),
    )
    assert [(f.verdict, f.path, f.ours) for f in findings] == [
        (Verdict.OVERRIDDEN, "Thing.Versus", "{dictionary}")
    ]


def test_a_weapon_field_the_engine_lacks_is_lost() -> None:
    effective = EffectiveRules(actors={}, weapons={"tgun": EffectiveWeapon(fields={}, warheads={})})
    findings = d.diff_weapon_tree(tree(TGun=branch(ReloadDelay=leaf("20"))), effective)
    assert verdicts(findings) == [(Verdict.LOST, "TGun", "ReloadDelay")]


def test_children_of_a_plain_value_are_lost() -> None:
    imported = tree(tsoldier=branch(Health=branch(HP=branch("1", Extra=leaf("2")))))
    findings = d.diff_actor_tree(imported, rules(tsoldier={"Health": {"HP": "1"}}))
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
    findings = d.diff_weapon_tree(imported, effective)
    assert verdicts(findings) == [
        (Verdict.MATCH, "TGun", "ReloadDelay"),
        (Verdict.OVERRIDDEN, "TGun", "Burst"),
        (Verdict.MATCH, "TGun", "Warhead@1Dam"),
        (Verdict.MATCH, "TGun", "Warhead@1Dam.Damage"),
        (Verdict.LOST, "TGun", "Warhead@2Eff"),
        (Verdict.OVERRIDDEN, "TGun", "-Warhead@1Dam"),
        (Verdict.MATCH, "TGun", "-Warhead@3Old"),
    ]


def test_a_row_whose_trait_the_actor_lacks_is_unapplied() -> None:
    actors = {"tsoldier": branch(Health=branch(HP=leaf("1"))), "twall": branch()}
    findings = d.unapplied_rows(RULES, MAPPING, actors)
    assert findings == [
        Finding(
            Verdict.UNAPPLIED,
            subject="tsoldier",
            path="Mobile.Speed",
            key="Speed",
            original="4",
            source="[TSOLDIER] Speed",
        ),
        Finding(
            Verdict.UNAPPLIED,
            subject="twall",
            path="Health.HP",
            key="Strength",
            original="200",
            source="[TWALL] Strength",
        ),
    ]


def test_a_key_is_unapplied_only_when_the_actor_has_the_trait_of_none_of_its_rows() -> None:
    mapping = load_mapping(
        """\
actor_lists = ["InfantryTypes"]
damage_warheads = ["SpreadDamage"]

[[actor]]
ini = "Speed"
trait = "Mobile"
field = "Speed"
conversion = "speed"

[[actor]]
ini = "Speed"
trait = "BallisticMissile"
field = "Speed"
conversion = "integer"
"""
    )
    rules = parse_ini("[InfantryTypes]\n1=WALKER\n2=STATUE\n\n[WALKER]\nSpeed=4\n\n[STATUE]\nSpeed=4\n")
    actors = {"walker": branch(Mobile=branch()), "statue": branch()}
    findings = d.unapplied_rows(rules, mapping, actors)
    assert [(finding.subject, finding.path, finding.key) for finding in findings] == [
        ("statue", "Mobile.Speed or BallisticMissile.Speed", "Speed")
    ]


def test_a_type_without_an_actor_is_unmatched() -> None:
    findings = d.unmatched_types(RULES, MAPPING, {"tsoldier": branch(), "TWALL": branch()})
    assert verdicts(findings) == [(Verdict.UNMATCHED, "TGHOST", "")]


def test_a_weapon_without_a_weapon_of_ours_is_unmatched() -> None:
    rules = parse_ini("[TGUN]\nWarhead=AP\n\n[AP]\nVerses=100%\n\n[TSOLDIER]\nStrength=1\n")
    assert [(f.verdict, f.subject, f.key) for f in d.unmatched_weapons(rules, {})] == [
        (Verdict.UNMATCHED, "TGUN", "Warhead")
    ]
    assert d.unmatched_weapons(rules, {"tgun": branch()}) == []


def test_kept_entries_are_unconverted_with_their_text_private() -> None:
    findings = d.unconverted(
        [
            "[TPET] Speed=x: not a number",
            "[General]: missing, so ...",
            "tsoldier HitShape: a Circle",
            "[TPET] art section TART: missing, so ...",
        ]
    )
    assert [(f.verdict, f.subject, f.key, f.source) for f in findings] == [
        (Verdict.UNCONVERTED, "TPET", "Speed", "[TPET] Speed=x: not a number"),
        (Verdict.UNCONVERTED, "General", "", "[General]: missing, so ..."),
        (Verdict.UNCONVERTED, "", "", "tsoldier HitShape: a Circle"),
        (Verdict.UNCONVERTED, "TPET", "", "[TPET] art section TART: missing, so ..."),
    ]


def test_mapped_keys_come_from_every_kind_of_row() -> None:
    assert {"strength", "speed"} <= d.mapped_actor_keys(MAPPING)
    assert "rof" in d.mapped_weapon_keys(MAPPING)
    assert "strength" not in d.mapped_weapon_keys(MAPPING)


def test_every_key_the_importer_reads_by_name_counts_as_mapped() -> None:
    source = (
        pathlib.Path(__file__).resolve().parents[2] / "tools" / "import" / "rules_from_ini.py"
    ).read_text()
    read = set(re.findall(r'\b(?:section|weapon)\.get\("([A-Za-z0-9]+)"\)', source))
    assert read
    assert read <= ACTOR_KEYS_READ_BY_NAME | WEAPON_KEYS_READ_BY_NAME


def test_unmapped_keys_are_counted_across_matched_sections() -> None:
    # TSTONE has no Warhead key, so it is no weapon section, though a weapon of ours has its name.
    actors = {"tsoldier": branch(), "twall": branch()}
    findings = d.unmapped_keys(RULES, MAPPING, actors, {"tgun": branch(), "tstone": branch()})
    assert [(f.subject, f.key, f.count) for f in findings] == [
        (d.ACTOR_SECTIONS, "Explodes", 1),
        (d.WEAPON_SECTIONS, "Projectile", 1),
    ]
    assert all(f.verdict is Verdict.UNMAPPED for f in findings)


def test_diff_rules_runs_the_import_and_every_check() -> None:
    game_rules = parse_ini(
        "[InfantryTypes]\n1=TSOLDIER\n2=TGHOST\n\n[BuildingTypes]\n1=TWALL\n\n"
        "[TSOLDIER]\nStrength=100\nSpeed=4\nImage=TSOLDIER\nExplodes=no\n\n[TWALL]\nStrength=200\n\n"
        "[TGUN]\nROF=20\nWarhead=TAP\n\n[TAP]\nVerses=100%\n\n[TCANNON]\nROF=30\nWarhead=TAP\n",
        "rulesmd.ini",
    )
    actors = {
        "tsoldier": branch(Health=branch(HP=leaf("1")), Mobile=branch(Speed=leaf("1"))),
        "twall": branch(Health=branch(HP=leaf("1"))),
    }
    effective = EffectiveRules(
        actors={
            "tsoldier": {"Health": {"HP": "100"}, "Mobile": {"Speed": "1"}},
            "twall": {"Health": {"HP": "150"}},
        },
        weapons={"tgun": EffectiveWeapon(fields={"ReloadDelay": "20"}, warheads={})},
    )
    findings = d.diff_rules(
        game_rules,
        parse_ini("", "artmd.ini"),
        MAPPING,
        actors=actors,
        weapons={"tgun": branch(ReloadDelay=leaf("1"))},
        effective=effective,
        string_keys=frozenset(),
        drawn_from_art={},
    )
    assert [(f.verdict, f.subject, f.path, f.key) for f in findings] == [
        (Verdict.MATCH, "tsoldier", "Health.HP", ""),
        (Verdict.OVERRIDDEN, "tsoldier", "Mobile.Speed", ""),
        (Verdict.OVERRIDDEN, "twall", "Health.HP", ""),
        (Verdict.MATCH, "tgun", "ReloadDelay", ""),
        (Verdict.UNMATCHED, "TGHOST", "", ""),
        (Verdict.UNMATCHED, "TCANNON", "", "Warhead"),
        (Verdict.UNMAPPED, d.ACTOR_SECTIONS, "", "Explodes"),
    ]


def test_a_spawner_key_whose_actor_has_no_spawner_trait_is_unapplied() -> None:
    mapping = load_mapping(
        'actor_lists = ["VehicleTypes"]\ndamage_warheads = ["SpreadDamage"]\n\n'
        '[[spawner]]\ntrait = "TLauncherParent"\nfield = "Actors"\n\n'
        '[[spawner]]\ntrait = "TCarrierParent"\nfield = "Actors"\n'
    )
    game_rules = parse_ini(
        "[VehicleTypes]\n1=TBOAT\n2=TSHIP\n\n[TBOAT]\nSpawns=TDRONE\nSpawnsNumber=3\n\n"
        "[TSHIP]\nSpawns=TDRONE\nSpawnsNumber=2\n",
        "rulesmd.ini",
    )
    actors = {"tboat": branch(), "tship": branch(TCarrierParent=branch())}
    findings = d.unapplied_rows(game_rules, mapping, actors)
    path = "TLauncherParent.Actors or TCarrierParent.Actors"
    assert [(f.subject, f.path, f.key) for f in findings] == [
        ("tboat", path, "Spawns"),
        ("tboat", path, "SpawnsNumber"),
    ]


def test_a_weapon_field_removal_is_not_compared() -> None:
    effective = EffectiveRules(
        actors={}, weapons={"tgun": EffectiveWeapon(fields={"Burst": "1"}, warheads={})}
    )
    assert d.diff_weapon_tree(tree(TGun=branch(**{"-Burst": branch()})), effective) == []


def test_a_weapon_the_engine_lacks_is_lost() -> None:
    effective = EffectiveRules(actors={}, weapons={})
    assert verdicts(d.diff_weapon_tree(tree(TGun=branch(ReloadDelay=leaf("20"))), effective)) == [
        (Verdict.LOST, "TGun", "")
    ]


def test_a_weapon_inheritance_is_not_compared() -> None:
    effective = EffectiveRules(actors={}, weapons={"tgun": EffectiveWeapon(fields={}, warheads={})})
    assert d.diff_weapon_tree(tree(TGun=branch(Inherits=leaf("^TBase"))), effective) == []
