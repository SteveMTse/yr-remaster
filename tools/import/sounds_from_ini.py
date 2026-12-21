#!/usr/bin/env python3
"""Give our units the voices, and our weapons and abilities the sounds, that the game's rules name.

The game's rules name a sound, and its sound list, soundmd.ini, says which files that sound plays. This reads
both and writes three git-ignored files of overrides: a voice set for each type of the game that has an actor
of ours with a voice, the rules that give it to the actor and the sounds that all share, and the weapons'
reports. tools/import/sounds.toml says which key fills what.

It runs after rules_from_ini.py, as it also gives a report to the weapons which that import writes.

Exit codes: 0 ok; 1 a file could not be read, understood or written; 2 usage error.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys
import tomllib
from collections.abc import Mapping as Table
from dataclasses import dataclass
from typing import Final

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import miniyaml
from ini import IniError, IniFile, IniSection, read_ini
from miniyaml import MiniYamlError, Node, Tree
from output_paths import OutputPathError, check_output_path, write_atomically
from rules_from_ini import (
    ImportSummary,
    Mapping,
    RulesImportError,
    by_folded_name,
    listed_types,
    listed_weapons,
    load_index,
    load_mapping,
    unit_weapon_aliases,
)
from text_files import TextFileError, read_utf8

REPO_ROOT: Final = pathlib.Path(__file__).resolve().parents[2]
HEADER: Final = "# Written by tools/import/sounds_from_ini.py. Do not edit.\n"
FILE_TYPE: Final = ".wav"
# What soundmd.ini puts before a file of its own sound bank.
BANK_MARK: Final = "$"
# The list whose types burn, melt and are crushed as upstream's soldiers do, whose cries the set adds.
SOLDIERS: Final = "InfantryTypes"
SOLDIERS_CRIES: Final = "^InfantryDeath"
VOICE_TRAIT: Final = "Voiced"
# The phrase that a trait of the engine speaks where the rules name none. An actor that speaks a phrase its
# set lacks stops the game.
DEFAULT_PHRASES: Final = {"DeathSounds": "Die", "AnnounceOnBuild": "Build"}
# What this writes, by its entry in the mod's manifest. The import must not read its own last output, or a
# sound would outlive the trait or the weapon it was for.
OWN_OUTPUT: Final = ("yr|rules/imported/sounds.yaml", "yr|weapons/imported/sounds.yaml")


class SoundImportError(ValueError):
    """A table or a sound list this importer can't read."""


@dataclass(frozen=True)
class VoiceRow:
    """The phrases of one name in a voice set, and the keys that may name their sound, the first one first."""

    name: str
    keys: tuple[str, ...]
    is_optional: bool


@dataclass(frozen=True)
class SharedRow:
    """A field of a trait, and the section and key that name the sound it plays, whoever has the trait.

    Some of the engine's fields hold one file, which `is_single` says.
    """

    section: str
    ini: str
    trait: str
    field: str
    is_single: bool


@dataclass(frozen=True)
class SoundTable:
    """What tools/import/sounds.toml says."""

    voices: tuple[VoiceRow, ...]
    shared: tuple[SharedRow, ...]


@dataclass(frozen=True)
class Imported:
    """The three trees of overrides, and what was left as it is, a line for each."""

    voices: Tree
    rules: Tree
    weapons: Tree
    kept: list[str]


def _entries(data: Table[str, object], name: str) -> list[dict[str, object]]:
    """The table's rows of one kind."""
    rows = data.get(name, [])
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise SoundImportError(f"[[{name}]]: expected tables")
    return rows


def _check_keys(row: dict[str, object], where: str, required: set[str], optional: frozenset[str]) -> None:
    """Raise unless the row has every required key and no unknown one."""
    missing, unknown = sorted(required - set(row)), sorted(set(row) - required - optional)
    if missing or unknown:
        wrong = [f"missing {name}" for name in missing] + [f"unknown {name}" for name in unknown]
        raise SoundImportError(f"{where}: {', '.join(wrong)}")


