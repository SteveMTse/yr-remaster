"""Who may build each type: the countries by the game's rules, against those by ours.

The game says it in the type's own section, and ours by the type's prerequisites. No row of the import's
mapping reads either, so without this nothing would find a type that a wrong country builds
(docs/design/fidelity-harness.md, "Who builds a type").
"""

from __future__ import annotations

import sys
from collections.abc import Iterable, Mapping

from effective import EffectiveRules, FieldValue, Members
from findings import Finding, Verdict
from ini import IniFile, split_names
from miniyaml import Node
from mission_map import FACTIONS
from mission_rules import DISABLED, Builder
from unused import listed_sections

_PROVIDER = "ProvidesPrerequisite"


def builder_findings(
    rules: IniFile, lists: Iterable[str], actors: dict[str, Node], effective: EffectiveRules
) -> list[Finding]:
    """A finding for each type of `lists` with a section and an actor of ours: whether the same countries
    build it."""
    level = _highest_level(rules)
    by_country = _by_country(effective.actors.get("player", {}))
    findings = []
    for _, actor_key, section in listed_sections(rules, lists, actors):
        traits = effective.actors.get(actor_key.lower())
        if traits is None:
            continue
        original = frozenset(
            faction for country, faction in FACTIONS.items() if Builder(country, level).may_build(section)
        )
        ours = _our_builders(traits.get("Buildable"), by_country)
        findings.append(
            Finding(
                Verdict.MATCH if ours == original else Verdict.OVERRIDDEN,
                subject=actor_key,
                path="Buildable.Prerequisites",
                ours=_named(ours),
                original=_named(original),
                source=f"[{section.name}] TechLevel, RequiredHouses, ForbiddenHouses",
            )
        )
    return findings


def _highest_level(rules: IniFile) -> int:
    """The highest level that a skirmish has; where the rules name none, no type's is too high."""
    section = rules.section("MultiplayerDialogSettings")
    level = None if section is None else section.get("TechLevel")
    return sys.maxsize if level is None else int(level.text)


def _by_country(player: Mapping[str, Mapping[str, FieldValue]]) -> dict[str, set[str]]:
    """The prerequisites that a player has by the country they play, each with the countries that give it."""
    by_country: dict[str, set[str]] = {}
    for trait, fields in player.items():
        factions = fields.get("Factions")
        if trait.partition("@")[0] == _PROVIDER and isinstance(factions, Members) and factions.items:
            by_country.setdefault(str(fields["Prerequisite"]), set()).update(factions.items)
    return by_country


def _our_builders(
    buildable: Mapping[str, FieldValue] | None, by_country: Mapping[str, set[str]]
) -> frozenset[str]:
    """The countries that can have all that the type needs, as far as that goes by the country.

    Whatever else it needs, a building or a level, a player of any country can have.
    """
    if buildable is None:
        return frozenset()
    needed = [name.removeprefix("~") for name in split_names(str(buildable.get("Prerequisites", "")))]
    if DISABLED.removeprefix("~") in needed:
        return frozenset()
    builders = set(FACTIONS.values())
    for name in needed:
        if name.startswith("!"):
            builders -= by_country.get(name.removeprefix("!"), set())
        else:
            builders &= by_country.get(name, builders)
    return frozenset(builders)


def _named(countries: frozenset[str]) -> str:
    return ", ".join(sorted(countries)) or "nobody"
