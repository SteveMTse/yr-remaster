"""Tests for tools/import/mission_data.py, on a small made-up mission, the example of its design note."""

from __future__ import annotations

import copy
import dataclasses
import itertools
import json
import pathlib
import re
import sys
from collections.abc import Callable
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import mission_data as m
import triggers_dump
from ini import parse_ini
from miniyaml import render
from mission_sounds import SoundLists

NOTE = m.REPO_ROOT / "docs" / "design" / "mission-player.md"

EVERY = ["easy", "medium", "hard"]

SOUNDS = "[THorn]\nSounds=$thorna $thornb\nVolume=70\n"
SPEECHES = "[TReady]\nAllied=tall01\nRussian=trus01\n"
THEMES = "[Themes]\n1=TMarch\n[TMarch]\nSound=TMarch01\n"
# The example's art rules give no animation a sound.
LISTS = SoundLists(
    parse_ini(SOUNDS, "soundmd.ini"),
    parse_ini(SPEECHES, "evamd.ini"),
    parse_ini(THEMES, "thememd.ini"),
    "Allied",
    parse_ini("", "artmd.ini"),
)

DUMP: dict[str, Any] = {
    "map": "tmission",
    "size": [40, 60],
    "basic": {"Player": "Blue"},
    "houses": {
        "Blue": {
            "country": "Blueland",
            "player": True,
            "allies": ["Blue"],
            "credits": 25,
            "tech-level": 10,
            "iq": 0,
            "automatic": [],
            "edge": "South",
            "color": "TBlue",
            "percent-built": 0,
            "base": [],
        },
        "Red Base": {
            "country": "Redling",
            "player": False,
            "allies": ["Red Base"],
            "credits": 50,
            "tech-level": 9,
            "iq": 5,
            "automatic": ["Production"],
            "edge": "East",
            "color": "TRed",
            "percent-built": 100,
            "base": [["GAPOWR", 52, 77]],
        },
    },
    "variables": {
        "1": {"name": "Gate open", "set": True},
        "2": {"name": "Bridge up", "set": False},
        "4": {"name": "Alarm", "set": True},
    },
    "waypoints": {"7": [32, 85]},
    "triggers": {
        "01000001": {
            "name": "The bridge is crossed",
            "house": "Blueland",
            "linked": None,
            "disabled": True,
            "difficulties": ["medium", "hard"],
            "events": [{"event": "entered-by", "house": "Redling"}, {"event": "local-clear", "local": 2}],
            "actions": [
                {"action": "set-local", "local": 2},
                {"action": "reinforce-at", "team": "01000010", "waypoint": 7},
                {"action": "play-sound-at", "sound": "THorn", "waypoint": 7},
                {"action": "play-speech", "speech": "TReady"},
            ],
        }
    },
    "tags": {
        "02000001": {
            "name": "The bridge",
            "trigger": "01000001",
            "repeat": "always",
            "cells": [[33, 83], [33, 84]],
            "objects": [
                {"name": "Structure4", "type": "GAPOWR", "house": "Blue", "cell": [30, 80]},
                {"name": "Unit0", "type": "MTNK", "house": "Blue", "cell": [31, 80]},
            ],
            "teams": [],
        }
    },
    "teams": {
        "01000010": {
            "name": "Relief",
            "house": "Blueland",
            "script": "01000020",
            "members": [["MTNK", 2], ["E1", 1]],
            "waypoint": 7,
            "transport-waypoint": None,
            "tag": None,
            "max": 5,
            "priority": 4,
            "group": -1,
            "tech-level": 0,
            "veterancy": 1,
            "mind-control-decision": None,
            "flags": ["Aggressive"],
        }
    },
    "scripts": {
        "01000020": {
            "name": "To the bridge",
            "steps": [
                {"step": "move-to", "waypoint": 7},
                {"step": "attack-building", "building": "GAPOWR", "which": "nearest"},
            ],
        }
    },
    "ai-triggers": {
        "03000001": {
            "name": "Rush",
            "enabled": True,
            "teams": ["01000010"],
            "house": "Redling",
            "tech-level": 3,
            "condition": "enemy-owns",
            "object": "GAPOWR",
            "comparison": ">=",
            "amount": 2,
            "weights": [50.0, 20.0, 70.0],
            "skirmish": False,
            "side": "any",
            "base-defense": False,
            "difficulties": EVERY,
        }
    },
    "missing": {},
    "own-rules": [],
}

TRIGGER = "01000001"
TAG = "02000001"
TEAM = "01000010"
SCRIPT = "01000020"
AI_TRIGGER = "03000001"


def _dump(**parts: dict[str, Any]) -> dict[str, Any]:
    """The example with some keys of some things changed: `triggers={"01000001": {"disabled": False}}`."""
    dump = copy.deepcopy(DUMP)
    for part, things in parts.items():
        held = dump[part.replace("_", "-")]
        for name, changes in things.items():
            held[name] = {**held.get(name, {}), **changes}
    return dump


def _converted(dump: dict[str, Any], played: frozenset[str] | None = None) -> tuple[str, list[str]]:
    """The rules as text, and what was left out."""
    rules = m.convert(dump, LISTS, played)
    return render(rules.tree, "").lstrip("\n"), rules.left_out


def _block(text: str, *path: str) -> list[str]:
    """The lines under the node that `path` leads to, without the indentation they share."""
    lines = text.splitlines()
    for depth, key in enumerate(path):
        start = next(i for i, line in enumerate(lines) if re.match(rf"\t{{{depth}}}{re.escape(key)}:", line))
        rest = lines[start + 1 :]
        end = next((i for i, line in enumerate(rest) if not line.startswith("\t" * (depth + 1))), len(rest))
        lines = rest[:end]
    return [line.removeprefix("\t" * len(path)) for line in lines]


def _trigger(text: str, trigger: str = TRIGGER, tag: str = TAG) -> list[str]:
    return _block(text, "World", "MissionTriggers", "Tags", tag, "Triggers", trigger)


def _team(text: str) -> list[str]:
    return _block(text, "World", "MissionTeams", "Types", TEAM)


def _ai_trigger(text: str) -> list[str]:
    return _block(text, "World", "MissionHouses", "AITriggers", AI_TRIGGER)


# The whole file ---------------------------------------------------------------


def test_the_example_of_the_design_note_is_what_the_tool_writes() -> None:
    blocks = re.findall(r"```yaml\n(.*?)```", NOTE.read_text(encoding="utf-8"), re.DOTALL)
    examples = [block for block in blocks if "MissionHouses:" in block]
    assert len(examples) == 1
    assert _converted(DUMP) == (examples[0], [])


def test_a_mission_with_nothing_in_it_has_only_its_houses() -> None:
    dump = {
        **copy.deepcopy(DUMP),
        "variables": {},
        "waypoints": {},
        "triggers": {},
        "tags": {},
        "teams": {},
        "scripts": {},
        "ai-triggers": {},
    }
    text, left_out = _converted(dump)
    assert left_out == []
    assert [part for part in ("Tags:", "Types:", "Scripts:", "\tSounds:", "Speeches:") if part in text] == []
    assert _block(text, "World", "MissionHouses", "Houses", "Blue") == [
        "Cash: 2500",
        "TechLevel: 10",
        "Edge: South",
    ]


# Names and values -------------------------------------------------------------


@pytest.mark.parametrize(
    ("event", "lines"),
    [
        pytest.param({"event": "never"}, ["0: Never"], id="no-value"),
        pytest.param({"event": "random-delay", "frames": 90}, ["0: RandomDelay", "Ticks: 90"], id="frames"),
        pytest.param({"event": "time-elapsed", "seconds": 0}, ["0: TimeElapsed", "Seconds: 0"], id="nought"),
        pytest.param(
            {"event": "type-exists", "count": 2, "type": "MTNK"},
            ["0: TypeExists", "Count: 2", "Type: mtnk"],
            id="a-type",
        ),
        pytest.param(
            {"event": "building-built", "building": "GAPOWR"},
            ["0: BuildingBuilt", "Type: gapowr"],
            id="a-building",
        ),
        pytest.param(
            {"event": "attacked-by", "house": "anyone"}, ["0: AttackedBy", "House: Anyone"], id="anyone"
        ),
        pytest.param({"event": "global-set", "global": 3}, ["0: GlobalSet", "Variable: 3"], id="a-variable"),
        pytest.param(
            {"event": "credits-below", "credits": 900}, ["0: CreditsBelow", "Credits: 900"], id="by-rule"
        ),
    ],
)
def test_an_event_is_its_class_with_a_field_for_each_value(event: dict[str, Any], lines: list[str]) -> None:
    text, left_out = _converted(_dump(triggers={TRIGGER: {"events": [event]}}))
    assert left_out == []
    events = _block(text, "World", "MissionTriggers", "Tags", TAG, "Triggers", TRIGGER, "Events")
    assert [line.strip() for line in events] == lines


