"""Tests for tools/testmaps/play_mission.py: what leads to a mission's goals and end, and the played copy."""

from __future__ import annotations

import pathlib
import re
import sys
from typing import Any

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "testmaps"))
sys.path.insert(0, str(ROOT / "tools" / "import"))

import build_missions  # noqa: E402
import play_mission as p  # noqa: E402
import run_test_map  # noqa: E402
import triggers_dump  # noqa: E402


def trigger(
    *actions: dict[str, Any],
    events: tuple[dict[str, Any], ...] = (),
    linked: str | None = None,
    sleeps: bool = False,
) -> dict[str, Any]:
    return {
        "house": "Us",
        "linked": linked,
        "disabled": sleeps,
        "difficulties": ["easy", "medium", "hard"],
        "events": list(events),
        "actions": list(actions),
    }


def tags(*triggers: str, repeat: str = "once") -> dict[str, dict[str, str]]:
    return {f"T_{name}": {"trigger": name, "repeat": repeat} for name in triggers}


def variable(change: str, number: int) -> dict[str, Any]:
    return {"event": f"local-{change}", "local": number}


SOON = {"event": "time-elapsed", "seconds": 9}
TIMER = {"event": "mission-timer-expired"}
WAKE = {"action": "enable-trigger", "trigger": "ASKED"}
FORCE = {"action": "force-trigger", "trigger": "ASKED"}
WIN = {"action": "win", "house": "Us"}
LOSE = {"action": "lose", "house": "Us"}
DUMP: dict[str, Any] = {
    "basic": {"Player": "Us"},
    "houses": {
        "Us": {"country": "Us", "player": True},
        "Friends": {"country": "Friends", "player": True},
        "Them There": {"country": "THEM", "player": False},
    },
    "variables": {"7": {"name": "is up", "set": True}, "8": {"name": "is down", "set": False}},
    "teams": {"HELP": {"script": "ARRIVES"}, "IDLERS": {"script": None}},
    "tags": {**tags("COMES", repeat="always"), **tags("WAKES", "WON", "LOST")},
    "scripts": {
        "ARRIVES": {"steps": [{"step": "guard"}, {"step": "change-script", "script": "CLEARS"}]},
        "CLEARS": {"steps": [{"step": "clear-local", "local": 5}]},
    },
    "triggers": {
        "SPARE": trigger({"action": "enable-trigger", "trigger": "LOST"}),
        "COMES": trigger(
            {"action": "enable-trigger", "trigger": "WAKES"},
            events=({"event": "entered-by", "house": "Them"},),
            linked="SETS",
        ),
        "WAKES": trigger({"action": "enable-trigger", "trigger": "WON"}),
        "WON": trigger(
            WIN,
            {"action": "force-trigger", "trigger": "WAKES"},
            events=({"event": "local-set", "local": 3},),
        ),
        "SETS": trigger(
            {"action": "set-local", "local": 3}, events=({"event": "type-gone", "type": "TBARN"},)
        ),
        "SETS_ANOTHER": trigger({"action": "set-local", "local": 4}),
        "LOST": trigger(LOSE, events=({"event": "destroyed"},)),
    },
    "missing": {},
}


def goals(*lines: str) -> str:
    """A mission.yaml with a goal for each line, which says what marks it."""
    marks = "".join(f"\t\t\tgoal-{i}:\n\t\t\t\tText: csf-x\n\t\t\t\t{line}\n" for i, line in enumerate(lines))
    return f"Player@Us:\n\tX:\n\nWorld:\n\tMissionGoals:\n\t\tGoals:\n{marks}"


def test_what_leads_to_a_trigger_is_followed_back_over_what_wakes_it_and_over_variables() -> None:
    """Also where triggers lead to each other in a ring. A link leads to nothing: it only shares a tag."""
    assert p.leading_to(DUMP, ["WON"]) == ["COMES", "WAKES", "WON", "SETS"]
    assert p.leading_to(DUMP, ["LOST"]) == ["SPARE", "LOST"]
    assert p.leading_to(DUMP, ["SETS"]) == ["SETS"]


def test_an_end_is_what_wins_or_loses_by_itself() -> None:
    assert p.ending(DUMP, "wins") == ["WON"]
    assert p.ending(DUMP, "loses") == ["LOST"]


