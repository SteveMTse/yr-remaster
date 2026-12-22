#!/usr/bin/env python3
"""The numbers of the original's rules that a mission's player goes by: how its teams keep together, how often
the computer's houses look for a new one, and how many they have at a time.

They hold for every mission, but a map may change them, so each mission has its own.
docs/design/mission-maps.md tells how they come into its rules.
"""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Callable

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from conversions import cells_to_wdist, frames_to_ticks, integer, percent
from ini import IniFile, IniSection
from miniyaml import Node, Tree

SECTIONS = ("General", "AI")
DIFFICULTIES = ("hard", "medium", "easy")  # in the order in which a key lists a number for each

Conversion = Callable[[str], str | int]

# By trait and field: the original's key, and what makes the field's value of its.
NUMBERS: dict[str, dict[str, tuple[str, Conversion]]] = {
    "MissionTriggers": {"RevealRadius": ("RevealTriggerRadius", cells_to_wdist)},
    "MissionTeams": {"StrayDistance": ("Stray", cells_to_wdist)},
    "MissionHouses": {
        "SuccessWeight": ("AITriggerSuccessWeightDelta", integer),
        "FailureWeight": ("AITriggerFailureWeightDelta", integer),
        "RecordPercent": ("AITriggerTrackRecordCoefficient", percent),
        "UnfilledTeamTime": ("DissolveUnfilledTeamDelay", frames_to_ticks),
        "NearlyReadyPercent": ("AIMinorSuperReadyPercent", percent),
    },
}

# The same for the fields that have a number for each difficulty.
NUMBERS_BY_DIFFICULTY: dict[str, dict[str, tuple[str, Conversion]]] = {
    "MissionHouses": {
        "TeamDelays": ("TeamDelays", frames_to_ticks),
        "MostTeams": ("TotalAITeamCap", integer),
        "MostDefensiveTeams": ("MaximumAIDefensiveTeams", integer),
    },
}


# Every key that is read here.
KEYS = tuple(
    key
    for table in (NUMBERS, NUMBERS_BY_DIFFICULTY)
    for fields in table.values()
    for key, _ in fields.values()
)


class MissionNumbersError(ValueError):
    """Rules without a number that a mission needs."""


def numbers(rules: IniFile) -> Tree:
    """The traits of the world that hold the numbers of `rules`."""
    sections = [section for section in map(rules.section, SECTIONS) if section is not None]
    tree: Tree = {}
    for trait, fields in NUMBERS.items():
        tree[trait] = Node(None, {})
        for field, (key, convert) in fields.items():
            tree[trait].nodes[field] = Node(str(convert(_text(sections, key))), {})
    for trait, fields in NUMBERS_BY_DIFFICULTY.items():
        for field, (key, convert) in fields.items():
            tree[trait].nodes[field] = Node(None, _by_difficulty(key, _text(sections, key), convert))
    return tree


def _text(sections: list[IniSection], key: str) -> str:
    for section in sections:
        value = section.get(key)
        if value is not None:
            return value.text
    raise MissionNumbersError(f"the rules have no {key}")


def _by_difficulty(key: str, text: str, convert: Conversion) -> Tree:
    listed = [item.strip() for item in text.split(",")]
    if len(listed) != len(DIFFICULTIES):
        raise MissionNumbersError(f"{key}: {text} has no number for each difficulty")
    return {name: Node(str(convert(item)), {}) for name, item in zip(DIFFICULTIES, listed, strict=True)}
