"""The rules diff: what the import makes of the game's rules, against the rules as the engine loads them.

docs/design/fidelity-harness.md ("The rules diff") gives the verdicts. Every finding's values are private
(findings.py); this module only finds, and report.py decides what may be shown.
"""

from __future__ import annotations

import re

from effective import EffectiveRules, EffectiveWeapon, FieldValue, LoadedObject, Members
from findings import Finding, Verdict
from ini import IniFile, IniSection
from miniyaml import Node, Tree
from normalize import same_members, same_value
from rules_from_ini import (
    ACTOR_KEYS_READ_BY_NAME,
    WEAPON_KEYS_READ_BY_NAME,
    Mapping,
    by_folded_name,
    import_footprints,
    import_rules,
    listed_types,
)

# What a listed type's section or a weapon's section says, for `unmapped` findings' subject.
ACTOR_SECTIONS = "(actor sections)"
WEAPON_SECTIONS = "(weapon sections)"
WARHEAD_KEY = "Warhead"
"""The key that makes a section of the game's rules a weapon, for the importer as for the diff."""

# One entry of the importer's summary: `[Section] Key=...` or `[Section] Key: ...`, or `[Section]` followed by
# prose, whose first word is not a key.
_ENTRY = re.compile(r"\[([^\]]*)\](?: ([A-Za-z0-9_]+)(?=[=:]))?")


def diff_actor_tree(actor_tree: Tree, effective: EffectiveRules) -> list[Finding]:
    """Compare every value the import writes for an actor with the actor's effective rules.

    - An actor key the effective rules lack (names compare lowercased) gives one `lost` finding with an
      empty path.
    - A child key starting with `Inherits` is skipped: an inheritance has no value of its own, and what
      it brings is compared through the fields it sets.
    - A child key `-Trait` is a removal: `overridden` (ours `present`, original `removed`) when the
      effective actor still has `Trait`, else `match`; the path is the key as written.
    - Any other child key is a trait: `lost` with the trait as path when the effective actor lacks it,
      else each of its children is compared by `compare_node` with the path `Trait.Field`.
    Findings come in the tree's order.
    """
    findings: list[Finding] = []
    for name, actor in actor_tree.items():
        ours = effective.actors.get(name.lower())
        if ours is None:
            findings.append(Finding(Verdict.LOST, subject=name))
            continue
        for key, node in actor.nodes.items():
            if key.startswith("Inherits"):
                continue
            if key.startswith("-"):
                findings.append(_removal_finding(name, key, key[1:] in ours))
                continue
            fields = ours.get(key)
            if fields is None:
                findings.append(Finding(Verdict.LOST, subject=name, path=key))
                continue
            for field, field_node in node.nodes.items():
                findings += compare_node(name, f"{key}.{field}", field_node, fields.get(field))
    return findings


def diff_weapon_tree(weapon_tree: Tree, effective: EffectiveRules) -> list[Finding]:
    """Compare every value the import writes for a weapon with the weapon's effective rules.

    As `diff_actor_tree`, except that a weapon's child key is a field of the weapon, compared with its
    `fields`; or a key starting with `Warhead`, compared with the warhead of that key (its node's value
    with the warhead's type, its children with the warhead's fields); or `-Warhead...`, a warhead's
    removal.
    """
    findings: list[Finding] = []
    for name, weapon in weapon_tree.items():
        ours = effective.weapons.get(name.lower())
        if ours is None:
            findings.append(Finding(Verdict.LOST, subject=name))
            continue
        findings += diff_weapon(name, weapon, ours)
    return findings


def compare_node(subject: str, path: str, node: Node, ours: FieldValue | None) -> list[Finding]:
    """Compare one imported node with the effective value at the same place.

    - `ours` is None: one `lost` finding for `path`.
    - The node has a value: when `ours` is text, `match` if `normalize.same_value` says so, else
      `overridden`; when `ours` is a LoadedObject, the node's value compares with its `type`; when
      `ours` is a dictionary, `overridden` with ours `{dictionary}`; when `ours` is a set's members,
      `match` if `normalize.same_members` says so, in any order.
    - Each child `C` of the node compares with `ours[C]` when `ours` is a dictionary, with
      `ours.fields[C]` when it is a LoadedObject, and is `lost` otherwise; its path is `path.C`.
    Every finding carries `ours` and `original` as text (private).
    """
    if ours is None:
        return [Finding(Verdict.LOST, subject=subject, path=path)]

    findings: list[Finding] = []
    if node.value is not None:
        findings.append(_value_finding(subject, path, node.value, ours))
    for child_key, child in node.nodes.items():
        findings += compare_node(subject, f"{path}.{child_key}", child, _child_value(ours, child_key))
    return findings