def goal(given: tuple[str, ...] = (), reached: tuple[str, ...] = (), required: bool = True) -> p.Goal:
    return p.Goal(given, reached, required)


def test_a_goal_is_marked_by_what_gives_it_and_then_by_what_reaches_it() -> None:
    """Each id is trimmed, as the engine trims it."""
    text = goals(
        "ReachedBy: A ,B",
        "GivenBy: C\n\t\t\t\tReachedBy: D",
        "GivenBy: E\n\t\t\t\tIsRequired: False",
        "IsRequired: true",
    )
    assert p.goals_of(text) == [
        goal(reached=("A", "B")),
        goal(("C",), ("D",)),
        goal(("E",), required=False),
        goal(),
    ]
    assert p.goals_of("World:\n\tX:\n") == []


def test_a_win_comes_by_way_of_each_goal_that_the_mission_can_give() -> None:
    """Not of what can't spring, nor of what is the win itself. A loss has no goals."""
    able = {"COMES", "SETS", "WON"}
    marks = [goal(("COMES", "HARDER")), goal(("HARDER",)), goal(reached=("WON",)), goal(("SETS", "WON"))]
    assert p.stages(DUMP, "wins", marks, able) == [p.Stage(("COMES",)), p.Stage(("SETS",)), p.Stage(("WON",))]
    assert p.stages(DUMP, "loses", marks, able) == [p.Stage(("LOST",))]


def test_a_goal_that_the_player_neednt_reach_isnt_missed() -> None:
    """Where it shows that goal to be reached, it counts only if the goal was given. Reaching a goal that this
    difficulty never gives is no stage, as the game counts only a goal that it gave as reached."""
    able = {"COMES", "SETS", "WAKES", "WON"}
    marks = [goal(("COMES",), ("SETS",), required=False), goal(reached=("WAKES",), required=False)]
    assert p.stages(DUMP, "wins", marks, able) == [
        p.Stage(("COMES",), optional=True),
        p.Stage(("SETS",), optional=True, given=1),
        p.Stage(("WAKES",), optional=True),
        p.Stage(("WON",)),
    ]
    assert p.stages(DUMP, "wins", [goal(("COMES",), ("SETS",))], able)[1] == p.Stage(("SETS",))
    never_given = [goal(("HARDER",), ("SETS",), required=False)]
    assert p.stages(DUMP, "wins", never_given, able) == [p.Stage(("WON",))]
    assert p.stages(DUMP, "wins", [goal(("HARDER",), ("SETS",))], able) == [p.Stage(("WON",))]


@pytest.mark.parametrize(
    ("asked", "others", "springs"),
    [
        (trigger(), [], False),
        (trigger(), [trigger(FORCE)], True),
        (trigger(), [trigger(FORCE, sleeps=True)], False),
        (trigger(sleeps=True), [], False),
        (trigger(events=(SOON,), sleeps=True), [trigger(WAKE, events=(SOON,))], True),
        (trigger(events=(SOON,), sleeps=True), [trigger(WAKE, events=(SOON,), sleeps=True)], False),
        (
            trigger(events=(SOON,), sleeps=True),
            [trigger(WAKE, events=(SOON,), sleeps=True), trigger(WAKE, events=(SOON,))],
            True,
        ),
        (trigger(events=(variable("set", 7),)), [], True),
        (trigger(events=(variable("clear", 7),)), [], False),
        (trigger(events=(variable("clear", 7),)), [trigger({"action": "clear-local", "local": 7})], True),
        (trigger(events=(variable("clear", 8),)), [], True),
        (trigger(events=(variable("set", 8),)), [], False),
        (trigger(events=(variable("set", 8),)), [trigger({"action": "reinforce", "team": "HELP"})], False),
        (trigger(events=(variable("set", 8),)), [trigger({"action": "set-local", "local": 8})], True),
        (trigger(events=(variable("set", 9),)), [], False),
        (trigger(events=(SOON, variable("set", 8))), [], False),
        (trigger(events=(variable("set", 8),), sleeps=True), [trigger(FORCE)], True),
        (trigger(events=(variable("set", 8),), sleeps=True), [trigger(FORCE, sleeps=True)], False),
        (trigger(events=({"event": "global-set", "global": 5},)), [], True),
        (trigger(events=({"event": "mission-timer-expired"},)), [], False),
        (trigger(events=({"event": "mission-timer-expired"},)), [trigger({"action": "start-timer"})], True),
    ],
)
def test_a_trigger_can_spring_if_others_can_wake_it_and_bring_about_what_it_waits_for(
    asked: dict[str, Any], others: list[dict[str, Any]], springs: bool
) -> None:
    """Only a trigger changes a variable of the mission's, which may also be right from the start. One that
    waits for nothing springs only when another forces it, as the game has it."""
    awake = [{**other, "events": other["events"] or [SOON]} for other in others]
    triggers = {"ASKED": asked, **{f"OTHER{i}": other for i, other in enumerate(awake)}}
    assert ("ASKED" in p.able_to_spring({**DUMP, "triggers": triggers})) == springs