@pytest.mark.parametrize(
    ("action", "lines"),
    [
        pytest.param({"action": "nothing"}, ["0: Nothing"], id="no-value"),
        pytest.param(
            {"action": "ai-triggers-begin", "house": "Redling"},
            ["0: AITriggersBegin", "House: Red Base"],
            id="ai-in-capitals",
        ),
        pytest.param(
            {"action": "set-superweapon-charge", "superweapon": "TStormSpecial", "percent": 50},
            ["0: SetSuperweaponCharge", "Power: TStormSpecial", "Percent: 50"],
            id="a-superweapon",
        ),
        pytest.param(
            {"action": "show-text", "text": "TMission:The Text"},
            ["0: ShowText", "Text: csf-tmission-the-text"],
            id="a-text",
        ),
        pytest.param(
            {"action": "set-tech-level-of", "type": "MTNK", "tech-level": 3},
            ["0: SetTechLevelOf", "Type: mtnk", "Level: 3"],
            id="a-tech-level",
        ),
        pytest.param(
            {"action": "create-crate", "crate": "heal-base", "waypoint": 7},
            ["0: CreateCrate", "Crate: HealBase", "Waypoint: 7"],
            id="a-word",
        ),
        pytest.param(
            {"action": "resize-view", "rectangle": [5, 6, 70, 80]},
            ["0: ResizeView", "Bounds: 6, 28, 70, 162"],
            id="a-rectangle",
        ),
        *(
            pytest.param(
                {"action": "open-sidebar-tab", "tab": tab},
                ["0: OpenSidebarTab", f"Tab: {group}"],
                id=f"the-sidebar-s-tab-of-{group}",
            )
            for tab, group in enumerate(("Building", "Support", "Infantry", "Vehicle"))
        ),
        pytest.param(
            {"action": "explosion", "weapon": 41, "waypoint": 7},
            ["0: Explosion", "Waypoint: 7"],
            id="a-weapon-that-only-the-engine-knows",
        ),
        pytest.param(
            {"action": "auto-base-building", "enabled": False},
            ["0: AutoBaseBuilding", "Enabled: false"],
            id="no",
        ),
        pytest.param(
            {"action": "flash-cameo", "type": "MTNK", "frames": 30},
            ["0: FlashCameo", "Type: mtnk", "Ticks: 30"],
            id="a-type",
        ),
        pytest.param(
            {"action": "play-sound-at", "sound": "THorn", "waypoint": 7},
            ["0: PlaySoundAt", "Sound: THorn", "Waypoint: 7"],
            id="a-sound",
        ),
        pytest.param(
            {"action": "play-animation", "animation": "TBOOM", "waypoint": 7},
            ["0: PlayAnimation", "Animation: tboom", "Waypoint: 7"],
            id="an-image",
        ),
        pytest.param(
            {"action": "play-particles", "particles": "TSmoke", "waypoint": 7},
            ["0: PlayParticles", "Particles: tsmoke", "Waypoint: 7"],
            id="a-particle-system",
        ),
    ],
)
def test_an_action_is_its_class_with_a_field_for_each_value(action: dict[str, Any], lines: list[str]) -> None:
    text, left_out = _converted(_dump(triggers={TRIGGER: {"actions": [action]}}))
    assert left_out == []
    actions = _block(text, "World", "MissionTriggers", "Tags", TAG, "Triggers", TRIGGER, "Actions")
    assert [line.strip() for line in actions] == lines


@pytest.mark.parametrize(
    ("step", "lines"),
    [
        pytest.param({"step": "guard", "time": 20}, ["0: Guard", "Tenths: 20"], id="a-time"),
        pytest.param(
            {"step": "take-posture", "mission": "area-guard"},
            ["0: TakePosture", "Posture: AreaGuard"],
            id="a-posture",
        ),
        pytest.param(
            {"step": "take-posture", "mission": "stop"}, ["0: TakePosture", "Posture: Sleep"], id="who-stops"
        ),
        pytest.param(
            {"step": "take-posture", "mission": "wait"}, ["0: TakePosture", "Posture: Sleep"], id="who-waits"
        ),
        pytest.param(
            {"step": "unload", "keep": "passengers"}, ["0: Unload", "Keep: Passengers"], id="whom-it-keeps"
        ),
        pytest.param(
            {"step": "attack", "target": "harvesters-and-refineries"},
            ["0: Attack", "Target: HarvestersAndRefineries"],
            id="a-target",
        ),
        pytest.param(
            {"step": "move-to-cell", "cell": [32, 85]}, ["0: MoveToCell", "Cell: 40,52"], id="a-cell"
        ),
        pytest.param(
            {"step": "change-house", "house": "Redling"}, ["0: ChangeHouse", "House: Red Base"], id="a-house"
        ),
        pytest.param(
            {"step": "change-script", "script": SCRIPT},
            ["0: ChangeScript", f"Script: {SCRIPT}"],
            id="a-script",
        ),
        pytest.param({"step": "face", "facing": "north"}, ["0: Face", "Facing: 896"], id="north"),
        pytest.param({"step": "face", "facing": "north-east"}, ["0: Face", "Facing: 768"], id="north-east"),
        pytest.param({"step": "face", "facing": "south"}, ["0: Face", "Facing: 384"], id="south"),
        pytest.param({"step": "face", "facing": "west"}, ["0: Face", "Facing: 128"], id="west"),
        pytest.param({"step": "face", "facing": "north-west"}, ["0: Face", "Facing: 0"], id="north-west"),
    ],
)
def test_a_step_is_its_class_with_a_field_for_each_value(step: dict[str, Any], lines: list[str]) -> None:
    text, left_out = _converted(_dump(scripts={SCRIPT: {"steps": [step]}}))
    assert left_out == []
    steps = _block(text, "World", "MissionTeams", "Scripts", SCRIPT, "Steps")
    assert [line.strip() for line in steps] == lines


def test_a_name_loses_its_outer_blanks() -> None:
    text, _ = _converted(_dump(triggers={TRIGGER: {"name": " Wave #2 "}}))
    assert _trigger(text)[0] == "Name: Wave \\#2"


def test_a_name_with_nothing_left_is_left_out() -> None:
    text, _ = _converted(_dump(triggers={TRIGGER: {"name": "  "}}))
    assert _trigger(text)[0] == "House: Blue"


# Triggers and tags ------------------------------------------------------------


def _chain(**second: object) -> dict[str, Any]:
    """The example with a second trigger that the first links to."""
    trigger = {
        **DUMP["triggers"][TRIGGER],
        "name": "Then",
        "disabled": False,
        "difficulties": EVERY,
        **second,
    }
    return _dump(triggers={TRIGGER: {"linked": "01000002"}, "01000002": trigger})


def test_a_tag_holds_its_trigger_and_those_linked_to_it_in_turn() -> None:
    dump = _chain(linked="01000000")
    dump["triggers"]["01000000"] = {**DUMP["triggers"][TRIGGER], "name": "At last"}
    text, left_out = _converted(dump)
    assert left_out == []
    triggers = _block(text, "World", "MissionTriggers", "Tags", TAG, "Triggers")
    assert [line for line in triggers if not line.startswith("\t")] == ["01000001:", "01000002:", "01000000:"]
    assert _trigger(text, "01000002")[:3] == ["Name: Then", "House: Blue", "Events:"]


def test_a_tag_ends_at_a_link_to_a_trigger_that_isn_t_there() -> None:
    text, left_out = _converted(_chain(linked="01000099"))
    assert left_out == ["trigger 01000002: there is no trigger 01000099, to which it links"]
    triggers = _block(text, "World", "MissionTriggers", "Tags", TAG, "Triggers")
    assert [line for line in triggers if not line.startswith("\t")] == ["01000001:", "01000002:"]


def test_a_trigger_that_waits_for_nothing_may_wait_to_be_forced() -> None:
    dump = _chain(events=[])
    dump["triggers"][TRIGGER]["actions"] = [{"action": "force-trigger", "trigger": "01000002"}]
    text, left_out = _converted(dump)
    assert left_out == []
    assert _trigger(text, "01000002")[:4] == ["Name: Then", "House: Blue", "Events:", "Actions:"]


