#!/usr/bin/env python3
"""What a mission's map changes of the game's rules, as rules for that map alone.

A map of the original's may hold sections of the rules: a unit's price, a weapon's damage, a building of its
own that is another one's twin. The game reads them over its own. So this tool imports the rules twice, as the
game has them and as the map changes them, and writes only where the two differ. Ours are made of the
expansion's rules, so a map of the first game's brings what that game's rules say otherwise as well. What the
map's player may build is worked out here too, since the original asks for the house's technology level and
its country, and ours for prerequisites. docs/design/mission-maps.md tells how.
"""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Iterable, Mapping, Set
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import Any, TypeAlias

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from conversions import ini_bool
from ini import IniFile, IniSection, parse_ini, split_names
from miniyaml import Node, Tree
from mission_numbers import KEYS as NUMBER_KEYS
from mission_numbers import SECTIONS as NUMBER_SECTIONS
from rules_from_ini import Mapping as IniMapping
from rules_from_ini import OwnKeys, import_rules
from triggers_dump import LISTS

Thing: TypeAlias = Mapping[str, Any]

NUMBERED = frozenset(LISTS.values())  # the sections that only list types, by number
DISABLED = "~disabled"  # nobody builds it
WITHHELD = "~disabled.player"  # the player doesn't; the computer's houses may, which ask for DISABLED alone
LEVEL_CHANGED = "~mission."  # and the type: the prerequisite that MissionTechLevels provides
NEVER_BUILT = -1
DRAWING = ("RenderSprites", "RenderVoxels")  # the traits that draw an actor by the name of an image

# The keys that say who builds a type, and those of a country that the missions' tools read.
BUILDER_KEYS = ("Prerequisite", "TechLevel", "RequiredHouses", "ForbiddenHouses")
COUNTRY_KEYS = ("MultiplayPassive", "ParentCountry", "Side")
COLORS = "Colors"  # a section that they read whole, for the players

# The start of the prerequisites that the builder's own side or country gives, as `player.soviets`: what the
# original says with RequiredHouses and ForbiddenHouses.
BUILDERS_OWN = "player."

# The names that the original has for a kind of building, of which a type then needs any one, and the
# prerequisites that ours of that kind give. None gives `factory`, so a map that asks for it is refused.
KINDS = {
    "barracks": "barracks",
    "factory": "factory",
    "power": "power",
    "proc": "refinery",
    "radar": "radar",
    "tech": "tech",
}

# What the key `Factory` of a building says that makes the types of a list.
MADE_AS = {
    "AircraftTypes": "AircraftType",
    "BuildingTypes": "BuildingType",
    "InfantryTypes": "InfantryType",
    "VehicleTypes": "UnitType",
}


class MissionRulesError(ValueError):
    """A change of the rules that ours can't have."""


@dataclass(frozen=True)
class RuleBook:
    """What the import of the rules reads: the game's files, the table of what to import, and our rules."""

    rules: IniFile
    mapping: IniMapping
    actors: dict[str, Node]
    weapons: dict[str, Node]
    own: OwnKeys
    string_keys: frozenset[str]
    first: IniFile | None = None  # the first game's rules, if it is that game's maps that change them

    @cached_property
    def game(self) -> IniFile:
        """The rules of the game that the maps were made for."""
        return self.rules if self.first is None else of_first_game(self.rules, self.first)

    def changed_by(self, mission: IniFile, dump: Thing) -> IniFile:
        """The game's rules with those of a map in place of its own."""
        return self.game.changed_by(mission, dump["own-rules"], NUMBERED)


def of_first_game(rules: IniFile, first: IniFile) -> IniFile:
    """The rules that a map of the first game's changes: what `first` says, over those of the expansion, which
    know more kinds of things and say more of each. Nobody builds what the expansion brought."""
    both = rules.changed_by(first, [section.name for section in first.sections()], NUMBERED)
    brought = []
    for section in MADE_AS:
        known = {name.casefold() for name in first.type_list(section)}
        brought += [name for name in rules.type_list(section) if name.casefold() not in known]
    withheld = "".join(f"[{name}]\nTechLevel={NEVER_BUILT}\n" for name in brought)
    return both.changed_by(parse_ini(withheld, first.source), brought, NUMBERED)


