"""Tests for the rows of tools/import/rules_from_ini.py that keep units immune to psionics out of the
berserk gas, mark the types berserk units spare, time the gas's deploy and import the gas's time (M4g),
through the committed table on small rules of ours."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from test_rules_from_ini import NO_SPREAD, _import_with, _node

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

BERSERKABLE = {
    "Berserkable": _node(RequiresCondition=_node("berserk")),
    "ExternalCondition@berserk": _node(Condition=_node("berserk")),
    "RejectsOrders@berserk": _node(RequiresCondition=_node("berserk")),
    "WithColoredOverlay@berserk": _node(Color=_node("E0202070")),
    "Targetable@berserkable": _node(TargetTypes=_node("Berserkable")),
}

RULES = """\
[InfantryTypes]
1=TCALM
2=TPSYCHIC
3=THALFWAY
4=TFRIEND
5=TFOE

[VehicleTypes]
1=TDRONE
2=TTANKFRIEND

[AircraftTypes]
1=TPLANEFRIEND

[BuildingTypes]
1=TFORT

[TCALM]
Primary=TGAS

[TPSYCHIC]
ImmuneToPsionics=yes

[THALFWAY]
ImmuneToPsionics=yes

[TFRIEND]
BerserkFriendly=yes

[TFOE]
BerserkFriendly=no

[TDRONE]
Primary=TGAS

[TTANKFRIEND]
BerserkFriendly=true

[TPLANEFRIEND]
BerserkFriendly=yes

[TFORT]
BerserkFriendly=yes

[TGAS]
Damage=90
ROF=120
Warhead=TGASWH

[TGASWH]
Verses=100%,90%,80%,70%,60%,50%,40%,30%,20%,10%,0%
"""

GAS_VERSUS = {
    "None": "100", "Flak": "90", "Plate": "80", "Light": "70", "Medium": "60", "Heavy": "50",
    "Wood": "40", "Steel": "30", "Concrete": "20", "Drone": "10", "Rocket": "0",
}  # fmt: skip

ACTOR_INDEX = {
    "tcalm": _node(**BERSERKABLE),
    "tpsychic": _node(**BERSERKABLE),
    "tfriend": _node(**BERSERKABLE),
    "tfoe": _node(**BERSERKABLE),
    "ttankfriend": _node(**BERSERKABLE),
    "thalfway": _node(**{key: BERSERKABLE[key] for key in ("Berserkable", "ExternalCondition@berserk")}),
    "tplanefriend": _node(Health=_node(HP=_node("900"))),
    "tfort": _node(Health=_node(HP=_node("900"))),
    "tdrone": _node(**{"GrantTimedConditionOnDeploy@gas": _node(CooldownTicks=_node("100"))}),
}
WEAPON_INDEX = {
    "TGAS": _node(**{"Warhead@1Dam": _node("Berserk", Condition=_node("berserk"), Damage=_node("200"))}),
}
INDEX = json.dumps({"actors": ACTOR_INDEX, "weapons": WEAPON_INDEX})

ACTORS, WEAPONS, _ = _import_with(COMMITTED, RULES, INDEX)


def test_a_unit_immune_to_psionics_loses_all_that_makes_it_go_berserk() -> None:
    assert ACTORS["tpsychic"] == {
        "-Berserkable": None,
        "-ExternalCondition@berserk": None,
        "-RejectsOrders@berserk": None,
        "-WithColoredOverlay@berserk": None,
        "-Targetable@berserkable": None,
    }


def test_immunity_takes_away_only_the_berserk_traits_a_unit_has() -> None:
    assert ACTORS["thalfway"] == {"-Berserkable": None, "-ExternalCondition@berserk": None}


def test_a_unit_without_immunity_keeps_its_berserk_traits() -> None:
    assert "tcalm" not in ACTORS
    assert "tfoe" not in ACTORS


@pytest.mark.parametrize("name", ["tfriend", "ttankfriend", "tplanefriend"])
def test_a_soldier_vehicle_or_aircraft_marked_berserk_friendly_takes_the_template(name: str) -> None:
    assert ACTORS[name] == {"Inherits@BerserkFriendly": "^BerserkFriendly"}


def test_a_building_marked_berserk_friendly_takes_no_template() -> None:
    assert "tfort" not in ACTORS


def test_the_gas_deploy_waits_for_the_gas_to_reload() -> None:
    assert ACTORS["tdrone"] == {"GrantTimedConditionOnDeploy@gas": {"CooldownTicks": "120"}}


def test_the_gas_takes_its_damage_as_its_time_and_its_warhead_verses() -> None:
    assert WEAPONS["TGAS"]["Warhead@1Dam"] == (
        "Berserk",
        {"Damage": "90", "Versus": GAS_VERSUS, **NO_SPREAD},
    )


# A child of an immune parent inherits the parent's removals (D-103): one that is immune too writes none of
# its own, which the engine would refuse, and one whose own flag keeps the traits loses them, which the import
# reports.
FAMILY_RULES = """\
[InfantryTypes]
1=TSIRE
2=TSCION
3=TWARD

[TSIRE]
ImmuneToPsionics=yes

[TSCION]
ImmuneToPsionics=yes

[TWARD]
ImmuneToPsionics=no
"""


def _family_index(*children: str) -> str:
    actors = {name: _node(**BERSERKABLE) for name in ("tsire", *children)}
    own = {
        "tsire": [[key, None] for key in BERSERKABLE],
        **{name: [["Inherits", "tsire"]] for name in children},
    }
    return json.dumps({"actors": actors, "weapons": {}, "own": own})


def test_an_immune_child_inherits_its_immune_parents_removals() -> None:
    actors, _, _ = _import_with(COMMITTED, FAMILY_RULES, _family_index("tscion"))
    assert actors["tsire"] == {f"-{key}": None for key in BERSERKABLE}
    assert "tscion" not in actors


def test_a_child_that_loses_what_its_own_flag_keeps_is_reported() -> None:
    actors, _, summary = _import_with(COMMITTED, FAMILY_RULES, _family_index("tscion", "tward"))
    assert "tward" not in actors
    for key in BERSERKABLE:
        assert (
            f"[TWARD] ImmuneToPsionics: tward loses {key} with a removal it inherits,"
            " which the import can't undo" in summary.kept
        )