def test_triggers_that_only_wake_each_other_never_spring() -> None:
    ring = {
        "A": trigger({"action": "enable-trigger", "trigger": "B"}, events=(SOON,), sleeps=True),
        "B": trigger({"action": "enable-trigger", "trigger": "A"}, events=(SOON,), sleeps=True),
    }
    assert p.able_to_spring({**DUMP, "triggers": ring}) == set()
    ring["C"] = trigger({"action": "enable-trigger", "trigger": "A"}, events=(SOON,))
    assert p.able_to_spring({**DUMP, "triggers": ring}) == {"A", "B", "C"}


@pytest.mark.parametrize(
    ("cause", "event"),
    [
        ({"action": "force-trigger", "trigger": "WON"}, {"event": "destroyed"}),
        ({"action": "clear-local", "local": 5}, {"event": "local-clear", "local": 5}),
        ({"action": "set-global", "global": 5}, {"event": "global-set", "global": 5}),
        ({"action": "set-timer", "seconds": 60}, {"event": "mission-timer-expired"}),
        ({"action": "start-timer"}, {"event": "mission-timer-expired"}),
        ({"action": "reinforce", "team": "HELP"}, {"event": "local-clear", "local": 5}),
        ({"action": "reinforce-at", "team": "HELP"}, {"event": "local-clear", "local": 5}),
        ({"action": "reinforce-by-chronosphere", "team": "HELP"}, {"event": "local-clear", "local": 5}),
    ],
)
def test_whatever_brings_about_what_an_end_waits_for_leads_to_it(
    cause: dict[str, Any], event: dict[str, Any]
) -> None:
    others: list[dict[str, Any]] = [
        {"action": "set-local", "local": 5},
        {"action": "clear-local", "local": 6},
        {"action": "clear-global", "global": 5},
        {"action": "create-team", "team": "IDLERS"},
        {"action": "create-team", "team": "UNKNOWN"},
    ]
    triggers = {"CAUSE": trigger(cause), "OTHER": trigger(*others), "WON": trigger(WIN, events=(event,))}
    assert p.leading_to({**DUMP, "triggers": triggers}, ["WON"]) == ["CAUSE", "WON"]


def test_what_another_house_wins_the_player_loses() -> None:
    triggers = {
        "THEY_WIN": trigger({"action": "win", "house": "them"}),
        "THEY_LOSE": trigger({"action": "lose", "house": "Them"}),
    }
    assert p.ending({**DUMP, "triggers": triggers}, "loses") == ["THEY_WIN"]
    assert p.ending({**DUMP, "triggers": triggers}, "wins") == ["THEY_LOSE"]


def test_a_mission_can_also_be_lost_by_what_only_announces_it() -> None:
    triggers = {"WON": trigger(WIN), "LOST": trigger({"action": "announce-lose"})}
    assert p.ending({**DUMP, "triggers": triggers}, "loses") == ["LOST"]


def planned(dump: dict[str, Any], end: str = "wins", marks: tuple[p.Goal, ...] = ()) -> str:
    return p.plan(dump, end, "medium", marks, "x")