def test_a_trigger_that_s_left_out_doesn_t_take_the_next_with_it() -> None:
    dump = _chain()
    dump["triggers"][TRIGGER]["difficulties"] = []
    text, left_out = _converted(dump)
    assert left_out == ["trigger 01000001: it exists in no difficulty"]
    assert _trigger(text, "01000002")[0] == "Name: Then"


@pytest.mark.parametrize(
    ("event", "why"),
    [
        ("building-exists", ["trigger 01000002: it waits for TWELL, which no rules describe"]),
        ("building-built", ["trigger 01000002: it waits for TWELL, which no rules describe"]),
        ("building-gone", []),
    ],
)
def test_a_trigger_that_waits_for_a_building_which_nobody_can_have_is_left_out(
    event: str, why: list[str]
) -> None:
    dump = _chain(events=[{"event": event, "building": "TWELL"}])
    assert _converted(dump)[1] == []
    dump["missing"] = {"buildings": ["TWELL"]}
    assert _converted(dump)[1] == why


def test_a_trigger_that_waits_for_what_nobody_can_have_may_wait_to_be_forced() -> None:
    dump = _chain(events=[{"event": "building-exists", "building": "TWELL"}])
    dump["triggers"][TRIGGER]["actions"] = [{"action": "force-trigger", "trigger": "01000002"}]
    dump["missing"] = {"buildings": ["TWELL"]}
    text, left_out = _converted(dump)
    assert left_out == []
    assert _trigger(text, "01000002")[:4] == ["Name: Then", "House: Blue", "Events:", "Actions:"]


def test_a_tag_repeats_once_unless_it_says_otherwise() -> None:
    once, _ = _converted(_dump(tags={TAG: {"repeat": "once"}}))
    assert _block(once, "World", "MissionTriggers", "Tags", TAG)[0] == "Cells: 41,50, 41,51"
    once_all, _ = _converted(_dump(tags={TAG: {"repeat": "once-all"}}))
    assert _block(once_all, "World", "MissionTriggers", "Tags", TAG)[0] == "Repeat: OnceAll"


def test_a_tag_that_only_teams_carry_names_no_cell_and_no_actor() -> None:
    text, _ = _converted(_dump(tags={TAG: {"cells": [], "objects": [], "teams": [TEAM]}}))
    assert _block(text, "World", "MissionTriggers", "Tags", TAG)[:2] == ["Repeat: Always", "Triggers:"]


def test_a_trigger_that_starts_enabled_in_every_difficulty_says_nothing_of_it() -> None:
    text, _ = _converted(_dump(triggers={TRIGGER: {"disabled": False, "difficulties": EVERY}}))
    assert _trigger(text)[:3] == ["Name: The bridge is crossed", "House: Blue", "Events:"]


def test_a_trigger_of_a_house_that_isn_t_there_acts_for_no_one() -> None:
    text, left_out = _converted(_dump(triggers={TRIGGER: {"house": "Nowhere"}}))
    assert left_out == []
    assert _trigger(text)[:2] == ["Name: The bridge is crossed", "Enabled: false"]


def test_a_trigger_that_does_nothing_stays_since_it_ends_its_tag() -> None:
    text, left_out = _converted(_dump(triggers={TRIGGER: {"actions": []}}, ai_triggers={}))
    assert left_out == []
    assert _trigger(text)[-1] == "Actions:"


# What can't play ----------------------------------------------------------------


def test_a_trigger_that_no_tag_leads_to_is_left_out() -> None:
    dump = _dump()
    dump["triggers"]["01000003"] = copy.deepcopy(DUMP["triggers"][TRIGGER])
    text, left_out = _converted(dump)
    assert left_out == ["trigger 01000003: no tag leads to it"]
    assert "01000003" not in text


def test_a_tag_goes_with_its_last_trigger_and_no_team_carries_it() -> None:
    dump = _dump(
        triggers={TRIGGER: {"events": [], "actions": []}},
        teams={TEAM: {"tag": TAG}},
    )
    text, left_out = _converted(dump)
    assert sorted(left_out) == [
        "tag 02000001: it has no trigger",
        "trigger 01000001: it waits for nothing and does nothing",
    ]
    assert "Tags:" not in text
    assert "Tag: 02000001" not in text


def test_a_tag_whose_trigger_the_map_doesn_t_hold_is_left_out() -> None:
    dump = _dump()
    dump["tags"]["02000009"] = {**DUMP["tags"][TAG], "trigger": "01000099"}
    _, left_out = _converted(dump)
    assert left_out == ["tag 02000009: it has no trigger"]


@pytest.mark.parametrize(
    ("action", "why"),
    [
        pytest.param(
            {"action": "enable-trigger", "trigger": "01000099"},
            "there is no trigger 01000099",
            id="a-trigger",
        ),
        pytest.param({"action": "destroy-tag", "tag": "02000099"}, "there is no tag 02000099", id="a-tag"),
        pytest.param({"action": "create-team", "team": "01000098"}, "there is no team 01000098", id="a-team"),
        pytest.param(
            {"action": "reinforce-at", "team": TEAM, "waypoint": 12},
            "there is no waypoint 12",
            id="a-waypoint",
        ),
        pytest.param({"action": "play-sound", "sound": "TBell"}, "there is no sound TBell", id="a-sound"),
        pytest.param({"action": "play-speech", "speech": "TGo"}, "there is no speech TGo", id="a-speech"),
        pytest.param({"action": "play-music", "theme": "TWaltz"}, "there is no theme TWaltz", id="a-track"),
        pytest.param(
            {"action": "flash-cameo", "type": 12, "frames": 30}, "there is no type 12", id="a-type-by-number"
        ),
        pytest.param(
            {"action": "play-particles", "particles": 12, "waypoint": 7},
            "there is no particles 12",
            id="a-particle-system-past-the-list",
        ),
    ],
)
def test_an_action_that_names_what_isn_t_there_is_left_out(action: dict[str, Any], why: str) -> None:
    actions = [action, {"action": "nothing"}]
    text, left_out = _converted(_dump(triggers={TRIGGER: {"actions": actions}}))
    assert left_out == [f"trigger 01000001, {action['action']}: {why}"]
    assert _trigger(text)[-2:] == ["Actions:", "\t0: Nothing"]


@pytest.mark.parametrize("share", ["ai-team-ratio", "aircraft-ratio", "infantry-ratio", "unit-ratio"])
def test_an_action_that_sets_a_share_of_what_a_house_makes_is_left_out(share: str) -> None:
    actions = [{"action": share, "percent": 40}, {"action": "nothing"}]
    text, left_out = _converted(_dump(triggers={TRIGGER: {"actions": actions}}))
    assert left_out == [f"trigger 01000001, {share}: nothing of ours reads the share"]
    assert _trigger(text)[-2:] == ["Actions:", "\t0: Nothing"]


def test_a_track_has_the_key_of_our_list() -> None:
    actions = [{"action": "play-music", "theme": "tmarch"}]
    text, left_out = _converted(_dump(triggers={TRIGGER: {"actions": actions}}))
    assert left_out == []
    assert _trigger(text)[-3:] == ["Actions:", "\t0: PlayMusic", "\t\tMusic: tmarch01"]


def test_a_sound_and_a_speech_that_no_action_plays_any_more_aren_t_written() -> None:
    actions = [
        {"action": "play-sound-at", "sound": "THorn", "waypoint": 12},
        {"action": "play-speech", "speech": "TReady"},
    ]
    text, left_out = _converted(_dump(triggers={TRIGGER: {"actions": actions}}))
    assert left_out == ["trigger 01000001, play-sound-at: there is no waypoint 12"]
    assert _block(text, "World", "MissionSounds") == ["Speeches:", "\tTReady: tall01.wav"]


def test_an_action_on_a_trigger_that_was_left_out_goes_too() -> None:
    dump = _dump(triggers={TRIGGER: {"actions": [{"action": "enable-trigger", "trigger": "01000003"}]}})
    dump["triggers"]["01000003"] = copy.deepcopy(DUMP["triggers"][TRIGGER])
    text, left_out = _converted(dump)
    assert sorted(left_out) == [
        "trigger 01000001, enable-trigger: there is no trigger 01000003",
        "trigger 01000003: no tag leads to it",
    ]
    assert _trigger(text)[-1] == "Actions:"


def test_a_team_without_members_is_no_team() -> None:
    text, left_out = _converted(_dump(teams={TEAM: {"members": []}}))
    assert sorted(left_out) == [
        "AI trigger 03000001: it has no team",
        "trigger 01000001, reinforce-at: there is no team 01000010",
    ]
    assert "Types:" not in text
    assert "Scripts:" not in text


