#!/usr/bin/env python3
"""Write what a mission map's triggers do as readable JSON, for whoever rebuilds the mission.

A mission of Red Alert 2 or Yuri's Revenge is an INI file: triggers made of events and actions, the teams
they send out and the scripts those follow, nearly all of it numbers. This tool reads mission maps taken
from the player's own game files and writes each one's triggers, tags, teams, scripts, AI triggers,
variables and waypoints to ``generated/missions/<map>/triggers.json`` (git-ignored, since it holds the
game's data). Numbers become names: an event's or an action's from ``trigger_types.toml``, a house's, a
building's or a unit's from the rules the map was made for. The AI triggers that the game has for every map
are among them, with their teams, scripts and task forces. docs/design/mission-triggers.md describes the
file it writes.

A map whose name ends in ``md`` is Yuri's Revenge's, and counts in the lists of ``rulesmd.ini`` and
``artmd.ini``; any other counts in those of ``rules.ini`` and ``art.ini``. The game's own AI triggers are in
``aimd.ini`` or ``ai.ini``.

Examples::

    python tools/import/triggers_dump.py generated/mission-maps/all01umd.map
    python tools/import/triggers_dump.py generated/mission-maps/*.map --dry-run

Exit codes: 0 ok; 1 a map or the rules can't be read or hold something this tool doesn't know, or a file
can't be written; 2 usage error, such as two maps of one name or an output that git could track.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import struct
import sys
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TypeAlias

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from conversions import ini_bool
from ini import IniError, IniFile, parse_ini, read_ini
from output_paths import OutputPathError, check_output_path, write_atomically

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
TYPES = REPO_ROOT / "tools" / "import" / "trigger_types.toml"
EXTRACT = REPO_ROOT / "generated" / "extract"
OUTPUT = REPO_ROOT / "generated" / "missions"

Json: TypeAlias = "bool | int | float | str | list[Json] | dict[str, Json] | None"

# Where a kind's numbers count from: the section of the rules that lists the things by position, to which a
# map adds those of its own. The movies' list is in the art file. A particle system past its list's end stays
# a number: the game knows more than the list names, in an order that no source gives (mission-particles.md).
LISTS = {
    "aircraft": "AircraftTypes",
    "animation": "Animations",
    "building": "BuildingTypes",
    "house": "Countries",
    "infantry": "InfantryTypes",
    "movie": "Movies",
    "particles": "ParticleSystems",
    "superweapon": "SuperWeaponTypes",
    "unit": "VehicleTypes",
    "voxel": "VoxelAnims",
}

# The section that holds or lists the IDs of each kind a map refers to.
HOLDERS = {
    "scripts": "ScriptTypes",
    "tags": "Tags",
    "task-forces": "TaskForces",
    "teams": "TeamTypes",
    "triggers": "Triggers",
}

# The sections that list what a computer's house makes its teams of, which the game's own AI file has too.
AI_LISTS = ("TeamTypes", "ScriptTypes", "TaskForces")
AI_TRIGGERS = "AITriggerTypes"
AI_SWITCHES = "AITriggerTypesEnable"

# The kinds whose value is the ID of something else in the map, and those whose value is any other name.
REFERENCES = frozenset(("tag", "team", "trigger"))
NAMES = frozenset(("sound", "speech", "text", "theme", "type"))

NUMBER_AND_TYPE = "2"  # the code of an event whose value the name of a type follows

SKILL = "IQ"  # the rules' section that says from which skill on a house does each thing by itself
HIGHEST_SKILL = "maxiqlevels"  # and its one key that names no such thing, in lower case
NO_GROUP = -1  # the group of a team that is of its task force's, and of a task force that is of none
LATER_SCRIPTS = 7  # how many the game's own list of scripts has gained since the maps were made (D-212)
NEVER_BUILT = -1  # the technology level of what no house builds, which a type has without one
EXPANSION = "md"  # what the names of the expansion's files, and of its maps, end in

NUMBER = re.compile(r"-?[0-9]+")
DECIMAL = re.compile(r"-?[0-9]+(\.[0-9]+)?")
WAYPOINT = re.compile(r"[A-Z]+")
EVERY_HOUSE = -1  # the house number that stands for every house
EVERY_HOUSE_NAME = "<all>"  # and how an AI trigger writes it
ANYONE = "anyone"  # what the graph writes for either
NOTHING = frozenset(("<none>", "none"))  # how the maps write that a field names nothing, in lower case
CELL_ROW = 1000  # a cell is its Y times this plus its X
WANTED = 65536  # a wanted building is its number plus a multiple of this, which says which of them
# The keys under which the dump holds the values of these kinds, where they aren't the kind: a wanted building
# is the building and which of them, and a value that nothing reads is left out.
HELD_AS: Mapping[str, tuple[str, ...]] = {"-": (), "wanted-building": ("building", "which")}
FIRST_LETTER = ord("A")
LETTERS = 26
AMOUNT = struct.Struct("<ii")  # an AI trigger's amount and how it compares, at the start of its 32 bytes
AMOUNT_DIGITS = 64

# A team's keys, and what the graph calls what each holds. Every other key is one of its flags.
TEAM_KEYS = {
    "Name": "name",
    "House": "house",
    "Script": "script",
    "TaskForce": "members",
    "Waypoint": "waypoint",
    "TransportWaypoint": "transport-waypoint",
    "Tag": "tag",
    "Max": "max",
    "Priority": "priority",
    "Group": "group",
    "TechLevel": "tech-level",
    "VeteranLevel": "veterancy",
    "MindControlDecision": "mind-control-decision",
}

# The sections of placed objects: what the map importer calls an actor of each, how many comma-separated
# fields a line has, and which of them is the tag.
OBJECTS = {
    "Structures": ("Structure", 17, 6),
    "Units": ("Unit", 14, 7),
    "Infantry": ("Infantry", 14, 8),
    "Aircraft": ("Aircraft", 12, 7),
}

WIDTH = 110  # a value that fits on a line this long is written on one line


class TriggerError(ValueError):
    """A map or the table of types holds something this tool can't read."""


