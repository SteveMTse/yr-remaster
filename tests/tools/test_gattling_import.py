"""Tests of the importer's gattling stages (D-101, docs/design/gattling.md)."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import rules_from_ini as r
from test_rules_from_ini import MAPPING, _import_with, _node

LISTS = 'actor_lists = ["VehicleTypes", "BuildingTypes"]\ndamage_warheads = ["SpreadDamage"]\n'

ROW = """\
[[weapon]]
ini = "ROF"
field = "ReloadDelay"
conversion = "integer"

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

# A tank with two stages and both ranks, and a defence with three stages and no elite stand-ins. The numbers
# are the test's own.
RULES = """\
[VehicleTypes]
1=TGAT

[BuildingTypes]
1=TGUN

[TGAT]
IsGattling=yes
WeaponStages=2
RateUp=2
RateDown=3
Stage1=10
Stage2=20
EliteStage1=8
EliteStage2=16
Weapon1=TGround1
Weapon2=TAir1
Weapon3=TGround2
Weapon4=TAir2
EliteWeapon1=TGround1E
EliteWeapon2=TAir1E
EliteWeapon3=TGround2E
EliteWeapon4=TAir2E

[TGUN]
IsGattling=yes
WeaponStages=3
RateUp=1
RateDown=1
Stage1=5
Stage2=9
Stage3=13
Weapon1=TGround1
Weapon2=TAir1
Weapon3=TGround2
Weapon4=TAir2
Weapon5=TMade
Weapon6=TAir3

[TGround1]
ROF=31
Warhead=TWH

[TAir1]
ROF=32
Warhead=TWH

[TGround2]
ROF=33
Warhead=TWH

[TAir2]
ROF=34
Warhead=TWH

[TGround1E]
ROF=35
Warhead=TWH

[TAir1E]
ROF=36
Warhead=TWH

[TGround2E]
ROF=37
Warhead=TWH

[TAir2E]
ROF=38
Warhead=TWH

[TMade]
ROF=39
Warhead=TWH

[TAir3]
ROF=40
Warhead=TWH

[TWH]
Wall=no
"""


def _armament(weapon: str, condition: str | None = None) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "Weapon": _node(weapon),
        "LocalOffset": _node("1,2,3"),
        "MuzzleSequence": _node("muzzle"),
    }
    if condition is not None:
        fields["RequiresCondition"] = _node(condition)
    return _node(**fields)


def _tank(stand_in_condition: str = "!rank-elite") -> dict[str, Any]:
    return _node(
        Gattling=_node(Condition=_node("gattling"), Stages=_node("100"), EliteCondition=_node("rank-elite")),
        **{
            "Armament@primary": _armament("TStandIn", stand_in_condition),
            "Armament@elite": _armament("TStandIn", "rank-elite"),
            "Armament@antiair": _armament("TStandInAA", stand_in_condition),
            "Armament@antiair-elite": _armament("TStandInAA", "rank-elite"),
        },
    )


def _defence() -> dict[str, Any]:
    return _node(
        Gattling=_node(Condition=_node("spin"), Stages=_node("100")),
        **{"Armament@primary": _armament("TStandIn"), "Armament@antiair": _armament("TStandInAA")},
    )


def _weapon(reload: str) -> dict[str, Any]:
    return _node(ReloadDelay=_node(reload), **{"Warhead@1Dam": _node("SpreadDamage", Damage=_node("10"))})


def _index(actors: dict[str, Any] | None = None, weapons: dict[str, Any] | None = None) -> str:
    return json.dumps(
        {
            "actors": actors if actors is not None else {"tgat": _tank(), "tgun": _defence()},
            "weapons": weapons
            if weapons is not None
            else {"TStandIn": _weapon("10"), "TStandInAA": _weapon("10")},
        }
    )


def _copy(weapon: str, condition: str) -> dict[str, str]:
    """A stage armament as the import writes it: the stand-in's fields, the stage's weapon and condition."""
    return {
        "Weapon": weapon,
        "LocalOffset": "1,2,3",
        "MuzzleSequence": "muzzle",
        "RequiresCondition": condition,
    }


def test_a_gattling_gets_its_rates_and_stage_ends() -> None:
    actor_tree, _, summary = _import_with(LISTS + ROW, RULES, _index())
    assert actor_tree["tgat"]["Gattling"] == {
        "RateUp": "2",
        "RateDown": "3",
        "Stages": "10, 20",
        "EliteStages": "8, 16",
    }
    assert summary.gattlings == 2


