"""Tests for the rows of tools/import/rules_from_ini.py that make the tech buildings (M5c): what they mend,
whom their paradrops drop and what a secret lab may hold, through the committed table
on small rules of ours."""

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
from test_rules_from_ini import _node, _plain

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = (ROOT / "tools" / "import" / "ini_mapping.toml").read_text(encoding="utf-8")

RULES = """\
[BuildingTypes]
1=TWARD
2=TDROP
3=TLAB

[InfantryTypes]
1=TSOLDIER
2=TSCOUT

[VehicleTypes]
1=TTRUCK

[General]
SelfHealInfantryAmount=7
SelfHealInfantryFrames=30
SelfHealUnitAmount=3
SelfHealUnitFrames=45
AllyParaDropInf=TSOLDIER,TSCOUT
AllyParaDropNum=2,1
SecretInfantry=TSCOUT,TGONE
SecretBuildings=TWARD,TDROP

[TWARD]
Capturable=yes
InfantryGainSelfHeal=2
CaptureEvaEvent=EVA_WardTaken

[TDROP]
UnitsGainSelfHeal=3

[TLAB]
Strength=10

[TSOLDIER]
Strength=10

[TSCOUT]
Strength=10

[TTRUCK]
Strength=10
"""

ACTORS = {
    "tward": _node(
        **{
            "ProvidesMending@soldiers": _node(Type=_node("soldier")),
            "Buildable": _node(),
            "CaptureNotification": _node(),
        }
    ),
    "tdrop": _node(
        **{
            "ParatroopersPower@Allies": _node(DropItems=_node("someone")),
            "ProvidesMending@vehicles": _node(Type=_node("vehicle")),
        }
    ),
    "tlab": _node(UnlocksSecret=_node()),
    "tsoldier": _node(**{"ReceivesMending@soldiers": _node(Type=_node("soldier"))}),
    "tscout": _node(Buildable=_node()),
    "ttruck": _node(**{"ReceivesMending@vehicles": _node(Type=_node("vehicle"))}),
}


def _import(rules: str = RULES) -> tuple[dict[str, Any], r.ImportSummary]:
    index = json.dumps({"actors": ACTORS, "weapons": {}})
    actors, weapons = r.index_from_json(index)
    tree, _, summary = r.import_rules(
        ini.parse_ini(rules, "rulesmd.ini"),
        r.load_mapping(COMMITTED),
        actors,
        weapons,
        frozenset(),
        own=r.own_keys_from_json(index),
    )
    return _plain(tree), summary


def test_buildings_mend_and_soldiers_and_vehicles_are_mended_each_by_their_own_numbers() -> None:
    actors, _ = _import()
    assert actors["tward"]["ProvidesMending@soldiers"] == {"Shares": "2"}
    assert actors["tdrop"]["ProvidesMending@vehicles"] == {"Shares": "3"}
    assert actors["tsoldier"]["ReceivesMending@soldiers"] == {"Amount": "7", "Interval": "30"}
    assert actors["ttruck"]["ReceivesMending@vehicles"] == {"Amount": "3", "Interval": "45"}


def test_a_building_that_is_taken_has_the_announcers_line_for_it() -> None:
    actors, _ = _import()
    assert actors["tward"]["CaptureNotification"] == {"Notification": "WardTaken"}