@dataclass(frozen=True)
class Meaning:
    """What a number stands for: a name, and the kind of each value that goes with it."""

    name: str
    kinds: tuple[str, ...]


@dataclass(frozen=True)
class TriggerTypes:
    """The table in ``trigger_types.toml``."""

    events: Mapping[int, Meaning]
    actions: Mapping[int, Meaning]
    script_actions: Mapping[int, Meaning]
    values: Mapping[str, Mapping[int, str]]  # a kind's words, by number
    sections: frozenset[str]  # the sections the game itself gives a map, whatever its lists name


def keys_of(kinds: Iterable[str]) -> list[str]:
    """The keys under which the dump holds the values of an event, action or step whose values are of these
    kinds."""
    return [key for kind in kinds for key in HELD_AS.get(kind, (kind,))]


def load_types(text: str) -> TriggerTypes:
    """Read the table of types from the text of ``trigger_types.toml``."""
    table = tomllib.loads(text)
    return TriggerTypes(
        events=_meanings(table, "events"),
        actions=_meanings(table, "actions"),
        script_actions=_meanings(table, "script-actions"),
        values={
            kind: {int(number): word for number, word in words.items()}
            for kind, words in table["values"].items()
        },
        sections=frozenset(table["map"]["sections"]),
    )


def _meanings(table: Mapping[str, Mapping[str, object]], section: str) -> dict[int, Meaning]:
    meanings = {}
    for number, words in table[section].items():
        if not number.isdecimal() or not isinstance(words, list) or not words or not _all_text(words):
            raise TriggerError(f"[{section}] {number}: not a number with a name and the kinds of its values")
        meanings[int(number)] = Meaning(words[0], tuple(words[1:]))
    return meanings


def _all_text(words: Sequence[object]) -> bool:
    return all(isinstance(word, str) for word in words)