def test_a_step_to_a_waypoint_that_isn_t_there_goes_on_to_the_next_line() -> None:
    steps = [{"step": "guard", "time": 1}, {"step": "move-to", "waypoint": 12}, {"step": "deploy"}]
    text, left_out = _converted(_dump(scripts={SCRIPT: {"steps": steps}}))
    assert left_out == ["script 01000020, line 2: there is no waypoint 12"]
    assert _block(text, "World", "MissionTeams", "Scripts", SCRIPT, "Steps")[2:] == [
        "1: JumpToLine",
        "\tLine: 3",
        "2: Deploy",
    ]


# What an animation sounds as it starts ---------------------------------------------------------------

ANIMATION: dict[str, Any] = {"action": "play-animation", "animation": "TBOOM", "waypoint": 7}


def _animated(art: str, action: dict[str, Any] = ANIMATION) -> tuple[str, list[str]]:
    """The rules as text, and what was left out, of the example whose trigger has this action, with these art
    rules."""
    lists = dataclasses.replace(LISTS, art=parse_ini(art, "artmd.ini"))
    rules = m.convert(_dump(triggers={TRIGGER: {"actions": [action]}}), lists, None)
    return render(rules.tree, "").lstrip("\n"), rules.left_out


def _actions(text: str) -> list[str]:
    return [
        line.strip()
        for line in _block(text, "World", "MissionTriggers", "Tags", TAG, "Triggers", TRIGGER, "Actions")
    ]


ALONE = ["0: PlayAnimation", "Animation: tboom", "Waypoint: 7"]


@pytest.mark.parametrize(
    "art",
    [
        pytest.param("[TBOOM]\nStartSound=THorn\n", id="its-start-sound"),
        pytest.param("[TBOOM]\nReport=THorn\n", id="its-report"),
        pytest.param(
            "[TBOOM]\nStartSound=THorn\nReport=TGone\n", id="its-start-sound-rather-than-its-report"
        ),
        pytest.param("[tboom]\nStartSound=THorn\n", id="whatever-the-letter-case-of-its-name"),
    ],
)
def test_an_animation_plays_the_sound_that_it_starts_with(art: str) -> None:
    text, left_out = _animated(art)
    assert left_out == []
    assert _actions(text) == [*ALONE, "Sound: THorn"]


def test_the_sound_that_an_animation_starts_with_is_among_the_mission_s_sounds() -> None:
    text, _ = _animated("[TBOOM]\nStartSound=THorn\n")
    assert _block(text, "World", "MissionSounds") == [
        "Sounds:",
        "\tTHorn:",
        "\t\tFiles: thorna.wav, thornb.wav",
        "\t\tVolume: 70",
    ]


def test_an_animation_that_starts_with_one_of_several_sounds_plays_without_one() -> None:
    """The original picks one of them as the animation starts, which ours doesn't."""
    text, left_out = _animated("[TBOOM]\nReport=THorn,TBeep\n")
    assert left_out == [f"trigger {TRIGGER}, play-animation: its animation starts with one of 2 sounds"]
    assert _actions(text) == ALONE


def test_an_animation_whose_sound_the_list_hasn_t_got_plays_without_it() -> None:
    text, left_out = _animated("[TBOOM]\nStartSound=TGone\n")
    assert left_out == [
        f"trigger {TRIGGER}, play-animation: there is no sound TGone, which its animation starts with"
    ]
    assert _actions(text) == ALONE
    assert "TGone" not in text


@pytest.mark.parametrize(
    "art",
    [
        pytest.param("", id="the-art-hasn-t-got-it"),
        pytest.param("[TBOOM]\nRate=300\n", id="it-names-no-sound"),
    ],
)
def test_an_animation_without_a_sound_plays_alone(art: str) -> None:
    text, left_out = _animated(art)
    assert left_out == []
    assert _actions(text) == ALONE


def test_only_an_animation_starts_with_a_sound() -> None:
    """Particles of the name of an animation with a sound play without it."""
    action = {"action": "play-particles", "particles": "TBOOM", "waypoint": 7}
    text, left_out = _animated("[TBOOM]\nStartSound=THorn\n", action)
    assert left_out == []
    assert _actions(text) == ["0: PlayParticles", "Particles: tboom", "Waypoint: 7"]


# What a script plays: a sound or a speech, by its number in the original's list -----------------------

# The lists that a step's number counts through, from 0, in the order their names stand. Their keys are
# only labels.
LISTED = SoundLists(
    parse_ini("[SoundList]\n5=TBeep\n2=THorn\n" + SOUNDS + "[TBeep]\nSounds=tbeep\n", "soundmd.ini"),
    parse_ini("[DialogList]\n1=TGone\n0=TReady\n" + SPEECHES, "evamd.ini"),
    LISTS.themes,
    "Allied",
    LISTS.art,
)


# The example's trigger without what it plays itself: what is written then is what the script plays.
QUIET: list[dict[str, Any]] = [{"action": "reinforce-at", "team": TEAM, "waypoint": 7}]


def _scripted(*steps: dict[str, Any], plays: list[dict[str, Any]] = QUIET) -> tuple[str, list[str]]:
    """The rules as text, and what was left out, of the example whose script has these steps and whose
    trigger these actions."""
    dump = _dump(scripts={SCRIPT: {"steps": list(steps)}}, triggers={TRIGGER: {"actions": plays}})
    rules = m.convert(dump, LISTED, None)
    return render(rules.tree, "").lstrip("\n"), rules.left_out


def _steps(text: str) -> list[str]:
    return _block(text, "World", "MissionTeams", "Scripts", SCRIPT, "Steps")


def test_a_step_names_the_sound_and_the_speech_that_its_number_counts_to() -> None:
    text, left_out = _scripted(
        {"step": "play-sound", "sound-number": 1}, {"step": "play-speech", "speech-number": 1}
    )
    assert left_out == []
    assert _steps(text) == ["0: PlaySound", "\tSound: THorn", "1: PlaySpeech", "\tSpeech: TReady"]


def test_what_only_a_script_plays_is_written_as_what_a_trigger_plays() -> None:
    text, _ = _scripted(
        {"step": "play-sound", "sound-number": 1}, {"step": "play-speech", "speech-number": 1}
    )
    assert _block(text, "World", "MissionSounds") == [
        "Sounds:",
        "\tTHorn:",
        "\t\tFiles: thorna.wav, thornb.wav",
        "\t\tVolume: 70",
        "Speeches:",
        "\tTReady: tall01.wav",
    ]


def test_a_sound_that_a_trigger_and_a_script_both_play_is_written_once() -> None:
    plays = [*QUIET, {"action": "play-sound", "sound": "THorn"}]
    text, _ = _scripted({"step": "play-sound", "sound-number": 1}, plays=plays)
    assert _block(text, "World", "MissionSounds", "Sounds").count("THorn:") == 1


@pytest.mark.parametrize("number", [2, -1])
def test_a_step_whose_number_the_list_hasn_t_got_goes_on_to_the_next_line(number: int) -> None:
    text, left_out = _scripted({"step": "play-sound", "sound-number": number}, {"step": "deploy"})
    assert left_out == [f"script 01000020, line 1: there is no sound {number}"]
    assert _steps(text) == ["0: JumpToLine", "\tLine: 2", "1: Deploy"]


def test_a_step_that_counts_to_a_speech_without_a_file_goes_on_to_the_next_line() -> None:
    text, left_out = _scripted(
        {"step": "deploy"}, {"step": "play-speech", "speech-number": 0}, {"step": "deploy"}
    )
    assert left_out == ["script 01000020, line 2: there is no speech TGone"]
    assert _steps(text) == ["0: Deploy", "1: JumpToLine", "\tLine: 3", "2: Deploy"]
    assert "Speeches:" not in text


def test_what_only_a_script_that_no_team_follows_plays_isn_t_written() -> None:
    dump = _dump(triggers={TRIGGER: {"actions": QUIET}})
    dump["scripts"]["01000021"] = {"name": "Unused", "steps": [{"step": "play-sound", "sound-number": 1}]}
    rules = m.convert(dump, LISTED, None)
    assert _block(render(rules.tree, "").lstrip("\n"), "World", "MissionSounds") == []


def test_only_teams_that_something_makes_and_their_scripts_are_written() -> None:
    dump = _dump()
    dump["teams"]["01000011"] = {**DUMP["teams"][TEAM], "script": "01000021"}
    dump["scripts"]["01000021"] = copy.deepcopy(DUMP["scripts"][SCRIPT])
    text, left_out = _converted(dump)
    assert left_out == ["team 01000011: nothing makes it"]
    assert text == _converted(DUMP)[0]


