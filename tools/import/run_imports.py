#!/usr/bin/env python3
"""Run every importer in order and report how long each step took.

The importers read the game's own files -- extracted archives, CSF string tables --
and write generated outputs under ``generated/`` and the ``imported/`` folders of
``mods/yr/fluent``, ``mods/yr/rules``, ``mods/yr/weapons``, ``mods/yr/sequences``
and ``mods/yr/uibits``.
Those outputs are git-ignored, so a fresh clone has none of them.  On a machine
without the game's files (CI), pass ``--placeholders`` to write empty but valid
outputs instead: that is enough for the mod to load.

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
import csf_to_fluent
import extract_game_files
import miniyaml
import rules_from_ini
import sequences_from_art
import ui_art
from output_paths import check_output_path
from sequences_from_art import SequenceImportError

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


@dataclasses.dataclass(frozen=True)
class Step:
    """One importer: its name in the report and its command-line entry point."""

    name: str
    run: collections.abc.Callable[[list[str]], int]


def _extract(argv: list[str]) -> int:
    """The extract step: the game's rules and strings, and the files the listed buildings' animations play."""
    try:
        listed = sequences_from_art.load_list(sequences_from_art.LIST.read_text(encoding="utf-8"))
    except (SequenceImportError, OSError) as error:
        print(f"run_imports: {error}", file=sys.stderr)
        return 1

    names = [*extract_game_files.GAME_FILES, *building_sequences.files(listed.buildings)]
    return extract_game_files.main([*argv, *names])


STEPS = (
    Step("extract", _extract),
    Step("strings", csf_to_fluent.main),
    Step("rules", rules_from_ini.main),
    Step("sequences", sequences_from_art.main),
    Step("ui art", ui_art.main),
)

PLACEHOLDER_HEADER = (
    "# Placeholder written by tools/import/run_imports.py --placeholders on a machine "
    "without the game's files. Run make import to replace it.\n"
)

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
        keys.update(STRING_KEY.findall(path.read_text(encoding="utf-8")))
    return sorted(keys)


def placeholder_outputs(repo_root: pathlib.Path) -> dict[pathlib.Path, str]:
    """Each imported file the mod loads, with placeholder text that is valid for its format."""
    # The soldiers and buildings are the tool's own list, wherever the outputs go.
    listed = sequences_from_art.load_list(sequences_from_art.LIST.read_text(encoding="utf-8"))
    # Fluent and YAML both read "#" lines as comments, so the header alone is valid; but the YAML lint
    # needs every string key the mod's own rules name, and every sequence the soldiers' and buildings'
    # traits name, even without text or frames.
    strings = "".join(f"{key} = {key}\n" for key in referenced_string_keys(repo_root))
    return {
        repo_root / "mods/yr/fluent/imported/game.ftl": PLACEHOLDER_HEADER + strings,
        repo_root / "mods/yr/rules/imported/values.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/weapons/imported/values.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/sequences/imported/infantry.yaml": miniyaml.render(
            sequences_from_art.placeholder_tree(listed), PLACEHOLDER_HEADER
        ),
        repo_root / "mods/yr/sequences/imported/structures.yaml": miniyaml.render(
            building_sequences.placeholder_tree(listed.buildings), PLACEHOLDER_HEADER
        ),
    }


def write_placeholders(repo_root: pathlib.Path) -> list[pathlib.Path]:
    """Write placeholders for outputs that don't exist yet; never overwrite real imports."""
    written: list[pathlib.Path] = []
    for path, text in placeholder_outputs(repo_root).items():
        check_output_path(path, repo_root)
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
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
    except (SequenceImportError, OSError) as error:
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
