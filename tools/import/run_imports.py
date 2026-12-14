#!/usr/bin/env python3
"""Run every importer in order and report how long each step took.

The importers read the game's own files -- extracted archives, CSF string tables --
and write generated outputs under ``generated/`` and the ``imported/`` folders of
``mods/yr/fluent``, ``mods/yr/rules`` and ``mods/yr/weapons``.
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
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import csf_to_fluent
import extract_game_files
import rules_from_ini
from output_paths import check_output_path

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


@dataclasses.dataclass(frozen=True)
class Step:
    """One importer: its name in the report and its command-line entry point."""

    name: str
    run: collections.abc.Callable[[list[str]], int]


STEPS = (
    Step("extract", extract_game_files.main),
    Step("strings", csf_to_fluent.main),
    Step("rules", rules_from_ini.main),
)

PLACEHOLDER_HEADER = (
    "# Placeholder written by tools/import/run_imports.py --placeholders on a machine "
    "without the game's files. Run make import to replace it.\n"
)


def placeholder_outputs(repo_root: pathlib.Path) -> dict[pathlib.Path, str]:
    """Each imported file the mod loads, with placeholder text that is valid for its format."""
    # Fluent and YAML both read "#" lines as comments, so the header alone is valid.
    return {
        repo_root / "mods/yr/fluent/imported/game.ftl": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/rules/imported/values.yaml": PLACEHOLDER_HEADER,
        repo_root / "mods/yr/weapons/imported/values.yaml": PLACEHOLDER_HEADER,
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
    args = _build_parser().parse_args(argv)
    if args.placeholders:
        written = write_placeholders(REPO_ROOT)
        for path in written:
            print(f"placeholder -> {path}")
        if not written:
            print("placeholders: every output already exists")
        return 0
    if not args.dry_run:
        # The extract step runs the yr mod, which can't load until each imported file exists.
        write_placeholders(REPO_ROOT)
    return run_steps(STEPS, ["--dry-run"] if args.dry_run else [])


if __name__ == "__main__":
    sys.exit(main())
