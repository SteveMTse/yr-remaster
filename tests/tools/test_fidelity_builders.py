"""Tests for tools/fidelity/builders.py: which countries build a type, by the game's rules and by ours."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from builders import builder_findings
from effective import EffectiveRules, FieldValue, Members
from findings import Finding, Verdict
from ini import parse_ini
from miniyaml import Node

ALLIES = frozenset({"america", "england", "france", "germany", "korea"})
EVERYBODY = ALLIES | {"cuba", "iraq", "libya", "russia", "yuri"}

# What our player gives by the country that they play, as player.yaml does, and one prerequisite that every
# player has whatever the country. The engine's dump writes every field, so that one has no country in it.
PLAYER: dict[str, dict[str, FieldValue]] = {
    "ProvidesPrerequisite@allies": {"Prerequisite": "player.allies", "Factions": Members(ALLIES)},
    "ProvidesPrerequisite@germany": {
        "Prerequisite": "player.germany",
        "Factions": Members(frozenset({"germany"})),
    },
    "ProvidesPrerequisite@russia": {
        "Prerequisite": "player.russia",
        "Factions": Members(frozenset({"russia"})),
    },
    "ProvidesPrerequisite@power": {"Prerequisite": "power", "Factions": Members(frozenset())},
}


def _finding(section: str, prerequisites: str | None, rules: str = "") -> Finding:
    """The finding for a tank that the game's rules have as `section`, and of which ours ask
    `prerequisites`, if anything at all."""
    game = parse_ini(f"{rules}[VehicleTypes]\n1=TANK\n[TANK]\n{section}", "rulesmd.ini")
    tank: dict[str, dict[str, FieldValue]] = {}
    if prerequisites is not None:
        tank["Buildable"] = {"Prerequisites": prerequisites}
    effective = EffectiveRules(actors={"player": PLAYER, "tank": tank}, weapons={})
    (finding,) = builder_findings(game, ["VehicleTypes"], {"tank": Node(None, {})}, effective)
    return finding


def _named(countries: frozenset[str]) -> str:
    return ", ".join(sorted(countries)) or "nobody"


def test_a_type_that_both_give_to_the_same_country_matches() -> None:
    assert _finding("TechLevel=1\nRequiredHouses=Germans\n", "power, ~player.germany") == Finding(
        Verdict.MATCH,
        subject="tank",
        path="Buildable.Prerequisites",
        ours="germany",
        original="germany",
        source="[TANK] TechLevel, RequiredHouses, ForbiddenHouses",
    )


@pytest.mark.parametrize(
    ("section", "prerequisites", "builders"),
    [
        pytest.param("TechLevel=1\n", "power", EVERYBODY, id="anybody"),
        pytest.param(
            "TechLevel=1\nRequiredHouses=Americans,British,French,Germans,Alliance\n",
            "~player.allies",
            ALLIES,
            id="a side",
        ),
        pytest.param(
            "TechLevel=1\nForbiddenHouses=germans\n", "~!player.germany", EVERYBODY - {"germany"}, id="not"
        ),
        pytest.param("TechLevel=-1\n", "~disabled, power", frozenset(), id="nobody"),
        pytest.param("TechLevel=-1\n", None, frozenset(), id="nobody, as nothing builds it"),
    ],
)
def test_the_same_countries_match(section: str, prerequisites: str | None, builders: frozenset[str]) -> None:
    finding = _finding(section, prerequisites)

    assert (finding.verdict, finding.ours, finding.original) == (
        Verdict.MATCH,
        _named(builders),
        _named(builders),
    )


@pytest.mark.parametrize(
    ("section", "prerequisites", "ours", "original"),
    [
        pytest.param(
            "TechLevel=1\nRequiredHouses=Russians\n", "~player.germany", "germany", "russia", id="another"
        ),
        pytest.param("TechLevel=1\n", "~disabled", "nobody", _named(EVERYBODY), id="ours nobody"),
        pytest.param("TechLevel=1\n", None, "nobody", _named(EVERYBODY), id="ours nothing"),
        pytest.param("RequiredHouses=Russians\n", "~player.russia", "russia", "nobody", id="no level"),
    ],
)
def test_other_countries_are_told(section: str, prerequisites: str | None, ours: str, original: str) -> None:
    finding = _finding(section, prerequisites)

    assert (finding.verdict, finding.ours, finding.original) == (Verdict.OVERRIDDEN, ours, original)


@pytest.mark.parametrize(("level", "original"), [("5", _named(EVERYBODY)), ("6", "nobody")])
def test_a_type_above_the_highest_level_of_a_skirmish_is_built_by_nobody(level: str, original: str) -> None:
    finding = _finding(f"TechLevel={level}\n", "power", "[MultiplayerDialogSettings]\nTechLevel=5\n")

    assert finding.original == original


def test_where_the_rules_name_no_highest_level_none_is_too_high() -> None:
    assert _finding("TechLevel=99\n", "power").original == _named(EVERYBODY)


def test_a_type_that_ours_dont_have_is_passed_over() -> None:
    game = parse_ini("[VehicleTypes]\n1=TANK\n[TANK]\nTechLevel=1\n", "rulesmd.ini")
    effective = EffectiveRules(actors={"player": PLAYER}, weapons={})

    assert builder_findings(game, ["VehicleTypes"], {"tank": Node(None, {})}, effective) == []