def load_table(text: str) -> SoundTable:
    """Read tools/import/sounds.toml."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SoundImportError(f"not TOML: {error}") from error
    unknown = sorted(set(data) - {"voice", "shared"})
    if unknown:
        raise SoundImportError(f"unknown: {', '.join(unknown)}")

    voices = []
    for row in _entries(data, "voice"):
        _check_keys(row, "[[voice]]", {"name", "keys"}, frozenset({"optional"}))
        name, keys, is_optional = row["name"], row["keys"], row.get("optional", False)
        if not isinstance(name, str) or not isinstance(is_optional, bool):
            raise SoundImportError(
                f"[[voice]] {name}: expected a text for name, and true or false for optional"
            )
        if not isinstance(keys, list) or not keys or not all(isinstance(key, str) for key in keys):
            raise SoundImportError(f"[[voice]] {name}: keys: expected at least one name")
        voices.append(VoiceRow(name, tuple(str(key) for key in keys), is_optional))

    shared = []
    for row in _entries(data, "shared"):
        _check_keys(row, "[[shared]]", {"section", "ini", "trait", "field"}, frozenset({"single"}))
        is_single = row.pop("single", False)
        if not isinstance(is_single, bool) or not all(isinstance(value, str) for value in row.values()):
            raise SoundImportError("[[shared]]: expected texts, and true or false for single")
        shared.append(
            SharedRow(str(row["section"]), str(row["ini"]), str(row["trait"]), str(row["field"]), is_single)
        )

    return SoundTable(tuple(voices), tuple(shared))


def files(sounds: IniFile, name: str) -> tuple[str, ...]:
    """The files that the sound `name` plays, without their type, one at random each time; none for a sound
    that isn't listed or is silent.

    A sound that loops may start with its first `Attack` files and end with its last `Decay` ones. The engine
    has only the sound of one shot, so the ones between them stand for it.
    """
    section = sounds.section(name)
    if section is None:
        return ()
    listed = section.get("Sounds")
    names = [part.lstrip(BANK_MARK).lower() for part in listed.text.split()] if listed is not None else []
    lead, tail = _count(section, "Attack"), _count(section, "Decay")
    middle = names[lead : max(lead, len(names) - tail)]
    return tuple(middle or names)


def _count(section: IniSection, key: str) -> int:
    """How many files a looping sound sets apart under `key`: none unless its `Control` names that part."""
    control = section.get("Control")
    if control is None or key.casefold() not in control.text.casefold().split():
        return 0
    value = section.get(key)
    if value is None:
        return 1
    text = value.text.strip()
    if not text.isdecimal():
        raise SoundImportError(f"[{section.name}] {key}={text}: expected a whole number")
    return int(text)


def _named_files(section: IniSection, key: str, sounds: IniFile, kept: list[str]) -> tuple[str, ...]:
    """The files of the sound that the section's `key` names, or none, reported where it names one."""
    value = section.get(key)
    name = value.text.strip() if value is not None else ""
    if not name:
        return ()
    found = files(sounds, name)
    if not found:
        kept.append(f"[{section.name}] {key}: the sound list has no files for {name}")
    return found


def _phrases(names: tuple[str, ...]) -> Node:
    """A phrase of a voice set, whose files the engine gives the set's type."""
    return Node(", ".join(names), {})


def _file_names(names: tuple[str, ...]) -> Node:
    """A field that lists sound files by their whole names."""
    return Node(", ".join(name + FILE_TYPE for name in names), {})


def _spoken(actor: Node) -> set[str]:
    """The phrases that the actor's traits speak, as far as its rules or the engine name them."""
    spoken = set()
    for key, trait in actor.nodes.items():
        voice = trait.nodes.get("Voice")
        phrase = DEFAULT_PHRASES.get(key.partition("@")[0]) if voice is None else voice.value
        if phrase:
            spoken.add(phrase)
    return spoken