class NumberedNames:
    """What the numbers in one map stand for: the names in the rules' lists, then those the map adds to them;
    what a house of a given skill does by itself; and which technology a type needs."""

    def __init__(self, rules: IniFile, art: IniFile, mission: IniFile) -> None:
        self._rules = rules
        self._mission = mission
        self._names: dict[str, list[str]] = {}
        for kind, section in LISTS.items():
            names = (art if kind == "movie" else rules).type_list(section)
            known = {name.casefold() for name in names}
            names += [name for name in mission.type_list(section) if name.casefold() not in known]
            self._names[kind] = names
        self._automatic = _skills(rules)

    def name(self, kind: str, number: int) -> str:
        """The name of thing `number` of a kind in `LISTS`; ValueError where its list has no such number."""
        names = self._names[kind]
        if not 0 <= number < len(names):
            raise ValueError(f"no {kind} {number}")
        return names[number]

    def count(self, kind: str) -> int:
        """How many things of a kind in `LISTS` have a number."""
        return len(self._names[kind])

    def is_described(self, name: str) -> bool:
        """Whether the map's own rules or the game's say anything of a type, and don't only list it."""
        return any(rules.section(name) is not None for rules in (self._mission, self._rules))

    def automatic(self, skill: int) -> list[str]:
        """What a house of this skill does without being told, by the rules' names, in their order."""
        return [name for name, least in self._automatic if skill >= least]

    def technology(self, kind: str) -> int:
        """The technology level from which on a house can build a type, by the map's own rules or else by the
        game's; ValueError where it is no number."""
        for rules in (self._mission, self._rules):
            section = rules.section(kind)
            level = None if section is None else section.get("TechLevel")
            if level is not None:
                try:
                    return _number(level.text)
                except ValueError as error:
                    raise ValueError(f"{rules.source}: [{kind}] TechLevel: {error}") from error
        return NEVER_BUILT


def _skills(rules: IniFile) -> list[tuple[str, int]]:
    """Each thing that the rules say a house may do by itself, with the least skill at which it does."""
    section = rules.section(SKILL)
    if section is None:
        return []
    skills = []
    for key in filter(lambda key: key.casefold() != HIGHEST_SKILL, section.keys()):
        least = section.require(key).text
        try:
            skills.append((key, _number(least)))
        except ValueError as error:
            raise TriggerError(f"{rules.source}: [{SKILL}] {key}: {error}") from error
    return skills