def test_the_scripts_that_a_followed_one_changes_to_are_written_too() -> None:
    """Those that these change to as well, even in a circle, but none that only one without a team does."""
    goes_to = {SCRIPT: "01000021", "01000021": "01000022", "01000022": SCRIPT, "01000023": "01000024"}
    dump = _dump()
    for name in (*goes_to, "01000024"):
        dump["scripts"][name] = {"name": "", "steps": []}
    for name, other in goes_to.items():
        dump["scripts"][name]["steps"] = [{"step": "change-script", "script": other}]
    text, left_out = _converted(dump)
    assert left_out == []
    scripts = _block(text, "World", "MissionTeams", "Scripts")
    assert [line for line in scripts if not line.startswith("\t")] == [
        "01000020:",
        "01000021:",
        "01000022:",
    ]


@pytest.mark.parametrize(
    "parts",
    [
        pytest.param({"triggers": {TRIGGER: {"actions": []}}}, id="an-ai-trigger"),
        pytest.param({"ai_triggers": {AI_TRIGGER: {"enabled": False}}}, id="an-action"),
    ],
)
def test_a_team_needs_only_one_to_make_it(parts: dict[str, dict[str, Any]]) -> None:
    text, left_out = _converted(_dump(**parts))
    assert left_out == []
    assert _team(text) == _team(_converted(DUMP)[0])


# Teams ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "lines"),
    [
        pytest.param({"veterancy": 3}, ["Level: 2"], id="a-rank"),
        pytest.param({"veterancy": 0}, [], id="no-rank"),
        pytest.param({"group": 6}, ["Group: 6"], id="a-group"),
        pytest.param({"group": -2}, ["TakesAnyGroup: true"], id="any-group"),
        pytest.param({"mind-control-decision": 1}, ["MindControlled: Recruit"], id="recruits"),
        pytest.param({"mind-control-decision": 2}, ["MindControlled: Grind"], id="grinds"),
        pytest.param({"mind-control-decision": 3}, ["MindControlled: BioReactor"], id="fills-a-reactor"),
        pytest.param({"mind-control-decision": 4}, ["MindControlled: Hunt"], id="has-them-hunt"),
        pytest.param({"mind-control-decision": 5}, [], id="keeps-them"),
        pytest.param({"tag": TAG}, ["Tag: 02000001"], id="a-tag"),
        pytest.param({"flags": ["AreTeamMembersRecruitable"]}, ["LetsMembersGo: true"], id="lets-go"),
        pytest.param({"flags": ["Droppod"]}, ["ArrivesByPlane: true"], id="by-plane"),
        pytest.param({"flags": ["Full"]}, ["ArrivesLoaded: true"], id="loaded"),
        pytest.param({"flags": ["IsBaseDefense"]}, ["DefendsBase: true"], id="defends"),
        pytest.param({"flags": ["Recruiter"], "group": -2}, ["TakesAnyGroup: true"], id="recruits-once"),
        pytest.param({"flags": ["Reinforce"]}, ["ReplacesLosses: true"], id="replaces"),
        pytest.param({"flags": ["Suicide"]}, ["IgnoresAttacks: true"], id="ignores"),
        pytest.param({"flags": ["TransportsReturnOnUnload"]}, ["TransportsReturn: true"], id="returns"),
        pytest.param({"flags": ["Whiner", "AvoidThreats", "Autocreate"]}, [], id="nothing"),
        pytest.param(
            {"flags": ["UseTransportOrigin"], "transport-waypoint": 7}, ["TransportWaypoint: 7"], id="origin"
        ),
        pytest.param({"transport-waypoint": 7}, [], id="an-origin-it-doesn-t-use"),
    ],
)
def test_a_team_s_wishes_are_fields_of_their_own(changes: dict[str, Any], lines: list[str]) -> None:
    text, left_out = _converted(_dump(teams={TEAM: {"flags": [], **changes}}))
    assert left_out == []
    always = [
        "Name: Relief",
        "House: Blue",
        "Members: mtnk, mtnk, e1",
        "Script: 01000020",
        "Waypoint: 7",
        "Max: 5",
        "Priority: 4",
    ]
    assert [line for line in _team(text) if line not in always] == lines


def test_a_team_at_its_defaults_says_little() -> None:
    changes = {"name": "", "max": -1, "priority": 0, "waypoint": None, "flags": []}
    text, _ = _converted(_dump(teams={TEAM: changes}))
    assert _team(text) == ["House: Blue", "Members: mtnk, mtnk, e1", "Script: 01000020"]


def test_the_first_waypoint_is_nought() -> None:
    dump = _dump(teams={TEAM: {"waypoint": 0, "transport-waypoint": 0, "flags": ["UseTransportOrigin"]}})
    dump["waypoints"]["0"] = [32, 85]
    assert {"Waypoint: 0", "TransportWaypoint: 0"} <= set(_team(_converted(dump)[0]))


def test_a_team_may_be_of_no_house() -> None:
    """The teams of the game's own AI triggers belong to whichever house makes them."""
    text, left_out = _converted(_dump(teams={TEAM: {"house": None}}))
    assert left_out == []
    assert [line for line in _team(text) if line.startswith("House")] == []


def test_a_team_may_have_no_script() -> None:
    text, left_out = _converted(_dump(teams={TEAM: {"script": None}}))
    assert left_out == []
    assert [line for line in _team(text) if line.startswith("Script")] == []
    assert "Scripts:" not in text


# Houses and AI triggers ---------------------------------------------------------


def test_a_house_s_habits_are_fields_of_their_own() -> None:
    habits = [
        "SuperWeapons",
        "Production",
        "GuardArea",
        "RepairSell",
        "AutoCrush",
        "Scatter",
        "ContentScan",
        "Aircraft",
        "Harvester",
        "SellBack",
    ]
    changes = {"credits": 0, "tech-level": 0, "edge": "North", "base": [], "automatic": habits}
    text, _ = _converted(_dump(houses={"Red Base": changes}))
    assert _block(text, "World", "MissionHouses", "Houses", "Red Base") == [
        "GuardsArea: true",
        "ReplacesMiners: true",
        "Produces: true",
        "RepairsBuildings: true",
        "SellsBuildings: true",
        "FiresSuperweapons: true",
    ]


@pytest.mark.parametrize(("house", "is_named"), [("Red Base", True), ("Blue", True), ("Blue", False)])
def test_a_house_that_the_player_commands_does_nothing_by_itself(house: str, is_named: bool) -> None:
    """Its units stand as the player's own do, whatever the map gives it for a computer. Not every map says
    of the player's own house that they command it."""
    changes = {"player": is_named, "automatic": ["Production", "GuardArea"]}
    text, _ = _converted(_dump(houses={house: changes}))
    lines = _block(text, "World", "MissionHouses", "Houses", house)
    assert [line for line in lines if line.endswith(": true")] == []


def test_a_house_builds_its_base_in_the_order_of_its_plan() -> None:
    base = [["NAPOWR", 52, 77], ["GAPOWR", 50, 77], ["NAPOWR", 52, 79]]
    text, _ = _converted(_dump(houses={"Red Base": {"base": base}}))
    assert _block(text, "World", "MissionHouses", "Houses", "Red Base", "Base") == [
        "0: napowr",
        "\tCell: 60,44",
        "1: gapowr",
        "\tCell: 58,44",
        "2: napowr",
        "\tCell: 60,46",
    ]


def test_a_house_plans_no_building_that_the_dump_lists_as_described_by_no_rules() -> None:
    """The original would put it up with no rules at all."""
    base = [["NAPOWR", 52, 77], ["TSHED", 50, 77], ["GAPOWR", 52, 79]]
    dump = _dump(houses={"Red Base": {"base": base}})
    dump["missing"] = {"buildings": ["TSHED"]}
    text, left_out = _converted(dump)
    assert _block(text, "World", "MissionHouses", "Houses", "Red Base", "Base") == [
        "0: napowr",
        "\tCell: 60,44",
        "1: gapowr",
        "\tCell: 60,46",
    ]
    assert [line for line in left_out if line.startswith("house ")] == [
        "house Red Base, planned building 1: no rules describe TSHED"
    ]


def test_an_edge_is_one_whatever_the_case_of_its_letters() -> None:
    text, _ = _converted(_dump(houses={"Blue": {"edge": "SOUTH"}, "Red Base": {"edge": "north"}}))
    assert "Edge: South" in _block(text, "World", "MissionHouses", "Houses", "Blue")
    assert "Edge" not in "".join(_block(text, "World", "MissionHouses", "Houses", "Red Base"))


