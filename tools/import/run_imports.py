#!/usr/bin/env python3
"""Run every importer in order and report how long each step took.

The importers read the game's own files -- extracted archives, CSF string tables --
and write generated outputs under ``generated/`` and the ``imported/`` folders of
``mods/yr/fluent``, ``mods/yr/rules``, ``mods/yr/weapons``, ``mods/yr/audio``, ``mods/yr/sequences``
and ``mods/yr/uibits``.
Those outputs are git-ignored, so a fresh clone has none of them.  On a machine
without the game's files (CI), pass ``--placeholders`` to write empty but valid
outputs instead, and images of the right sizes with nothing where the game's art
goes: that is enough for the mod to load.

The last step imports nothing: it fails if a sequence of the mod's own images shows nothing.

See docs/design/importers.md for what each importer does and where it writes.

Examples:
    make import
    tools/import/run_imports.py --placeholders

Exit codes: 0 ok; otherwise the exit code of the first step that failed.
"""

import argparse
import collections.abc
import dataclasses
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import building_sequences
import civilian_buildings
import csf_to_fluent
import effect_sequences
import extract_game_files
import miniyaml
import music_from_ini
import particle_systems
import rules_from_ini
import sequences_from_art
import sounds_from_ini
import tilesets
import ui_art
from ini import IniError, read_ini
from output_paths import check_output_path
from sequences_from_art import SequenceImportError
from text_files import TextFileError, read_utf8

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


@dataclasses.dataclass(frozen=True)
class Step:
    """One importer: its name in the report and its command-line entry point."""

    name: str
    run: collections.abc.Callable[[list[str]], int]


def _extract(argv: list[str]) -> int:
    """The extract step: the game's rules and strings, and the files the listed buildings' animations play."""
    try:
        listed = sequences_from_art.load_list(read_utf8(sequences_from_art.LIST))
    except (SequenceImportError, TextFileError, OSError) as error:
        print(f"run_imports: {error}", file=sys.stderr)
        return 1

    names = [
        *extract_game_files.GAME_FILES,
        *tilesets.INIS,
        *building_sequences.files(listed.buildings),
    ]
    return extract_game_files.main([*argv, *names])


def _extract_civilians(argv: list[str]) -> int:
    """The step after it: the pictures of the missions' buildings, whose names depend on the rules."""
    try:
        rules = read_ini(civilian_buildings.EXTRACTED / "rulesmd.ini")
        listed = civilian_buildings.load_list(civilian_buildings.LIST.read_text(encoding="utf-8"), rules)
    except (civilian_buildings.CivilianBuildingError, IniError, OSError) as error:
        print(f"run_imports: {error}", file=sys.stderr)
        return 1

    return extract_game_files.main([*argv, *civilian_buildings.files(listed)])


def _refuse_blank_sequences(argv: list[str]) -> int:
    """The last step: a sequence of the mod's own images in which no frame shows anything is a mistake, and
    one that neither the lint nor a test map can tell."""
    # A dry run writes no sequences to look at.
    if "--dry-run" in argv:
        return 0

    try:
        blank = extract_game_files.utility_stdout(REPO_ROOT, "yr", ["--list-blank-sequences"]).splitlines()
    except extract_game_files.UtilityError as error:
        print(f"run_imports: {error}", file=sys.stderr)
        return 1

    if not blank:
        return 0

    print("\n  ".join(["run_imports: no frame of these sequences shows anything:", *blank]), file=sys.stderr)
    return 1


STEPS = (
    Step("extract", _extract),
    Step("civilian pictures", _extract_civilians),
    Step("strings", csf_to_fluent.main),
    Step("tilesets", tilesets.main),
    Step("civilian buildings", civilian_buildings.main),
    Step("rules", rules_from_ini.main),
    Step("sounds", sounds_from_ini.main),
    Step("music", music_from_ini.main),
    Step("sequences", sequences_from_art.main),
    Step("particle systems", particle_systems.main),
    Step("ui art", ui_art.main),
    Step("blank sequences", _refuse_blank_sequences),
)

PLACEHOLDER_NOTE = (
    "Placeholder written by tools/import/run_imports.py --placeholders on a machine "
    "without the game's files. Run make import to replace it."
)
PLACEHOLDER_HEADER = f"# {PLACEHOLDER_NOTE}\n"

# A key of the imported string table, as csf_to_fluent names them.
STRING_KEY = re.compile(r"\bcsf-[a-z0-9_-]+")


def referenced_string_keys(repo_root: pathlib.Path) -> list[str]:
    """Every imported string key the mod's own YAML names, sorted, each once."""
    mod = repo_root / "mods" / "yr"
    keys: set[str] = set()
    for path in sorted(mod.rglob("*.yaml")):
        # The imported folders hold the importers' outputs, whose keys the real string table declares.
        if "imported" in path.relative_to(mod).parts:
            continue
        keys.update(STRING_KEY.findall(read_utf8(path)))
    return sorted(keys)