class MissionReader:
    """Reads one mission map into the graph that docs/design/mission-triggers.md describes.

    Every method that reads a part of the map raises TriggerError, as ``<file>: [<section>] <key>: <what>``
    with the name that the merged file goes by, where the part isn't written as the game writes it: a field
    missing, too many or not a number, or a number that no table or list has. The ID of a thing the map
    doesn't hold is no error: the graph lists it as missing. One that differs from the thing's own ID only
    in letter case stands for it, and is written as that. A section the map lacks holds nothing. The
    constructor reads nothing of the map.
    """

    def __init__(self, source: str, mission: IniFile, names: NumberedNames, types: TriggerTypes) -> None:
        self._name = source
        self._mission = mission
        self._names = names
        self._types = types
        self._held: dict[str, dict[str, str]] = {}  # the map's own IDs of each kind, by their lower case
        self._missing: dict[str, set[str]] = {}

    def graph(self) -> dict[str, Json]:
        """The whole mission, as the design note's table of the file describes it."""
        self._missing = {}
        return {
            "map": self._name,
            "size": self._size(),
            "basic": dict(self._lines("Basic")),
            "houses": {name: self._house(name) for name in self._listed("Houses")},
            "variables": self._each("VariableNames", _variable),
            "waypoints": self._each("Waypoints", _cell_of),
            "triggers": {trigger: self._trigger(trigger) for trigger, _ in self._lines("Triggers")},
            "tags": self.tags(),
            "teams": {name: self.team(name) for name in self._listed("TeamTypes")},
            "scripts": {name: self.script(name) for name in self._listed("ScriptTypes")},
            "ai-triggers": {name: self.ai_trigger(name) for name, _ in self._lines("AITriggerTypes")},
            "missing": {kind: [*sorted(ids)] for kind, ids in sorted(self._missing.items())},
            "own-rules": self._own_rules(),
        }

    def _size(self) -> list[Json]:
        """How many cells wide and high the map is."""
        with self._reading("Map", "Size") as text:
            left, top, width, height = _fields(text, 4)
            if (_number(left), _number(top)) != (0, 0):
                raise ValueError("the map doesn't start at 0,0")
            return [_number(width), _number(height)]

    def events(self, trigger: str) -> list[Json]:
        """What trigger `trigger` waits for: every event of its line in ``[Events]``, in order."""
        with self._reading("Events", trigger) as text:
            fields = text.split(",")
            events: list[Json] = []
            for _ in range(_count(*_take(fields, 1))):
                number, code, value = _take(fields, 3)
                event = self._types.events.get(_number(number))
                if event is not None and (code == NUMBER_AND_TYPE) != ("type" in event.kinds):
                    raise ValueError(f"event {number} has code {code}")
                values = [value, *_take(fields, 1)] if code == NUMBER_AND_TYPE else [value]
                events.append(self._meant("event", self._types.events, number, values))
            _nothing_left(fields)
            return events

    def actions(self, trigger: str) -> list[Json]:
        """What trigger `trigger` does: every action of its line in ``[Actions]``, in order."""
        with self._reading("Actions", trigger) as text:
            fields = text.split(",")
            actions: list[Json] = []
            for _ in range(_count(*_take(fields, 1))):
                number, _code, value, left, top, width, height, last = _take(fields, 8)
                action = self._types.actions.get(_number(number))
                if action is not None and action.kinds == ("rectangle",):
                    rectangle: list[Json] = [_number(side) for side in (left, top, width, height)]
                    actions.append({"action": action.name, "rectangle": rectangle})
                    continue
                if action is not None and action.kinds[1:] == ("waypoint",):
                    last = str(waypoint_number(last))
                actions.append(self._meant("action", self._types.actions, number, [value, last]))
            _nothing_left(fields)
            return actions

    def script(self, name: str) -> dict[str, Json]:
        """The name and the lines of the script in section `name`."""
        steps: list[Json] = []
        for key in self._numbered(name):
            with self._reading(name, key) as text:
                number, value = _fields(text, 2)
                steps.append(self._meant("step", self._types.script_actions, number, [value]))
        return {"name": self._value(name, "Name"), "steps": steps}

    def team(self, name: str) -> dict[str, Json]:
        """The team in section `name`, with the members its task force lists."""
        readers: dict[str, Callable[[str], Json]] = {
            "Name": str,
            "House": str,
            "Script": lambda text: self._known("scripts", text),
            "TaskForce": self._members,
            "Waypoint": waypoint_number,
            "TransportWaypoint": waypoint_number,
            "Tag": lambda text: self._known("tags", text),
        }
        team: dict[str, Json] = {
            word: self._value(name, key, readers.get(key, _number)) for key, word in TEAM_KEYS.items()
        }
        if team["group"] in (None, NO_GROUP):
            team["group"] = self._group_of(self._value(name, "TaskForce"))
        others = [key for key, _ in self._lines(name) if key not in TEAM_KEYS]
        return {**team, "flags": [key for key in others if self._value(name, key, _yes)]}

    def _group_of(self, task_force: Json) -> Json:
        group = self._value(task_force, "Group", _number) if isinstance(task_force, str) else None
        return NO_GROUP if group is None else group

    def tags(self) -> dict[str, Json]:
        """Every tag by its ID, each with the cells, objects and teams that carry it."""
        cells: dict[str, list[Json]] = {}
        for key, _ in self._lines("CellTags"):
            with self._reading("CellTags", key) as text:
                held = self._known("tags", text)
                if held is not None:
                    cells.setdefault(held, []).append(cell(_number(key)))
        objects = self._tagged_objects()
        teams: dict[str, list[Json]] = {}
        for team in self._listed("TeamTypes"):
            carried = self._value(team, "Tag", lambda text: self._known("tags", text))
            if isinstance(carried, str):
                teams.setdefault(carried, []).append(team)
        return {
            tag: {
                **self._tag(tag),
                "cells": cells.get(tag, []),
                "objects": objects.get(tag, []),
                "teams": teams.get(tag, []),
            }
            for tag, _ in self._lines("Tags")
        }

    def ai_trigger(self, name: str) -> dict[str, Json]:
        """The AI trigger on line `name` of ``[AITriggerTypes]``."""
        with self._reading(AI_TRIGGERS, name) as text:
            (
                title, team, house, _level, condition, thing, digits, *weights, skirmish, _unread,
                side, base_defense, second_team, easy, medium, hard,
            ) = _fields(text, 18)  # fmt: skip
            if len(digits) != AMOUNT_DIGITS:
                raise ValueError(f"{len(digits)} digits instead of {AMOUNT_DIGITS}")
            amount, comparison = AMOUNT.unpack_from(bytes.fromhex(digits))
            teams = [each for each in (team, second_team) if _named(each)]
            return {
                "name": title,
                "enabled": self._value(AI_SWITCHES, name, _yes),
                "teams": [self._known("teams", each) for each in teams],
                "house": ANYONE if house.casefold() == EVERY_HOUSE_NAME else _named(house),
                "tech-level": self._technology_for(teams),
                "condition": self._word("condition", _number(condition)),
                "object": _named(thing),
                "comparison": self._word("comparison", comparison),
                "amount": amount,
                "weights": [_decimal(weight) for weight in weights],
                "skirmish": _flag(skirmish),
                "side": self._word("side", _number(side)),
                "base-defense": _flag(base_defense),
                "difficulties": _difficulties(easy, medium, hard),
            }

    def _technology_for(self, teams: Sequence[str]) -> int:
        """The technology level from which on a house can build every member of these teams. The game works it
        out by itself, whatever the AI trigger's line says."""
        levels = [NEVER_BUILT]
        for team in teams:
            task_force = self._value(team, "TaskForce")
            if isinstance(task_force, str):
                levels += [self._names.technology(kind) for kind, _ in self._task_force(task_force)]
        return max(levels)

    def _trigger(self, trigger: str) -> dict[str, Json]:
        with self._reading("Triggers", trigger) as text:
            house, linked, name, disabled, easy, medium, hard, _unread = _fields(text, 8)
            return {
                "name": name,
                "house": _named(house),
                "linked": self._known("triggers", linked),
                "disabled": _flag(disabled),
                "difficulties": _difficulties(easy, medium, hard),
                "events": self.events(trigger),
                "actions": self.actions(trigger),
            }

    def _tag(self, tag: str) -> dict[str, Json]:
        with self._reading("Tags", tag) as text:
            repeat, name, trigger = _fields(text, 3)
            return {
                "name": name,
                "trigger": self._known("triggers", trigger),
                "repeat": self._word("repeat", _number(repeat)),
            }

    def _tagged_objects(self) -> dict[str, list[Json]]:
        """The placed objects that carry each tag, under the names their actors get."""
        objects: dict[str, list[Json]] = {}
        for section, (actor, count, tag_field) in OBJECTS.items():
            for key, _ in self._lines(section):
                with self._reading(section, key) as text:
                    fields = _fields(text, count)
                    house, kind, _health, x, y = fields[:5]
                    place: list[Json] = [_number(x), _number(y)]
                    tag = self._known("tags", fields[tag_field])
                    if tag is not None:
                        thing: Json = {"name": f"{actor}{key}", "type": kind, "house": house, "cell": place}
                        objects.setdefault(tag, []).append(thing)
        return objects

    def _house(self, name: str) -> dict[str, Json]:
        base: list[Json] = []
        for key in self._numbered(name):
            with self._reading(name, key) as text:
                kind, x, y = _fields(text, 3)
                base.append([self._building(kind), _number(x), _number(y)])
        skill = self._value(name, "IQ", _number)
        return {
            "country": self._value(name, "Country") or name,
            "player": self._value(name, "PlayerControl", _yes),
            "allies": self._value(name, "Allies", lambda text: [ally.strip() for ally in text.split(",")]),
            "credits": self._value(name, "Credits", _number),
            "tech-level": self._value(name, "TechLevel", _number),
            "iq": skill,
            "automatic": [*self._names.automatic(skill)] if isinstance(skill, int) else [],
            "edge": self._value(name, "Edge"),
            "color": self._value(name, "Color"),
            "percent-built": self._value(name, "PercentBuilt", _number),
            "base": base,
        }

    def _members(self, task_force: str) -> list[Json]:
        return [[kind, count] for kind, count in self._task_force(task_force)]

    def _task_force(self, name: str) -> list[tuple[str, int]]:
        """Each type of a task force, with how many it has of it."""
        members: list[tuple[str, int]] = []
        if self._known("task-forces", name) is not None:
            for key in self._numbered(name):
                with self._reading(name, key) as text:
                    count, kind = _fields(text, 2)
                    members.append((kind, _number(count)))
        return members

    def _own_rules(self) -> list[Json]:
        """The map's sections that are neither the game's own for every map nor named by one of its lists."""
        known = {name.casefold() for name in self._types.sections}
        for section in ("Houses", "TeamTypes", "ScriptTypes", "TaskForces"):
            known.update(name.casefold() for name in self._listed(section))
        return [section.name for section in self._mission.sections() if section.name.casefold() not in known]

    def _meant(
        self, word: str, meanings: Mapping[int, Meaning], number: str, values: Sequence[str]
    ) -> dict[str, Json]:
        """An event, action or step under its name, with the values that something reads."""
        meaning = meanings.get(_number(number))
        if meaning is None:
            raise ValueError(f"no {word} {number}")
        meant: dict[str, Json] = {word: meaning.name}
        for kind, value in zip(meaning.kinds, values, strict=False):
            meant.update(zip(keys_of((kind,)), self._dumped(kind, value), strict=True))
        return meant

    def _dumped(self, kind: str, value: str) -> tuple[Json, ...]:
        """What the dump holds for a value of some kind, in the order of the keys that `keys_of` gives it."""
        if kind == "-":
            return ()
        if kind == "wanted-building":
            which, building = divmod(_number(value), WANTED)
            return self._position("building", building), self._word("which", which)
        return (self._named_value(kind, value),)

    def _named_value(self, kind: str, value: str) -> Json:
        is_number = NUMBER.fullmatch(value) is not None
        if kind in REFERENCES:
            return self._known(f"{kind}s", value)
        if kind == "script":
            return self._script_at(_number(value))
        if kind in NAMES:
            return int(value) if kind == "type" and is_number else value
        if kind in LISTS:
            return self._position(kind, int(value)) if is_number else value
        if kind in self._types.values:
            return self._word(kind, _number(value))
        return {"cell": _cell_of, "enabled": _flag}.get(kind, _number)(value)

    def _position(self, kind: str, number: int) -> str | int:
        """The name of the thing at a place in its list, noted as missing where it is a building that no rules
        describe. A particle system past the list's end stays its number."""
        if kind == "house" and number == EVERY_HOUSE:
            return ANYONE
        if kind == "particles" and number >= self._names.count(kind):
            return number
        name = self._names.name(kind, number)
        return self._building(name) if kind == "building" else name

    def _building(self, name: str) -> str:
        """The name of a building that the map means, noted as missing where no rules describe it."""
        if not self._names.is_described(name):
            self._missing.setdefault("buildings", set()).add(name)
        return name

    def _script_at(self, number: int) -> str:
        """The ID of the script that a number means. It counts the game's own, then the map's."""
        scripts = [*self._listed("ScriptTypes")]
        if not 0 <= number < len(scripts) - LATER_SCRIPTS:
            raise ValueError(f"no script {number}")
        return scripts[number + LATER_SCRIPTS]

    def _word(self, kind: str, number: int) -> str:
        word = self._types.values[kind].get(number)
        if word is None:
            raise ValueError(f"no {kind} {number}")
        return word

    def _known(self, kind: str, name: str) -> str | None:
        """The ID of the thing that `name` stands for, or `name`, noted as missing, where the map doesn't hold
        it; None where it names nothing."""
        if _named(name) is None:
            return None
        if kind not in self._held:
            self._held[kind] = {each.casefold(): each for each in self._ids(kind)}
        held = self._held[kind].get(name.casefold())
        if held is None:
            self._missing.setdefault(kind, set()).add(name)
        return held or name

    def _ids(self, kind: str) -> list[str]:
        """The ID of each thing of a kind that the map holds."""
        section = self._mission.section(HOLDERS[kind])
        if section is None:
            return []
        return section.keys() if kind in ("tags", "triggers") else self._mission.type_list(section.name)

    def _lines(self, section: str) -> Iterator[tuple[str, str]]:
        """Each key of a section with its text, in order; none where the map lacks the section."""
        found = self._mission.section(section)
        for key in [] if found is None else found.keys():
            with self._reading(section, key) as text:
                yield key, text

    def _each(self, section: str, read: Callable[[str], Json]) -> dict[str, Json]:
        return {key: self._value(section, key, read) for key, _ in self._lines(section)}

    def _numbered(self, section: str) -> list[str]:
        """The keys of a section that are numbers, in the order of the numbers."""
        return sorted((key for key, _ in self._lines(section) if NUMBER.fullmatch(key)), key=int)

    def _listed(self, section: str) -> Iterator[str]:
        """The sections that a list of the map names, each once. The map must hold them all."""
        listed: set[str] = set()
        for key, _ in self._lines(section):
            with self._reading(section, key) as name:
                if name not in self._mission:
                    raise ValueError(f"the map has no [{name}]")
            if name.casefold() not in listed:
                listed.add(name.casefold())
                yield name

    def _value(self, section: str, key: str, read: Callable[[str], Json] = str) -> Json:
        """One key of a section as `read` understands it; None where it is left out or names nothing."""
        found = self._mission.section(section)
        if found is None or key not in found:
            return None
        with self._reading(section, key) as text:
            return None if _named(text) is None else read(text)

    @contextmanager
    def _reading(self, section: str, key: str) -> Iterator[str]:
        """The text of one line, whose place goes into the message of whatever is wrong with it."""
        try:
            found = self._mission.section(section)
            if found is None:
                raise ValueError("the map has no such section")
            yield found.require(key).text
        except TriggerError:
            raise
        except ValueError as error:
            raise TriggerError(f"{self._mission.source}: [{section}] {key}: {error}") from error