def voice_set(
    section: IniSection, sounds: IniFile, rows: tuple[VoiceRow, ...], *, is_soldier: bool, kept: list[str]
) -> Node:
    """The voice set of the type `section` describes, with the phrases that the game gives it."""
    phrases: Tree = {}
    lacking: list[str] = []
    for row in rows:
        found = next(
            (names for key in row.keys if (names := _named_files(section, key, sounds, lacking))), ()
        )
        if found:
            phrases[row.name] = _phrases(found)
    # Several phrases may fall back on one key, whose missing sound is worth one line.
    kept += dict.fromkeys(lacking)
    nodes: Tree = {"Inherits": Node(SOLDIERS_CRIES, {})} if is_soldier else {}
    return Node(None, {**nodes, "DefaultVariant": Node(FILE_TYPE, {}), "Voices": Node(None, phrases)})


def _lacking(voice: Node, rows: tuple[VoiceRow, ...], actor: Node) -> list[str]:
    """The phrases that the set lacks though each set needs them, or this actor speaks them."""
    spoken = _spoken(actor)
    given = voice.nodes["Voices"].nodes
    return [row.name for row in rows if row.name not in given and (not row.is_optional or row.name in spoken)]


def _import_voices(
    rules: IniFile,
    sounds: IniFile,
    table: SoundTable,
    *,
    mapping: Mapping,
    actors: Table[str, Node],
    result: Imported,
) -> None:
    """Give each listed type whose actor of ours speaks a voice set of its own."""
    folded = by_folded_name(dict(actors), "actor")
    for list_name, type_name in listed_types(rules, mapping.actor_lists):
        actor = folded.get(type_name.casefold())
        section = rules.section(type_name)
        if actor is None or section is None or VOICE_TRAIT not in actors[actor].nodes:
            continue
        voice = voice_set(section, sounds, table.voices, is_soldier=list_name == SOLDIERS, kept=result.kept)
        lacking = _lacking(voice, table.voices, actors[actor])
        if lacking:
            result.kept.append(f"{actor}: the game gives it no {', '.join(lacking)}, so it keeps our voice")
            # Written, as the actor may inherit another whose voice this import replaces.
            ours = actors[actor].nodes[VOICE_TRAIT].nodes
            result.rules.setdefault(actor, Node(None, {})).nodes[VOICE_TRAIT] = Node(None, dict(ours))
            continue
        name = f"Imported.{actor}"
        result.voices[name] = voice
        result.rules.setdefault(actor, Node(None, {})).nodes[VOICE_TRAIT] = Node(
            None, {"VoiceSet": Node(name, {})}
        )


def _import_shared(
    rules: IniFile, sounds: IniFile, table: SoundTable, actors: Table[str, Node], result: Imported
) -> None:
    """Give every actor with a shared row's trait that row's sound."""
    for row in table.shared:
        section = rules.section(row.section)
        names = _named_files(section, row.ini, sounds, result.kept) if section is not None else ()
        if not names:
            result.kept.append(f"[{row.section}] {row.ini}: no sound, so {row.trait} keeps ours")
            continue
        if row.is_single and len(names) > 1:
            result.kept.append(
                f"[{row.section}] {row.ini}: several files, where {row.trait}'s {row.field} takes one"
            )
            continue
        having = [actor for actor, node in actors.items() if row.trait in node.nodes]
        if not having:
            result.kept.append(
                f"[{row.section}] {row.ini}: no actor has {row.trait}, so its sound plays nowhere"
            )
        for actor in having:
            nodes = result.rules.setdefault(actor, Node(None, {})).nodes
            nodes.setdefault(row.trait, Node(None, {})).nodes[row.field] = _file_names(names)