@dataclass(frozen=True)
class OwnRules:
    """The rules and weapons of one map, and a line for each change that ours can't have."""

    actors: Tree
    weapons: Tree
    left_out: list[str] = field(default_factory=list)


def own_rules(book: RuleBook, mission: IniFile, dump: Thing) -> OwnRules:
    """What `mission` changes, by the sections that its `dump` lists as rules."""
    changed = book.changed_by(mission, dump)
    twins, lacking = _twins(book, changed)
    left_out = [f"type {name}: ours have no actor of its image" for name in lacking]
    actors = {**book.actors, **{twin: book.actors[model] for twin, model in twins.items()}}
    own = {**book.own, **{twin: book.own.get(model, ()) for twin, model in twins.items()}}

    plain_actors, plain_weapons, plain = import_rules(
        book.rules, book.mapping, book.actors, book.weapons, book.string_keys, own=book.own
    )
    map_actors, map_weapons, summary = import_rules(
        changed, book.mapping, actors, book.weapons, book.string_keys, own=own
    )
    left_out += [f"rules: {line}" for line in summary.kept if line not in plain.kept]
    skipped = {name.casefold() for name in (COLORS, *LISTS.values(), *lacking)}
    own_sections = [mission.section(name) for name in dump["own-rules"] if name.casefold() not in skipped]
    read = _read_elsewhere(changed, twins, actors)
    left_out += _unread([section for section in own_sections if section], book.game, summary.used, read)
    for twin, model in twins.items():
        # The twin inherits its model as the map changes that.
        if model in map_actors:
            plain_actors[twin] = map_actors[model]

    tree = difference(plain_actors, map_actors, actors)
    left_out += _take_templates_back(tree, plain_actors, map_actors, actors, own)
    for twin, model in twins.items():
        nodes = tree.get(twin, Node(None, {})).nodes
        tree[twin] = Node(None, {"Inherits": Node(model, {}), **_images(model, book.actors[model]), **nodes})
    left_out += _add_prerequisites(tree, replace(book, actors=actors), changed, twins, dump)
    return OwnRules(tree, difference(plain_weapons, map_weapons, book.weapons), left_out)


def _twins(book: RuleBook, changed: IniFile) -> tuple[dict[str, str], list[str]]:
    """The map's own types that ours don't have, each with the actor whose image it has, and those without
    one."""
    twins: dict[str, str] = {}
    lacking: list[str] = []
    for section in MADE_AS:
        known = {name.casefold() for name in book.game.type_list(section)}
        for name in changed.type_list(section):
            if name.casefold() in known or name.lower() in book.actors:
                continue
            rules = changed.section(name)
            image = None if rules is None else rules.get("Image")
            model = None if image is None else image.text.lower()
            if model is None or model not in book.actors:
                lacking.append(name)
            else:
                twins[name.lower()] = model
    return twins, lacking


def _images(model: str, actor: Node) -> dict[str, Node]:
    """What has a twin look like its model, which it inherits: a trait that draws goes by the name of its own
    actor where it names no image."""
    return {
        trait: Node(None, {"Image": Node(model, {})})
        for trait, node in actor.nodes.items()
        if trait.partition("@")[0] in DRAWING and "Image" not in node.nodes
    }


def _read_elsewhere(
    changed: IniFile, twins: Iterable[str], actors: Mapping[str, Node]
) -> set[tuple[str, str]]:
    """Each section and key, in lower case, that another part of the missions' tools reads than the import."""
    keys = {
        **dict.fromkeys(NUMBER_SECTIONS, NUMBER_KEYS),
        **dict.fromkeys(changed.type_list(LISTS["house"]), COUNTRY_KEYS),
        **{name: BUILDER_KEYS for name, actor in actors.items() if _prerequisites(actor) is not None},
    }
    read = {(name.casefold(), key.casefold()) for name, listed in keys.items() for key in listed}
    return read | {(twin, "image") for twin in twins}