def placeholder_outputs(repo_root: pathlib.Path) -> dict[pathlib.Path, bytes]:
    """Each imported file the mod loads, with placeholder content that is valid for its format."""
    # The soldiers, buildings, flags and insignias are the tools' own lists, wherever the outputs go.
    listed = sequences_from_art.load_list(read_utf8(sequences_from_art.LIST))
    art = ui_art.load_list(read_utf8(ui_art.LIST))
    upstream = ui_art.load_upstream(read_utf8(ui_art.UPSTREAM_CHROME), ui_art.UPSTREAM_BUTTONS.read_bytes())
    # Fluent and YAML both read "#" lines as comments, so the header alone is valid; but the YAML lint
    # needs every string key the mod's own rules name, and every sequence the soldiers', buildings' and
    # effects' rules name, even without text or frames.
    strings = "".join(f"{key} = {key}\n" for key in referenced_string_keys(repo_root))
    texts = {
        repo_root / "mods/yr/fluent/imported/game.ftl": PLACEHOLDER_HEADER + strings,
        repo_root / "mods/yr/rules/imported/civilians.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/rules/imported/values.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/weapons/imported/values.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/audio/imported/voices.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/audio/imported/music.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/rules/imported/sounds.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/rules/imported/particle-systems.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/weapons/imported/sounds.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/sequences/imported/civilians.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/sequences/imported/particles.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/sequences/imported/infantry.yaml": miniyaml.render(
            sequences_from_art.placeholder_tree(listed), PLACEHOLDER_HEADER
        ),
        repo_root / "mods/yr/sequences/imported/structures.yaml": miniyaml.render(
            building_sequences.placeholder_tree(listed.buildings), PLACEHOLDER_HEADER
        ),
        repo_root / "mods/yr/sequences/imported/effects.yaml": miniyaml.render(
            effect_sequences.placeholder_tree(listed.effects), PLACEHOLDER_HEADER
        ),
    }
    texts.update(
        (repo_root / path.relative_to(tilesets.REPO_ROOT), PLACEHOLDER_HEADER + text)
        for path, text in tilesets.placeholders().items()
    )
    outputs = {path: text.encode("utf-8") for path, text in texts.items()}
    # An image has no comment lines, so it carries the note in a PNG text chunk, where check-imports finds it
    # as it finds the header of a text file.
    images = ui_art.placeholder_images(art, repo_root / ui_art.OUTPUT.relative_to(ui_art.REPO_ROOT), upstream)
    outputs.update({path: ui_art.write_png(image, PLACEHOLDER_NOTE) for path, image in images.items()})
    return outputs


def write_placeholders(repo_root: pathlib.Path) -> list[pathlib.Path]:
    """Write placeholders for outputs that don't exist yet; never overwrite real imports."""
    written: list[pathlib.Path] = []
    for path, content in placeholder_outputs(repo_root).items():
        check_output_path(path, repo_root)
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        written.append(path)
    return written


def run_steps(steps: collections.abc.Sequence[Step], argv: list[str]) -> int:
    """Run each step with `argv`; stop at the first non-zero exit code and return it."""
    started = time.monotonic()
    for step in steps:
        t = time.monotonic()
        code = step.run(list(argv))
        elapsed = time.monotonic() - t
        print(f"[{step.name}] {elapsed:.1f} s")
        if code != 0:
            print(f"run_imports: step {step.name!r} failed with exit code {code}", file=sys.stderr)
            return code
    total = time.monotonic() - started
    print(f"all {len(steps)} imports done in {total:.1f} s")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--placeholders",
        action="store_true",
        help="write placeholder outputs where none exist, run no importer",
    )
    parser.add_argument("--dry-run", action="store_true", help="pass --dry-run to every importer")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run every importer in order, or write the placeholders; the exit code."""
    args = _build_parser().parse_args(argv)
    # The extract step runs the yr mod, which can't load until each imported file exists, so a real run
    # writes the placeholders too.
    try:
        written = write_placeholders(REPO_ROOT) if args.placeholders or not args.dry_run else []
    except (SequenceImportError, ui_art.UiArtError, TextFileError, OSError) as error:
        print(f"run_imports: {error}", file=sys.stderr)
        return 1

    if not args.placeholders:
        return run_steps(STEPS, ["--dry-run"] if args.dry_run else [])

    for path in written:
        print(f"placeholder -> {path}")
    if not written:
        print("placeholders: every output already exists")
    return 0


if __name__ == "__main__":
    sys.exit(main())