def test_a_country_is_its_house_s_whatever_the_case_of_its_letters() -> None:
    text, _ = _converted(
        _dump(
            houses={"Blue": {"country": "blueland"}},
            triggers={TRIGGER: {"house": "BLUELAND"}},
            teams={TEAM: {"house": "BlueLand"}},
        )
    )
    assert _trigger(text)[1] == "House: Blue"
    assert _team(text)[1] == "House: Blue"


def test_a_house_of_a_country_that_only_it_has_owns_that_country_s_teams() -> None:
    houses = {
        "Blue": {"country": "Blue"},
        "Red Base": {"country": "Redland"},
        "Red": {**DUMP["houses"]["Red Base"]},
    }
    text, left_out = _converted(_dump(houses=houses, teams={TEAM: {"house": "Redling"}}))
    assert left_out == []
    assert _team(text)[1] == "House: Red"
    assert _trigger(text)[1] == "Enabled: false"


def test_a_house_without_anything_to_say_is_still_there() -> None:
    changes = {"credits": None, "tech-level": None, "edge": None, "player": False}
    text, _ = _converted(_dump(houses={"Blue": changes}))
    assert _block(text, "World", "MissionHouses", "Houses")[:2] == ["Blue:", "Red Base:"]


@pytest.mark.parametrize(
    ("sign", "word"),
    [("<=", "AtMost"), ("=", "Exactly"), (">=", "AtLeast"), (">", "More"), ("!=", "Not")],
)
def test_an_ai_trigger_s_sign_is_a_word(sign: str, word: str) -> None:
    text, _ = _converted(_dump(ai_triggers={AI_TRIGGER: {"comparison": sign}}))
    assert f"Comparison: {word}" in _ai_trigger(text)


def test_an_ai_trigger_at_its_defaults_says_little() -> None:
    changes = {
        "name": "",
        "house": "anyone",
        "tech-level": 0,
        "condition": "always",
        "comparison": "<",
        "amount": 0,
        "weights": [0.0, 0.0, 0.0],
    }
    text, left_out = _converted(_dump(ai_triggers={AI_TRIGGER: changes}))
    assert left_out == []
    assert _ai_trigger(text) == ["Teams: 01000010"]


def test_an_ai_trigger_names_its_side_its_purpose_and_its_difficulties() -> None:
    changes = {"side": "yuri", "base-defense": True, "difficulties": ["hard"], "teams": [TEAM, TEAM]}
    text, _ = _converted(_dump(ai_triggers={AI_TRIGGER: changes}))
    assert _ai_trigger(text)[2] == "Teams: 01000010, 01000010"
    assert _ai_trigger(text)[-3:] == ["Side: Yuri", "DefendsBase: true", "Difficulties: hard"]


def test_a_type_that_the_condition_doesn_t_ask_for_isn_t_written() -> None:
    changes = {"condition": "enemy-credits", "amount": 1000}
    text, left_out = _converted(_dump(ai_triggers={AI_TRIGGER: changes}))
    assert left_out == []
    assert [line for line in _ai_trigger(text) if line.startswith(("Condition", "Type"))] == [
        "Condition: EnemyCredits"
    ]


@pytest.mark.parametrize(
    ("condition", "word"),
    [("enemy-owns", "EnemyOwns"), ("neutral-owns", "NeutralOwns"), ("owner-owns", "OwnerOwns")],
)
def test_an_ai_trigger_that_asks_who_owns_a_type_names_it(condition: str, word: str) -> None:
    text, _ = _converted(_dump(ai_triggers={AI_TRIGGER: {"condition": condition}}))
    assert _ai_trigger(text)[4:6] == [f"Condition: {word}", "Type: gapowr"]


@pytest.mark.parametrize(
    ("changes", "why"),
    [
        pytest.param({"object": None}, "it asks who owns a type and names none", id="of-nothing"),
        pytest.param({"house": None}, "it has no house", id="of-no-house"),
        pytest.param(
            {"house": "Nowhere"}, "no house has the country Nowhere", id="of-a-country-without-a-house"
        ),
        pytest.param({"teams": ["01000098"]}, "it has no team", id="without-a-team"),
    ],
)
def test_an_ai_trigger_that_can_t_act_is_left_out(changes: dict[str, Any], why: str) -> None:
    text, left_out = _converted(_dump(ai_triggers={AI_TRIGGER: changes}))
    assert left_out == [f"AI trigger 03000001: {why}"]
    assert "AITriggers:" not in text


def test_an_ai_trigger_sends_the_team_that_is_there() -> None:
    text, left_out = _converted(_dump(ai_triggers={AI_TRIGGER: {"teams": ["01000098", TEAM]}}))
    assert left_out == ["AI trigger 03000001: there is no team 01000098"]
    assert _ai_trigger(text)[2] == "Teams: 01000010"


@pytest.mark.parametrize("changes", [{"enabled": False}, {"enabled": None}, {"difficulties": []}])
def test_an_ai_trigger_that_never_acts_is_left_out_without_a_word(changes: dict[str, Any]) -> None:
    text, left_out = _converted(_dump(ai_triggers={AI_TRIGGER: changes}))
    assert left_out == []
    assert "AITriggers:" not in text


# Errors -----------------------------------------------------------------------


def _two_tags(dump: dict[str, Any]) -> None:
    dump["tags"]["02000002"] = copy.deepcopy(DUMP["tags"][TAG])


def _two_houses(dump: dict[str, Any]) -> None:
    dump["houses"]["Blue"]["country"] = "Redling"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        pytest.param(
            lambda dump: dump["triggers"][TRIGGER].update(events=[]),
            "trigger 01000001: it waits for nothing",
            id="a-trigger-without-events",
        ),
        pytest.param(_two_tags, "trigger 01000001: two tags lead to it", id="a-trigger-in-two-tags"),
        pytest.param(
            lambda dump: dump["triggers"][TRIGGER].update(linked=TRIGGER),
            "trigger 01000001: it links back to itself",
            id="a-trigger-that-links-to-itself",
        ),
        pytest.param(_two_houses, "house Red Base: it has the country of Blue, Redling", id="one-country"),
        pytest.param(
            lambda dump: dump["triggers"][TRIGGER].update(
                events=[{"event": "low-power", "house": "Nowhere"}]
            ),
            "trigger 01000001: no house has the country Nowhere",
            id="an-event-s-house",
        ),
        pytest.param(
            lambda dump: dump["triggers"][TRIGGER].update(
                events=[{"event": "type-exists", "count": 1, "type": 12}]
            ),
            "trigger 01000001: a type is known by its name, not as number 12",
            id="an-event-s-type",
        ),
        pytest.param(
            lambda dump: dump["scripts"][SCRIPT]["steps"].append({"step": "take-posture", "mission": "open"}),
            "script 01000020, step 3: units have no posture open",
            id="a-posture",
        ),
        pytest.param(
            lambda dump: dump["houses"]["Blue"].update(edge="Middle"),
            "house Blue: a map has no edge Middle",
            id="an-edge",
        ),
        pytest.param(
            lambda dump: dump["triggers"]["01000001"]["actions"].append({"action": "win", "house": None}),
            "trigger 01000001: it has no house",
            id="an-action-s-house",
        ),
        pytest.param(
            lambda dump: dump["teams"][TEAM].update(house="Nowhere"),
            "team 01000010: no house has the country Nowhere",
            id="a-team-s-house",
        ),
        pytest.param(
            lambda dump: dump["teams"][TEAM].update(script="01000029"),
            "team 01000010: there is no script 01000029",
            id="a-team-s-script",
        ),
        pytest.param(
            lambda dump: dump["teams"][TEAM].update(waypoint=12),
            "team 01000010: there is no waypoint 12",
            id="a-team-s-waypoint",
        ),
        pytest.param(
            lambda dump: dump["teams"][TEAM].update(
                {"flags": ["UseTransportOrigin"], "transport-waypoint": 12}
            ),
            "team 01000010: there is no waypoint 12",
            id="where-a-transport-starts",
        ),
        pytest.param(
            lambda dump: dump["teams"][TEAM].update(tag="02000009"),
            "team 01000010: there is no tag 02000009",
            id="a-team-s-tag",
        ),
        pytest.param(
            lambda dump: dump["teams"][TEAM].update(flags=["Sings"]),
            "team 01000010: no field stands for Sings",
            id="a-flag",
        ),
        pytest.param(
            lambda dump: dump["triggers"][TRIGGER].update(actions=[{"action": "open-sidebar-tab", "tab": 4}]),
            "trigger 01000001: the sidebar has no tab 4",
            id="a-sidebar-s-tab",
        ),
        pytest.param(
            lambda dump: dump["houses"]["Red Base"].update(automatic=["Sings"]),
            "house Red Base: no field stands for Sings",
            id="a-habit",
        ),
        pytest.param(
            lambda dump: dump["ai-triggers"][AI_TRIGGER].update(weights=[50.5, 20.0, 70.0]),
            "AI trigger 03000001: the weight 50.5 isn't whole",
            id="a-weight",
        ),
        pytest.param(
            lambda dump: dump["ai-triggers"][AI_TRIGGER].update(weights=[50.0, 20.0, float("inf")]),
            "AI trigger 03000001: the weight inf isn't whole",
            id="a-weight-without-end",
        ),
    ],
)
def test_what_the_tool_can_t_judge_is_an_error(
    change: Callable[[dict[str, Any]], None], message: str
) -> None:
    dump = _dump()
    change(dump)
    with pytest.raises(m.MissionDataError, match=f"^{re.escape(message)}"):
        m.convert(dump, LISTS)


