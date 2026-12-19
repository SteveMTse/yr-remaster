"""The comparison of what the import writes with the rules as the engine loads them, value by value.

docs/design/fidelity-harness.md ("Verdicts") gives the verdicts. Every finding's values are private
(findings.py).
"""

from __future__ import annotations

from effective import EffectiveRules, EffectiveWeapon, FieldValue, LoadedObject, Members
from findings import Finding, Verdict
from miniyaml import Node, Tree
from normalize import same_members, same_value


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


def field_text(value: FieldValue) -> str:
    """Our value as a finding shows it: an object by its type, a set by its members."""
    if isinstance(value, dict):
        return "{dictionary}"
    if isinstance(value, Members):
        return ", ".join(sorted(value.items))
    return value.type if isinstance(value, LoadedObject) else value


def _value_finding(subject: str, path: str, original: str, ours: FieldValue) -> Finding:
    """One imported value against the effective value at the same place; a dictionary has none of its own."""
    text = field_text(ours)
    if isinstance(ours, Members):
        same = same_members(ours.items, original)
    else:
        same = not isinstance(ours, dict) and same_value(text, original)
    return Finding(
        Verdict.MATCH if same else Verdict.OVERRIDDEN,
        subject=subject,
        path=path,
        ours=text,
        original=original,
    )


def _child_value(ours: FieldValue, key: str) -> FieldValue | None:
    """The effective value under `key`, within whatever form `ours` takes."""
    if isinstance(ours, LoadedObject):
        return ours.fields.get(key)
    if isinstance(ours, dict):
        return ours.get(key)
    return None