def _unread(
    sections: Iterable[IniSection],
    plain: IniFile,
    used: Set[tuple[str, str]],
    elsewhere: Set[tuple[str, str]],
) -> list[str]:
    """A line for each section of the map's rules with what it changes and nothing of ours reads."""
    lines = []
    for section in sections:
        before = plain.section(section.name)
        known = {key for read_in, key in used | elsewhere if read_in == section.name.casefold()}
        unread = [
            key
            for key in map(str, section.keys())
            if key.casefold() not in known and _text(before, key) != _text(section, key)
        ]
        if unread:
            lines.append(f"rules: [{section.name}]: nothing of ours reads {', '.join(unread)}")
    return lines


def _text(section: IniSection | None, key: str) -> str | None:
    value = None if section is None else section.get(key)
    return None if value is None else value.text


# The difference of two imports ----------------------------------------------------


def difference(plain: Tree, changed: Tree, hand: Mapping[str, Node]) -> Tree:
    """What has to be written over `plain` to come to `changed`. Both lie over the nodes of `hand`, so what
    only `plain` has goes back to what those say, and a node that `plain` removes comes back with whatever
    those say of it besides what `changed` does."""
    result: Tree = {}
    for key in dict.fromkeys((*plain, *changed)):
        before = plain.get(key)
        after = changed.get(key)
        if after is None and f"-{key}" in changed:
            continue  # it goes altogether
        if after is None:
            result.update(_undone(key, plain[key], hand))
        elif before is None:
            ours = result.get(key)
            result[key] = after if ours is None else Node(after.value, {**ours.nodes, **after.nodes})
        elif before != after:
            below = hand[key].nodes if key in hand else {}
            nodes = difference(before.nodes, after.nodes, below)
            if after.value != before.value or nodes:
                result[key] = Node(after.value, nodes)
    return result


def _undone(key: str, plain: Node, hand: Mapping[str, Node]) -> Tree:
    """What takes back `plain`, a node that the plain import wrote: our own node without what only the import
    has under it, or its removal if we have none."""
    name = key.removeprefix("-")
    if name in hand:
        ours = hand[name]
        extra = difference(plain.nodes, {}, ours.nodes)
        return {name: Node(ours.value, {**ours.nodes, **extra})}
    return {} if key.startswith("-") else {f"-{name}": Node(None, {})}


def _take_templates_back(
    tree: Tree, plain: Tree, changed: Tree, hand: Mapping[str, Node], own: OwnKeys
) -> list[str]:
    """Have each actor of `tree` that no longer takes a template lose the traits that it brought, and
    return a line for each trait that it keeps.

    The engine removes what an actor inherits, but not that it inherits it. A trait that our own rules give
    the actor as well stays, with whatever the template sets of it (the index has a template's keys alone),
    unless `changed` takes it away, from the actor or from one that it inherits."""
    kept = []
    for name, actor in tree.items():
        for key in [key for key in actor.nodes if key.startswith("-Inherits")]:
            template = plain[name].nodes[key.removeprefix("-")].value
            del actor.nodes[key]
            parents = [changed[parent].nodes for parent in _inherited(name, own) if parent in changed]
            for trait in sorted(_traits(template, own)):
                removal = f"-{trait}"
                if removal in actor.nodes:
                    continue
                if trait in hand[name].nodes and not any(removal in nodes for nodes in parents):
                    kept.append(f"type {name}: its {trait} stays as {template} has it")
                else:
                    actor.nodes[removal] = Node(None, {})
    return kept


