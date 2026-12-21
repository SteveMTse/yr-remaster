"""Tests for tools/fidelity/combat.py: reading the case table and the log, the formula, and the verdicts."""

from __future__ import annotations

import pathlib
import re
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
    check_fired,
    expected,
    judge,
    parse_cases,
    parse_log,
)
from effective import EffectiveRules, EffectiveWeapon, FieldValue
from ini import parse_ini

RULES = """
[TRifleman]
Strength=129
Armor=none
Primary=TRifle
Secondary=TBurster

[TBurstGunner]
Primary=TBurster

[TScout]
Strength=110
Armor=none

[TTank]
Strength=410
Armor=heavy
Primary=TCannon

[TRifle]
Damage=13
ROF=17
Warhead=TBullets

[TCannon]
Damage=90
ROF=50
Warhead=TPierce

[TBurster]
Damage=10
ROF=31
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

[TArcer]
Primary=TArc

[TArc]
Damage=20
ROF=50
Burst=2
Warhead=TSoft
"""

PARASITE = """
[InfantryTypes]
1=trifleman

[THound]
Primary=TFangs

[TFangs]
Damage=60
ROF=25
Warhead=TGrip

[TGrip]
Parasite=yes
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
ARCER_ON_SCOUT = Case(name="arcer_vs_scout", attacker="TArcer", target="TScout", distance=1)
HOUND_ON_RIFLEMAN = Case(name="hound_vs_rifleman", attacker="THound", target="TRifleman", distance=1)
HOUND_ON_TANK = Case(name="hound_vs_tank", attacker="THound", target="TTank", distance=1)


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


@pytest.mark.parametrize("text", ["", "COMBAT a_vs_b hits=3 first=100 dead=160\nFatal Lua Error: tired\n"])
def test_parse_log_refuses_a_game_that_was_cut_short(text: str) -> None:
    with pytest.raises(CombatError, match=r"no line says COMBAT done"):
        parse_log(text)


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
        parse_log(f"{line}\nCOMBAT done\n")


def test_parse_log_rejects_a_name_logged_twice() -> None:
    lines = (
        "COMBAT a_vs_b hits=3 first=100 dead=160",
        "COMBAT a_vs_b hits=4 first=90 dead=150",
        "COMBAT done",
    )
    with pytest.raises(CombatError, match=r"logged twice"):
        parse_log("\n".join(lines))


def test_expected_rifle_on_rifleman_needs_ten_shots_over_153_ticks() -> None:
    assert expected(parse_ini(RULES), RIFLE_ON_RIFLEMAN, [5]) == Expected(shots=10, ticks=153, reloads=9)


def test_expected_rifle_on_tank_needs_410_shots_over_6953_ticks() -> None:
    assert expected(parse_ini(RULES), RIFLE_ON_TANK, [5]) == Expected(shots=410, ticks=6953, reloads=409)


def test_expected_cannon_on_rifleman_needs_five_shots_over_200_ticks() -> None:
    assert expected(parse_ini(RULES), CANNON_ON_RIFLEMAN, [5]) == Expected(shots=5, ticks=200, reloads=4)


def test_expected_burster_on_rifleman_with_one_burst_delay() -> None:
    assert expected(parse_ini(RULES), BURSTER_ON_RIFLEMAN, [5]) == Expected(shots=13, ticks=164, reloads=4)


def test_expected_burster_on_rifleman_with_two_burst_delays() -> None:
    assert expected(parse_ini(RULES), BURSTER_ON_RIFLEMAN, [2, 7]) == Expected(13, ticks=160, reloads=4)


def test_expected_a_burst_cut_short_counts_the_delays_of_its_shots_in_order() -> None:
    # 110 / 10 = 11 shots: three whole bursts of 3 (each 2 + 7 within, then 31 to reload) and one shot
    # into the fourth, which comes the first delay, 2, after the burst's first shot.
    assert expected(parse_ini(RULES), BURSTER_ON_SCOUT, [2, 7]) == Expected(11, ticks=3 * 40 + 2, reloads=3)


def test_expected_a_burst_cut_short_with_one_delay_for_every_shot() -> None:
    assert expected(parse_ini(RULES), BURSTER_ON_SCOUT, [5]) == Expected(11, ticks=3 * 41 + 5, reloads=3)


def test_expected_a_burst_without_gaps_takes_its_reloads_alone() -> None:
    assert expected(parse_ini(RULES), BURSTER_ON_SCOUT, [0]) == Expected(shots=11, ticks=3 * 31, reloads=3)


# The arc's six shots on the scout (110 / 20), two to a burst: five pauses between them.
@pytest.mark.parametrize("reload", [75, 60, 50, 1])
def test_expected_a_gap_as_long_as_the_reload_starts_the_burst_again(reload: int) -> None:
    """The engine loads the whole burst once a reload's time has passed since the last shot, so the weapon
    fires a gap apart for ever, and its reload shows nowhere."""
    rules = parse_ini(
        (RULES + EXTRA).replace("[TArc]\nDamage=20\nROF=50", f"[TArc]\nDamage=20\nROF={reload}")
    )
    assert expected(rules, ARCER_ON_SCOUT, [75]) == Expected(shots=6, ticks=5 * 75, reloads=0)


def test_expected_a_gap_a_tick_short_of_the_reload_leaves_the_burst_to_end() -> None:
    assert expected(parse_ini(RULES + EXTRA), ARCER_ON_SCOUT, [49]) == Expected(
        shots=6, ticks=3 * 49 + 2 * 50, reloads=2
    )


@pytest.mark.parametrize(
    ("delays", "ticks"),
    [
        pytest.param([2, 31], 5 * 2 + 5 * 31, id="after-the-second-shot"),
        pytest.param([31, 2], 10 * 31, id="after-the-first-so-that-the-second-delay-never-comes"),
    ],
)
def test_expected_a_burst_starts_again_where_the_long_gap_is(delays: list[int], ticks: int) -> None:
    assert expected(parse_ini(RULES), BURSTER_ON_SCOUT, delays) == Expected(shots=11, ticks=ticks, reloads=0)


def test_expected_a_one_shot_kill_expects_zero_ticks() -> None:
    rules = RULES + "\n[Weakling]\nStrength=20\nArmor=none\nPrimary=TCannon\n"
    assert expected(parse_ini(rules), CANNON_ON_WEAKLING, [5]) == Expected(shots=1, ticks=0, reloads=0)


def test_expected_a_parasite_kills_a_soldier_with_its_first_bite() -> None:
    assert expected(parse_ini(RULES + PARASITE), HOUND_ON_RIFLEMAN, [5]) == Expected(1, ticks=0, reloads=0)


def test_expected_a_parasite_bites_anything_else_as_often_as_its_damage_takes() -> None:
    assert expected(parse_ini(RULES + PARASITE), HOUND_ON_TANK, [5]) == Expected(7, ticks=150, reloads=6)


def test_expected_a_soldier_falls_at_once_to_nothing_but_a_parasite() -> None:
    rules = RULES + PARASITE.replace("Parasite=yes", "Parasite=no")
    assert expected(parse_ini(rules), HOUND_ON_RIFLEMAN, [5]) == Expected(3, ticks=50, reloads=2)


@pytest.mark.parametrize("list_name", ["InfantryTypes", "VehicleTypes", "AircraftTypes", "BuildingTypes"])
@pytest.mark.parametrize(("attacker", "target"), [("toxin", "TScout"), ("TRifleman", "toxin")])
def test_expected_tells_a_type_from_a_warhead_that_only_its_case_tells_apart(
    list_name: str, attacker: str, target: str
) -> None:
    rules = (
        RULES
        + f"""