def _number(text: str) -> int:
    if not NUMBER.fullmatch(text):
        raise ValueError(f"{text!r} is no number")
    return int(text)


def _count(text: str) -> int:
    """How many of something a line goes on to name."""
    count = _number(text)
    if count < 0:
        raise ValueError(f"{text} is no count")
    return count


def _decimal(text: str) -> float:
    if not DECIMAL.fullmatch(text):
        raise ValueError(f"{text!r} is no number")
    return float(text)


def _flag(text: str) -> bool:
    if text not in ("0", "1"):
        raise ValueError(f"{text!r} is neither 0 nor 1")
    return text == "1"


def _cell_of(text: str) -> Json:
    return cell(_number(text))


def _yes(text: str) -> bool:
    if text.casefold() not in ("yes", "true", "no", "false"):
        raise ValueError(f"{text!r} is neither yes nor no")
    return text.casefold() in ("yes", "true")


def _named(text: str) -> str | None:
    return None if text.casefold() in NOTHING else text


def _fields(text: str, count: int) -> list[str]:
    fields = text.split(",")
    if len(fields) != count:
        raise ValueError(f"{len(fields)} fields instead of {count}")
    return fields


def _take(fields: list[str], count: int) -> list[str]:
    """The next `count` fields of a line, taken off its front."""
    if len(fields) < count:
        raise ValueError("it ends too early")
    taken = fields[:count]
    del fields[:count]
    return taken