def _import_reports(
    rules: IniFile,
    sounds: IniFile,
    mapping: Mapping,
    *,
    actors: dict[str, Node],
    weapons: dict[str, Node],
    result: Imported,
) -> None:
    """Give each weapon of ours the report of the game's weapon that fills it."""
    folded = by_folded_name(weapons, "weapon")
    aliases = unit_weapon_aliases(rules, mapping, actors, weapons, ImportSummary())
    for section, rival in listed_weapons(rules):
        if rival is not None:
            continue
        low = section.name.casefold()
        ours = [*([folded[low]] if low in folded else []), *aliases.get(low, ())]
        names = _named_files(section, "Report", sounds, result.kept) if ours else ()
        for weapon in ours:
            if names:
                result.weapons[weapon] = Node(None, {"Report": _file_names(names)})
            elif (ours_now := weapons[weapon].nodes.get("Report")) is not None:
                # Written, as the weapon may inherit another whose report this import replaces.
                result.weapons[weapon] = Node(None, {"Report": ours_now})
                result.kept.append(f"{weapon}: the game gives [{section.name}] no report, so it keeps ours")
            else:
                result.kept.append(
                    f"{weapon}: neither the game's [{section.name}] nor ours has a report, so it is"
                    " silent but for what it inherits"
                )


def import_sounds(
    rules: IniFile,
    sounds: IniFile,
    table: SoundTable,
    mapping: Mapping,
    *,
    actors: dict[str, Node],
    weapons: dict[str, Node],
) -> Imported:
    """The whole import: voices, shared sounds and reports."""
    result = Imported({}, {}, {}, [])
    _import_voices(rules, sounds, table, mapping=mapping, actors=actors, result=result)
    _import_shared(rules, sounds, table, actors, result)
    _import_reports(rules, sounds, mapping, actors=actors, weapons=weapons, result=result)
    return result


def _build_parser() -> argparse.ArgumentParser:
    """The command line."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    extract = REPO_ROOT / "generated" / "extract"
    yr = REPO_ROOT / "mods" / "yr"
    here = REPO_ROOT / "tools" / "import"
    for option, default, text in (
        ("--rules", extract / "rulesmd.ini", "the game's rules"),
        ("--sounds", extract / "soundmd.ini", "the game's sound list"),
        ("--table", here / "sounds.toml", "which keys fill what"),
        ("--mapping", here / "ini_mapping.toml", "the rules import's table of types and weapons"),
        ("--voices-output", yr / "audio" / "imported" / "voices.yaml", "the voice sets"),
        ("--rules-output", yr / "rules" / "imported" / "sounds.yaml", "the actor overrides"),
        ("--weapons-output", yr / "weapons" / "imported" / "sounds.yaml", "the weapon overrides"),
    ):
        shown = default.relative_to(REPO_ROOT)
        parser.add_argument(option, type=pathlib.Path, default=default, help=f"{text} (default: {shown})")
    parser.add_argument(
        "--dotnet",
        default=os.environ.get("DOTNET", "dotnet"),
        help="the dotnet command that runs the engine utility (default: $DOTNET or dotnet)",
    )
    parser.add_argument("--dry-run", action="store_true", help="import and report, but write nothing")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Import the sounds and write the three files."""
    args = _build_parser().parse_args(argv)
    outputs: tuple[pathlib.Path, ...] = (args.voices_output, args.rules_output, args.weapons_output)
    try:
        for path in outputs:
            check_output_path(path, REPO_ROOT)
        actors, weapons = load_index(
            REPO_ROOT, mod="yr", dotnet=args.dotnet, with_imported=True, without=OWN_OUTPUT
        )
        result = import_sounds(
            read_ini(args.rules),
            read_ini(args.sounds),
            load_table(read_utf8(args.table)),
            load_mapping(read_utf8(args.mapping)),
            actors=actors,
            weapons=weapons,
        )
        texts = [miniyaml.render(tree, HEADER) for tree in (result.voices, result.rules, result.weapons)]
        if not args.dry_run:
            for path, text in zip(outputs, texts, strict=True):
                write_atomically(path, text)
    except (
        SoundImportError,
        RulesImportError,
        IniError,
        MiniYamlError,
        OutputPathError,
        TextFileError,
        OSError,
    ) as error:
        print(f"sounds_from_ini: {error}", file=sys.stderr)
        return 1

    verb = "would write" if args.dry_run else "wrote"
    print(f"{verb} {len(result.voices)} voices and {len(result.weapons)} weapons' reports")
    for entry in result.kept:
        print(f"kept hand-written: {entry}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
