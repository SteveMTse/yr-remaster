#!/usr/bin/env python3
"""Shows that the combat checks catch a wrong rule: plays the combat map with one broken, and judges its log.

A break changes the damage, the reload or the armour of one type, and of any that inherits it, in a copy of
the map that git ignores and that goes once its game is over. It is caught when a duel it touches fails while
every other still passes; a duel it touches may pass, when the change moves neither its shots nor its time far
enough (docs/design/fidelity-harness.md, D-132). How many do follows from the game's numbers, so the counts
this prints never go into a committed file (D-130).

One game per call. Exit codes: 0 when the break is caught, 1 when it isn't, 2 when no game could be judged.
"""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "import"))

from combat import Case, CombatError, Duel, Outcome  # noqa: E402
from effective import EffectiveRulesError  # noqa: E402
from fidelity import build_parser, judge_log  # noqa: E402
from ini import IniError  # noqa: E402

MAPS = REPO_ROOT / "mods" / "yr" / "maps" / "test"
LOGS = REPO_ROOT / "build" / "logs"
RUNNER = REPO_ROOT / "tools" / "testmaps" / "run_test_map.py"
ORIGINAL = "combat"
COPY = "combat-mutant"
"""The copy's folder, whose name .gitignore's pattern for broken test maps covers."""

START = f'TestMap.Start("{ORIGINAL}",'
"""How the map's script opens its report: the test-map runner reads only the lines under the folder's name."""


class BreakError(Exception):
    """The combat map couldn't be copied, or the game of its copy left no log."""


@dataclass(frozen=True)
class Break:
    """One wrong rule: what it does, the rules that do it, the types whose rules it changes (the one it names
    and each that inherits it), and the side of a duel it counts for."""

    does: str
    rules: str
    actors: frozenset[str]
    on_target: bool = False

    def touches(self, case: Case) -> bool:
        """Whether one of the types stands on the side of the duel that the rule counts for."""
        return (case.target if self.on_target else case.attacker) in self.actors


BREAKS = {
    "damage": Break(
        "the heavy tank, and the lasher tank, which inherits it, hit half as hard again",
        "htnk:\n\tFirepowerMultiplier@break:\n\t\tModifier: 150\n",
        actors=frozenset({"htnk", "ltnk"}),
    ),
    "reload": Break(
        "the medium tank reloads in half the time",
        "mtnk:\n\tReloadDelayMultiplier@break:\n\t\tModifier: 50\n",
        actors=frozenset({"mtnk"}),
    ),
    "armour": Break(
        "the medium tank wears concrete",
        "mtnk:\n\tArmor:\n\t\tType: Concrete\n",
        actors=frozenset({"mtnk"}),
        on_target=True,
    ),
}


def write_copy(maps: pathlib.Path, broken: Break) -> None:
    """Writes a fresh copy of the combat map with the break, its script reporting under the copy's name."""
    copy = maps / COPY
    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(maps / ORIGINAL, copy)

    script = copy / "combat.lua"
    text = script.read_text(encoding="utf-8")
    if text.count(START) != 1:
        raise BreakError(f"{maps / ORIGINAL / script.name} doesn't open its report with {START}")
    script.write_text(text.replace(START, START.replace(ORIGINAL, COPY)), encoding="utf-8")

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


def is_caught(broken: Break, duels: Sequence[Duel]) -> bool:
    """Says how many duels failed, those the break touches and the others, and whether that catches it."""
    touched = [duel.outcome for duel in duels if broken.touches(duel.case)]
    others = [duel.outcome for duel in duels if not broken.touches(duel.case)]
    failed = len(touched) - touched.count(Outcome.PASS)
    failed_others = len(others) - others.count(Outcome.PASS)
    print(f"{broken.does}: {failed} of its {len(touched)} duels fail, and {failed_others} of the others")
    return failed > 0 and failed_others == 0


def _run(command: Sequence[str]) -> None:
    """Runs the test-map runner, whose own verdict doesn't count: a broken rule may outlast a duel's limit."""
    subprocess.run(command, cwd=REPO_ROOT, check=False)  # noqa: S603


def main(argv: list[str] | None = None) -> int:
    """Plays and judges the break `argv` names."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("broken", choices=sorted(BREAKS), help="the rule to break")
    broken = BREAKS[parser.parse_args(argv).broken]

    try:
        write_copy(MAPS, broken)
        duels = judge_log(build_parser().parse_args(["combat"]), play_copy(LOGS, _run))
    except (BreakError, CombatError, EffectiveRulesError, IniError, OSError) as error:
        print(f"combat_breaks: {error}", file=sys.stderr)
        return 2
    finally:
        shutil.rmtree(MAPS / COPY, ignore_errors=True)
    return 0 if is_caught(broken, duels) else 1


if __name__ == "__main__":
    sys.exit(main())
