"""Tests for tools/testmaps/play_mission.py: what leads to a mission's end, and the copy that is played."""

from __future__ import annotations

import pathlib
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
    *actions: dict[str, Any], events: tuple[dict[str, Any], ...] = (), linked: str | None = None
) -> dict[str, Any]:
    return {
        "house": "Us",
        "linked": linked,
        "difficulties": ["easy", "medium", "hard"],
        "events": list(events),
        "actions": list(actions),
    }


def tags(*triggers: str) -> dict[str, dict[str, str]]:
    return {f"T_{name}": {"trigger": name} for name in triggers}


WIN = {"action": "win", "house": "Us"}
LOSE = {"action": "lose", "house": "Us"}
DUMP: dict[str, Any] = {
    "basic": {"Player": "Us"},
    "houses": {"Us": {"country": "Us"}, "Them There": {"country": "THEM"}},
    "teams": {"HELP": {"script": "ARRIVES"}, "IDLERS": {"script": None}},
    "tags": tags("LINKS", "WON", "SETS", "LOST"),
    "scripts": {"ARRIVES": {"steps": [{"step": "guard"}, {"step": "clear-local", "local": 5}]}},
    "triggers": {
        "SPARE": trigger({"action": "enable-trigger", "trigger": "LOST"}),
        "LINKS": trigger(linked="ENABLES", events=({"event": "entered-by", "house": "Them"},)),
        "ENABLES": trigger({"action": "enable-trigger", "trigger": "WON"}),
        "WON": trigger(
            WIN,
            {"action": "force-trigger", "trigger": "ENABLES"},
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


def test_what_leads_to_an_end_is_followed_back_over_links_and_variables() -> None:
    """Also where triggers lead to each other in a ring."""
    assert p.leading_to(DUMP, "wins") == ["LINKS", "ENABLES", "WON", "SETS"]
    assert p.leading_to(DUMP, "loses") == ["SPARE", "LOST"]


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
    assert p.leading_to({**DUMP, "triggers": triggers}, "wins") == ["CAUSE", "WON"]


def test_what_another_house_wins_the_player_loses() -> None:
    triggers = {
        "THEY_WIN": trigger({"action": "win", "house": "them"}),
        "THEY_LOSE": trigger({"action": "lose", "house": "Them"}),
    }
    assert p.leading_to({**DUMP, "triggers": triggers}, "loses") == ["THEY_WIN"]
    assert p.leading_to({**DUMP, "triggers": triggers}, "wins") == ["THEY_LOSE"]


def test_a_mission_can_also_be_lost_by_what_only_announces_it() -> None:
    triggers = {"WON": trigger(WIN), "LOST": trigger({"action": "announce-lose"})}
    assert p.leading_to({**DUMP, "triggers": triggers}, "loses") == ["LOST"]


def test_the_plan_tells_the_driver_what_each_trigger_waits_for() -> None:
    """It names a house as the map does, not the country that a trigger names."""
    assert p.plan(DUMP, "wins", "harvest-play") == (
        "Plan = {\n"
        '\tMap = "harvest-play", End = "wins", Player = "Us",\n'
        '\tGuarded = { "LOST" },\n'
        "\tTasks = {\n"
        '\t\t{ Trigger = "LINKS", Events = { { Kind = "entered-by", House = "Them There" } } },\n'
        '\t\t{ Trigger = "ENABLES", Events = {  } },\n'
        '\t\t{ Trigger = "WON", Events = { { Kind = "local-set", House = "Us" } } },\n'
        '\t\t{ Trigger = "SETS", Events = { { Kind = "type-gone", House = "Us", Type = "tbarn" } } }\n'
        "\t}\n"
        "}\n"
    )


def test_the_driver_guards_only_what_must_not_be_destroyed_and_only_to_win() -> None:
    wait = trigger(LOSE, events=({"event": "time-elapsed", "seconds": 9},))
    gone = trigger(LOSE, events=({"event": "local-set", "local": 1}, {"event": "destroyed-by-anyone"}))
    dump = {**DUMP, "triggers": {**DUMP["triggers"], "LATE": wait, "GONE": gone}}
    assert p.guarded_by(dump) == ["LOST", "GONE"]
    assert "\tGuarded = {  },\n" in p.plan(dump, "loses", "x")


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
    assert p.plan(dump, "wins", "x") == p.plan(DUMP, "wins", "x")


def test_an_event_that_any_house_can_bring_about_names_none() -> None:
    entered = trigger(WIN, events=({"event": "entered-by", "house": "anyone"},))
    text = p.plan({**DUMP, "triggers": {"WON": entered}}, "wins", "x")
    assert '{ Trigger = "WON", Events = { { Kind = "entered-by" } } }' in text


def test_a_name_with_quotes_stays_one_string() -> None:
    dump = {**DUMP, "basic": {"Player": 'A "B" \\C'}}
    assert 'Player = "A \\"B\\" \\\\C",' in p.plan(dump, "wins", "x")


def test_the_copy_plays_by_the_runs_rules_last() -> None:
    assert p.with_rules("Title: X\nRules: a.yaml, b.yaml\nActors:\n") == (
        "Title: X\nRules: a.yaml, b.yaml, play.yaml\nActors:\n"
    )
    with pytest.raises(ValueError, match="no line of Rules"):
        p.with_rules("Title: X\n")


def test_a_run_has_its_difficulty() -> None:
    assert "\t\tDefault: hard\n" in p.rules("hard")


@pytest.fixture
def built(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """The folder of missions with one that is built, whose dump is the one above."""
    folder = tmp_path / "yr-allied-1"
    folder.mkdir()
    (folder / "map.yaml").write_text("Title: X\nRules: a.yaml\n", encoding="utf-8")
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
                "plan.lua": p.plan(DUMP, "loses", "yr-allied-1-play"),
                "play.yaml": p.rules("easy"),
            },
        )
    ]
    assert [folder.name for folder in built.iterdir()] == ["yr-allied-1"]


def test_a_dry_run_shows_the_plan_and_plays_nothing(
    built: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert p.main(["yr-allied-1", "--dry-run"]) == 0
    assert capsys.readouterr().out == p.plan(DUMP, "wins", "yr-allied-1-play")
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
