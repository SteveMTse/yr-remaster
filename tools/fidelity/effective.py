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


def _object(value: object, where: str) -> dict[str, object]:
    """`value` as a JSON object."""
    if not isinstance(value, dict):
        raise EffectiveRulesError(f"{where}: expected an object")
    return value


def _field(value: object, where: str) -> FieldValue:
    """One field's value: text, a dictionary of text, a set's members, or an object the engine loads from a
    nested node."""
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(member, str) for member in value):
        return Members(frozenset(value))
    if isinstance(value, dict):
        if "$type" in value:
            return _loaded(value, where)
        if all(isinstance(entry, str) for entry in value.values()):
            return value
    raise EffectiveRulesError(f"{where}: unexpected value")


def _loaded(value: dict[str, object], where: str) -> LoadedObject:
    """An object the engine loads from a nested node, by the type the node gives."""
    kind = value["$type"]
    if not isinstance(kind, str):
        raise EffectiveRulesError(f"{where}: unexpected value")
    return LoadedObject(type=kind, fields=_fields(value.get("$fields", {}), where))


def _fields(value: object, where: str) -> dict[str, FieldValue]:
    """The fields of one trait, weapon or loaded object, by name."""
    return {key: _field(entry, f"{where}/{key}") for key, entry in _object(value, where).items()}


def _weapon(value: object, where: str) -> EffectiveWeapon:
    """One weapon's own fields, and its warheads by their YAML keys."""
    weapon = _object(value, where)
    warheads: dict[str, LoadedObject] = {}
    for key, entry in _object(weapon.get("warheads"), f"{where}/warheads").items():
        warhead = _field(entry, f"{where}/{key}")
        if not isinstance(warhead, LoadedObject):
            raise EffectiveRulesError(f"{where}/{key}: expected a warhead")
        warheads[key] = warhead
    return EffectiveWeapon(fields=_fields(weapon.get("fields"), f"{where}/fields"), warheads=warheads)


def effective_from_json(text: str) -> EffectiveRules:
    """Parse the command's JSON."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as error:
        raise EffectiveRulesError(f"not JSON: {error}") from error

    rules = _object(parsed, "the rules")
    actors = {
        name.lower(): {
            trait: _fields(fields, f"actors/{name}/{trait}")
            for trait, fields in _object(traits, f"actors/{name}").items()
        }
        for name, traits in _object(rules.get("actors"), "actors").items()
    }
    weapons = {
        name.lower(): _weapon(weapon, f"weapons/{name}")
        for name, weapon in _object(rules.get("weapons"), "weapons").items()
    }
    return EffectiveRules(actors=actors, weapons=weapons)


def load_effective(
    repo_root: pathlib.Path, *, mod: str, dotnet: str, run: Runner | None = None
) -> EffectiveRules:
    """Run the engine's utility command and parse what it prints."""
    try:
        stdout = utility_stdout(repo_root, mod, ["--effective-rules-json"], dotnet=dotnet, run=run)
    except UtilityError as error:
        raise EffectiveRulesError(str(error)) from error
    return effective_from_json(stdout)