def _traits(template: str | None, own: OwnKeys) -> set[str]:
    """The traits that a template of our rules has, by itself or by those that it inherits."""
    traits: set[str] = set()
    for key, parent in own.get(template or "", ()):
        if parent is not None:
            traits |= _traits(parent, own)
        elif key.startswith("-"):
            traits.discard(key.removeprefix("-"))
        else:
            traits.add(key)
    return traits


# What the map's player may build --------------------------------------------------


@dataclass(frozen=True)
class Builder:
    """The house that the map's player has, as the rules on who builds what see it."""

    country: str
    level: int

    def may_build(self, section: IniSection) -> bool:
        """Whether the original lets this house build the type of `section`, once it has what that needs."""
        level = _number(section, "TechLevel")
        return level != NEVER_BUILT and level <= self.level and self.is_let(section)

    def is_let(self, section: IniSection) -> bool:
        """Whether the original lets this house's country build the type of `section`, whatever its level.

        It asks for the country by its own name, and not for the one that it stems from. So what is forbidden
        to the game's countries of a side isn't to one of the map's own. `Owner` is no part of this: it says
        whose factories make the type (D-219)."""
        required = section.names("RequiredHouses")
        return (not required or self._is_in(required)) and not self._is_in(section.names("ForbiddenHouses"))

    def _is_in(self, countries: Iterable[str]) -> bool:
        return self.country.casefold() in {name.casefold() for name in countries}


class Needs:
    """What a type of the original's needs before it, as prerequisites that something of ours provides.

    Every building of the original's counts by its own name, and ours only do where a rule says so: `unnamed`
    holds those that a type needs and that lack such a rule. `unknown` has a line for each that a type needs
    and that the original's rules don't have."""

    def __init__(self, rules: IniFile, actors: Mapping[str, Node]) -> None:
        self._rules = rules
        self._actors = actors
        self.unnamed: set[str] = set()
        self.unknown: set[str] = set()
        self._givers: dict[str | None, set[str]] = {}  # of each prerequisite of ours, whoever provides it
        for name, actor in actors.items():
            for trait, node in actor.nodes.items():
                if trait.partition("@")[0] == "ProvidesPrerequisite":
                    provided = node.nodes.get("Prerequisite", Node(name, {})).value
                    self._givers.setdefault(provided, set()).add(name)

    def is_met_by(self, prerequisite: str, names: Iterable[str]) -> bool:
        """Whether one of `names` stands for a prerequisite of ours: by its name, as a building that provides
        it, or as a kind of building of which ours name one."""
        wanted = prerequisite.removeprefix("~")
        return any(
            name == wanted or name in self._givers.get(wanted, ()) or wanted in self._givers.get(name, ())
            for name in names
        )

    def of(self, section: IniSection, made_as: str) -> list[str]:
        """What the type of `section` needs, which is `made_as` by the factories that make it. Of those, what
        it names hides it until it is there, as ours are hidden until there is their factory."""
        named = zip(section.names("Prerequisite"), _needed_by(section), strict=True)
        return [
            f"~{ours}" if self._is_factory(ours, made_as) else ours
            for name, ours in named
            if self._exists(section, name, ours)
        ]

    def _is_factory(self, ours: str, made_as: str) -> bool:
        """Whether a building that provides `ours` makes the types that are `made_as`."""
        factories = (_text(self._rules.section(name), "Factory") for name in self._givers.get(ours, {ours}))
        return any(made is not None and made.casefold() == made_as.casefold() for made in factories)

    def _exists(self, section: IniSection, name: str, ours: str) -> bool:
        """Whether there is what the type of `section` needs by this name, for which we say `ours`. It is an
        error if only the original has it."""
        if ours in self._givers:
            return True
        if ours in self._actors and "Building" in self._actors[ours].nodes:
            self.unnamed.add(ours)
            return True
        if name.casefold() in KINDS or self._rules.section(name) is not None:
            raise MissionRulesError(f"[{section.name}] needs {name}, and nothing of ours provides that")
        self.unknown.add(f"rules: [{section.name}] Prerequisite={name}: no such building")
        return False


