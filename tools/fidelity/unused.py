"""Which keys of the game's sections the import took no account of (docs/design/fidelity-harness.md,
"Unused keys").

The import records every key it uses (`ImportSummary.use`). This module sets the sections the diff answers
for against that record: the listed types', their support powers', our weapons' and those weapons' warheads'.
A key the import left unused is `unapplied` when a row of the mapping reads it in that kind of section, and
`unmapped` when none does. An `unapplied` one mostly has no place to go to in our rules, or stands in the
section of a type that the row isn't for. A row for some actors alone doesn't read its key in the sections of
the other types, where it stays `unmapped`. A warhead that shares its section with a country or a type has
that one's keys counted with its own.
"""

from __future__ import annotations

import string
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from findings import Finding, Verdict
from ini import IniFile, IniSection
from miniyaml import Node
from rules_from_ini import WARHEAD_KEY, Mapping, Row, by_folded_name, listed_types, listed_weapons

# What an `unmapped` finding calls the sections of each kind, which it counts rather than names.
ACTOR_SECTIONS = "(actor sections)"
POWER_SECTIONS = "(power sections)"
WEAPON_SECTIONS = "(weapon sections)"
WARHEAD_SECTIONS = "(warhead sections)"

_POWER_KEYS = ("SuperWeapon", "SuperWeapon2")


class _Targets:
    """The places in our rules that the mapping sends each key of one kind of section to, each with the
    `[[actor]]` row that sends it there, or none where a row of another kind does."""

    def __init__(self) -> None:
        self._places: dict[str, list[tuple[str, Row | None]]] = {}
        self._numbered: dict[str, str] = {}

    def add(self, key: str, *places: str, row: Row | None = None) -> None:
        """Note that the mapping sends `key` to `places`, each once, by `row` if an `[[actor]]` row does."""
        known = self._places.setdefault(key.casefold(), [])
        known += [(place, row) for place in places if (place, row) not in known]

    def add_numbered(self, prefix: str, place: str) -> None:
        """Note that the mapping sends each key made of `prefix` and a number to `place`."""
        self._numbered[prefix.casefold()] = place

    def of(self, key: str, subject: str) -> str:
        """The places of `key` in the section of `subject`, joined by " or ", or nothing when no row reads it
        there. A row for some actors reads its key in their sections alone, but one for some lists in those of
        every list, as `unapplied` takes in a row that isn't for a section's list."""
        folded = key.casefold()
        places = self._places.get(folded, [])
        found = [place for place, row in places if row is None or row.is_for_actor(subject)]
        if found:
            return " or ".join(dict.fromkeys(found))
        prefix = folded.rstrip(string.digits)
        return "" if prefix == folded else self._numbered.get(prefix, "")


@dataclass(frozen=True)
class _Kind:
    """One kind of section: its name, where the mapping sends its keys, and each section with the name of the
    actor or weapon of ours it is about, the first of them where several share it."""

    name: str
    targets: _Targets
    sections: dict[str, tuple[str, IniSection]]


def unused_keys(
    rules: IniFile,
    mapping: Mapping,
    *,
    actors: dict[str, Node],
    weapons: dict[str, Node],
    unit_weapons: dict[str, tuple[str, ...]],
    used: set[tuple[str, str]],
) -> list[Finding]:
    """A finding for each key that the import left unused, by `used`, its record of sections and keys.

    - `unapplied` for each section with a key that a row reads: subject our actor or weapon, path the rows'
      fields joined by " or "; the INI value and `[section] key` are private.
    - `unmapped` for each key that no row reads, once for all sections of the same kind: subject the kind,
      `count` the number of sections with the key. Keys compare casefolded and are reported as first spelled.

    The `unapplied` come first, in the sections' order, then the `unmapped`, sorted by key within each kind.
    """
    unapplied: list[Finding] = []
    unmapped: list[Finding] = []
    for kind in _kinds(rules, mapping, actors, weapons, unit_weapons):
        counts: dict[str, tuple[str, int]] = {}
        for subject, section in kind.sections.values():
            for key in _unused(section, used):
                path = kind.targets.of(key, subject)
                if path:
                    unapplied.append(_unapplied(subject, path, section, key))
                    continue
                spelling, count = counts.get(key.casefold(), (key, 0))
                counts[key.casefold()] = (spelling, count + 1)
        unmapped += [
            Finding(Verdict.UNMAPPED, subject=kind.name, key=spelling, count=count)
            for _, (spelling, count) in sorted(counts.items())
        ]
    return unapplied + unmapped


def undiscounted(mapping: Mapping, actors: Iterable[str]) -> list[Finding]:
    """An `unapplied` finding for each of `actors` that the game's factory plants discount but whose rules
    lack the trait that takes the discount (`ImportSummary.undiscounted`)."""
    path = " or ".join(dict.fromkeys(f"{row.trait}.{row.field}" for row in mapping.bonus_rows))
    return [
        Finding(Verdict.UNAPPLIED, subject=actor, path=path, source="the factory plants' discount")
        for actor in actors
    ]


def weapon_sections(
    rules: IniFile, weapons: dict[str, Node], unit_weapons: dict[str, tuple[str, ...]]
) -> Iterator[tuple[str, IniSection]]:
    """Each weapon section of the rules that the import reads (`listed_weapons`) with each weapon of ours that
    it fills: the one of its name, then those of names of their own (`ImportSummary.unit_weapons`)."""
    folded = by_folded_name(weapons, "weapon")
    for section, rival in listed_weapons(rules):
        if rival is not None:
            continue
        low = section.name.casefold()
        if low in folded:
            yield folded[low], section
        for weapon_key in unit_weapons.get(low, ()):
            yield weapon_key, section


