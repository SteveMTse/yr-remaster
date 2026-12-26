#!/usr/bin/env python3
"""Shows that the combat checks catch a wrong rule: plays the combat map with one broken, and judges its log.

A break changes the damage, the reload or the armour of one type, and of any that inherits it, in a copy of
the map that git ignores and that goes once its game is over. It is caught when a duel it touches fails, in
the way such a break shows, while every other still passes; a duel it touches may pass, when the change moves
neither its shots nor its time far enough (docs/design/fidelity-harness.md, D-132). How many do follows from
the game's numbers, so the counts this prints never go into a committed file (D-130).

Play the map itself first (tools/testmaps/run_test_map.py combat): a duel that fails without the break would
count as caught, so every duel of the map's newest kept log has to pass, under the rules of today.

One game per call. Exit codes: 0 when the break is caught, 1 when it isn't, 2 when no game could be judged.
"""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "import"))

from combat import Case, CombatError, Duel, Outcome
from effective import EffectiveRulesError
from fidelity import COMBAT_MAP, build_parser, judge_log, newest_log
from ini import IniError
from text_files import TextFileError, read_utf8

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MAPS = REPO_ROOT / "mods" / "yr" / "maps" / "test"
LOGS = REPO_ROOT / "build" / "logs"
RUNNER = REPO_ROOT / "tools" / "testmaps" / "run_test_map.py"
COPY = f"{COMBAT_MAP}-mutant"
"""The copy's folder, whose name .gitignore's pattern for broken test maps covers."""

START = f'TestMap.Start("{COMBAT_MAP}",'
"""How the map's script opens its report: the test-map runner reads only the lines under the folder's name."""


class BreakError(Exception):
    """The combat map couldn't be copied, or a game that this judges by is missing, unfinished or failed."""


@dataclass(frozen=True)
class Break:
    """One wrong rule: what it does, the rules that do it, the types whose rules it changes (the one it names
    and each that inherits it), the outcomes it gives a duel that notices it, and the side of a duel it counts
    for."""

    does: str
    rules: str
    actors: frozenset[str]
    fails_as: frozenset[Outcome]
    on_target: bool = False

    def touches(self, case: Case) -> bool:
        """Whether one of the types stands on the side of the duel that the rule counts for."""
        return (case.target if self.on_target else case.attacker) in self.actors


BREAKS = {
    "damage": Break(
        "the heavy tank and China's twin of it hit half as hard again, and so do the lasher tank, the"
        " gattling tank and the Magnetron, which inherit it",
        "htnk:\n\tFirepowerMultiplier@break:\n\t\tModifier: 150\n",
        actors=frozenset({"htnk", "ltnk", "tele", "ytnk", "cnhtnk"}),
        fails_as=frozenset({Outcome.HITS}),
    ),
    "reload": Break(
        "the medium tank reloads in half the time",
        "mtnk:\n\tReloadDelayMultiplier@break:\n\t\tModifier: 50\n",
        actors=frozenset({"mtnk"}),
        fails_as=frozenset({Outcome.TIME}),
    ),
    "armour": Break(
        "the medium tank wears concrete",
        "mtnk:\n\tArmor:\n\t\tType: Concrete\n",
        actors=frozenset({"mtnk"}),
        # Against a weapon that is weak on concrete the tank may outlive the duel.
        fails_as=frozenset({Outcome.HITS, Outcome.TIMEOUT}),
        on_target=True,
    ),
}


def write_copy(maps: pathlib.Path, broken: Break) -> None:
    """Writes a fresh copy of the combat map with the break, its script reporting under the copy's name."""
    copy = maps / COPY
    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(maps / COMBAT_MAP, copy)

    script = copy / "combat.lua"
    text = read_utf8(script)
    if text.count(START) != 1:
        raise BreakError(f"{maps / COMBAT_MAP / script.name} doesn't open its report with {START}")
    script.write_text(text.replace(START, START.replace(COMBAT_MAP, COPY)), encoding="utf-8")

    with (copy / "rules.yaml").open("a", encoding="utf-8") as rules:
        rules.write("\n" + broken.rules)


def play_copy(logs: pathlib.Path, run: Callable[[Sequence[str]], object]) -> pathlib.Path:
    """Plays the copy with the test-map runner and returns the log it kept of the game."""
    before = set(logs.glob(f"{COPY}-*.lua.log"))
    run([sys.executable, str(RUNNER), COPY])
    kept = sorted(set(logs.glob(f"{COPY}-*.lua.log")) - before)
    if not kept:
        raise BreakError(f"the game of {COPY} left no log: see what the runner printed")
    return kept[-1]


def judge_game(log: pathlib.Path) -> list[Duel]:
    """The duels of a game, which must have played them all."""
    duels = judge_log(build_parser().parse_args(["combat"]), log)
    if unplayed := [duel.case.name for duel in duels if duel.outcome is Outcome.UNPLAYED]:
        raise BreakError(f"{log.name} lacks {len(unplayed)} duels of the case table, {unplayed[0]} first")
    return duels


def check_unbroken(log: pathlib.Path) -> None:
    """Refuse to break a rule while a duel of the map itself fails: it would count as the break's."""
    if failing := [duel.case.name for duel in judge_game(log) if duel.outcome is not Outcome.PASS]:
        raise BreakError(f"{len(failing)} duels of {log.name} fail without a break, {failing[0]} first")


def is_caught(broken: Break, duels: Sequence[Duel]) -> bool:
    """Whether duels the break touches fail, each in a way the break can cause, and no other does."""
    failing = [duel for duel in duels if duel.outcome is not Outcome.PASS]
    return bool(failing) and all(
        broken.touches(duel.case) and duel.outcome in broken.fails_as for duel in failing
    )


def summary(broken: Break, duels: Sequence[Duel]) -> str:
    """One line on how the duels came out, those the break touches and the others."""
    touched = Counter(duel.outcome.value for duel in duels if broken.touches(duel.case))
    others = Counter(duel.outcome.value for duel in duels if not broken.touches(duel.case))
    return f"{broken.does}: its duels {_tally(touched)}; the others {_tally(others)}"


def _tally(outcomes: Counter[str]) -> str:
    """How many duels had each outcome, in a fixed order."""
    return ", ".join(f"{name} {count}" for name, count in sorted(outcomes.items())) or "none"


def _run(command: Sequence[str]) -> None:
    """Runs the test-map runner, whose own verdict doesn't count: a broken rule may outlast a duel's limit."""
    subprocess.run(command, cwd=REPO_ROOT, check=False)  # noqa: S603


def main(argv: list[str] | None = None) -> int:
    """Plays and judges the break `argv` names."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("broken", choices=sorted(BREAKS), help="the rule to break")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="check the map's own game and say which rules the copy would break, but play nothing",
    )
    args = parser.parse_args(argv)
    broken = BREAKS[args.broken]

    try:
        check_unbroken(newest_log(LOGS))
        if args.dry_run:
            print(f"would play {MAPS / COPY} with these rules added:\n{broken.rules}")
            return 0
        try:
            write_copy(MAPS, broken)
            duels = judge_game(play_copy(LOGS, _run))
        finally:
            shutil.rmtree(MAPS / COPY, ignore_errors=True)
    except (BreakError, CombatError, EffectiveRulesError, IniError, TextFileError, OSError) as error:
        print(f"combat_breaks: {error}", file=sys.stderr)
        return 2

    print(summary(broken, duels))
    return 0 if is_caught(broken, duels) else 1


if __name__ == "__main__":
    sys.exit(main())
