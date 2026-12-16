"""Tests for tools/fidelity/combat.py: reading the case table and the log, the formula, and the verdicts."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "fidelity"))

from combat import (
    Case,
    CombatError,
    Expected,
    Measured,
    Outcome,
    burst_delays,
    expected,
    judge,
    parse_cases,
    parse_log,
)
from effective import EffectiveRules, EffectiveWeapon
from ini import parse_ini

RULES = """
[TRifleman]
Strength=125
Armor=none
Primary=TRifle
Secondary=TBurster

[TBurstGunner]
Primary=TBurster

[TScout]
Strength=110
Armor=none

[TTank]
Strength=400
Armor=heavy
Primary=TCannon

[TRifle]
Damage=15
ROF=20
Warhead=TBullets

[TCannon]
Damage=90
ROF=50
Warhead=TPierce

[TBurster]
Damage=10
ROF=30
Burst=3
Warhead=TBullets

[TBullets]
Verses=100%,80%,80%,50%,25%,10%,100%,10%,10%,100%,100%

[TPierce]
Verses=30%,40%,60%,80%,100%,100%,50%,100%,100%,100%,100%
"""

EXTRA = """
[TGunner]
Primary=TPlain

[TPlain]
Damage=90
ROF=50
Warhead=TSoft

[TSoft]
Spread=0

[TDuddy]
Primary=TDud

[TDud]
Damage=90
ROF=50
Warhead=TBlank

[TBlank]
Verses=0%,0%,0%,0%,0%,0%,0%,0%,0%,0%,0%

[TBreaker]
Primary=TBroken