[{list_name}]
1=TOXIN

[TOXIN]
Strength=110
Armor=none
Primary=TRifle

[Toxin]
Verses=1%,1%,1%,1%,1%,1%,1%,1%,1%,1%,1%
"""
    )
    case = Case(name=f"{attacker}_vs_{target}", attacker=attacker, target=target, distance=1)
    assert expected(parse_ini(rules), case, [5]) == Expected(shots=9, ticks=136, reloads=8)


@pytest.mark.parametrize("delays", [[], [1, 2, 3]])
def test_expected_rejects_a_wrong_number_of_burst_delays(delays: list[int]) -> None:
    with pytest.raises(CombatError, match=r"burst delays"):
        expected(parse_ini(RULES), BURSTER_ON_RIFLEMAN, delays)


def test_expected_reads_a_warhead_without_verses_as_all_100_percent() -> None:
    assert expected(parse_ini(RULES + EXTRA), GUNNER_ON_RIFLEMAN, [5]) == Expected(2, ticks=50, reloads=1)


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


def test_expected_counts_a_shot_that_rounds_to_no_harm_as_one_point() -> None:
    rules = (
        RULES
        + """
[TPeaShooter]
Primary=TPea

[TPea]
Damage=1
ROF=21
Warhead=TBullets

[TMidge]
Strength=5
Armor=heavy
"""
    )
    case = Case(name="pea_vs_midge", attacker="TPeaShooter", target="TMidge", distance=1)
    assert expected(parse_ini(rules), case, [5]) == Expected(shots=5, ticks=84, reloads=4)


def test_expected_counts_a_reload_of_zero_as_one_tick() -> None:
    rules = (
        RULES
        + """