def test_the_plan_tells_the_driver_what_each_trigger_waits_for() -> None:
    """It names a house as the map does, not the country that a trigger names."""
    assert p.plan(DUMP, "wins", "medium", [goal(reached=("SETS",))], "harvest-play") == (
        "Plan = {\n"
        '\tMap = "harvest-play", End = "wins", Player = "Us",\n'
        '\tWitness = "play.witness", Shield = "play-shield", Patience = 18000,\n'
        '\tCommanded = { "Friends" },\n'
        '\tGuarded = { "LOST" },\n'
        "\tGuardedTypes = {  },\n"
        "\tUnharmed = {  },\n"
        '\tFinal = { "WON", "LOST" },\n'
        "\tNever = {  }, Unreachable = {  },\n"
        "\tStages = {\n"
        '\t\t{ Ends = { "SETS" } },\n'
        '\t\t{ Ends = { "WON" } },\n'
        "\t},\n"
        "\tTriggers = {\n"
        '\t\t{ Id = "COMES", Repeats = true, WokenBy = {  },'
        ' Events = { { Kind = "entered-by", House = "Them There", By = {  } } } },\n'
        '\t\t{ Id = "WAKES", WokenBy = { "COMES", "WON" }, Events = {  } },\n'
        '\t\t{ Id = "WON", WokenBy = { "WAKES" },'
        ' Events = { { Kind = "local-set", House = "Us", Local = 3, By = { "SETS" } } } },\n'
        '\t\t{ Id = "SETS", Repeats = true, WokenBy = {  },'
        ' Events = { { Kind = "type-gone", House = "Us", Type = "tbarn", By = {  } } } },\n'
        "\t}\n"
        "}\n"
    )


def test_a_trigger_that_wakes_another_twice_is_named_once() -> None:
    enable = {"action": "enable-trigger", "trigger": "WON"}
    force = {"action": "force-trigger", "trigger": "WON"}
    twice = trigger(enable, force, events=(SOON,))
    dump = {**DUMP, "triggers": {**DUMP["triggers"], "WAKES": twice}}
    assert '{ Id = "WON", WokenBy = { "WAKES" },' in planned(dump)


def test_a_goal_that_nothing_makes_spring_is_unreachable() -> None:
    """Also one that the mission leaves out, or doesn't have. A run to lose names none."""
    dump = {**DUMP, "triggers": {**DUMP["triggers"], "SLEEPS": trigger(events=(SOON,), sleeps=True)}}
    dump["tags"] = {**DUMP["tags"], **tags("SLEEPS")}
    marks = (goal(("SLEEPS",), ("SETS",)), goal(("UNTAGGED", "HARDER")), goal(("SLEEPS",)))
    dump["triggers"]["UNTAGGED"] = trigger(events=(SOON,))
    text = planned(dump, marks=marks)
    assert '\tNever = {  }, Unreachable = { "SLEEPS", "UNTAGGED", "HARDER" },\n' in text
    assert "\tNever = {  }, Unreachable = {  },\n" in planned(dump, "loses", marks)


def test_a_goal_woken_only_at_another_difficulty_than_its_own_is_unreachable() -> None:
    """The difficulties don't play together, so what wakes a goal at one can't help it at another."""
    goal_easy = {**trigger(events=(SOON,), sleeps=True), "difficulties": ["easy"]}
    waker_hard = {
        **trigger({"action": "enable-trigger", "trigger": "GOAL"}, events=(SOON,)),
        "difficulties": ["hard"],
    }
    triggers = {"GOAL": goal_easy, "WAKER": waker_hard, **DUMP["triggers"]}
    dump = {**DUMP, "triggers": triggers, "tags": {**DUMP["tags"], **tags("GOAL", "WAKER")}}
    for difficulty in p.DIFFICULTIES:
        text = p.plan(dump, "wins", difficulty, [goal(("GOAL",))], "x")
        assert '\tNever = {  }, Unreachable = { "GOAL" },\n' in text


def test_a_plan_leaves_out_what_plays_at_other_difficulties() -> None:
    """A goal that only another difficulty makes spring it names, and the run goes on without it."""
    wakes = trigger({"action": "enable-trigger", "trigger": "WON"}, events=(SOON,))
    easy = {**wakes, "difficulties": ["easy"]}
    woken = trigger(events=(SOON,), sleeps=True)
    later = {"action": "enable-trigger", "trigger": "WOKEN"}
    waker = {**trigger(later, events=(SOON,)), "difficulties": ["easy"]}
    triggers = {"EASY": easy, "WOKEN": woken, "WAKER": waker, **DUMP["triggers"]}
    dump = {**DUMP, "triggers": triggers, "tags": {**DUMP["tags"], **tags("EASY", "WOKEN", "WAKER")}}
    assert planned(dump) == planned(DUMP)
    marks = (goal(("EASY",)), goal(("WOKEN",)))
    assert "EASY" not in planned(dump, marks=marks).partition("Stages")[2]
    assert '\tNever = { "EASY", "WOKEN" }, Unreachable = {  },\n' in planned(dump, marks=marks)
    easily = p.plan(dump, "wins", "easy", marks, "x")
    assert '\tStages = {\n\t\t{ Ends = { "EASY" } },\n\t\t{ Ends = { "WOKEN" } },\n' in easily


