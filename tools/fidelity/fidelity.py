"""The faithfulness harness: how far the mod's rules are the game's (docs/design/fidelity-harness.md).

`fidelity.py rules` compares what the import makes of the game's rules with the rules the engine loads,
applies the hand-written explanations, writes the private listing with values under generated/fidelity/,
and with --report, the committed report, which states no value (D-130). It exits 1 while any finding is
neither a match nor explained.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "import"))
# The committed explanations give families of the format's keys a reason; the private ones pair the game's
# types with keys and fields, which only git-ignored files may do (D-130).
DEFAULT_EXPLAINED = (
    REPO_ROOT / "tools" / "fidelity" / "explained.toml",
    REPO_ROOT / "generated" / "fidelity" / "explained.toml",
)

import csf_to_fluent  # noqa: E402
import sequences_from_art  # noqa: E402
from csf import CsfError, parse_csf  # noqa: E402
from effective import EffectiveRulesError, load_effective  # noqa: E402
from explanations import Explanation, ExplanationError, apply, load_explained  # noqa: E402
from findings import Verdict, unexplained  # noqa: E402
from ini import IniError, read_ini  # noqa: E402
from miniyaml import MiniYamlError  # noqa: E402
from output_paths import OutputPathError, check_output_path, write_atomically  # noqa: E402
from report import render_private, render_public  # noqa: E402
from rules_diff import diff_rules  # noqa: E402
from rules_from_ini import RulesImportError, buildings_drawn_from_art, load_index, load_mapping  # noqa: E402

REPORT_HEADER = """\
# Faithfulness report

Written by `tools/fidelity/fidelity.py` ([design](../design/fidelity-harness.md)). The rules diff runs
the importer on the game's rules and compares what it writes with the rules as the engine loads them,
then sets every key of the game's sections against what the import reads. Each finding is to be a
match or explained: by a family of the format's keys in `tools/fidelity/explained.toml`, or by a
reason in the private explanations; the last line counts those that are neither. This report gives
tallies over the whole comparison only; which type, field or key each finding concerns, and every
value, are in the private listing under `generated/fidelity/`, which is never committed (D-130).

"""


def build_parser() -> argparse.ArgumentParser:
    """The command line: one subcommand per check."""
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    rules = subparsers.add_parser(
        "rules",
        help="compare the imported rules with the rules the engine loads",
    )
    rules.add_argument(
        "--rules",
        type=pathlib.Path,
        default=REPO_ROOT / "generated" / "extract" / "rulesmd.ini",
        help="the rules to compare (default: %(default)s)",
    )
    rules.add_argument(
        "--art",
        type=pathlib.Path,
        default=REPO_ROOT / "generated" / "extract" / "artmd.ini",
        help="the art rules to compare (default: %(default)s)",
    )
    rules.add_argument(
        "--art-list",
        type=pathlib.Path,
        default=sequences_from_art.LIST,
        help="the buildings whose size the importer takes from their art (default: %(default)s)",
    )
    rules.add_argument(
        "--csf",
        type=pathlib.Path,
        default=REPO_ROOT / "generated" / "extract" / "ra2md.csf",
        help="the text the engine reads (default: %(default)s)",
    )
    rules.add_argument(
        "--mapping",
        type=pathlib.Path,
        default=REPO_ROOT / "tools" / "import" / "ini_mapping.toml",
        help="the import's INI mapping (default: %(default)s)",
    )
    rules.add_argument(
        "--explained",
        type=pathlib.Path,
        action="append",
        default=None,
        help="an explanations file to apply, which must exist; may be given more than once (default: each of"
        f" {', '.join(str(path) for path in DEFAULT_EXPLAINED)} that exists)",
    )
    rules.add_argument(
        "--private-dir",
        type=pathlib.Path,
        default=REPO_ROOT / "generated" / "fidelity",
        help="where the private listing is written (default: %(default)s)",
    )
    rules.add_argument(
        "--report",
        type=pathlib.Path,
        default=None,
        help="also write the committed report here, e.g. docs/reports/fidelity.md",
    )
    rules.add_argument(
        "--mod",
        default="yr",
        help="the mod to compare (default: %(default)s)",
    )
    rules.add_argument(
        "--dotnet",
        default=os.environ.get("DOTNET", "dotnet"),
        help="the dotnet to run the import with (default: %(default)s)",
    )
    rules.add_argument(
        "--dry-run",
        action="store_true",
        help="compare and print the counts, but write nothing",
    )
    rules.set_defaults(handler=run_rules)
    return parser


def run_rules(args: argparse.Namespace) -> int:
    """The `rules` subcommand; its exit code."""
    try:
        check_output_path(args.private_dir / "rules.md", REPO_ROOT)
        rules = read_ini(args.rules)
        art = read_ini(args.art)
        string_keys = csf_to_fluent.message_keys(parse_csf(args.csf.read_bytes()))
        mapping = load_mapping(args.mapping.read_text(encoding="utf-8"))
        actors, weapons = load_index(REPO_ROOT, mod=args.mod, dotnet=args.dotnet)
        effective = load_effective(REPO_ROOT, mod=args.mod, dotnet=args.dotnet)
        findings = diff_rules(
            rules,
            art,
            mapping,
            actors=actors,
            weapons=weapons,
            effective=effective,
            string_keys=string_keys,
            drawn_from_art=buildings_drawn_from_art(args.art_list.read_text(encoding="utf-8")),
        )
        findings = apply(findings, _explanations(args.explained))
    except (
        RulesImportError,
        EffectiveRulesError,
        ExplanationError,
        IniError,
        CsfError,
        MiniYamlError,
        OutputPathError,
        OSError,
    ) as error:
        print(f"fidelity: {error}", file=sys.stderr)
        return 2

    counts: dict[Verdict, int] = {}
    for finding in findings:
        counts[finding.verdict] = counts.get(finding.verdict, 0) + 1
    for verdict in Verdict:
        count = counts.get(verdict, 0)
        if count > 0:
            print(f"{verdict.value}: {count}")

    private_path: pathlib.Path = args.private_dir / "rules.md"
    if args.dry_run:
        print(f"would write {private_path}")
        if args.report is not None:
            print(f"would write {args.report}")
        return 1 if unexplained(findings) else 0

    try:
        write_atomically(private_path, render_private(findings))
        print(f"wrote {private_path}")
        if args.report is not None:
            report_path: pathlib.Path = args.report
            write_atomically(report_path, REPORT_HEADER + render_public(findings))
            print(f"wrote {report_path}")
    except OSError as error:
        print(f"fidelity: {error}", file=sys.stderr)
        return 2
    return 1 if unexplained(findings) else 0


def _explanations(given: list[pathlib.Path] | None) -> list[Explanation]:
    """The entries of the files given, which must exist, or else of each default file that does, in order."""
    paths = given if given is not None else [path for path in DEFAULT_EXPLAINED if path.exists()]
    explanations: list[Explanation] = []
    for path in paths:
        try:
            explanations += load_explained(path.read_text(encoding="utf-8"))
        except ExplanationError as error:
            raise ExplanationError(f"{path}: {error}") from error
    return explanations


def main(argv: list[str] | None = None) -> int:
    """Run the subcommand `argv` names."""
    args = build_parser().parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    sys.exit(main())