[TBroken]
ROF=10
Warhead=TBullets
"""

TABLE = """
CombatCases = {
    -- a note
    { Name = "a_vs_b", Attacker = "a", Target = "b", Distance = 3 },
    { Name = "a_vs_c", Attacker = "a", Target = "c", Distance = 4 },
}
"""

LOG = """
TEST combat started
COMBAT a_vs_b hits=3 first=100 dead=160
COMBAT a_vs_c timeout hits=2
COMBAT done
"""

RIFLE_ON_RIFLEMAN = Case(name="rifle_vs_rifleman", attacker="TRifleman", target="TRifleman", distance=1)
RIFLE_ON_TANK = Case(name="rifle_vs_tank", attacker="TRifleman", target="TTank", distance=2)
BURSTER_ON_RIFLEMAN = Case(
    name="burster_vs_rifleman", attacker="TBurstGunner", target="TRifleman", distance=1
)
BURSTER_ON_SCOUT = Case(name="burster_vs_scout", attacker="TBurstGunner", target="TScout", distance=1)
CANNON_ON_RIFLEMAN = Case(name="cannon_vs_rifleman", attacker="TTank", target="TRifleman", distance=2)
CANNON_ON_WEAKLING = Case(name="cannon_vs_weakling", attacker="TTank", target="Weakling", distance=1)
GUNNER_ON_RIFLEMAN = Case(name="gunner_vs_rifleman", attacker="TGunner", target="TRifleman", distance=1)
DUDDY_ON_RIFLEMAN = Case(name="duddy_vs_rifleman", attacker="TDuddy", target="TRifleman", distance=1)
BREAKER_ON_RIFLEMAN = Case(name="breaker_vs_rifleman", attacker="TBreaker", target="TRifleman", distance=1)


def test_parse_cases_reads_two_cases_in_order() -> None:
    cases = parse_cases(TABLE)
    assert cases == [
        Case(name="a_vs_b", attacker="a", target="b", distance=3),
        Case(name="a_vs_c", attacker="a", target="c", distance=4),
    ]


@pytest.mark.parametrize(
    "line",
    [
        '{ Name = "a_vs_b", Attacker = "a", Target = "b", Distance = 3, Weapon = "Secondary" },',
        '{ Name = "a_vs_b", Attacker = "a", Distance = 3 },',
        '{ Name = "a_vs_b", Target = "b", Distance = 3 },',
        '{ Name = "a_vs_b", Attacker = "a", Target = "b" },',
        '{ Name = "a_vs_b", Attacker = "a", Target = "b", Distance = three },',
    ],
)
def test_parse_cases_rejects_a_case_line_with_a_missing_field(line: str) -> None:
    with pytest.raises(CombatError, match=r"line 2"):
        parse_cases(f"CombatCases = {{\n{line}\n}}\n")


@pytest.mark.parametrize(
    ("text", "pattern"),
    [
        (
            "CombatCases = {\n"
            '{ Name = "a_vs_b", Attacker = "a", Target = "b", Distance = 3 },\n'
            '{ Name = "a_vs_b", Attacker = "a", Target = "c", Distance = 4 },\n'
            "}\n",
            r"listed twice",
        ),
        ("CombatCases = {\n}\n", r"no case"),
    ],
)
def test_parse_cases_rejects_a_repeated_name_and_an_empty_table(text: str, pattern: str) -> None:
    with pytest.raises(CombatError, match=pattern):
        parse_cases(text)


def test_parse_log_reads_a_death_a_timeout_and_first_none() -> None:
    assert parse_log(LOG) == {
        "a_vs_b": Measured(hits=3, first=100, dead=160),
        "a_vs_c": Measured(hits=2, first=None, dead=None),
    }


def test_parse_log_ignores_lines_that_are_not_combat_reports() -> None:
    assert parse_log("COMBAT done\nTEST combat started\nLua says hi\n") == {}


@pytest.mark.parametrize(
    "line",
    [
        "COMBAT not a combat line",
        "COMBAT a_vs_b hits=two first=100 dead=160",
        "COMBAT a_vs_b hits=3 dead=160",
        "COMBAT a_vs_b first=100 dead=160",
    ],
)
def test_parse_log_rejects_a_malformed_combat_line(line: str) -> None:
    with pytest.raises(CombatError, match=r"not a combat line"):
        parse_log(line + "\n")


def test_parse_log_rejects_a_name_logged_twice() -> None:
    with pytest.raises(CombatError, match=r"logged twice"):
        parse_log("COMBAT a_vs_b hits=3 first=100 dead=160\nCOMBAT a_vs_b hits=4 first=90 dead=150\n")


def test_expected_rifle_on_rifleman_needs_nine_shots_over_160_ticks() -> None:
    assert expected(parse_ini(RULES), RIFLE_ON_RIFLEMAN, [5]) == Expected(shots=9, ticks=160)


def test_expected_rifle_on_tank_needs_400_shots_over_7980_ticks() -> None:
    assert expected(parse_ini(RULES), RIFLE_ON_TANK, [5]) == Expected(shots=400, ticks=7980)


def test_expected_cannon_on_rifleman_needs_five_shots_over_200_ticks() -> None:
    assert expected(parse_ini(RULES), CANNON_ON_RIFLEMAN, [5]) == Expected(shots=5, ticks=200)


def test_expected_burster_on_rifleman_with_one_burst_delay() -> None:
    assert expected(parse_ini(RULES), BURSTER_ON_RIFLEMAN, [5]) == Expected(shots=13, ticks=160)


def test_expected_burster_on_rifleman_with_two_burst_delays() -> None:
    assert expected(parse_ini(RULES), BURSTER_ON_RIFLEMAN, [2, 7]) == Expected(shots=13, ticks=156)


def test_expected_a_burst_cut_short_counts_the_delays_of_its_shots_in_order() -> None:
    # 110 / 10 = 11 shots: three whole bursts of 3 (each 2 + 7 within, then 30 to reload) and one shot
    # into the fourth, which comes the first delay, 2, after the burst's first shot.
    assert expected(parse_ini(RULES), BURSTER_ON_SCOUT, [2, 7]) == Expected(shots=11, ticks=3 * 39 + 2)


def test_expected_a_burst_cut_short_with_one_delay_for_every_shot() -> None:
    assert expected(parse_ini(RULES), BURSTER_ON_SCOUT, [5]) == Expected(shots=11, ticks=3 * 40 + 5)


def test_expected_a_one_shot_kill_expects_zero_ticks() -> None:
    rules = RULES + "\n[Weakling]\nStrength=20\nArmor=none\nPrimary=TCannon\n"
    assert expected(parse_ini(rules), CANNON_ON_WEAKLING, [5]) == Expected(shots=1, ticks=0)


@pytest.mark.parametrize("delays", [[], [1, 2, 3]])
def test_expected_rejects_a_wrong_number_of_burst_delays(delays: list[int]) -> None:
    with pytest.raises(CombatError, match=r"burst delays"):
        expected(parse_ini(RULES), BURSTER_ON_RIFLEMAN, delays)


def test_expected_reads_a_warhead_without_verses_as_all_100_percent() -> None:
    assert expected(parse_ini(RULES + EXTRA), GUNNER_ON_RIFLEMAN, [5]) == Expected(shots=2, ticks=50)


def test_expected_rejects_a_percentage_that_does_no_harm() -> None:
    with pytest.raises(CombatError, match=r"no harm"):
        expected(parse_ini(RULES + EXTRA), DUDDY_ON_RIFLEMAN, [5])


@pytest.mark.parametrize(
    ("case", "pattern"),
    [
        (Case(name="rifle_vs_nobody", attacker="TRifleman", target="Nobody", distance=1), r"Nobody"),
        (Case(name="cannon_vs_rifleman", attacker="TCannon", target="TRifleman", distance=1), r"Primary"),
        (BREAKER_ON_RIFLEMAN, r"Damage"),
    ],
)
def test_expected_rejects_a_missing_section_or_key(case: Case, pattern: str) -> None:
    with pytest.raises(CombatError, match=pattern):
        expected(parse_ini(RULES + EXTRA), case, [5])


def test_expected_rejects_a_bad_armor_name() -> None:
    rules = RULES + "\n[TNobody]\nStrength=50\nArmor=haunted\nPrimary=TRifle\n"
    case = Case(name="rifle_vs_nobody", attacker="TRifleman", target="TNobody", distance=1)
    with pytest.raises(CombatError, match=r"Armor"):
        expected(parse_ini(rules), case, [5])


def test_judge_reports_unplayed_when_nothing_was_measured() -> None:
    duel = judge(RIFLE_ON_TANK, Expected(shots=400, ticks=7980), None)
    assert duel.outcome is Outcome.UNPLAYED


def test_judge_reports_timeout_when_the_target_survived() -> None:
    duel = judge(RIFLE_ON_TANK, Expected(shots=400, ticks=7980), Measured(hits=399, first=100, dead=None))
    assert duel.outcome is Outcome.TIMEOUT


@pytest.mark.parametrize("hits", [0, 399, 401])
def test_judge_reports_hits_when_the_shot_count_is_wrong(hits: int) -> None:
    duel = judge(RIFLE_ON_TANK, Expected(shots=400, ticks=7980), Measured(hits=hits, first=100, dead=9000))
    assert duel.outcome is Outcome.HITS


def test_judge_passes_at_exactly_ten_percent_past_the_expected_time() -> None:
    duel = judge(RIFLE_ON_RIFLEMAN, Expected(shots=9, ticks=160), Measured(hits=9, first=100, dead=276))
    assert duel.outcome is Outcome.PASS


def test_judge_reports_time_just_past_the_tolerance() -> None:
    duel = judge(RIFLE_ON_RIFLEMAN, Expected(shots=9, ticks=160), Measured(hits=9, first=100, dead=277))
    assert duel.outcome is Outcome.TIME


def test_judge_passes_one_tick_late_on_a_zero_tick_expectation() -> None:
    duel = judge(CANNON_ON_WEAKLING, Expected(shots=1, ticks=0), Measured(hits=1, first=50, dead=51))
    assert duel.outcome is Outcome.PASS


def test_judge_reports_time_two_ticks_late_on_a_zero_tick_expectation() -> None:
    duel = judge(CANNON_ON_WEAKLING, Expected(shots=1, ticks=0), Measured(hits=1, first=50, dead=52))
    assert duel.outcome is Outcome.TIME


def test_burst_delays_reads_our_weapons_list() -> None:
    rules = EffectiveRules(
        actors={}, weapons={"tburster": EffectiveWeapon(fields={"BurstDelays": "2, 7"}, warheads={})}
    )
    assert burst_delays(rules, "TBurster") == [2, 7]


def test_burst_delays_needs_a_weapon_of_ours() -> None:
    with pytest.raises(CombatError, match=r"no weapon TBurster"):
        burst_delays(EffectiveRules(actors={}, weapons={}), "TBurster")


def test_burst_delays_must_be_ticks() -> None:
    rules = EffectiveRules(
        actors={}, weapons={"tburster": EffectiveWeapon(fields={"BurstDelays": "2, x"}, warheads={})}
    )
    with pytest.raises(CombatError, match=r"not a list of ticks"):
        burst_delays(rules, "TBurster")