def test_the_driver_waits_longer_than_any_clock_that_it_plays() -> None:
    """Or than any countdown that is set; never less than its own patience."""
    assert "Patience = 18000," in planned(DUMP)

    def patience(sets: dict[str, Any], *waits: dict[str, Any]) -> str:
        sets_off = trigger(sets, {"action": "start-timer"}, events=(SOON,))
        triggers = {"SETS": sets_off, "WON": trigger(WIN, events=waits)}
        return planned({**DUMP, "triggers": triggers, "tags": tags("SETS", "WON")})

    countdown = {"action": "set-timer", "seconds": 1500}
    late = {"event": "mission-time-elapsed", "seconds": 1300}
    assert f"Patience = {1500 * 15 + p.MARGIN}," in patience(countdown, late, TIMER)
    assert f"Patience = {1700 * 15 + p.MARGIN}," in patience(countdown, {**late, "seconds": 1700}, TIMER)
    assert f"Patience = {30000 + p.MARGIN}," in patience(
        countdown, {"event": "random-delay", "frames": 20000}
    )
    assert f"Patience = {9999 * 15 + p.MARGIN}," in patience(
        {"action": "extend-timer", "seconds": 9999}, TIMER
    )


def test_the_driver_knows_how_many_of_a_type_are_waited_for() -> None:
    count = {"event": "type-exists", "count": 3, "type": "HTNK"}
    built = {"event": "buildings-destroyed", "count": 2}
    text = planned({**DUMP, "triggers": {"WON": trigger(WIN, events=(count, built))}})
    assert '{ Kind = "type-exists", House = "Us", Type = "htnk", Count = 3, By = {  } }' in text
    assert '{ Kind = "buildings-destroyed", House = "Us", By = {  } }' in text


def test_a_variable_of_the_whole_campaign_has_no_number_that_the_driver_could_ask_for() -> None:
    event = {"event": "global-set", "global": 5}
    causes = trigger({"action": "set-global", "global": 5}, events=(SOON,))
    dump = {**DUMP, "triggers": {"CAUSE": causes, "WON": trigger(WIN, events=(event,))}}
    text = planned({**dump, "tags": tags("CAUSE", "WON")})
    assert 'Events = { { Kind = "global-set", House = "Us", By = { "CAUSE" } } }' in text


def test_the_driver_guards_only_what_must_not_be_destroyed_and_only_to_win() -> None:
    wait = trigger(LOSE, events=(SOON,))
    gone = trigger(LOSE, events=({"event": "local-set", "local": 1}, {"event": "destroyed-by-anyone"}))
    dump = {**DUMP, "triggers": {**DUMP["triggers"], "LATE": wait, "GONE": gone}}
    assert p.guarded_by(dump) == ["LOST", "GONE"]
    assert "\tGuarded = {  },\n" in planned(dump, "loses")


def test_the_driver_guards_the_buildings_whose_loss_loses_and_only_to_win() -> None:
    """Those of a type that the trigger's house mustn't be left without, also where the loss comes by way of
    another trigger; not where the building's loss only changes a variable."""
    gone = {"event": "building-gone", "building": "PLANT"}
    lost_plant = trigger({"action": "enable-trigger", "trigger": "LATE"}, events=(gone,))
    late = trigger(LOSE, events=(SOON,), sleeps=True)
    yard_gone = {"event": "building-gone", "building": "YARD"}
    unmissed = trigger({"action": "set-local", "local": 3}, events=(yard_gone,))
    dump = {
        **DUMP,
        "tags": {**DUMP["tags"], **tags("PLANT", "LATE", "YARD")},
        "triggers": {**DUMP["triggers"], "PLANT": lost_plant, "LATE": late, "YARD": unmissed},
    }
    guarded = '{ Kind = "building-gone", House = "Us", Type = "plant", By = {  } }'
    assert f"\tGuardedTypes = {{ {guarded} }},\n" in planned(dump)
    assert "\tGuardedTypes = {  },\n" in planned(dump, "loses")


