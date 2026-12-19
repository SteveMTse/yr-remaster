"""The faithfulness harness: how far the mod's rules are the game's (docs/design/fidelity-harness.md).

`fidelity.py rules` compares what the import makes of the game's rules with the rules the engine loads,
applies the hand-written explanations, writes the private listing with values under generated/fidelity/,
and with --report, the committed report, which states no value (D-130). It exits 1 while any finding is
neither a match nor explained.

`fidelity.py combat` judges the duels the combat test map played against the game's formula, writes the
private listing and, with --report, a committed report of tallies; it exits 1 while any duel fails.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys
import time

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
from combat import (  # noqa: E402
    Case,
    CombatError,
    Duel,
    Measured,
    Outcome,
    burst_delays,
    check_fired,
    expected,
    judge,
    parse_cases,
    parse_log,
    weapon_of,
)
from csf import CsfError, parse_csf  # noqa: E402
from effective import EffectiveRules, EffectiveRulesError, load_effective  # noqa: E402
from explanations import Explanation, ExplanationError, apply, load_explained  # noqa: E402
from findings import Verdict, unexplained  # noqa: E402
from ini import IniError, IniFile, read_ini  # noqa: E402
from miniyaml import MiniYamlError  # noqa: E402
from output_paths import OutputPathError, check_output_path, write_atomically  # noqa: E402
from report import render_combat_private, render_combat_public, render_private, render_public  # noqa: E402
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

KEPT_LOG = re.compile(r"combat-(?P<stamp>[0-9T]+)-run(?P<run>[0-9]+)\.lua\.log")
KEPT_STAMP = "%Y%m%dT%H%M%S"
"""The stamp's form, in local time, as the test-map runner writes it."""

PLAYED = (
    "engine/bin/OpenRA.*.dll",
    "mods/ra2/rules/*.yaml",
    "mods/ra2/weapons/*.yaml",
    "mods/yr/mod.yaml",
    "mods/yr/rules/*.yaml",
    "mods/yr/rules/imported/*.yaml",
    "mods/yr/weapons/*.yaml",
    "mods/yr/weapons/imported/*.yaml",
    "mods/yr/scripts/test-map.lua",
    "mods/yr/maps/test/combat/*",
)
"""What the game reads to play the combat map: a log older than any of these judges rules that are gone."""

COMBAT_REPORT_HEADER = """\
# Combat checks

Written by `tools/fidelity/fidelity.py combat` ([design](../design/fidelity-harness.md)) from the combat
map's kept log. Each duel of the map's case table is timed from the target's first hit to its death and
judged against the time the game's own formula gives, within 10 % (D-132). This report tallies the
outcomes over all the duels only; each duel's pair and numbers are in the private listing under
`generated/fidelity/`, which is never committed (D-130).

"""


def _add_shared_options(subparser: argparse.ArgumentParser) -> None:
    """The options every check takes: the game's rules, where to write, and how to run the engine."""
    subparser.add_argument(
        "--rules",
        type=pathlib.Path,
        default=REPO_ROOT / "generated" / "extract" / "rulesmd.ini",
        help="the game's rules (default: %(default)s)",
    )
    subparser.add_argument(
        "--private-dir",
        type=pathlib.Path,
        default=REPO_ROOT / "generated" / "fidelity",
        help="where the private listing is written (default: %(default)s)",
    )
    subparser.add_argument(
        "--report",
        type=pathlib.Path,
        default=None,
        help="also write the committed report here, e.g. docs/reports/fidelity.md",
    )
    subparser.add_argument(
        "--mod",
        default="yr",
        help="the mod to check (default: %(default)s)",
    )
    subparser.add_argument(
        "--dotnet",
        default=os.environ.get("DOTNET", "dotnet"),
        help="the dotnet to run the engine's utility with (default: %(default)s)",
    )
    subparser.add_argument(
        "--dry-run",
        action="store_true",
        help="check and print the counts, but write nothing",
    )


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
    _add_shared_options(rules)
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
    rules.set_defaults(handler=run_rules)

    combat = subparsers.add_parser("combat", help="judge the combat map's duels against the game's formula")
    _add_shared_options(combat)
    combat.add_argument(
        "--cases",
        type=pathlib.Path,
        default=REPO_ROOT / "mods" / "yr" / "maps" / "test" / "combat" / "cases.lua",
        help="the combat map's case table (default: %(default)s)",
    )
    combat.add_argument(
        "--log",
        type=pathlib.Path,
        default=None,
        help="the combat map's lua.log (default: the newest kept one in build/logs/)",
    )
    combat.set_defaults(handler=run_combat)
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

    outputs = [(args.private_dir / "rules.md", render_private(findings))]
    if args.report is not None:
        outputs.append((args.report, REPORT_HEADER + render_public(findings)))
    if not _write(outputs, dry_run=args.dry_run):
        return 2
    return 1 if unexplained(findings) else 0


