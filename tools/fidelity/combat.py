"""Combat checks: the duels the combat test map played, against the time the game's own formula gives.

The map (`mods/yr/maps/test/combat/`) logs, for each case of its `cases.lua`, how often its target was
hit and the ticks of the first hit and of its death. This module reads both, works out from the game's
files how many shots each target takes and how long they take from the first to the last, and judges
every case (docs/design/fidelity-harness.md, "The combat checks", D-132). The expected and measured
numbers come from the game's files and each case names a pair of its types, so every duel goes to the
private listing only; the committed report tallies the outcomes and says whether enough duels time a
reload (D-130).
"""

from __future__ import annotations

import enum
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeVar

from conversions import ConversionError, armor, frames_to_ticks, ini_bool, integer, versus
from effective import EffectiveRules
from ini import IniFile

_T = TypeVar("_T")

WEAPON_KEY = "Primary"
"""The key of the attacker's section that names the weapon it fires in a duel. An attack order fires every
armament that can hit the target, so a case belongs in the table only when the first alone can; the hits
of another would make it fail as `hits` (D-132)."""

PERCENT = 100
TOLERANCE_PERCENT = 10
"""How far the measured time may stray from the expected one (PLAN.md, M5)."""

TYPE_LISTS = ("InfantryTypes", "VehicleTypes", "AircraftTypes", "BuildingTypes")
"""The game's lists of its types, in the spelling that tells a type's section from any other."""

TIMED_DUELS = 40
"""The duels that have to pass, by PLAN.md's bar for M5. One that says nothing of its weapon's reload isn't
timed by the game's formula, so it doesn't count."""

MIN_TOLERANCE_TICKS = 1
"""One tick either way always passes: ten percent of an expectation under ten ticks rounds down to none,
and a tick is the measure's own grain."""

CASE_PATTERN = re.compile(
    r'^\s*\{\s*Name = "(?P<name>\w+)", Attacker = "(?P<attacker>\w+)", Target = "(?P<target>\w+)", '
    r"Distance = (?P<distance>[0-9]+) \},?\s*$"
)
"""The one form a case of `cases.lua` takes; the reader accepts nothing else, so a typo fails loudly."""

DEATH_PATTERN = re.compile(
    r"^COMBAT (?P<name>\w+) hits=(?P<hits>[0-9]+) first=(?P<first>[0-9]+|none) dead=(?P<dead>[0-9]+)$"
)
TIMEOUT_PATTERN = re.compile(r"^COMBAT (?P<name>\w+) timeout hits=(?P<hits>[0-9]+)$")
COMBAT_PREFIX = "COMBAT "
COMBAT_DONE = "COMBAT done"


class CombatError(ValueError):
    """A case table, log or rule the combat checks cannot read."""


class Outcome(enum.Enum):
    """How one duel came out against the formula."""

    PASS = "pass"  # noqa: S105 (a verdict, not a password)
    HITS = "hits"  # The target took a different number of hits from the shots the formula needs.
    TIME = "time"  # The right number of hits, over a time outside the tolerance.
    TIMEOUT = "timeout"  # The target outlived the map's limit, or the attacker died first.
    UNPLAYED = "unplayed"  # The log has no line for the case.


@dataclass(frozen=True)
class Case:
    """One duel of the case table."""

    name: str
    attacker: str
    target: str
    distance: int


@dataclass(frozen=True)
class Measured:
    """What the map logged for one case; `first` and `dead` are None on a timeout."""

    hits: int
    first: int | None
    dead: int | None


@dataclass(frozen=True)
class Expected:
    """The formula's shots to kill, the ticks from the first shot to the last, and how many of the pauses
    between them are the weapon's reload; the others are our own gaps between the shots of a burst."""

    shots: int
    ticks: int
    reloads: int

    @property
    def timed(self) -> bool:
        """Whether the duel times the weapon's reload: one that its first burst ends says nothing of it."""
        return self.reloads > 0


@dataclass(frozen=True)
class Duel:
    """A judged case. All of it is private: the case names a pair of the game's types, and `expected` and
    `measured` hold its numbers (D-130)."""

    case: Case
    outcome: Outcome
    expected: Expected
    measured: Measured | None