def listed_sections(
    rules: IniFile, lists: Iterable[str], actors: dict[str, Node]
) -> Iterator[tuple[str, str, IniSection]]:
    """Each type of `lists` with both a section and an actor of ours: its list, the actor and the section."""
    folded = by_folded_name(actors, "actor")
    for list_name, type_id in listed_types(rules, lists):
        actor_key = folded.get(type_id.casefold())
        section = rules.section(type_id)
        if actor_key is not None and section is not None:
            yield list_name, actor_key, section


def _unused(section: IniSection, used: set[tuple[str, str]]) -> list[str]:
    """The section's keys that the import didn't use, as first spelled, each once whatever its case."""
    unused: dict[str, str] = {}
    spellings = section.keys()
    for key in spellings:
        if (section.name.casefold(), key.casefold()) not in used:
            unused.setdefault(key.casefold(), key)
    return list(unused.values())


def _unapplied(subject: str, path: str, section: IniSection, key: str) -> Finding:
    return Finding(
        Verdict.UNAPPLIED,
        subject=subject,
        path=path,
        key=key,
        original=section.require(key).text,
        source=f"[{section.name}] {key}",
    )


def _kinds(
    rules: IniFile,
    mapping: Mapping,
    actors: dict[str, Node],
    weapons: dict[str, Node],
    unit_weapons: dict[str, tuple[str, ...]],
) -> list[_Kind]:
    """The four kinds of section the diff answers for, with the sections of the types and weapons of ours."""
    types: dict[str, tuple[str, IniSection]] = {}
    powers: dict[str, tuple[str, IniSection]] = {}
    for _, actor_key, section in listed_sections(rules, mapping.actor_lists, actors):
        types.setdefault(section.name, (actor_key, section))
        for key in _POWER_KEYS:
            _add_named(powers, rules, section, key, actor_key)

    ours: dict[str, tuple[str, IniSection]] = {}
    warheads: dict[str, tuple[str, IniSection]] = {}
    for weapon_key, section in weapon_sections(rules, weapons, unit_weapons):
        ours.setdefault(section.name, (weapon_key, section))
        _add_named(warheads, rules, section, WARHEAD_KEY, weapon_key)

    return [
        _Kind(ACTOR_SECTIONS, _actor_targets(mapping), types),
        _Kind(POWER_SECTIONS, _power_targets(mapping), powers),
        _Kind(WEAPON_SECTIONS, _weapon_targets(mapping), ours),
        _Kind(WARHEAD_SECTIONS, _warhead_targets(mapping), warheads),
    ]


def _add_named(
    sections: dict[str, tuple[str, IniSection]], rules: IniFile, holder: IniSection, key: str, subject: str
) -> None:
    """Add to `sections` the one that `holder` names with `key`, if it names one that exists."""
    name = holder.get(key)
    section = None if name is None else rules.section(name.text)
    if section is not None:
        sections.setdefault(section.name, (subject, section))


def _actor_targets(mapping: Mapping) -> _Targets:
    targets = _Targets()
    for row in mapping.actor_rows:
        targets.add(row.ini, f"{row.trait}.{row.field}", row=row)
    for spawner in mapping.spawner_rows:
        for key in (spawner.type_key, spawner.count_key):
            targets.add(key, f"{spawner.trait}.{spawner.field}")
    for removal in mapping.removal_rows:
        targets.add(removal.ini, removal.traits[0])
    for flag in mapping.flag_inherit_rows:
        targets.add(flag.ini, flag.template)
    for bonus in mapping.bonus_rows:
        targets.add(bonus.ini, f"{bonus.trait}.{bonus.field}")
    for occupant in mapping.occupant_power_rows:
        targets.add(occupant.count, "Cargo.MaxWeight")
        targets.add(occupant.amount, f"{occupant.trait}.Amount")
    for power in mapping.power_rows:
        for key in _POWER_KEYS:
            targets.add(key, *power.traits)
    # The keys that name a gattling's weapons are left out, since other units name theirs with the same ones.
    for gattling in mapping.gattlings:
        targets.add(gattling.flag, gattling.trait)
        targets.add(gattling.stages, f"{gattling.trait}.Stages")
        targets.add(gattling.rate_up, f"{gattling.trait}.RateUp")
        targets.add(gattling.rate_down, f"{gattling.trait}.RateDown")
        targets.add_numbered(gattling.stage_end, f"{gattling.trait}.Stages")
        targets.add_numbered(gattling.elite_stage_end, f"{gattling.trait}.EliteStages")
    return targets


def _power_targets(mapping: Mapping) -> _Targets:
    targets = _Targets()
    for row in mapping.power_rows:
        targets.add(row.ini, *(f"{trait}.{row.field}" for trait in row.traits))
    return targets


def _weapon_targets(mapping: Mapping) -> _Targets:
    targets = _Targets()
    for row in mapping.weapon_rows:
        targets.add(row.ini, row.field)
    for row in mapping.damage_warhead_rows:
        targets.add(row.ini, *(f"{warhead}.{row.field}" for warhead in mapping.damage_warheads))
    for field_row in mapping.warhead_field_rows:
        targets.add(field_row.ini, f"{field_row.warhead}.{field_row.field}")
    for controller in mapping.controller_rows:
        targets.add("InfiniteMindControl", f"{controller.trait}.Capacity")
    targets.add(WARHEAD_KEY, *(f"{warhead}.Versus" for warhead in mapping.damage_warheads))
    return targets


def _warhead_targets(mapping: Mapping) -> _Targets:
    targets = _Targets()
    targets.add("Verses", *(f"{warhead}.Versus" for warhead in mapping.damage_warheads))
    return targets