@pytest.mark.parametrize(
    ("side", "trait"),
    [
        ("Amer", "ParatroopersPower@paratroopers"),
        ("Ally", "ParatroopersPower@Allies"),
        ("Sov", "ParatroopersPower@Soviets"),
        ("Yuri", "ParatroopersPower@Yuri"),
    ],
)
def test_each_sides_paradrop_reads_its_own_list(
    side: str, trait: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    lists = "".join(
        f"{other}ParaDropInf={'TSCOUT' if other == side else 'TSOLDIER'}\n"
        f"{other}ParaDropNum={3 if other == side else 1}\n"
        for other in ("Amer", "Ally", "Sov", "Yuri")
    )
    monkeypatch.setitem(ACTORS, "tdrop", _node(**{trait: _node(DropItems=_node("someone"))}))
    rules = RULES.replace("AllyParaDropInf=TSOLDIER,TSCOUT\nAllyParaDropNum=2,1\n", lists)
    actors, _ = _import(rules)
    assert actors["tdrop"][trait]["DropItems"] == "tscout, tscout, tscout"


def test_chinas_paradrop_drops_the_twins_of_the_soviet_drop(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each type of the Soviet list stands for its China twin, as often as its count says; a type without a
    twin is left out and reported (docs/design/china-side.md)."""
    monkeypatch.setitem(ACTORS, "cntsoldier", _node(Buildable=_node()))
    monkeypatch.setitem(
        ACTORS, "tdrop", _node(**{"ParatroopersPower@China": _node(DropItems=_node("someone"))})
    )
    lists = "SovParaDropInf=TSOLDIER,TSCOUT\nSovParaDropNum=2,1\n"
    actors, summary = _import(RULES.replace("AllyParaDropInf=TSOLDIER,TSCOUT\nAllyParaDropNum=2,1\n", lists))
    assert actors["tdrop"]["ParatroopersPower@China"]["DropItems"] == "cntsoldier, cntsoldier"
    assert "[General] SovParaDropInf: TSCOUT left out of ParatroopersPower@China, no cntscout" in summary.kept


def test_an_empty_entry_moves_no_count_to_another_type() -> None:
    rules = RULES.replace("TSOLDIER,TSCOUT", "TSOLDIER,,TSCOUT").replace("Num=2,1", "Num=2,,1,")
    assert _import(rules)[0]["tdrop"]["ParatroopersPower@Allies"]["DropItems"] == "tsoldier, tsoldier, tscout"


def test_a_list_whose_trait_nobody_has_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(ACTORS, "tlab", _node(Other=_node()))
    kept = _import()[1].kept
    assert any("no mapped actor has UnlocksSecret, so it sets nothing" in line for line in kept)


def test_a_paradrop_drops_each_type_as_often_as_its_count_says() -> None:
    actors, _ = _import()
    assert actors["tdrop"]["ParatroopersPower@Allies"]["DropItems"] == "tsoldier, tsoldier, tscout"


@pytest.mark.parametrize("counts", ["AllyParaDropNum=2,few", "AllyParaDropNum=-1,1", "AllyParaDropNum=,"])
def test_counts_that_are_no_whole_numbers_drop_each_type_once(counts: str) -> None:
    actors, summary = _import(RULES.replace("AllyParaDropNum=2,1", counts))
    assert actors["tdrop"]["ParatroopersPower@Allies"]["DropItems"] == "tsoldier, tscout"
    assert any(
        "AllyParaDropNum" in kept and "not whole numbers, so each type counts once" in kept
        for kept in summary.kept
    )


def test_types_without_a_count_drop_once() -> None:
    actors, summary = _import(RULES.replace("AllyParaDropNum=2,1", "AllyParaDropNum=2"))
    assert actors["tdrop"]["ParatroopersPower@Allies"]["DropItems"] == "tsoldier, tsoldier, tscout"
    assert any("AllyParaDropNum: 1 numbers for the 2 types" in kept for kept in summary.kept)
    actors, summary = _import(RULES.replace("AllyParaDropNum=2,1", ""))
    assert actors["tdrop"]["ParatroopersPower@Allies"]["DropItems"] == "tsoldier, tscout"
    assert any("AllyParaDropNum: missing" in kept for kept in summary.kept)


def test_numbers_past_the_types_and_numbers_of_none_are_said() -> None:
    actors, summary = _import(RULES.replace("AllyParaDropNum=2,1", "AllyParaDropNum=2,1,4"))
    assert actors["tdrop"]["ParatroopersPower@Allies"]["DropItems"] == "tsoldier, tsoldier, tscout"
    assert any("AllyParaDropNum: 3 numbers for the 2 types" in kept for kept in summary.kept)
    actors, summary = _import(RULES.replace("AllyParaDropNum=2,1", "AllyParaDropNum=0,0"))
    assert "ParatroopersPower@Allies" not in actors.get("tdrop", {})
    assert any("AllyParaDropInf: gives none of our actors" in kept for kept in summary.kept)


def test_a_lab_may_hold_what_its_keys_list_and_our_rules_can_build() -> None:
    """TGONE has no actor of ours, and TDROP's can't be built."""
    actors, summary = _import()
    assert actors["tlab"]["UnlocksSecret"] == {"Items": "tscout, tward"}
    left_out = [kept for kept in summary.kept if "left out of UnlocksSecret" in kept]
    assert len(left_out) == 2
    assert "[General] SecretUnits: missing, so it adds nothing to UnlocksSecret" in summary.kept
    assert "SecretInfantry: TGONE" in left_out[0]
    assert "SecretBuildings: TDROP" in left_out[1]


def test_a_drop_of_no_type_we_have_keeps_its_hand_written_soldiers() -> None:
    actors, summary = _import(RULES.replace("TSOLDIER,TSCOUT", "TGONE"))
    assert "ParatroopersPower@Allies" not in actors.get("tdrop", {})
    assert any("AllyParaDropInf: gives none of our actors" in kept for kept in summary.kept)


def test_rules_without_a_general_section_set_nothing() -> None:
    actors, summary = _import(RULES.replace("[General]", "[Other]"))
    assert "tlab" not in actors
    assert any(line.startswith("[General]: missing, so the lists of types") for line in summary.kept)


def test_counts_need_one_key_alone() -> None:
    mapping = COMMITTED.replace('keys = ["AllyParaDropInf"]', 'keys = ["AllyParaDropInf", "AmerParaDropInf"]')
    with pytest.raises(r.RulesImportError, match="counts needs exactly one key"):
        r.load_mapping(mapping)


def test_chinas_fortress_tank_mends_at_the_elite_units_rate(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Fortress tank, no unit of the original, takes the elite mending's pace from the same key
    (docs/design/china-side.md)."""
    monkeypatch.setitem(ACTORS, "ttruck", _node(**{"ChangesHealth@ELITE": _node(Delay=_node("1"))}))
    monkeypatch.setitem(ACTORS, "cnapoc", _node(**{"ChangesHealth@fortress": _node(Delay=_node("1"))}))
    actors, _ = _import(RULES.replace("[General]\n", "[General]\nRepairRate=0.5\n"))
    elite = actors["ttruck"]["ChangesHealth@ELITE"]["Delay"]
    assert elite != "1"
    assert actors["cnapoc"]["ChangesHealth@fortress"] == {"Delay": elite}