def _needed_by(section: IniSection) -> list[str]:
    """What the type of `section` needs, by our names, whether anything of ours provides that or not."""
    return [KINDS.get(name.casefold(), name.casefold()) for name in section.names("Prerequisite")]


def _add_prerequisites(
    tree: Tree, book: RuleBook, changed: IniFile, twins: Mapping[str, str], dump: Thing
) -> list[str]:
    """Write into `tree` the prerequisites of every type that this map's player may build where ours don't
    let them, or the other way round, and the levels of the types whose level a trigger changes. A line for
    each building that a type needs and that doesn't exist."""
    house = dump["houses"][played_house(dump)]
    builder = Builder(house["country"], house["tech-level"] or 0)
    needs = Needs(changed, book.actors)
    levels = _levels(changed, dump)

    all_wanted: dict[str, list[str]] = {}
    written: set[str] = set()
    for section_name, made_as in MADE_AS.items():
        known = {name.casefold() for name in book.rules.type_list(section_name)}
        for name in changed.type_list(section_name):
            section = changed.section(name)
            actor = book.actors.get(name.lower())
            ours = None if actor is None or section is None else _prerequisites(actor)
            if ours is None or section is None:
                continue
            has_level = name.lower() in levels
            if builder.is_let(section) if has_level else builder.may_build(section):
                plain = book.rules.section(twins.get(name.lower(), name))
                wanted = _asked_of_its_builder(ours, plain, section, needs, made_as)
                if has_level:
                    wanted.insert(0, LEVEL_CHANGED + name.lower())
            elif has_level or _number(section, "TechLevel") != NEVER_BUILT:
                wanted = [WITHHELD]
            else:
                wanted = ours if DISABLED in ours else [DISABLED]
            all_wanted[name.lower()] = wanted
            if wanted != ours or name.casefold() not in known:
                written.add(name.lower())

    for name, wanted in all_wanted.items():
        # One that is made after another would have that one's prerequisites as the map changes them.
        if name in written or not written.isdisjoint(_inherited(name, book.own)):
            _set_prerequisites(tree, name, wanted)
    for name in sorted(needs.unnamed):
        node = tree.get(name, Node(None, {}))
        tree[name] = replace(node, nodes={**node.nodes, "ProvidesPrerequisite@mission": Node(None, {})})
    if levels:
        nodes = {kind: Node(str(level), {}) for kind, level in levels.items()}
        player = tree.get("Player", Node(None, {}))
        trait = Node(None, {"Levels": Node(None, nodes)})
        tree["Player"] = replace(player, nodes={**player.nodes, "MissionTechLevels": trait})
    return sorted(needs.unknown)


def _inherited(name: str, own: OwnKeys) -> set[str]:
    """Whatever a type of ours inherits, by itself or by way of another."""
    found: set[str] = set()
    ahead = [name]
    while ahead:
        parents = {parent for _, parent in own.get(ahead.pop(), ()) if parent is not None} - found
        found |= parents
        ahead += parents
    return found


def _set_prerequisites(tree: Tree, name: str, wanted: list[str]) -> None:
    """Write into `tree` what a type needs, which may be nothing. The engine keeps ours where the map's are
    empty, so they have to go, and it refuses to take away what isn't there, so something is there first."""
    node = tree.get(name, Node(None, {}))
    buildable = node.nodes.get("Buildable", Node(None, {}))
    fields = {**buildable.nodes, "Prerequisites": Node(", ".join(wanted or [DISABLED]), {})}
    if not wanted:
        fields["-Prerequisites"] = Node(None, {})
    tree[name] = replace(node, nodes={**node.nodes, "Buildable": replace(buildable, nodes=fields)})