def diff_weapon(subject: str, weapon: Node, ours: EffectiveWeapon) -> list[Finding]:
    """The findings of one imported weapon against its effective form (`diff_weapon_tree`'s rules)."""
    findings: list[Finding] = []
    for key, node in weapon.nodes.items():
        if key.startswith("Inherits"):
            continue
        if key.startswith("-Warhead"):
            findings.append(_removal_finding(subject, key, key[1:] in ours.warheads))
            continue
        # A removed field still loads, at its default, so nothing tells whether its removal took.
        if key.startswith("-"):
            continue
        if key.startswith("Warhead"):
            findings += _warhead_findings(subject, key, node, ours.warheads.get(key))
            continue
        findings += compare_node(subject, key, node, ours.fields.get(key))
    return findings


def unapplied_rows(rules: IniFile, mapping: Mapping, actors: dict[str, Node]) -> list[Finding]:
    """An `unapplied` finding for each INI key of a listed type's section that rows selected by the type's
    keys map (`[[actor]]` rows, and `[[spawner]]` rows by their two keys) but that the importer skipped,
    since the type's actor has the trait of none of the rows for that key: subject the actor, path the
    rows' `Trait.Field`s joined by " or ", key the INI key; the INI value and `[section] key` are private.

    Rows that select actors by a trait of ours (`[[actor_weapon]]`, `[[controller]]`, occupant power)
    apply to the actors with that trait only, so they can't be skipped this way."""
    findings: list[Finding] = []
    folded = by_folded_name(actors, "actor")
    for list_name, type_id in listed_types(rules, mapping.actor_lists):
        actor_key = folded.get(type_id.casefold())
        section = rules.section(type_id)
        if actor_key is None or section is None:
            continue
        traits = actors[actor_key].nodes
        for ini_key, targets in _targets_by_key(mapping, list_name).items():
            value = section.get(ini_key)
            if value is None or any(trait in traits for trait, _field in targets):
                continue
            findings.append(
                Finding(
                    Verdict.UNAPPLIED,
                    subject=actor_key,
                    path=" or ".join(f"{trait}.{field}" for trait, field in targets),
                    key=ini_key,
                    original=value.text,
                    source=f"[{section.name}] {ini_key}",
                )
            )
    return findings


def _targets_by_key(mapping: Mapping, list_name: str) -> dict[str, list[tuple[str, str]]]:
    """The trait and field each key of a type of `list_name` goes to, by the rows that apply to the list,
    in the mapping's order."""
    targets: dict[str, list[tuple[str, str]]] = {}
    for row in mapping.actor_rows:
        if not row.lists or list_name in row.lists:
            targets.setdefault(row.ini, []).append((row.trait, row.field))
    for spawner in mapping.spawner_rows:
        if not spawner.lists or list_name in spawner.lists:
            for key in (spawner.type_key, spawner.count_key):
                targets.setdefault(key, []).append((spawner.trait, spawner.field))
    return targets


def unmatched_types(rules: IniFile, mapping: Mapping, actors: dict[str, Node]) -> list[Finding]:
    """An `unmatched` finding, subject the type ID, for each listed type with no actor of ours."""
    folded = by_folded_name(actors, "actor")
    return [
        Finding(Verdict.UNMATCHED, subject=type_id)
        for _list_name, type_id in listed_types(rules, mapping.actor_lists)
        if folded.get(type_id.casefold()) is None
    ]


def unmatched_weapons(rules: IniFile, weapons: dict[str, Node]) -> list[Finding]:
    """An `unmatched` finding, subject the section and key `Warhead`, for each weapon of the game's rules
    (a section with a Warhead key, as the importer reads them) that has no weapon of ours."""
    folded = by_folded_name(weapons, "weapon")
    return [
        Finding(Verdict.UNMATCHED, subject=section.name, key=WARHEAD_KEY)
        for section in rules.sections()
        if WARHEAD_KEY in section and folded.get(section.name.casefold()) is None
    ]