def test_two_triggers_that_link_to_each_other_are_an_error() -> None:
    with pytest.raises(m.MissionDataError, match="links back to itself"):
        m.convert(_chain(linked=TRIGGER), LISTS)


# What isn't played yet ----------------------------------------------------------


def test_what_no_class_plays_yet_is_written_by_its_name_if_allowed() -> None:
    played = frozenset(("EnteredByEvent", "SetLocalAction", "MoveToStep"))
    text, left_out = _converted(DUMP, played)
    assert left_out == []
    assert _block(text, "World", "MissionTriggers", "Tags", TAG, "Triggers", TRIGGER, "Events")[2:] == [
        "1: NotPlayed",
        "\tName: LocalClear",
    ]
    assert _block(text, "World", "MissionTriggers", "Tags", TAG, "Triggers", TRIGGER, "Actions")[2:] == [
        "1: NotPlayed",
        "\tName: ReinforceAt",
        "2: NotPlayed",
        "\tName: PlaySoundAt",
        "3: NotPlayed",
        "\tName: PlaySpeech",
    ]
    assert _block(text, "World", "MissionTeams", "Scripts", SCRIPT, "Steps")[2:] == [
        "1: NotPlayed",
        "\tName: AttackBuilding",
    ]
    assert TEAM in text, "a team that only an action without a class names is still written"


def test_a_posture_that_ours_don_t_have_takes_a_class_of_its_own() -> None:
    steps = [{"step": "take-posture", "mission": word} for word in ("sleep", "rescue")]
    text, _ = _converted(_dump(scripts={SCRIPT: {"steps": steps}}), frozenset(("TakePostureStep",)))
    assert _block(text, "World", "MissionTeams", "Scripts", SCRIPT, "Steps") == [
        "0: TakePosture",
        "\tPosture: Sleep",
        "1: NotPlayed",
        "\tName: TakePostureRescue",
    ]


@pytest.mark.parametrize("played", [None, frozenset(("TakePostureHarvestStep",))], ids=["unasked", "played"])
def test_a_posture_that_a_step_of_its_own_plays_names_the_step(played: frozenset[str] | None) -> None:
    steps = [{"step": "take-posture", "mission": "harvest"}]
    text, _ = _converted(_dump(scripts={SCRIPT: {"steps": steps}}), played)
    assert _block(text, "World", "MissionTeams", "Scripts", SCRIPT, "Steps") == ["0: TakePostureHarvest"]


@pytest.mark.parametrize("off", [{"enabled": False}, {"difficulties": []}])
def test_a_team_of_an_ai_trigger_that_is_switched_off_is_left_out_without_a_word(off: dict[str, Any]) -> None:
    dump = _dump()
    name, trigger = next(iter(dump["ai-triggers"].items()))
    dump["teams"]["SPARE"] = dump["teams"]["IDLE"] = next(iter(dump["teams"].values()))
    dump["ai-triggers"] = {name: {**trigger, **off, "teams": ["SPARE"]}}

    left_out = m.convert(dump, LISTS).left_out

    assert "team IDLE: nothing makes it" in left_out
    assert "team SPARE: nothing makes it" not in left_out


def test_a_team_of_an_ai_trigger_that_is_on_but_left_out_is_named_too() -> None:
    dump = _dump()
    name, trigger = next(iter(dump["ai-triggers"].items()))
    dump["teams"]["SPARE"] = next(iter(dump["teams"].values()))
    dump["ai-triggers"] = {name: {**trigger, "house": None, "teams": ["SPARE"]}}

    assert "team SPARE: nothing makes it" in m.convert(dump, LISTS).left_out


def test_the_postures_are_those_of_our_sources() -> None:
    source = (m.MISSIONS / "Posture.cs").read_text(encoding="utf-8")
    names = re.findall(r"^\t\t(\w+),?$", source, re.MULTILINE)
    assert {re.sub(r"(?<=[a-z])(?=[A-Z])", "-", name).lower() for name in names} == set(m.POSTURES.values())


def test_the_classes_there_are_come_from_our_sources(tmp_path: pathlib.Path) -> None:
    for folder, text in {
        "Events": "public sealed class NeverEvent : MissionEvent\n\tpublic abstract class ByHouseEvent",
        "Actions": "\tpublic class NothingAction : MissionAction\n\t// class OldAction\n\tclass HiddenAction",
        "Steps": "\tpublic class DeployStep : MemberStep\n\tpublic class Stepper",
    }.items():
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "Some.cs").write_text(text, encoding="utf-8")
    (tmp_path / "Other.cs").write_text("public class OtherStep", encoding="utf-8")
    assert m.played_classes(tmp_path) == {"NeverEvent", "NothingAction", "DeployStep"}


def test_our_own_sources_play_the_first_names() -> None:
    assert {"TimeElapsedEvent", "EnableTriggerAction", "JumpToLineStep"} <= m.played_classes(m.MISSIONS)


# A public class of our sources: its name, the class it is made from if it says, and its body if it has one.
CLASS = re.compile(
    r"^\tpublic (?:sealed |abstract )?class (\w+)(?:<[^>\n]*>)?(?:\s*:\s*(\w+))?[^\n{]*"
    r"(?:\{ \}|\n\t\{\n(.*?)\n\t\})$",
    re.MULTILINE | re.DOTALL,
)
# A line of a class's body that declares a field that rules may give it: public, and of each of its things.
FIELD = re.compile(r"\t\tpublic (?!static |const )[\w<>\[\]?,. ]+ (\w+)(?: = .*)?;")


def _is_attribute(line: str) -> bool:
    """Whether a line of a class's body is an attribute of what follows, or goes on with one."""
    return line.startswith(("\t\t[", "\t\t\t"))


def _loaded_fields(folder: pathlib.Path) -> dict[str, dict[str, bool]]:
    """Each public class of the sources under `folder`, with the fields that rules may give it, its own and
    those of the classes it is made from, each with whether the rules must (as `FieldLoader` loads them for
    `MissionYaml.Load`)."""
    made_from: dict[str, str] = {}
    own: dict[str, dict[str, bool]] = {}
    for path in sorted(folder.rglob("*.cs")):
        for name, base, body in CLASS.findall(path.read_text(encoding="utf-8")):
            made_from[name], own[name] = base, {}
            lines = body.split("\n")
            for number, line in enumerate(lines):
                if field := FIELD.fullmatch(line):
                    attributes = " ".join(itertools.takewhile(_is_attribute, reversed(lines[:number])))
                    if "FieldLoader.Ignore" not in attributes:
                        own[name][field[1]] = "FieldLoader.Require" in attributes

    def loaded(name: str) -> dict[str, bool]:
        return {**loaded(made_from[name]), **own[name]} if name in own else {}

    return {name: loaded(name) for name in own}


def _things(word: str, meaning: triggers_dump.Meaning) -> list[dict[str, Any]]:
    """An event, action or step of this meaning as the dump holds it, each of its values 0; if it takes a
    posture, once with one that ours have and once with each that has a class of its own."""
    thing: dict[str, Any] = {word: meaning.name, **dict.fromkeys(triggers_dump.keys_of(meaning.kinds), 0)}
    if "mission" not in thing:
        return [thing]
    return [{**thing, "mission": posture} for posture in (min(m.POSTURES), *sorted(m.OWN_POSTURES))]