def _nothing_left(fields: Sequence[str]) -> None:
    if fields:
        raise ValueError(f"{len(fields)} fields too many")


def _variable(text: str) -> Json:
    name, starts_set = _fields(text, 2)
    return {"name": name, "set": _flag(starts_set)}


def _difficulties(*flags: str) -> list[Json]:
    return [name for name, flag in zip(("easy", "medium", "hard"), flags, strict=True) if _flag(flag)]


def waypoint_number(letters: str) -> int:
    """The number of a waypoint written in letters: A is 0, Z is 25, AA is 26; ValueError for any other."""
    if not WAYPOINT.fullmatch(letters):
        raise ValueError(f"{letters!r} is no waypoint")
    number = 0
    for letter in letters:
        number = number * LETTERS + ord(letter) - FIRST_LETTER + 1
    return number - 1


def cell(number: int) -> list[Json]:
    """The X and Y of a cell written as one number."""
    y, x = divmod(number, CELL_ROW)
    return [x, y]


def render(value: Json, indent: int = 0, start: str = "") -> str:
    """`value` as JSON text after `start`: on one line of at most `WIDTH` characters if it fits, or with each
    of its items on lines of their own, one space further in."""
    line = f"{' ' * indent}{start}{json.dumps(value, ensure_ascii=False)}"
    if len(line) < WIDTH or not isinstance(value, dict | list) or not value:
        return line
    if isinstance(value, dict):
        opening, closing = "{}"
        items = [
            render(item, indent + 1, f"{json.dumps(key, ensure_ascii=False)}: ")
            for key, item in value.items()
        ]
    else:
        opening, closing = "[]"
        items = [render(item, indent + 1) for item in value]
    return "\n".join((f"{' ' * indent}{start}{opening}", ",\n".join(items), f"{' ' * indent}{closing}"))