def parse_cases(text: str) -> list[Case]:
    """Read `cases.lua`: every line that opens with `{` must match CASE_PATTERN; names are unique."""
    cases: list[Case] = []
    names: set[str] = set()
    for n, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped.startswith("{"):
            continue
        match = CASE_PATTERN.fullmatch(stripped)
        if match is None:
            raise CombatError(f"cases.lua line {n}: not a case: {stripped}")
        data = match.groupdict()
        name = data["name"]
        if name in names:
            raise CombatError(f"cases.lua line {n}: case {name} is listed twice")
        names.add(name)
        cases.append(
            Case(
                name=name,
                attacker=data["attacker"],
                target=data["target"],
                distance=int(data["distance"]),
            )
        )
    if not cases:
        raise CombatError("cases.lua lists no case")
    return cases


def parse_log(text: str) -> dict[str, Measured]:
    """Read the `COMBAT` lines of a lua.log by case name; other lines are skipped. A log without the line that
    ends them is of a game that was cut short, and refused."""
    results: dict[str, Measured] = {}
    lines = [line.strip() for line in text.splitlines()]
    if COMBAT_DONE not in lines:
        raise CombatError(f"lua.log: no line says {COMBAT_DONE}: the game ended before its duels did")

    for stripped in lines:
        if not stripped.startswith(COMBAT_PREFIX) or stripped == COMBAT_DONE:
            continue
        name, measured = _combat_line(stripped)
        if name in results:
            raise CombatError(f"lua.log: case {name} is logged twice")
        results[name] = measured
    return results


def _combat_line(line: str) -> tuple[str, Measured]:
    """One `COMBAT` line's case name and measurement."""
    death = DEATH_PATTERN.fullmatch(line)
    if death is not None:
        first = death["first"]
        return death["name"], Measured(
            int(death["hits"]), None if first == "none" else int(first), int(death["dead"])
        )
    timeout = TIMEOUT_PATTERN.fullmatch(line)
    if timeout is not None:
        return timeout["name"], Measured(int(timeout["hits"]), None, None)
    raise CombatError(f"lua.log: not a combat line: {line}")


def _section_text(rules: IniFile, section_name: str, key: str) -> str | None:
    """A key's text, None when the section lacks the key; a missing section is an error."""
    section = rules.section(section_name)
    if section is None:
        raise CombatError(f"no section [{section_name}] in the game's rules")
    value = section.get(key)
    return None if value is None else value.text


def _value(rules: IniFile, section_name: str, key: str) -> str:
    """A key's text, which must be there."""
    text = _section_text(rules, section_name, key)
    if text is None:
        raise CombatError(f"[{section_name}] has no {key}")
    return text


def _converted(section_name: str, key: str, text: str, conversion: Callable[[str], _T]) -> _T:
    """A value through the importer's conversion, its error naming where it came from."""
    try:
        return conversion(text)
    except ConversionError as error:
        raise CombatError(f"[{section_name}] {key}: {error}") from error


def _type_name(rules: IniFile, name: str) -> str:
    """The game's spelling of the type an actor of ours is named for. A warhead may share a type's name but
    for the case of its letters, which the name of our actor, all in lower case, doesn't tell."""
    for list_name in TYPE_LISTS:
        for type_name in rules.type_list(list_name):
            if type_name.casefold() == name.casefold():
                return type_name
    return name


def weapon_of(rules: IniFile, case: Case) -> str:
    """The name of the game's weapon the case's attacker fires: its section's `WEAPON_KEY`."""
    return _value(rules, _type_name(rules, case.attacker), WEAPON_KEY)


def burst_delays(effective: EffectiveRules, weapon: str) -> list[int]:
    """Our weapon's ticks between the shots of a burst, which the game's files don't give.

    Our weapons carry the game's names, so `weapon` names ours too.
    """
    ours = effective.weapons.get(weapon.lower())
    text = None if ours is None else ours.fields.get("BurstDelays")
    if not isinstance(text, str):
        raise CombatError(f"our rules have no weapon {weapon} with BurstDelays")
    try:
        return [int(part) for part in text.split(",")]
    except ValueError as error:
        raise CombatError(f"weapon {weapon}: BurstDelays is not a list of ticks: {text}") from error


def check_fired(effective: EffectiveRules, case: Case, weapon: str) -> None:
    """Refuse a case whose attacker doesn't fire `weapon` in our rules: the game's numbers for it would say
    nothing of what ours fires instead.

    The armaments of an elite unit, or of one that has deployed, are named primary too. A duel's attacker
    has just been made, so only those count that are on while no condition is granted.
    """
    traits = effective.actors.get(case.attacker.lower())
    if traits is None:
        raise CombatError(f"{case.name}: our rules have no actor {case.attacker}")

    fired = []
    for key, fields in traits.items():
        in_use = fields.get("Name") == "primary" and fields.get("$enabled") == "True"
        armed_with = fields.get("Weapon")
        if key.split("@")[0] == "Armament" and in_use and isinstance(armed_with, str):
            fired.append(armed_with.lower())

    if weapon.lower() not in fired:
        others = ", ".join(sorted(fired)) or "nothing"
        raise CombatError(f"{case.name}: {case.attacker} fires {others}, not {weapon}")


