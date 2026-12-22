#!/usr/bin/env python3
"""The frame of a mission's map: its players, its size and which files its rules come from.

The engine's --import-mission reads the ground and the actors out of the original's map, and takes everything
else that a map.yaml says from the file that this tool writes. docs/design/mission-maps.md describes both.
"""

from __future__ import annotations

import colorsys
import pathlib
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, TypeAlias

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from ini import IniFile
from miniyaml import Node, Tree
from mission_data import map_bounds
from mission_rules import built_as, is_passive, played_house, side_of

Thing: TypeAlias = Mapping[str, Any]

AUTHOR = "Westwood"
CATEGORY = "Campaign"
VISIBILITY = "MissionSelector"  # only the list of missions has it, no skirmish's
WORLD = "Neutral"  # the player whom the engine gives the map's trees and bridges

# Our countries by the original's, and the one that stands for a side where a country of the map's own does.
FACTIONS = {
    "alliance": "korea",
    "americans": "america",
    "british": "england",
    "french": "france",
    "germans": "germany",
    "africans": "libya",
    "arabs": "iraq",
    "confederation": "cuba",
    "russians": "russia",
    "yuricountry": "yuri",
}
SIDE_FACTIONS = {"gdi": "america", "nod": "russia", "thirdside": "yuri"}
FALLBACK = "Creeps"  # the player whom MindControllable's FallbackOwner names
BRIGHTEST = 255  # the most that a colour's hue, saturation or value may be
NO_SIDE = "america"  # for the civilians, who build nothing


class MissionMapError(ValueError):
    """A map whose frame can't be written."""


@dataclass(frozen=True)
class Texts:
    """What the mission's name and briefing are, from the player's own string table."""

    title: str
    briefing: str


def frame(dump: Thing, rules: IniFile, title: str, size: Sequence[int], weapons: Sequence[str]) -> Tree:
    """Everything that the map.yaml has beside its ground and its actors. `rules` are those that the map
    changed, `size` is the part of the map that is played on, and `weapons` are the files of its weapons."""
    tree = {
        "Title": Node(title, {}),
        "Author": Node(AUTHOR, {}),
        "Categories": Node(CATEGORY, {}),
        "Visibility": Node(VISIBILITY, {}),
        "Bounds": Node(map_bounds(*size), {}),
        "Players": Node(None, players(dump, rules)),
        "Rules": Node("yr|rules/campaign.yaml, rules.yaml, triggers.yaml, mission.yaml", {}),
        "FluentMessages": Node("yr|fluent/campaign.ftl", {}),
    }
    if weapons:
        tree["Weapons"] = Node(", ".join(weapons), {})
    return tree


def players(dump: Thing, rules: IniFile) -> Tree:
    """A player for each house, named as it, one for the world if none of them is called so, and the one that
    takes the units that nobody controls any more, whose former owner has lost."""
    played = played_house(dump)
    houses = dump["houses"]
    passive = {name for name, house in houses.items() if is_passive(rules, house["country"])}
    for name in houses:
        for ours in (WORLD, FALLBACK):
            if name != ours and name.casefold() == ours.casefold():
                raise MissionMapError(f"house {name}: the engine knows it as {ours} alone")
    result: Tree = {}
    if WORLD not in houses:
        result[f"PlayerReference@{WORLD}"] = _player(WORLD, NO_SIDE, OwnsWorld="True", NonCombatant="True")
    if FALLBACK not in houses:
        result[f"PlayerReference@{FALLBACK}"] = _player(FALLBACK, NO_SIDE, NonCombatant="True")
    for name, house in houses.items():
        friends = {friend.casefold() for friend in house["allies"] or ()}
        allies = [other for other in houses if other != name and other.casefold() in friends]
        fields = {
            "Color": _color(rules, house["color"]),
            "Allies": ", ".join(allies),
            # The original counts everyone as an enemy who isn't an ally, but nobody fires at the passive.
            "Enemies": ", ".join(o for o in houses if o != name and o not in allies and o not in passive),
        }
        if name in passive:
            fields.update(NonCombatant="True", Enemies="")
        if house["player"] and name != played:
            fields.update(Commander=played)
        if name == WORLD:
            # The engine wants the world's owner without friends. Nothing of its own ever looks for a target.
            fields.update(OwnsWorld="True", Allies="", Enemies="")
        if name == played:
            fields.update(
                Playable="True",
                Required="True",
                AllowBots="False",
                LockFaction="True",
                LockColor="True",
                LockSpawn="True",
                LockTeam="True",
            )
        node = _player(name, _faction(rules, house["country"], name in passive, name == played), **fields)
        result[f"PlayerReference@{name}"] = node
    return result


def _player(name: str, faction: str, **fields: str) -> Node:
    held = {"Name": name, "Faction": faction, **fields}
    return Node(None, {key: Node(value, {}) for key, value in held.items() if value})


def _faction(rules: IniFile, country: str, is_civilian: bool, is_played: bool) -> str:
    """Which of our countries a house of the original's has: the same, or the one that it stems from, or one
    of its side."""
    if is_civilian:
        return NO_SIDE
    root = built_as(rules, country)
    faction = FACTIONS.get(root.casefold())
    side = side_of(rules, country)
    if faction is not None:
        if side.casefold() == side_of(rules, root).casefold():
            return faction
        if is_played:
            raise MissionMapError(f"country {country} is on another side than {root}, as which it builds")
    if side.casefold() not in SIDE_FACTIONS:
        raise MissionMapError(f"country {country}: no country of ours is on the side {side}")
    return SIDE_FACTIONS[side.casefold()]


def _color(rules: IniFile, name: str | None) -> str:
    """A colour of the rules' list as ours are written; they have its hue, saturation and value."""
    listed = rules.section("Colors")
    color = None if name is None or listed is None else listed.get(name)
    if color is None:
        raise MissionMapError(f"the rules have no colour {name}")
    try:
        hue, saturation, value = (int(part) / BRIGHTEST for part in color.text.split(","))
        rgb = bytes(round(part * BRIGHTEST) for part in colorsys.hsv_to_rgb(hue, saturation, value))
    except ValueError as error:
        raise MissionMapError(f"colour {name}: {color.text} is no hue, saturation and value") from error
    return rgb.hex().upper()