def with_general(mission: IniFile, general: IniFile) -> IniFile:
    """The mission with the game's own AI triggers, teams, scripts and task forces, which it holds like its
    own. A team, script or task force that the mission has too is the mission's alone, whichever
    file lists it."""
    listed = {name for file in (mission, general) for kind in AI_LISTS for name in file.type_list(kind)}
    own = [name for name in listed if mission.section(name) is not None]
    every = [section.name for section in mission.sections()]
    merged = general.without([*own, AI_SWITCHES]).changed_by(mission, every, AI_LISTS)
    return merged.changed_by(_switches(mission, general), [AI_SWITCHES], ()).without((), merged.source)


def _switches(mission: IniFile, general: IniFile) -> IniFile:
    """Which of the game's own AI triggers play: all but those that one of the files switches off, or none
    where the mission says so. One of the mission's own plays only if the mission switches it on."""
    basic = mission.section("Basic")
    flag = None if basic is None else basic.get("IgnoreGlobalAITriggers")
    is_without = flag is not None and ini_bool(flag.text)
    theirs, ours = (file.section(AI_TRIGGERS) for file in (general, mission))
    lines = [f"[{AI_SWITCHES}]\n"]
    for name in () if theirs is None else theirs.keys():
        if ours is None or name not in ours:
            switches = (file.section(AI_SWITCHES) for file in (mission, general))
            said = [value.text for each in switches if each and (value := each.get(name)) is not None]
            lines.append(f"{name}={'no' if is_without else next(iter(said), 'yes')}\n")
    return parse_ini("".join(lines), general.source)