[TSpammer]
Primary=TSpam

[TSpam]
Damage=100
ROF=0
Warhead=TBullets

[TWall]
Strength=300
Armor=none
"""
    )
    case = Case(name="spammer_vs_wall", attacker="TSpammer", target="TWall", distance=1)
    assert expected(parse_ini(rules), case, [5]) == Expected(shots=3, ticks=2, reloads=2)


def test_only_a_duel_that_outlasts_a_reload_is_timed() -> None:
    assert Expected(shots=1, ticks=0, reloads=0).timed is False
    assert Expected(shots=2, ticks=5, reloads=0).timed is False
    assert Expected(shots=2, ticks=50, reloads=1).timed is True


def test_judge_reports_unplayed_when_nothing_was_measured() -> None:
    duel = judge(RIFLE_ON_TANK, Expected(shots=410, ticks=6953, reloads=409), None)
    assert duel.outcome is Outcome.UNPLAYED


def test_judge_reports_timeout_when_the_target_survived() -> None:
    duel = judge(
        RIFLE_ON_TANK, Expected(shots=410, ticks=6953, reloads=409), Measured(hits=409, first=100, dead=None)
    )
    assert duel.outcome is Outcome.TIMEOUT


@pytest.mark.parametrize("hits", [0, 409, 411])
def test_judge_reports_hits_when_the_shot_count_is_wrong(hits: int) -> None:
    duel = judge(
        RIFLE_ON_TANK, Expected(shots=410, ticks=6953, reloads=409), Measured(hits=hits, first=100, dead=7053)
    )
    assert duel.outcome is Outcome.HITS


def test_judge_passes_at_exactly_ten_percent_past_the_expected_time() -> None:
    duel = judge(
        RIFLE_ON_RIFLEMAN, Expected(shots=5, ticks=200, reloads=4), Measured(hits=5, first=100, dead=320)
    )
    assert duel.outcome is Outcome.PASS


def test_judge_reports_time_just_past_the_tolerance() -> None:
    duel = judge(
        RIFLE_ON_RIFLEMAN, Expected(shots=5, ticks=200, reloads=4), Measured(hits=5, first=100, dead=321)
    )
    assert duel.outcome is Outcome.TIME


def test_judge_passes_at_exactly_ten_percent_short_of_the_expected_time() -> None:
    duel = judge(
        RIFLE_ON_RIFLEMAN, Expected(shots=5, ticks=200, reloads=4), Measured(hits=5, first=100, dead=280)
    )
    assert duel.outcome is Outcome.PASS


def test_judge_reports_time_for_a_duel_that_ends_too_early() -> None:
    duel = judge(
        RIFLE_ON_RIFLEMAN, Expected(shots=5, ticks=200, reloads=4), Measured(hits=5, first=100, dead=279)
    )
    assert duel.outcome is Outcome.TIME


def test_judge_passes_one_tick_late_on_a_zero_tick_expectation() -> None:
    duel = judge(
        CANNON_ON_WEAKLING, Expected(shots=1, ticks=0, reloads=0), Measured(hits=1, first=50, dead=51)
    )
    assert duel.outcome is Outcome.PASS


def test_judge_reports_time_two_ticks_late_on_a_zero_tick_expectation() -> None:
    duel = judge(
        CANNON_ON_WEAKLING, Expected(shots=1, ticks=0, reloads=0), Measured(hits=1, first=50, dead=52)
    )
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


def rifleman_with(traits: dict[str, dict[str, FieldValue]]) -> EffectiveRules:
    """Our rules with RIFLE_ON_RIFLEMAN's attacker alone, and these traits on it."""
    return EffectiveRules(actors={"trifleman": traits}, weapons={})