def test_each_stage_gets_a_copy_of_each_stand_in() -> None:
    """Stage N's armaments need the stand-in's own condition and N - 1 of the gattling's."""
    actor_tree, _, _ = _import_with(LISTS + ROW, RULES, _index())
    tank = actor_tree["tgat"]
    assert tank["Armament@primary-1"] == _copy("TGround1", "!rank-elite && gattling == 0")
    assert tank["Armament@antiair-1"] == _copy("TAir1", "!rank-elite && gattling == 0")
    assert tank["Armament@elite-1"] == _copy("TGround1E", "rank-elite && gattling == 0")
    assert tank["Armament@antiair-elite-1"] == _copy("TAir1E", "rank-elite && gattling == 0")
    assert tank["Armament@primary-2"] == _copy("TGround2", "!rank-elite && gattling == 1")
    assert tank["Armament@antiair-2"] == _copy("TAir2", "!rank-elite && gattling == 1")
    assert tank["Armament@elite-2"] == _copy("TGround2E", "rank-elite && gattling == 1")
    assert tank["Armament@antiair-elite-2"] == _copy("TAir2E", "rank-elite && gattling == 1")
    assert not any(key.endswith("-3") for key in tank)


def test_the_stand_ins_go() -> None:
    actor_tree, _, _ = _import_with(LISTS + ROW, RULES, _index())
    removed = {key for key in actor_tree["tgat"] if key.startswith("-")}
    assert removed == {"-Armament@primary", "-Armament@elite", "-Armament@antiair", "-Armament@antiair-elite"}
    assert all(actor_tree["tgat"][key] is None for key in removed)


def test_a_stand_in_without_a_condition_takes_the_stages_alone() -> None:
    """The defence has no elite stand-ins and its trait no elite condition, so it gets neither elite copies
    nor elite stage ends, and its own condition counts its stages."""
    actor_tree, _, _ = _import_with(LISTS + ROW, RULES, _index())
    defence = actor_tree["tgun"]
    assert defence["Gattling"] == {"RateUp": "1", "RateDown": "1", "Stages": "5, 9, 13"}
    assert defence["Armament@primary-3"] == _copy("TMade", "spin == 2")
    assert defence["Armament@antiair-3"] == _copy("TAir3", "spin == 2")
    copies = {key for key in defence if key.startswith("Armament@")}
    assert copies == {f"Armament@{name}-{n}" for name in ("primary", "antiair") for n in (1, 2, 3)}
    assert {key for key in defence if key.startswith("-")} == {"-Armament@primary", "-Armament@antiair"}


def test_a_condition_with_an_or_is_kept_whole() -> None:
    """`&&` binds before `||`, so a stand-in's condition with an `||` keeps its meaning only in brackets."""
    index = _index(actors={"tgat": _tank("!rank-elite || cheat"), "tgun": _defence()})
    actor_tree, _, _ = _import_with(LISTS + ROW, RULES, index)
    assert (
        actor_tree["tgat"]["Armament@primary-2"]["RequiresCondition"]
        == "(!rank-elite || cheat) && gattling == 1"
    )


def test_a_stage_weapon_our_rules_lack_inherits_its_stand_ins() -> None:
    """Ground weapons inherit the ground stand-in's weapon and air weapons the air one's, and the weapon rows
    give each the original's numbers."""
    _, weapon_tree, _ = _import_with(LISTS + ROW, RULES, _index())
    assert weapon_tree["TGround1"] == {"Inherits": "TStandIn", "ReloadDelay": "31"}
    assert weapon_tree["TAir2E"] == {"Inherits": "TStandInAA", "ReloadDelay": "38"}
    assert weapon_tree["TMade"] == {"Inherits": "TStandIn", "ReloadDelay": "39"}
    assert set(weapon_tree) == {
        "TGround1",
        "TAir1",
        "TGround2",
        "TAir2",
        "TGround1E",
        "TAir1E",
        "TGround2E",
        "TAir2E",
        "TMade",
        "TAir3",
    }


def test_a_stage_weapon_our_rules_define_keeps_its_own() -> None:
    """A weapon our rules have is imported as any other is, and inherits nothing new."""
    weapons = {"TStandIn": _weapon("10"), "TStandInAA": _weapon("10"), "tmade": _weapon("12")}
    _, weapon_tree, _ = _import_with(LISTS + ROW, RULES, _index(weapons=weapons))
    assert weapon_tree["tmade"] == {"ReloadDelay": "39"}
    assert "TMade" not in weapon_tree


def test_a_unit_without_the_flag_is_left_alone() -> None:
    rules = RULES.replace("[TGAT]\nIsGattling=yes\n", "[TGAT]\nIsGattling=no\n", 1)
    actor_tree, weapon_tree, summary = _import_with(LISTS + ROW, rules, _index())
    assert "tgat" not in actor_tree
    assert "TGround1E" not in weapon_tree
    assert summary.gattlings == 1