def game_of(map_name: str) -> str:
    """What the names of the files that a map was made for end in: EXPANSION, or nothing in the first game."""
    return EXPANSION if map_name.lower().removesuffix(".map").endswith(EXPANSION) else ""


def dump(path: pathlib.Path, extract: pathlib.Path, types: TriggerTypes) -> dict[str, Json]:
    """Read the mission map at `path`, with the rules, art and AI files in `extract` that it was made for."""
    name = path.stem.lower()
    game = game_of(name)
    mission = read_ini(path)
    rules, art, general = (read_ini(extract / f"{file}{game}.ini") for file in ("rules", "art", "ai"))
    names = NumberedNames(rules, art, mission)
    return MissionReader(name, with_general(mission, general), names, types).graph()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("maps", nargs="+", type=pathlib.Path, metavar="MAP", help="a mission map")
    parser.add_argument(
        "--extract", type=pathlib.Path, default=EXTRACT, help="where the game's rules, art and AI files are"
    )
    parser.add_argument("--output", type=pathlib.Path, default=OUTPUT, help="where to write each mission")
    parser.add_argument("--dry-run", action="store_true", help="read every map, but write nothing")
    return parser


def _targets(maps: Sequence[pathlib.Path], output: pathlib.Path) -> dict[pathlib.Path, pathlib.Path]:
    """Each file to write, with the map it is for; OutputPathError where git could track one or two maps have
    the same."""
    targets: dict[pathlib.Path, pathlib.Path] = {}
    for path in maps:
        target = output / path.stem.lower() / "triggers.json"
        check_output_path(target, REPO_ROOT)
        if target in targets:
            raise OutputPathError(f"{path}: {target} is already {targets[target]}'s")
        targets[target] = path
    return targets


def main(argv: Sequence[str] | None = None) -> int:
    """Dump every map named on the command line; the exit code. Nothing is written unless every map reads."""
    args = _build_parser().parse_args(argv)
    try:
        targets = _targets(args.maps, args.output)
    except OutputPathError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    types = load_types(TYPES.read_text(encoding="utf-8"))
    graphs: dict[pathlib.Path, dict[str, Json]] = {}
    for target, path in targets.items():
        try:
            graphs[target] = dump(path, args.extract, types)
        except (IniError, OSError, TriggerError) as error:
            print(f"error: {error}", file=sys.stderr)
    if len(graphs) < len(targets):
        return 1

    for target, graph in graphs.items():
        if not args.dry_run:
            try:
                write_atomically(target, render(graph) + "\n")
            except OSError as error:
                print(f"error: {target}: {error}", file=sys.stderr)
                return 1
        print(f"{'would write' if args.dry_run else 'wrote'} {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