def _asked_of_its_builder(
    ours: list[str], plain: IniSection | None, section: IniSection, needs: Needs, made_as: str
) -> list[str]:
    """What a type asks of a house that may build it, where ours ask for `ours`, the game's rules have it, or
    the type that it is the twin of, as `plain`, and the map as `section`.

    Where the map leaves alone what the type needs, and ours let somebody build it, ours say what it needs
    beyond who that is. Otherwise the original's list says it, or the map's where that names other buildings:
    it takes the place of all that ours stood for, the factory too, and only what hides ours for another
    reason stays, such as a technology that has to be stolen."""
    left = [item for item in ours if item != DISABLED and not _is_the_builders_own(item)]
    before, after = [] if plain is None else _needed_by(plain), _needed_by(section)
    if set(before) != set(after) or DISABLED in ours:
        left = [item for item in left if item.startswith("~") and not needs.is_met_by(item, before)]
    elif left:
        return left
    if not left and not after:
        raise MissionRulesError(f"[{section.name}] names nothing that it needs, and neither do ours")
    wanted = {item.removeprefix("~"): item for item in left}
    for item in needs.of(section, made_as):
        wanted.setdefault(item.removeprefix("~"), item)
    return list(wanted.values())


def _is_the_builders_own(prerequisite: str) -> bool:
    """Whether a prerequisite of ours goes by who builds, and not by what they have."""
    return prerequisite.removeprefix("~").removeprefix("!").startswith(BUILDERS_OWN)


def _prerequisites(actor: Node) -> list[str] | None:
    """What an actor of ours asks for before it is built; None if nobody builds it at all."""
    buildable = actor.nodes.get("Buildable")
    if buildable is None:
        return None
    listed = buildable.nodes.get("Prerequisites")
    return [] if listed is None or listed.value is None else split_names(listed.value)


def _levels(changed: IniFile, dump: Thing) -> dict[str, int]:
    """The level with which each type starts whose level a trigger of the map changes."""
    kinds = {
        action["type"].lower(): action["type"]
        for trigger in dump["triggers"].values()
        for action in trigger["actions"]
        if action["action"] == "set-tech-level-of"
    }
    levels = {}
    for ours, name in sorted(kinds.items()):
        section = changed.section(name)
        levels[ours] = NEVER_BUILT if section is None else _number(section, "TechLevel")
    return levels


def played_house(dump: Thing) -> str:
    """The house that the player has. Others may be under their orders too, but are not theirs."""
    name = dump["basic"].get("Player")
    if name not in dump["houses"]:
        raise MissionRulesError(f"the map gives its player the house {name}, which it doesn't have")
    return str(name)


def root_of(rules: IniFile, country: str) -> str:
    """The country that a country stems from in the end: itself if it names none, or names itself."""
    seen = set()
    while country.casefold() not in seen:
        seen.add(country.casefold())
        parent = _text(rules.section(country), "ParentCountry")
        if parent is None or parent.casefold() == country.casefold():
            return country
        country = parent
    raise MissionRulesError(f"country {country} stems from itself")


def side_of(rules: IniFile, country: str) -> str:
    """The side that a country is on."""
    side = _of_country(rules, country, "Side")
    if side is None:
        raise MissionRulesError(f"country {country} is on no side")
    return side


def is_passive(rules: IniFile, country: str) -> bool:
    """Whether a country takes no part in the war, as the civilians."""
    flag = _of_country(rules, country, "MultiplayPassive")
    return flag is not None and ini_bool(flag)


def _of_country(rules: IniFile, country: str, key: str) -> str | None:
    """What a country says of itself, or else the one that it stems from."""
    own, inherited = (_text(rules.section(name), key) for name in (country, root_of(rules, country)))
    return inherited if own is None else own


def _number(section: IniSection, key: str) -> int:
    """A whole number; a type without one has the level of what nobody builds."""
    value = section.get(key)
    if value is None:
        return NEVER_BUILT
    try:
        return int(value.text)
    except ValueError as error:
        raise MissionRulesError(
            f"{section.source}: [{section.name}] {key}: {value.text} is no number"
        ) from error
