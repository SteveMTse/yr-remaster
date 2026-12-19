"""What our rules give a type or a weapon where the import writes nothing for a key of its section
(docs/design/fidelity-harness.md, "Left out").

It writes nothing for a key the section leaves out, nor for a flag that leaves the type an ability. Our rules
then keep what a template, a hand-written block or a counterpart of another side gave them, the imported
values and removals of either included (D-083), and no comparison with the import finds it. Where the mapping
says what the original reads for a missing key, the two compare; elsewhere, a value that our rules set is a
finding of its own.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

from compare import compare_node, field_text
from conversions import CONVERSIONS
from effective import EffectiveRules, EffectiveWeapon, FieldValue
from findings import Finding, Verdict
from ini import IniFile, IniSection
from miniyaml import Node
from rules_from_ini import Mapping, RemovalRow, Row, damage_warhead_keys
from unused import listed_sections, weapon_sections


def left_out_keys(
    rules: IniFile,
    mapping: Mapping,
    *,
    actors: dict[str, Node],
    weapons: dict[str, Node],
    unit_weapons: dict[str, tuple[str, ...]],
    loaded_actors: dict[str, Node],
    loaded_weapons: dict[str, Node],
    effective: EffectiveRules,
) -> list[Finding]:
    """The findings for the keys that the sections of our types and weapons leave out, of the `[[actor]]`,
    `[[removal]]`, `[[weapon]]` and `[[damage_warhead]]` rows, and for the flags that leave a type an ability.

    `actors` and `weapons` are our hand-written rules, merged; the `loaded` ones have the import merged in.
    `unit_weapons` names the weapons of ours that the import filled under names of their own.

    - A row with a default: `match` when our effective value is the default, converted, else `left-out`.
    - A row without one: `left-out` when our rules, and not only the engine's default, set the field.
    - A removal row, for a type of its lists whose section leaves it the ability: `match` when our actor has
      it, else `left-out` where the flag is missing and `lost` where it says so.
    A trait or warhead that our actor or weapon lacks has nothing to compare. Every `left-out` and `lost`
    finding has the key as its key, and `ours` and the source are private.
    """
    findings: list[Finding] = []
    for list_name, actor_key, section in listed_sections(rules, mapping.actor_lists, actors):
        traits = effective.actors.get(actor_key.lower())
        if traits is None:
            continue
        for row in mapping.actor_rows:
            if row.ini in section or row.trait not in traits or (row.lists and list_name not in row.lists):
                continue
            trait = loaded_actors[actor_key].nodes.get(row.trait)
            findings += _compare_default(
                section,
                row,
                subject=actor_key,
                path=f"{row.trait}.{row.field}",
                ours=traits[row.trait].get(row.field),
                is_set=trait is not None and row.field in trait.nodes,
            )
        findings += [
            _ability_finding(section, removal, actor_key, removal.traits[0] in traits)
            for removal in mapping.removal_rows
            if list_name in removal.lists and _leaves_ability(section, removal, actors[actor_key])
        ]

    for weapon_key, section in weapon_sections(rules, weapons, unit_weapons):
        weapon = effective.weapons.get(weapon_key.lower())
        if weapon is not None:
            for row, path, ours, is_set in _weapon_fields(mapping, loaded_weapons[weapon_key], weapon):
                if row.ini not in section:
                    findings += _compare_default(
                        section, row, subject=weapon_key, path=path, ours=ours, is_set=is_set
                    )
    return findings


def _weapon_fields(
    mapping: Mapping, node: Node, weapon: EffectiveWeapon
) -> Iterator[tuple[Row, str, FieldValue | None, bool]]:
    """Each row that reads a weapon's section, with the path of its field, our value, and whether our rules
    set it: the weapon's own fields, then those of its one damage warhead, when it has just one."""
    for row in mapping.weapon_rows:
        yield row, row.field, weapon.fields.get(row.field), row.field in node.nodes
    keys = damage_warhead_keys(node, mapping.damage_warheads)
    if len(keys) != 1 or keys[0] not in weapon.warheads:
        return
    for row in mapping.damage_warhead_rows:
        ours = weapon.warheads[keys[0]].fields.get(row.field)
        yield row, f"{keys[0]}.{row.field}", ours, row.field in node.nodes[keys[0]].nodes


def _compare_default(
    section: IniSection, row: Row, *, subject: str, path: str, ours: FieldValue | None, is_set: bool
) -> list[Finding]:
    """The finding for one row whose key `section` leaves out, or none where neither side says anything."""
    source = _source(section, row.ini)
    if row.default is not None:
        default = Node(str(CONVERSIONS[row.conversion](row.default)), {})
        return [
            finding
            if finding.verdict is Verdict.MATCH
            else replace(finding, verdict=Verdict.LEFT_OUT, key=row.ini, source=source)
            for finding in compare_node(subject, path, default, ours)
        ]
    if not is_set or ours is None:
        return []
    return [
        Finding(
            Verdict.LEFT_OUT, subject=subject, path=path, key=row.ini, ours=field_text(ours), source=source
        )
    ]


def _leaves_ability(section: IniSection, row: RemovalRow, by_hand: Node) -> bool:
    """Whether the section leaves its type the ability that the row's flag can take away.

    A flag that says so where our hand-written rules lack the ability isn't used, which unused.py reports.
    """
    flag = section.get(row.ini)
    return flag is None or (not row.removes(flag) and row.traits[0] in by_hand.nodes)


def _ability_finding(section: IniSection, row: RemovalRow, subject: str, has_it: bool) -> Finding:
    """Whether our actor has the ability that its section leaves it: a removal that the import wrote for the
    type it inherits takes it away all the same (D-083)."""
    if has_it:
        return Finding(Verdict.MATCH, subject=subject, path=row.traits[0], ours="present", original="present")
    flag = section.get(row.ini)
    return Finding(
        Verdict.LEFT_OUT if flag is None else Verdict.LOST,
        subject=subject,
        path=row.traits[0],
        key=row.ini,
        ours="absent",
        original="present",
        source=_source(section, row.ini) if flag is None else f"[{section.name}] {row.ini}={flag.text}",
    )


def _source(section: IniSection, key: str) -> str:
    return f"[{section.name}] {key}: left out"