def test_an_attack_has_to_do_no_harm_where_the_carriers_damage_loses_and_only_to_win() -> None:
    """As a psychic's takeover does (D-228). Damage that loses by way of another trigger counts too, and
    damage that only warns doesn't."""
    attack = {"event": "attacked-by", "house": "Friends"}
    hurt = trigger(LOSE, events=({"event": "first-damaged"},), linked="SEIZED")
    halving = {"event": "half-health-in-combat"}
    halved = trigger({"action": "set-local", "local": 2}, events=(halving,), linked="TAKEN")
    halved_loses = trigger(LOSE, events=(variable("set", 2),))
    dump = {
        **DUMP,
        "tags": {**DUMP["tags"], **tags("HURT", "HALVED", "HALVED_LOSES", "WARNED", "STRUCK")},
        "triggers": {
            **DUMP["triggers"],
            "HURT": hurt,
            "SEIZED": trigger(WIN, events=(attack,)),
            "HALVED": halved,
            "TAKEN": trigger(WIN, events=(attack,)),
            "HALVED_LOSES": halved_loses,
            "WARNED": trigger({"action": "show-text"}, events=({"event": "first-damaged"},), linked="SPARED"),
            "SPARED": trigger(WIN, events=(attack,)),
            "STRUCK": trigger(WIN, events=(attack,)),
        },
    }
    assert '\tUnharmed = { "SEIZED", "TAKEN" },\n' in planned(dump)
    assert "\tUnharmed = {  },\n" in planned(dump, "loses")


def test_a_plan_names_no_trigger_that_the_mission_leaves_out() -> None:
    gone = {"event": "destroyed"}
    never = {**trigger(LOSE, events=(gone,)), "difficulties": []}
    spare = {
        "UNTAGGED": trigger(LOSE, events=(gone,)),
        "NEVER": never,
        "UNTAGGED_WIN": trigger(WIN, events=(gone,)),
    }
    dump = {
        **DUMP,
        "triggers": {**DUMP["triggers"], **spare},
        "tags": {**DUMP["tags"], **tags("NEVER")},
    }
    assert planned(dump) == planned(DUMP)


def test_an_event_that_any_house_can_bring_about_names_none() -> None:
    entered = trigger(WIN, events=({"event": "entered-by", "house": "anyone"},))
    text = planned({**DUMP, "triggers": {"WON": entered}})
    assert '{ Id = "WON", WokenBy = {  }, Events = { { Kind = "entered-by", By = {  } } } }' in text


def test_a_name_with_quotes_stays_one_string() -> None:
    dump = {**DUMP, "basic": {"Player": 'A "B" \\C'}}
    assert 'Player = "A \\"B\\" \\\\C",' in planned(dump)


def test_the_copy_plays_by_the_runs_rules_last() -> None:
    assert p.with_rules("Title: X\nRules: a.yaml, b.yaml\nActors:\n") == (
        "Title: X\nRules: a.yaml, b.yaml, play.yaml\nActors:\n"
    )
    with pytest.raises(ValueError, match="no line of Rules"):
        p.with_rules("Title: X\n")


def test_a_run_has_its_difficulty_and_somebody_who_stays() -> None:
    """The latter counts for every trigger that waits for the player to have nothing left."""
    rules = p.rules("hard")
    assert "\t\tDefault: hard\n" in rules
    assert "\nplay.witness:\n" in rules
    assert "\t\tForce: Infantry, Buildings\n" in rules


@pytest.mark.parametrize("entrant", ["spy", "e1", "engineer"])
def test_a_unit_that_the_driver_sends_into_a_building_can_have_a_shield(entrant: str) -> None:
    """Which nothing harms through, once the driver gives it: guards killed those that went before."""
    rules = p.rules("easy")
    assert (
        f"\n{entrant}:\n\tExternalCondition@PLAYSHIELD:\n\t\tCondition: play-shield\n"
        "\tDamageMultiplier@PLAYSHIELD:\n\t\tModifier: 0\n\t\tRequiresCondition: play-shield\n"
    ) in rules


def test_the_shield_is_for_the_types_that_the_driver_sends_into_buildings() -> None:
    """The driver shields its units of these types: one that the rules left out would end a run in error."""
    driver = (ROOT / "mods" / "yr" / "scripts" / "mission-driver.lua").read_text(encoding="utf-8")
    sent = re.findall(r'^local (?:Scout|Spy|Captor)Type = "([a-z0-9]+)"$', driver, re.M)
    assert sorted(sent) == sorted(p.ENTRANTS)