def unconverted(kept: list[str]) -> list[Finding]:
    """An `unconverted` finding for each entry the importer kept, its whole text private.

    An entry starting `[Section] Key` names the section as subject and the key; one starting
    `[Section]` names only the section; any other names neither.
    """
    findings: list[Finding] = []
    for entry in kept:
        matched = _ENTRY.match(entry)
        if matched is None:
            subject = ""
            key = ""
        else:
            subject = matched.group(1) or ""
            key = matched.group(2) or ""
        findings.append(Finding(Verdict.UNCONVERTED, subject=subject, key=key, source=entry))
    return findings


def mapped_actor_keys(mapping: Mapping) -> frozenset[str]:
    """The keys of a type's section that some mapping row reads, or the importer by name, casefolded."""
    keys = {row.ini.casefold() for row in mapping.actor_rows}
    keys.update(row.weapon.casefold() for row in mapping.actor_weapon_rows)
    keys.update(row.ini.casefold() for row in mapping.removal_rows)
    keys.update(row.ini.casefold() for row in mapping.power_rows)
    keys.update(row.ini.casefold() for row in mapping.bonus_rows)
    keys.update(row.ini.casefold() for row in mapping.flag_inherit_rows)
    keys.update(row.type_key.casefold() for row in mapping.spawner_rows)
    keys.update(row.count_key.casefold() for row in mapping.spawner_rows)
    keys.update(row.weapon.casefold() for row in mapping.controller_rows)
    keys.update(row.count.casefold() for row in mapping.occupant_power_rows)
    keys.update(row.amount.casefold() for row in mapping.occupant_power_rows)
    keys.update(key.casefold() for key in ACTOR_KEYS_READ_BY_NAME)
    return frozenset(keys)


def mapped_weapon_keys(mapping: Mapping) -> frozenset[str]:
    """The keys of a weapon's section that some mapping row reads, or the importer by name, casefolded."""
    keys = {row.ini.casefold() for row in mapping.weapon_rows}
    keys.update(row.ini.casefold() for row in mapping.damage_warhead_rows)
    keys.update(row.ini.casefold() for row in mapping.warhead_field_rows)
    keys.update(row.ini.casefold() for row in mapping.actor_weapon_rows)
    keys.update(key.casefold() for key in WEAPON_KEYS_READ_BY_NAME)
    return frozenset(keys)


def unmapped_keys(
    rules: IniFile, mapping: Mapping, actors: dict[str, Node], weapons: dict[str, Node]
) -> list[Finding]:
    """One `unmapped` finding for each key that no row reads, of the sections of the listed types that have
    an actor of ours (subject ACTOR_SECTIONS) and of the weapon sections that have a weapon of ours
    (subject WEAPON_SECTIONS); `count` is the number of sections with the key. Keys compare casefolded and
    are reported as first spelled; findings are sorted by subject, then key."""
    actor_counts = _unmapped_counts(_listed_sections(rules, mapping, actors), mapped_actor_keys(mapping))
    weapon_counts = _unmapped_counts(_weapon_sections(rules, weapons), mapped_weapon_keys(mapping))

    rows: list[tuple[str, str, int, str]] = []
    for subject, counts in ((ACTOR_SECTIONS, actor_counts), (WEAPON_SECTIONS, weapon_counts)):
        for folded, (count, spelling) in counts.items():
            rows.append((subject, folded, count, spelling))
    return [
        Finding(Verdict.UNMAPPED, subject=subject, key=spelling, count=count)
        for subject, _, count, spelling in sorted(rows)
    ]