def test_a_gattling_that_inherits_another_is_refused() -> None:
    """It would keep the other's later stages, and the engine refuses to remove its stand-ins twice."""
    index = json.loads(_index())
    index["own"] = {"tgat": [["Inherits", "^T"]], "^T": [["Inherits", "tgun"]], "tgun": [["Gattling", None]]}
    with pytest.raises(
        r.RulesImportError, match="tgat inherits tgun, and the import gives both their stages"
    ):
        _import_with(LISTS + ROW, RULES, json.dumps(index))


def test_a_gattling_whose_rules_lack_the_trait_is_reported() -> None:
    tank = _tank()
    del tank["nodes"]["Gattling"]
    actor_tree, _, summary = _import_with(
        LISTS + ROW, RULES, _index(actors={"tgat": tank, "tgun": _defence()})
    )
    assert "tgat" not in actor_tree
    assert any(entry.startswith("[TGAT]") and "Gattling" in entry for entry in summary.kept)


@pytest.mark.parametrize(
    ("old", "new", "why"),
    [
        ("Stage2=20\n", "Stage2=10\n", "above the one before"),
        ("Stage2=20\n", "", "Stage2"),
        ("Stage1=10\n", "Stage1=0\n", "above zero"),
        ("WeaponStages=2\n", "WeaponStages=0\n", "WeaponStages"),
        ("WeaponStages=2\n", "", "WeaponStages"),
        ("Weapon3=TGround2\n", "", "Weapon3"),
        ("EliteWeapon4=TAir2E\n", "", "EliteWeapon4"),
    ],
)
def test_a_gattling_the_import_cant_read_keeps_its_stand_ins(old: str, new: str, why: str) -> None:
    """Half a gattling would be worse than its stand-ins: nothing of it is written, and why is reported."""
    actor_tree, weapon_tree, summary = _import_with(LISTS + ROW, RULES.replace(old, new, 1), _index())
    assert "tgat" not in actor_tree
    assert "TGround1E" not in weapon_tree
    assert any(entry.startswith("[TGAT]") and why in entry for entry in summary.kept)
    assert summary.gattlings == 1


def test_elite_stage_ends_it_cant_read_leave_the_elite_on_the_stages() -> None:
    """A unit promoted then keeps its stages, as the trait does with no elite ends."""
    rules = RULES.replace("EliteStage2=16\n", "EliteStage2=4\n", 1)
    actor_tree, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert actor_tree["tgat"]["Gattling"] == {"RateUp": "2", "RateDown": "3", "Stages": "10, 20"}
    assert "Armament@elite-2" in actor_tree["tgat"]
    assert any(entry.startswith("[TGAT]") and "EliteStage" in entry for entry in summary.kept)


def test_a_gattling_our_rules_never_promote_takes_no_elite_stages() -> None:
    """A defence is never promoted, so elite stage ends and weapons have nothing in our rules to go to."""
    elite = "EliteStage1=2\nEliteStage2=4\nEliteStage3=6\nEliteWeapon1=TGround1E\nEliteWeapon2=TAir1E\n"
    rules = RULES.replace("Stage3=13\n", "Stage3=13\n" + elite, 1)
    actor_tree, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert actor_tree["tgun"]["Gattling"] == {"RateUp": "1", "RateDown": "1", "Stages": "5, 9, 13"}
    assert not [key for key in actor_tree["tgun"] if "elite" in key]
    assert not any(entry.startswith("[TGUN]") for entry in summary.kept)


def test_rates_it_lacks_stay_ours_and_the_import_says_so() -> None:
    rules = RULES.replace("RateUp=2\nRateDown=3\n", "", 1)
    actor_tree, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert actor_tree["tgat"]["Gattling"] == {"Stages": "10, 20", "EliteStages": "8, 16"}
    assert [entry for entry in summary.kept if entry.startswith("[TGAT]")] == [
        "[TGAT] RateUp: missing, so its gattling keeps the hand-written rate",
        "[TGAT] RateDown: missing, so its gattling keeps the hand-written rate",
    ]