def _write(outputs: list[tuple[pathlib.Path, str]], *, dry_run: bool) -> bool:
    """Write each text to its path, or with `dry_run` only say where; False, said on stderr, if one fails."""
    for path, text in outputs:
        if dry_run:
            print(f"would write {path}")
            continue
        try:
            write_atomically(path, text)
        except OSError as error:
            print(f"fidelity: {error}", file=sys.stderr)
            return False
        print(f"wrote {path}")
    return True


def newest_log(keep_dir: pathlib.Path) -> pathlib.Path:
    """The newest kept log of the combat map, by the runner's `combat-<stamp>-run<n>.lua.log` names: the
    latest stamp, then the highest run, counted as a number so that run 10 comes after run 9."""
    logs: list[tuple[str, int, pathlib.Path]] = []
    for path in keep_dir.glob("combat-*.lua.log"):
        match = KEPT_LOG.fullmatch(path.name)
        if match is not None:
            logs.append((match["stamp"], int(match["run"]), path))
    if not logs:
        raise CombatError(
            f"no combat log in {keep_dir}: play the map with tools/testmaps/run_test_map.py combat"
        )
    return max(logs)[2]


def played_at(log: pathlib.Path) -> float:
    """When the game that wrote `log` started, as a file's time: the stamp in the name the runner keeps a log
    under, or for a log of another name, the file's own time."""
    match = KEPT_LOG.fullmatch(log.name)
    if match is None:
        return log.stat().st_mtime
    return time.mktime(time.strptime(match["stamp"], KEPT_STAMP))


def check_fresh(log: pathlib.Path, root: pathlib.Path) -> None:
    """Refuse a log of a game that started before the newest of the files it read (`PLAYED`) last changed."""
    files = [path for pattern in PLAYED for path in root.glob(pattern) if path.is_file()]
    if not files:
        return
    newest = max(files, key=lambda path: path.stat().st_mtime)
    if played_at(log) < newest.stat().st_mtime:
        raise CombatError(
            f"{log.name} was played before {newest.relative_to(root)} last changed: "
            "play the map again with tools/testmaps/run_test_map.py combat"
        )


def judge_log(args: argparse.Namespace, log_path: pathlib.Path) -> list[Duel]:
    """Every case of the table, judged against the game's formula and the log."""
    rules = read_ini(args.rules)
    cases = parse_cases(args.cases.read_text(encoding="utf-8"))
    measured = parse_log(log_path.read_text(encoding="utf-8"))
    effective = load_effective(REPO_ROOT, mod=args.mod, dotnet=args.dotnet)
    return [_judge_case(case, rules, effective, measured) for case in cases]


def _judge_case(case: Case, rules: IniFile, effective: EffectiveRules, measured: dict[str, Measured]) -> Duel:
    """One case judged, once our attacker is known to fire the weapon the game gives it."""
    weapon = weapon_of(rules, case)
    check_fired(effective, case, weapon)
    expectation = expected(rules, case, burst_delays(effective, weapon))
    return judge(case, expectation, measured.get(case.name))


def run_combat(args: argparse.Namespace) -> int:
    """The `combat` subcommand; its exit code: 0 when every duel passes, 1 while any doesn't."""
    try:
        check_output_path(args.private_dir / "combat.md", REPO_ROOT)
        log_path: pathlib.Path = (
            args.log if args.log is not None else newest_log(REPO_ROOT / "build" / "logs")
        )
        check_fresh(log_path, REPO_ROOT)
        duels = judge_log(args, log_path)
    except (CombatError, EffectiveRulesError, IniError, OutputPathError, OSError) as error:
        print(f"fidelity: {error}", file=sys.stderr)
        return 2

    outcomes = [duel.outcome for duel in duels]
    timed = sum(duel.expected.timed for duel in duels)
    print(f"judged {log_path.name}")
    for outcome in Outcome:
        if outcome in outcomes:
            print(f"{outcome.value}: {outcomes.count(outcome)}")
    print(f"timed: {timed}")

    outputs = [(args.private_dir / "combat.md", render_combat_private(duels))]
    if args.report is not None:
        public = render_combat_public(outcomes, timed=timed, log=log_path.name)
        outputs.append((args.report, COMBAT_REPORT_HEADER + public))
    if not _write(outputs, dry_run=args.dry_run):
        return 2
    return 0 if all(outcome is Outcome.PASS for outcome in outcomes) else 1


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
