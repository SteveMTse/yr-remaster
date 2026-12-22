"""The rules diff: what the import makes of the game's rules, against the rules as the engine loads them.

docs/design/fidelity-harness.md ("The rules diff") gives the verdicts. compare.py compares the values that the
import writes, unused.py finds the keys it took no account of, and left_out.py what our rules say where the
game's say nothing. Every finding's values are private (findings.py); these modules only find, and report.py
decides what may be shown.
"""

from __future__ import annotations

import re

from builders import builder_findings
from compare import diff_actor_tree, diff_weapon_tree
from effective import EffectiveRules
from findings import Finding, Verdict
from ini import IniFile
from left_out import left_out_keys
from miniyaml import Node
from rules_from_ini import WARHEAD_KEY, Mapping, OwnKeys, by_folded_name, import_with_art, listed_types
from unused import undiscounted, unused_keys, weapon_sections

# One entry of the importer's summary: `[[table]] name ...`, a row of the mapping with the actor or weapon of
# ours it is for; `[Section] Key=...` or `[Section] Key: ...`; `[Section]` followed by prose, whose first word
# is not a key; or `actor: ...`.
_ENTRY = re.compile(
    r"\[\[[^\]]*\]\] (?P<row>[^\s:]+)"
    r"|\[(?P<section>[^\]]*)\](?: (?P<key>[A-Za-z0-9_]+)(?=[=:]))?"
    r"|(?P<actor>[^\s:]+): "
)


def diff_rules(
    rules: IniFile,
    art: IniFile,
    mapping: Mapping,
    *,
    actors: dict[str, Node],
    weapons: dict[str, Node],
    loaded_actors: dict[str, Node],
    loaded_weapons: dict[str, Node],
    effective: EffectiveRules,
    string_keys: frozenset[str],
    drawn_from_art: dict[str, str],
    own: OwnKeys,
) -> list[Finding]:
    """Every finding of the rules diff.

    The import runs in-process (`import_with_art`, which takes `drawn_from_art` as the importer's `--art-list`
    gives it) on our hand-written rules, `actors` and `weapons`, with the order in which the engine merged
    their keys, `own`, and its trees are compared with `effective`, as are the countries that may build each
    type (builders.py). Then come the keys the sections leave out, looked up in the `loaded` rules, which have
    the import merged in; the keys the import left unused; the types it found no discount trait on; the types
    and weapons without one of ours; and the values it couldn't convert. A weapon that the import makes, as it
    does for a gattling's stage, counts as ours from there on.
    """
    actor_tree, weapon_tree, summary = import_with_art(
        rules,
        art,
        mapping,
        actors=actors,
        weapons=weapons,
        string_keys=string_keys,
        own=own,
        drawn_from_art=drawn_from_art,
    )
    weapons = {**weapon_tree, **weapons}

    findings = diff_actor_tree(actor_tree, effective)
    findings += diff_weapon_tree(weapon_tree, effective)
    findings += builder_findings(rules, mapping.actor_lists, actors, effective)
    findings += left_out_keys(
        rules,
        mapping,
        actors=actors,
        weapons=weapons,
        unit_weapons=summary.unit_weapons,
        imported_actors=actor_tree,
        imported_weapons=weapon_tree,
        loaded_actors=loaded_actors,
        loaded_weapons=loaded_weapons,
        effective=effective,
    )
    findings += unused_keys(
        rules,
        mapping,
        actors=actors,
        weapons=weapons,
        unit_weapons=summary.unit_weapons,
        used=summary.used,
    )
    findings += undiscounted(mapping, summary.undiscounted)
    findings += unmatched_types(rules, mapping, actors)
    findings += unmatched_weapons(rules, weapons, summary.unit_weapons)
    findings += unconverted(summary.kept)
    return findings


def unmatched_types(rules: IniFile, mapping: Mapping, actors: dict[str, Node]) -> list[Finding]:
    """An `unmatched` finding, subject the type ID, for each listed type with no actor of ours."""
    folded = by_folded_name(actors, "actor")
    return [
        Finding(Verdict.UNMATCHED, subject=type_id)
        for _list_name, type_id in listed_types(rules, mapping.actor_lists)
        if folded.get(type_id.casefold()) is None
    ]


def unmatched_weapons(
    rules: IniFile, weapons: dict[str, Node], unit_weapons: dict[str, tuple[str, ...]]
) -> list[Finding]:
    """An `unmatched` finding, subject the section and key `Warhead`, for each weapon of the game's rules
    (a section with a Warhead key, as the importer reads them) that fills no weapon of ours, whether of its
    name or of another (`ImportSummary.unit_weapons`)."""
    ours = {section.name for _, section in weapon_sections(rules, weapons, unit_weapons)}
    return [
        Finding(Verdict.UNMATCHED, subject=section.name, key=WARHEAD_KEY)
        for section in rules.sections()
        if WARHEAD_KEY in section and section.name not in ours
    ]


def unconverted(kept: list[str]) -> list[Finding]:
    """An `unconverted` finding for each entry the importer kept, its whole text private.

    An entry starting `[Section] Key` names the section as subject and the key; one starting `[Section]` names
    only the section, and one starting `[[table]] name` or `actor:` our actor or weapon.
    """
    findings: list[Finding] = []
    for entry in kept:
        matched = _ENTRY.match(entry)
        names = {} if matched is None else matched.groupdict(default="")
        subject = names.get("section", "") or names.get("row", "") or names.get("actor", "")
        findings.append(Finding(Verdict.UNCONVERTED, subject=subject, key=names.get("key", ""), source=entry))
    return findings