def test_the_mapping_reads_the_row() -> None:
    mapping = r.load_mapping(LISTS + ROW)
    assert mapping.gattlings == (
        r.GattlingRow(
            flag="IsGattling",
            stages="WeaponStages",
            rate_up="RateUp",
            rate_down="RateDown",
            stage_end="Stage",
            elite_stage_end="EliteStage",
            weapon="Weapon",
            elite_weapon="EliteWeapon",
            trait="Gattling",
            ground="Armament@primary",
            air="Armament@antiair",
            elite_ground="Armament@elite",
            elite_air="Armament@antiair-elite",
        ),
    )
    assert MAPPING.gattlings == mapping.gattlings


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('trait = "Gattling"\n', "", r"^mapping: gattling row 1: missing trait$"),
        (
            'trait = "Gattling"\n',
            'trait = ""\n',
            r"^mapping: gattling row 1: trait must be a non-empty string$",
        ),
        (
            'trait = "Gattling"\n',
            'trait = "Gattling"\nspin = "x"\n',
            r"^mapping: gattling row 1: unknown spin$",
        ),
    ],
)
def test_a_bad_row_is_refused(old: str, new: str, message: str) -> None:
    with pytest.raises(r.RulesImportError, match=message):
        r.load_mapping(LISTS + ROW.replace(old, new, 1))


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("WeaponStages=2\n", "WeaponStages=two\n", "WeaponStages"),
        ("Stage2=20\n", "Stage2=x\n", "Stage2"),
    ],
)
def test_a_value_that_is_not_a_number_keeps_its_stand_ins(old: str, new: str, key: str) -> None:
    """Half a gattling would be worse than its stand-ins, so all of it is left out and the reason kept."""
    actor_tree, _, summary = _import_with(LISTS + ROW, RULES.replace(old, new, 1), _index())
    assert "tgat" not in actor_tree
    assert any(entry.startswith("[TGAT]") and key in entry for entry in summary.kept)


def test_a_negative_rate_is_reported_and_left_off() -> None:
    rules = RULES.replace("RateUp=2\n", "RateUp=-1\n", 1)
    actor_tree, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert actor_tree["tgat"]["Gattling"] == {"RateDown": "3", "Stages": "10, 20", "EliteStages": "8, 16"}
    assert "[TGAT] RateUp=-1: a rate can't be negative" in summary.kept


def test_a_rate_it_cant_read_leaves_the_trait_without_one() -> None:
    rules = RULES.replace("RateDown=3\n", "RateDown=slow\n", 1)
    actor_tree, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert "RateDown" not in actor_tree["tgat"]["Gattling"]
    assert any(entry.startswith("[TGAT]") and "RateDown" in entry for entry in summary.kept)


def test_a_stage_weapon_no_ini_section_defines_keeps_its_stand_ins() -> None:
    rules = RULES.replace("Weapon3=TGround2\n", "Weapon3=TNone\n", 1)
    actor_tree, _, summary = _import_with(LISTS + ROW, rules, _index())
    assert "tgat" not in actor_tree
    assert "[TGAT] Weapon3=TNone: no such weapon" in summary.kept


def test_a_stand_in_whose_weapon_our_rules_lack_keeps_its_stand_ins() -> None:
    tank = _tank()
    tank["nodes"]["Armament@primary"] = _armament("TMissing", "!rank-elite")
    actor_tree, _, summary = _import_with(
        LISTS + ROW, RULES, _index(actors={"tgat": tank, "tgun": _defence()})
    )
    assert "tgat" not in actor_tree
    assert "[TGAT] Armament@primary: our rules give it no weapon" in summary.kept


def test_a_gattling_node_with_no_condition_keeps_its_stand_ins() -> None:
    tank = _tank()
    tank["nodes"]["Gattling"] = _node(Stages=_node("100"), EliteCondition=_node("rank-elite"))
    actor_tree, _, summary = _import_with(
        LISTS + ROW, RULES, _index(actors={"tgat": tank, "tgun": _defence()})
    )
    assert "tgat" not in actor_tree
    assert "[TGAT] Gattling: our rules give it no Condition" in summary.kept


def test_a_gattling_with_no_stand_in_armaments_is_reported() -> None:
    """The trait reads and its section is whole, yet our rules give the actor nothing to copy."""
    tank = _tank()
    for key in ("Armament@primary", "Armament@elite", "Armament@antiair", "Armament@antiair-elite"):
        del tank["nodes"][key]
    actor_tree, _, summary = _import_with(
        LISTS + ROW, RULES, _index(actors={"tgat": tank, "tgun": _defence()})
    )
    assert "tgat" not in actor_tree
    assert "[TGAT] IsGattling: our rules give tgat no stand-in armaments" in summary.kept


def test_a_weapon_fired_from_two_stand_ins_inherits_the_first() -> None:
    """The ground stand-ins are copied first, so the weapon inherits theirs and says so where it is kept."""
    rules = RULES.replace("Weapon6=TAir3\n", "Weapon6=TMade\n", 1)
    _, weapon_tree, summary = _import_with(LISTS + ROW, rules, _index())
    assert weapon_tree["TMade"] == {"Inherits": "TStandIn", "ReloadDelay": "39"}
    assert "[TGUN] Weapon6=TMade: fires from stand-ins of two weapons; it inherits TStandIn" in summary.kept


def test_an_empty_list_of_stage_ends_is_a_problem() -> None:
    """A rule the import can't reach through RULES, since a count below one is refused first."""
    assert r._stage_ends_problem([]) == "a gattling needs at least one stage"