def _shots(rules: IniFile, case: Case, weapon: str) -> int:
    """How many shots of `weapon` fell the case's target. A parasite's bite kills a soldier at once, whatever
    its damage is (D-132)."""
    warhead = _value(rules, weapon, "Warhead")
    if ini_bool(_section_text(rules, warhead, "Parasite") or "") and _is_soldier(rules, case.target):
        return 1
    target = _type_name(rules, case.target)
    strength = _converted(target, "Strength", _value(rules, target, "Strength"), integer)
    return -(-strength // _per_shot(rules, case, weapon, warhead))


def _is_soldier(rules: IniFile, name: str) -> bool:
    return name.casefold() in (soldier.casefold() for soldier in rules.type_list("InfantryTypes"))


def _per_shot(rules: IniFile, case: Case, weapon: str, warhead: str) -> int:
    """The harm one shot of `weapon` does to the case's target: its Damage times the Verses of its armor."""
    damage = _converted(weapon, "Damage", _value(rules, weapon, "Damage"), integer)
    target = _type_name(rules, case.target)
    target_armor = _converted(target, "Armor", _value(rules, target, "Armor"), armor)
    verses_text = _section_text(rules, warhead, "Verses")
    percentage = (
        PERCENT if verses_text is None else _converted(warhead, "Verses", verses_text, versus)[target_armor]
    )
    if percentage == 0:
        raise CombatError(f"{case.name}: the weapon does no harm to the target's armor")
    return max(1, damage * percentage // PERCENT)


def _pauses(shots: int, burst: int, rof: int, burst_delays: Sequence[int]) -> tuple[int, int]:
    """The ticks from the first of `shots` shots to the last, and how many of the pauses between them are
    the reload, as the engine's Armament fires them: the shots of a burst are its delays apart, and the
    next burst comes the reload after the last of them. A gap as long as the reload reloads the weapon as
    well, so the burst starts again after it and the weapon never gets to its reload."""
    reload = max(1, rof)
    ticks, reloads, left = 0, 0, burst
    for _ in range(shots - 1):
        left -= 1
        if left == 0:
            ticks += reload
            reloads += 1
            left = burst
            continue

        gap = burst_delays[0] if len(burst_delays) == 1 else burst_delays[burst - left - 1]
        ticks += gap
        if gap >= reload:
            left = burst
    return ticks, reloads


def expected(rules: IniFile, case: Case, burst_delays: Sequence[int]) -> Expected:
    """The formula's numbers for one case; `burst_delays` is our weapon's, which the game's files lack."""
    weapon = weapon_of(rules, case)
    burst_text = _section_text(rules, weapon, "Burst")
    burst = 1 if burst_text is None else _converted(weapon, "Burst", burst_text, integer)
    if not burst_delays or (burst > 1 and len(burst_delays) not in (1, burst - 1)):
        raise CombatError(f"{case.name}: {len(burst_delays)} burst delays for a burst of {burst}")
    rof = _converted(weapon, "ROF", _value(rules, weapon, "ROF"), frames_to_ticks)
    shots = _shots(rules, case, weapon)
    ticks, reloads = _pauses(shots, max(1, burst), rof, burst_delays)
    return Expected(shots, ticks, reloads)


def judge(case: Case, expectation: Expected, measured: Measured | None) -> Duel:
    """Judge one case against its expectation."""
    if measured is None:
        return Duel(case, Outcome.UNPLAYED, expectation, measured)
    if measured.dead is None:
        return Duel(case, Outcome.TIMEOUT, expectation, measured)
    if measured.hits != expectation.shots or measured.first is None:
        return Duel(case, Outcome.HITS, expectation, measured)

    time = measured.dead - measured.first
    tolerance = max(MIN_TOLERANCE_TICKS, expectation.ticks * TOLERANCE_PERCENT // PERCENT)
    outcome = Outcome.PASS if abs(time - expectation.ticks) <= tolerance else Outcome.TIME
    return Duel(case, outcome, expectation, measured)