def armament(weapon: str, *, name: str = "primary", enabled: bool = True) -> dict[str, FieldValue]:
    """An armament's fields as the engine's utility prints them, on or off while no condition is granted."""
    return {"$enabled": str(enabled), "Name": name, "Weapon": weapon}


def test_an_attacker_that_fires_the_games_weapon_passes_whatever_the_letters_case() -> None:
    check_fired(rifleman_with({"Armament@primary": armament("TRIFLE")}), RIFLE_ON_RIFLEMAN, "TRifle")


def test_a_unit_as_it_is_made_fires_the_weapon_that_counts() -> None:
    plain, elite = armament("TRifle"), armament("TOther", enabled=False)
    check_fired(rifleman_with({"Armament": plain, "Armament@elite": elite}), RIFLE_ON_RIFLEMAN, "TRifle")


def test_the_weapon_of_an_elite_unit_alone_is_refused() -> None:
    plain, elite = armament("TOther"), armament("TRifle", enabled=False)
    with pytest.raises(CombatError, match="TRifleman fires tother, not TRifle"):
        check_fired(rifleman_with({"Armament": plain, "Armament@elite": elite}), RIFLE_ON_RIFLEMAN, "TRifle")


def test_an_attacker_that_fires_another_weapon_is_refused() -> None:
    with pytest.raises(CombatError, match="TRifleman fires tother, not TRifle"):
        check_fired(rifleman_with({"Armament@primary": armament("TOther")}), RIFLE_ON_RIFLEMAN, "TRifle")


@pytest.mark.parametrize(
    ("trait", "name"), [("Armament@garrison", "garrison"), ("AmbientSound@primary", "primary")]
)
def test_only_a_primary_armament_counts(trait: str, name: str) -> None:
    rules = rifleman_with({trait: armament("TRifle", name=name)})
    with pytest.raises(CombatError, match="TRifleman fires nothing, not TRifle"):
        check_fired(rules, RIFLE_ON_RIFLEMAN, "TRifle")


def test_an_attacker_our_rules_lack_is_refused() -> None:
    with pytest.raises(CombatError, match="our rules have no actor TRifleman"):
        check_fired(EffectiveRules(actors={}, weapons={}), RIFLE_ON_RIFLEMAN, "TRifle")


COMBAT_MAP = pathlib.Path(__file__).resolve().parents[2] / "mods" / "yr" / "maps" / "test" / "combat"


def test_the_committed_table_fits_the_maps_arenas() -> None:
    cases = parse_cases((COMBAT_MAP / "cases.lua").read_text(encoding="utf-8"))
    script = (COMBAT_MAP / "combat.lua").read_text(encoding="utf-8")
    columns, rows = (
        int(number) for number in re.findall(r"^Arena(?:Columns|Rows) = ([0-9]+)", script, re.MULTILINE)
    )
    assert 40 <= len(cases) <= columns * rows


def test_every_committed_case_is_named_after_its_pair() -> None:
    for case in parse_cases((COMBAT_MAP / "cases.lua").read_text(encoding="utf-8")):
        assert case.name == f"{case.attacker}_vs_{case.target}"
