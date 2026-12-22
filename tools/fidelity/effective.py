"""The rules as the engine loads them, read from `utility.sh yr --effective-rules-json`.

The JSON holds values from the game's files: keep it, and anything printed from it, out of git.
"""

from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass
from typing import TypeAlias

from extract_game_files import Runner, UtilityError, utility_stdout

# A field's value: the engine's text for it, or for a dictionary, its entries; for a set, its members; or for
# an object the engine loads from a nested node (a hit shape, a projectile), its type and fields.
FieldValue: TypeAlias = "str | dict[str, str] | Members | LoadedObject"


@dataclass(frozen=True)
class Members:
    """A set's members (a bit set, a hash set), each as the engine's text; their order means nothing."""

    items: frozenset[str]


@dataclass(frozen=True)
class LoadedObject:
    """An object the engine loaded from a node of its own: a warhead, a hit shape or a projectile.

    `type` is the node's value as YAML gives it (`SpreadDamage`, `Rectangle`, `Bullet`).
    """

    type: str
    fields: dict[str, FieldValue]


@dataclass(frozen=True)
class EffectiveWeapon:
    """A weapon's own fields, and its warheads by their YAML keys."""

    fields: dict[str, FieldValue]
    warheads: dict[str, LoadedObject]


@dataclass(frozen=True)
class EffectiveRules:
    """Every actor's traits by key, each trait's fields by name; and every weapon. Names are lowercased."""

    actors: dict[str, dict[str, dict[str, FieldValue]]]
    weapons: dict[str, EffectiveWeapon]


class EffectiveRulesError(ValueError):
    """The engine's output can't be read, or the engine failed."""


def _field(value: object, where: str) -> FieldValue:
    """One field's value: text, a dictionary of text, a set's members, or an object the engine loads from a
    nested node."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        if not all(isinstance(member, str) for member in value):
            raise EffectiveRulesError(f"{where}: unexpected value")
        return Members(frozenset(value))
    if isinstance(value, dict):
        if "$type" in value:
            kind = value["$type"]
            fields = value.get("$fields", {})
            if not isinstance(kind, str) or not isinstance(fields, dict):
                raise EffectiveRulesError(f"{where}: unexpected value")
            parsed: dict[str, FieldValue] = {}
            for key, entry in fields.items():
                parsed[key] = _field(entry, f"{where}/{key}")
            return LoadedObject(type=kind, fields=parsed)
        entries: dict[str, str] = {}
        for key, entry in value.items():
            if not isinstance(entry, str):
                raise EffectiveRulesError(f"{where}: unexpected value")
            entries[key] = entry
        return entries
    raise EffectiveRulesError(f"{where}: unexpected value")


def _actors(raw: dict[str, object]) -> dict[str, dict[str, dict[str, FieldValue]]]:
    """Each actor's traits by key, each trait's fields by name."""
    actors: dict[str, dict[str, dict[str, FieldValue]]] = {}
    for name, traits in raw.items():
        if not isinstance(name, str) or not isinstance(traits, dict):
            raise EffectiveRulesError(f"actors/{name}: expected an object")
        parsed_traits: dict[str, dict[str, FieldValue]] = {}
        for trait, fields in traits.items():
            if not isinstance(trait, str) or not isinstance(fields, dict):
                raise EffectiveRulesError(f"actors/{name}/{trait}: expected an object")
            parsed_traits[trait] = {
                key: _field(value, f"actors/{name}/{trait}/{key}") for key, value in fields.items()
            }
        actors[name.lower()] = parsed_traits
    return actors


def _weapons(raw: dict[str, object]) -> dict[str, EffectiveWeapon]:
    """Every weapon's own fields, and its warheads by their YAML keys."""
    weapons: dict[str, EffectiveWeapon] = {}
    for name, data in raw.items():
        if not isinstance(name, str) or not isinstance(data, dict):
            raise EffectiveRulesError(f"weapons/{name}: expected fields and warheads")
        raw_fields = data.get("fields")
        raw_warheads = data.get("warheads")
        if not isinstance(raw_fields, dict) or not isinstance(raw_warheads, dict):
            raise EffectiveRulesError(f"weapons/{name}: expected fields and warheads")
        weapon_fields: dict[str, FieldValue] = {}
        for key, value in raw_fields.items():
            weapon_fields[key] = _field(value, f"weapons/{name}/{key}")
        warheads: dict[str, LoadedObject] = {}
        for key, value in raw_warheads.items():
            warhead = _field(value, f"weapons/{name}/{key}")
            if not isinstance(warhead, LoadedObject):
                raise EffectiveRulesError(f"weapons/{name}/{key}: expected a warhead")
            warheads[key] = warhead
        weapons[name.lower()] = EffectiveWeapon(fields=weapon_fields, warheads=warheads)
    return weapons


def effective_from_json(text: str) -> EffectiveRules:
    """Parse the command's JSON."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as error:
        raise EffectiveRulesError(f"not JSON: {error}") from error

    if not isinstance(parsed, dict):
        raise EffectiveRulesError("expected an object with actors and weapons")

    actors_raw = parsed.get("actors")
    weapons_raw = parsed.get("weapons")
    if not isinstance(actors_raw, dict) or not isinstance(weapons_raw, dict):
        raise EffectiveRulesError("expected an object with actors and weapons")

    return EffectiveRules(actors=_actors(actors_raw), weapons=_weapons(weapons_raw))


def load_effective(
    repo_root: pathlib.Path, *, mod: str, dotnet: str, run: Runner | None = None
) -> EffectiveRules:
    """Run the engine's utility command and parse what it prints."""
    try:
        stdout = utility_stdout(repo_root, mod, ["--effective-rules-json"], dotnet=dotnet, run=run)
    except UtilityError as error:
        raise EffectiveRulesError(str(error)) from error
    return effective_from_json(stdout)