def diff_rules(
    rules: IniFile,
    art: IniFile,
    mapping: Mapping,
    *,
    actors: dict[str, Node],
    weapons: dict[str, Node],
    effective: EffectiveRules,
    string_keys: frozenset[str],
    drawn_from_art: dict[str, str],
) -> list[Finding]:
    """Every finding of the rules diff: the import run in-process (`import_rules` and `import_footprints`,
    which takes `drawn_from_art` as the importer's `--art-list` gives it),
    its trees compared with `effective`, then the unapplied rows, the unmatched types and weapons, the
    unconverted values and the unmapped keys."""
    actor_tree, weapon_tree, summary = import_rules(rules, mapping, actors, weapons, string_keys)
    import_footprints(rules, art, actors, actor_tree, summary, drawn_from_art=drawn_from_art)

    findings = diff_actor_tree(actor_tree, effective)
    findings += diff_weapon_tree(weapon_tree, effective)
    findings += unapplied_rows(rules, mapping, actors)
    findings += unmatched_types(rules, mapping, actors)
    findings += unmatched_weapons(rules, weapons)
    findings += unconverted(summary.kept)
    findings += unmapped_keys(rules, mapping, actors, weapons)
    return findings


def _listed_sections(rules: IniFile, mapping: Mapping, actors: dict[str, Node]) -> list[IniSection]:
    """The sections of the listed types that have an actor of ours."""
    sections: list[IniSection] = []
    folded = by_folded_name(actors, "actor")
    for _list_name, type_id in listed_types(rules, mapping.actor_lists):
        if folded.get(type_id.casefold()) is None:
            continue
        section = rules.section(type_id)
        if section is not None:
            sections.append(section)
    return sections


def _weapon_sections(rules: IniFile, weapons: dict[str, Node]) -> list[IniSection]:
    """The weapon sections of the rules (those with a Warhead key) that have a weapon of ours."""
    ours = {name.casefold() for name in weapons}
    return [
        section for section in rules.sections() if WARHEAD_KEY in section and section.name.casefold() in ours
    ]


def _unmapped_counts(sections: list[IniSection], mapped: frozenset[str]) -> dict[str, tuple[int, str]]:
    """Each unmapped key's casefolded form against how many sections hold it and its first spelling."""
    counts: dict[str, tuple[int, str]] = {}
    for section in sections:
        seen: set[str] = set()
        keys = section.keys()
        for key in keys:
            folded = key.casefold()
            if folded in mapped or folded in seen:
                continue
            seen.add(folded)
            count, spelling = counts.get(folded, (0, key))
            counts[folded] = (count + 1, spelling)
    return counts


def _removal_finding(subject: str, path: str, still_present: bool) -> Finding:
    """A `-Key` removal of the effective rules that may or may not have taken."""
    return Finding(
        Verdict.OVERRIDDEN if still_present else Verdict.MATCH,
        subject=subject,
        path=path,
        ours="present" if still_present else "absent",
        original="removed",
    )


def _warhead_findings(subject: str, key: str, node: Node, warhead: LoadedObject | None) -> list[Finding]:
    """One `Warhead...` key against the warhead of that name."""
    if warhead is None:
        return [Finding(Verdict.LOST, subject=subject, path=key)]

    findings: list[Finding] = []
    if node.value is not None:
        findings.append(_value_finding(subject, key, node.value, warhead.type))
    for child_key, child in node.nodes.items():
        findings += compare_node(subject, f"{key}.{child_key}", child, warhead.fields.get(child_key))
    return findings


def _value_finding(subject: str, path: str, original: str, ours: FieldValue) -> Finding:
    """One imported value against the effective text at the same place."""
    if isinstance(ours, dict):
        return Finding(Verdict.OVERRIDDEN, subject=subject, path=path, ours="{dictionary}", original=original)
    if isinstance(ours, Members):
        verdict = Verdict.MATCH if same_members(ours.items, original) else Verdict.OVERRIDDEN
        return Finding(
            verdict, subject=subject, path=path, ours=", ".join(sorted(ours.items)), original=original
        )
    text = ours.type if isinstance(ours, LoadedObject) else ours
    verdict = Verdict.MATCH if same_value(text, original) else Verdict.OVERRIDDEN
    return Finding(verdict, subject=subject, path=path, ours=text, original=original)


def _child_value(ours: FieldValue, key: str) -> FieldValue | None:
    """The effective value under `key`, within whatever form `ours` takes."""
    if isinstance(ours, LoadedObject):
        return ours.fields.get(key)
    if isinstance(ours, dict):
        return ours.get(key)
    return None