@pytest.fixture
def built(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """The folder of missions with one that is built, whose dump is the one above."""
    folder = tmp_path / "yr-allied-1"
    folder.mkdir()
    (folder / "map.yaml").write_text("Title: X\nRules: a.yaml\n", encoding="utf-8")
    (folder / "mission.yaml").write_text(goals("ReachedBy: SETS"), encoding="utf-8")
    monkeypatch.setattr(build_missions, "CAMPAIGN", tmp_path)
    monkeypatch.setattr(triggers_dump, "dump", lambda *_: DUMP)
    return tmp_path


@pytest.mark.parametrize("result", [0, 1])
def test_a_copy_is_played_and_removed(
    built: pathlib.Path, monkeypatch: pytest.MonkeyPatch, result: int
) -> None:
    played = []

    def run(argv: list[str]) -> int:
        copy = built / argv[0]
        played.append((argv, {file.name: file.read_text(encoding="utf-8") for file in copy.iterdir()}))
        return result

    monkeypatch.setattr(run_test_map, "main", run)
    arguments = ["yr-allied-1", "--end", "loses", "--difficulty", "easy", "--timeout", "60"]
    assert p.main(arguments) == result
    assert played == [
        (
            ["yr-allied-1-play", "--timeout", "60.0"],
            {
                "map.yaml": "Title: X\nRules: a.yaml, play.yaml\n",
                "mission.yaml": goals("ReachedBy: SETS"),
                "plan.lua": p.plan(DUMP, "loses", "easy", [], "yr-allied-1-play"),
                "play.yaml": p.rules("easy"),
            },
        )
    ]
    assert [folder.name for folder in built.iterdir()] == ["yr-allied-1"]


def test_a_dry_run_shows_the_plan_and_plays_nothing(
    built: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert p.main(["yr-allied-1", "--dry-run"]) == 0
    marks = [goal(reached=("SETS",))]
    assert capsys.readouterr().out == p.plan(DUMP, "wins", "medium", marks, "yr-allied-1-play")
    assert [folder.name for folder in built.iterdir()] == ["yr-allied-1"]


def test_a_mission_without_a_line_of_rules_is_no_run(
    built: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (built / "yr-allied-1" / "map.yaml").write_text("Title: X\n", encoding="utf-8")
    assert p.main(["yr-allied-1"]) == 2
    assert "no line of Rules; run make missions" in capsys.readouterr().err


@pytest.mark.usefixtures("built")
def test_a_mission_whose_map_is_gone_is_no_run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_dump(*_: object) -> None:
        raise FileNotFoundError("all01umd.map")

    monkeypatch.setattr(triggers_dump, "dump", no_dump)
    assert p.main(["yr-allied-1"]) == 2
    assert "all01umd.map; run make missions" in capsys.readouterr().err


def test_a_list_that_cant_be_read_is_no_run(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    listed = tmp_path / "missions.toml"
    listed.write_text("[[mission]]\nid = 1\n", encoding="utf-8")
    monkeypatch.setattr(build_missions, "LIST", listed)
    assert p.main(["yr-allied-1"]) == 2
    assert capsys.readouterr().err.startswith("play_mission: ")


def test_a_mission_that_isnt_built_is_no_run(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(build_missions, "CAMPAIGN", tmp_path)
    assert p.main(["yr-allied-1"]) == 2
    assert "run make missions" in capsys.readouterr().err


def test_a_mission_that_the_list_lacks_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as caught:
        p.main(["harvest"])
    assert caught.value.code == 2


def test_a_mission_whose_goals_cant_be_read_is_no_run(
    built: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (built / "yr-allied-1" / "mission.yaml").write_text("World:\n\t\tX:\n", encoding="utf-8")
    assert p.main(["yr-allied-1"]) == 2
    error = capsys.readouterr().err
    assert error.startswith("play_mission: the mission's goals: ")
    assert "run make missions" not in error


def test_goals_that_arent_text_are_no_run(built: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    (built / "yr-allied-1" / "mission.yaml").write_bytes(b"World:\n\xff\n")
    assert p.main(["yr-allied-1"]) == 2
    assert capsys.readouterr().err.startswith("play_mission: the mission's goals: ")