def _as_imported(word: str, thing: dict[str, Any]) -> dict[str, Any]:
    """The thing as the import hands it on: a step that plays a sound or a speech by its number in the
    original's list has the name that the number counts to instead."""
    return {m.NUMBERED.get(kind, kind): value for kind, value in thing.items()} if word == "step" else thing


def test_each_of_our_classes_loads_what_the_import_writes_for_it() -> None:
    # A class that lacks a field that the import writes, or needs one that it doesn't, refuses the rules of
    # every mission with its event, action or step. No test map shows it, as they are written by hand.
    types = triggers_dump.load_types(triggers_dump.TYPES.read_text(encoding="utf-8"))
    sections = {"event": types.events, "action": types.actions, "step": types.script_actions}
    loaded = _loaded_fields(m.MISSIONS)
    played = m.played_classes(m.MISSIONS)
    wrong = []
    for word, meanings in sections.items():
        for thing in (_as_imported(word, t) for meaning in meanings.values() for t in _things(word, meaning)):
            name = m.class_of(word, thing) + word.capitalize()
            if name in played:
                written = (kind for kind, value in thing.items() if m.is_written(word, kind, value))
                fields = {m.field_of(kind) for kind in written}
                needs = {field for field, must in loaded[name].items() if must}
                if fields - loaded[name].keys() or needs - fields:
                    wrong.append(f"{name}: written {sorted(fields)}, loads {loaded[name]}")
    assert wrong == []


# Command line -----------------------------------------------------------------


@pytest.fixture
def repo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    monkeypatch.setattr(m, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(m, "EXTRACTED", tmp_path)
    (tmp_path / "triggers.json").write_text(json.dumps(DUMP), encoding="utf-8")
    (tmp_path / "soundmd.ini").write_text(SOUNDS, encoding="utf-8")
    (tmp_path / "evamd.ini").write_text(SPEECHES, encoding="utf-8")
    (tmp_path / "thememd.ini").write_text(THEMES, encoding="utf-8")
    (tmp_path / "artmd.ini").write_text("", encoding="utf-8")
    return tmp_path


def _run(
    repo: pathlib.Path,
    *arguments: str,
    side: str = "Allied",
    output: str = "mods/yr/maps/campaign/t/triggers.yaml",
) -> int:
    return m.main([str(repo / "triggers.json"), str(repo / output), "--side", side, *arguments])


def test_the_command_writes_the_file(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(repo) == 0
    text = (repo / "mods/yr/maps/campaign/t/triggers.yaml").read_text(encoding="utf-8")
    assert text.startswith("# Generated by tools/import/mission_data.py")
    assert text.endswith("\n" + _converted(DUMP)[0])
    assert capsys.readouterr().out.startswith("wrote ")


def test_the_announcer_is_the_side_s_and_the_lists_may_lie_elsewhere(repo: pathlib.Path) -> None:
    lists = {"--sounds": "soundmd.ini", "--speeches": "evamd.ini", "--themes": "thememd.ini"}
    for name in lists.values():
        (repo / name).rename(repo / f"other-{name}")
    elsewhere = [word for option, name in lists.items() for word in (option, str(repo / f"other-{name}"))]
    assert _run(repo, *elsewhere, side="Russian") == 0
    text = (repo / "mods/yr/maps/campaign/t/triggers.yaml").read_text(encoding="utf-8")
    assert "\t\t\tTReady: trus01.wav\n" in text


def test_the_art_rules_may_lie_elsewhere(repo: pathlib.Path) -> None:
    dump = _dump(triggers={TRIGGER: {"actions": [ANIMATION]}})
    (repo / "triggers.json").write_text(json.dumps(dump), encoding="utf-8")
    (repo / "artmd.ini").rename(repo / "other-artmd.ini")
    (repo / "other-artmd.ini").write_text("[TBOOM]\nStartSound=THorn\n", encoding="utf-8")
    assert _run(repo, "--art", str(repo / "other-artmd.ini")) == 0
    text = (repo / "mods/yr/maps/campaign/t/triggers.yaml").read_text(encoding="utf-8")
    assert _actions(text) == [*ALONE, "Sound: THorn"]


def test_a_dry_run_says_what_is_left_out_and_writes_nothing(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dump = _dump(ai_triggers={AI_TRIGGER: {"object": None}})
    (repo / "triggers.json").write_text(json.dumps(dump), encoding="utf-8")
    assert _run(repo, "--dry-run") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "left out: AI trigger 03000001: it asks who owns a type and names none"
    assert lines[1].startswith("would write ")
    assert not (repo / "mods").exists()


def test_the_command_allows_what_isn_t_played_yet_only_when_told(
    repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(m, "MISSIONS", repo / "Missions")
    output = repo / "mods/yr/maps/campaign/t/triggers.yaml"
    assert _run(repo) == 0
    assert "NotPlayed" not in output.read_text(encoding="utf-8")
    assert _run(repo, "--allow-missing") == 0
    assert output.read_text(encoding="utf-8").count("NotPlayed") == 8


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("{", "triggers.json", id="no-json"),
        pytest.param("[]", "the dump is no table", id="a-list"),
        pytest.param(json.dumps({**DUMP, "teams": []}), "the dump's teams are no table", id="a-listed-part"),
        pytest.param(
            json.dumps({key: part for key, part in DUMP.items() if key != "size"}), "size", id="an-older-dump"
        ),
        pytest.param(json.dumps(_dump(teams={TEAM: {"flags": ["Sings"]}})), "Sings", id="an-unknown-flag"),
        pytest.param(
            json.dumps({**DUMP, "basic": {}}), "gives its player the house None", id="nobody-s-house"
        ),
        pytest.param(
            json.dumps(_dump(houses={"Blue:Two": {**DUMP["houses"]["Blue"], "country": "Two"}})),
            "Blue:Two",
            id="what-yaml-can-t-hold",
        ),
    ],
)
def test_a_dump_that_can_t_be_turned_writes_nothing(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], text: str, message: str
) -> None:
    (repo / "triggers.json").write_text(text, encoding="utf-8")
    assert _run(repo) == 1
    assert message in capsys.readouterr().err
    assert not (repo / "mods").exists()


def test_a_dump_in_another_encoding_is_an_error(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "triggers.json").write_bytes(b'{"map": "S\xfcd"}')
    assert _run(repo) == 1
    assert capsys.readouterr().err.startswith(f"error: {repo / 'triggers.json'}: ")


def test_a_file_that_can_t_be_written_is_an_error(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "mods").write_text("no folder", encoding="utf-8")
    assert _run(repo) == 1
    assert capsys.readouterr().err.startswith(f"error: {repo / 'mods/yr/maps/campaign/t/triggers.yaml'}: ")


@pytest.mark.parametrize("file", ["triggers.json", "soundmd.ini", "evamd.ini", "thememd.ini"])
def test_a_file_that_isn_t_there_is_an_error(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], file: str
) -> None:
    (repo / file).unlink()
    assert _run(repo) == 1
    assert file in capsys.readouterr().err
    assert not (repo / "mods").exists()


@pytest.mark.parametrize(
    ("sounds", "message"),
    [
        pytest.param(
            "[THorn]\nSounds=thorn\nVolume=loud\n", "[THorn] Volume: not an integer", id="no-number"
        ),
        pytest.param("[THorn]\nSounds=thorn\nSounds=tbell\n", "Sounds has different values", id="two-values"),
    ],
)
def test_a_list_that_can_t_be_turned_writes_nothing(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], sounds: str, message: str
) -> None:
    (repo / "soundmd.ini").write_text(sounds, encoding="utf-8")
    assert _run(repo) == 1
    assert message in capsys.readouterr().err
    assert not (repo / "mods").exists()


def test_nothing_is_written_where_git_would_see_it(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(repo, output="mods/yr/missions/t/triggers.yaml") == 2
    assert "importers write only under" in capsys.readouterr().err
    assert not (repo / "mods").exists()


def test_a_tag_keeps_the_carriers_that_the_map_has() -> None:
    whole = m.convert(DUMP, LISTS).tree
    carriers = "\t\t\t\tActors: "
    said = render(whole, "").splitlines()
    lines = [line for line in said if line.startswith(carriers)]
    names = [name for line in lines for name in line.removeprefix(carriers).split(", ")]
    assert names

    assert m.without_carriers(whole, names) == (whole, [])
    bare, told = m.without_carriers(whole, [])
    assert render(bare, "").splitlines() == [line for line in said if line not in lines]
    assert [line.rsplit(" ", 1)[1] for line in told] == names

    untagged = m.convert({**DUMP, "tags": {}}, LISTS).tree
    assert m.without_carriers(untagged, []) == (untagged, [])
