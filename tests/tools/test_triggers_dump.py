"""Tests for tools/import/triggers_dump.py, on a small made-up mission with types and houses of its own."""

from __future__ import annotations

import copy
import json
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import triggers_dump as t
from ini import parse_ini

TYPES = t.load_types(t.TYPES.read_text(encoding="utf-8"))

RULES = """\
[Countries]
0=Blueland
1=Redland
[BuildingTypes]
0=TPOWER
1=TTOWER
[VehicleTypes]
0=TTANK
[InfantryTypes]
0=TSOLDIER
[AircraftTypes]
0=TPLANE
[SuperWeaponTypes]
0=TStormSpecial
[Animations]
0=TBOOM
[VoxelAnims]
0=TDebris
[IQ]
MaxIQLevels=5
TProduction=5
TGuardArea=2
[TTANK]
TechLevel=6
[TSOLDIER]
TechLevel=4
"""

ART = "[Movies]\n0=tintro\n1=toutro\n"

AT_LEAST_TWO = "02000000" + "03000000" + "0" * 48  # the amount, the comparison, and six numbers nothing reads

MISSION = f"""\
[Basic]
Player=Blue
NextScenario=NEXT.MAP
[Map]
Size=0,0,40,60
Theater=TEMPERATE
[Houses]
0=Blue
1=Red Base
[Blue]
Country=Blueland
PlayerControl=yes
Allies=Blue
Credits=50
TechLevel=10
IQ=0
Edge=South
Color=TBlue
PercentBuilt=0
NodeCount=0
[Red Base]
Country=Redling
PlayerControl=no
Allies=Red Base,Blue
Credits=0
TechLevel=9
IQ=5
Edge=North
Color=TRed
PercentBuilt=100
NodeCount=2
000=TPOWER,10,20
001=TTOWER,12,20
[Countries]
0=Redland
1=Redling
[VariableNames]
0=Gate open,0
1=Bridge up,1
[Waypoints]
0=20010
27=31007
[CellTags]
20011=02000001
[Triggers]
01000001=Blueland,<none>,Blue wins,0,1,1,1,0
01000002=Redling,01000001,The wave,1,0,1,1,0
[Events]
01000001=2,11,0,2,60,2,4,TTANK
01000002=1,1,0,-1
[Actions]
01000001=1,1,0,0,0,0,0,0,A
01000002=3,80,1,01000010,0,0,0,0,AB,11,4,txt_wave,0,0,0,0,A,53,2,01000099,0,0,0,0,A
[Tags]
02000001=0,The gate,01000002
02000002=2,The tower,01000001
[TeamTypes]
0=01000010
[01000010]
Name=Red wave
House=Redling
Script=01000020
TaskForce=01000030
Waypoint=AB
Max=5
Priority=4
Group=-1
TechLevel=0
VeteranLevel=1
Tag=02000001
Full=yes
Autocreate=no
Suicide=yes
[ScriptTypes]
0=01000020
[01000020]
Name=To the gate
0=3,27
1=46,65537
2=11,15
[TaskForces]
0=01000030
[01000030]
Name=Two tanks
0=2,TTANK
1=4,TSOLDIER
Group=-1
[AITriggerTypes]
03000001=Rush,01000010,Redling,3,0,TTOWER,{AT_LEAST_TWO},50.000000,20.500000,70.000000,1,0,2,0,<none>,0,1,1
[AITriggerTypesEnable]
03000001=yes
0500000A=no
[Structures]
4=Red Base,TTOWER,256,12,20,64,02000002,0,0,0,0,0,0,0,0,0,0
[Units]
0=Blue,TTANK,256,30,31,0,Guard,None,0,-1,0,-1,0,0
[Infantry]
7=Blue,TSOLDIER,256,30,32,2,Guard,64,02000001,0,-1,0,0,0
[Aircraft]
0=Blue,TPLANE,256,33,30,0,Sleep,02000001,0,-1,0,0
[TTANK]
Strength=1
"""

GRAPH: dict[str, t.Json] = {
    "map": "tmission",
    "size": [40, 60],
    "basic": {"Player": "Blue", "NextScenario": "NEXT.MAP"},
    "houses": {
        "Blue": {
            "country": "Blueland",
            "player": True,
            "allies": ["Blue"],
            "credits": 50,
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
            "allies": ["Red Base", "Blue"],
            "credits": 0,
            "tech-level": 9,
            "iq": 5,
            "automatic": ["TProduction", "TGuardArea"],
            "edge": "North",
            "color": "TRed",
            "percent-built": 100,
            "base": [["TPOWER", 10, 20], ["TTOWER", 12, 20]],
        },
    },
    "variables": {"0": {"name": "Gate open", "set": False}, "1": {"name": "Bridge up", "set": True}},
    "waypoints": {"0": [10, 20], "27": [7, 31]},
    "triggers": {
        "01000001": {
            "name": "Blue wins",
            "house": "Blueland",
            "linked": None,
            "disabled": False,
            "difficulties": ["easy", "medium", "hard"],
            "events": [
                {"event": "all-destroyed", "house": "Redling"},
                {"event": "type-exists", "count": 4, "type": "TTANK"},
            ],
            "actions": [{"action": "win", "house": "Blueland"}],
        },
        "01000002": {
            "name": "The wave",
            "house": "Redling",
            "linked": "01000001",
            "disabled": True,
            "difficulties": ["medium", "hard"],
            "events": [{"event": "entered-by", "house": "anyone"}],
            "actions": [
                {"action": "reinforce-at", "team": "01000010", "waypoint": 27},
                {"action": "show-text", "text": "txt_wave"},
                {"action": "enable-trigger", "trigger": "01000099"},
            ],
        },
    },
    "tags": {
        "02000001": {
            "name": "The gate",
            "trigger": "01000002",
            "repeat": "once",
            "cells": [[11, 20]],
            "objects": [
                {"name": "Infantry7", "type": "TSOLDIER", "house": "Blue", "cell": [30, 32]},
                {"name": "Aircraft0", "type": "TPLANE", "house": "Blue", "cell": [33, 30]},
            ],
            "teams": ["01000010"],
        },
        "02000002": {
            "name": "The tower",
            "trigger": "01000001",
            "repeat": "always",
            "cells": [],
            "objects": [{"name": "Structure4", "type": "TTOWER", "house": "Red Base", "cell": [12, 20]}],
            "teams": [],
        },
    },
    "teams": {
        "01000010": {
            "name": "Red wave",
            "house": "Redling",
            "script": "01000020",
            "members": [["TTANK", 2], ["TSOLDIER", 4]],
            "waypoint": 27,
            "transport-waypoint": None,
            "tag": "02000001",
            "max": 5,
            "priority": 4,
            "group": -1,
            "tech-level": 0,
            "veterancy": 1,
            "mind-control-decision": None,
            "flags": ["Full", "Suicide"],
        }
    },
    "scripts": {
        "01000020": {
            "name": "To the gate",
            "steps": [
                {"step": "move-to", "waypoint": 27},
                {"step": "attack-building", "building": "TTOWER", "which": "most-threat"},
                {"step": "take-posture", "mission": "hunt"},
            ],
        }
    },
    "ai-triggers": {
        "03000001": {
            "name": "Rush",
            "enabled": True,
            "teams": ["01000010"],
            "house": "Redling",
            "tech-level": 6,
            "condition": "enemy-owns",
            "object": "TTOWER",
            "comparison": ">=",
            "amount": 2,
            "weights": [50.0, 20.5, 70.0],
            "skirmish": True,
            "side": "soviet",
            "base-defense": False,
            "difficulties": ["medium", "hard"],
        }
    },
    "missing": {"triggers": ["01000099"]},
    "own-rules": ["Countries", "TTANK"],
}


def _reader(mission: str) -> t.MissionReader:
    file = parse_ini(mission, "tmission.map")
    return t.MissionReader("tmission", file, t.NumberedNames(parse_ini(RULES), parse_ini(ART), file), TYPES)


def _changed(old: str, new: str) -> str:
    """The whole mission with one line of it changed, or taken out."""
    assert MISSION.count(old) == 1, old
    return MISSION.replace(old, new)


def test_a_mission_becomes_the_graph_of_its_design_note() -> None:
    graph = _reader(MISSION).graph()
    assert graph == GRAPH
    assert list(graph) == list(GRAPH)


@pytest.mark.parametrize(
    ("line", "events"),
    [
        pytest.param("0", [], id="none"),
        pytest.param("1,8,0,0", [{"event": "at-once"}], id="a-value-nothing-reads"),
        pytest.param("1,11,0,1", [{"event": "all-destroyed", "house": "Redland"}], id="a-house-of-the-rules"),
        pytest.param("1,19,0,1", [{"event": "building-built", "building": "TTOWER"}], id="a-building"),
        pytest.param("1,20,0,0", [{"event": "unit-built", "unit": "TTANK"}], id="a-unit"),
        pytest.param("1,21,0,0", [{"event": "infantry-trained", "infantry": "TSOLDIER"}], id="a-soldier"),
        pytest.param("1,22,0,0", [{"event": "aircraft-built", "aircraft": "TPLANE"}], id="an-aircraft"),
        pytest.param("1,34,0,12", [{"event": "comes-near", "waypoint": 12}], id="a-waypoint-as-a-number"),
        pytest.param("1,61,2,7,TTANK", [{"event": "type-gone", "type": "TTANK"}], id="only-a-type"),
        pytest.param(
            "2,61,2,7,TTANK,13,0,90",
            [{"event": "type-gone", "type": "TTANK"}, {"event": "time-elapsed", "seconds": 90}],
            id="one-after-a-type",
        ),
    ],
)
def test_an_event_names_what_it_waits_for(line: str, events: list[t.Json]) -> None:
    assert _reader(f"[Events]\nT1={line}\n").events("T1") == events


@pytest.mark.parametrize(
    ("line", "action"),
    [
        pytest.param("15,0,0,0,0,0,0,A", {"action": "allow-win"}, id="no-value"),
        pytest.param("1,0,-1,0,0,0,0,A", {"action": "win", "house": "anyone"}, id="every-house"),
        pytest.param(
            "10,0,1,0,0,0,0,A", {"action": "play-movie", "movie": "toutro"}, id="a-movie-of-the-art-file"
        ),
        pytest.param("11,4,txt_a,0,0,0,0,A", {"action": "show-text", "text": "txt_a"}, id="a-text"),
        pytest.param("19,7,Boom1,0,0,0,0,A", {"action": "play-sound", "sound": "Boom1"}, id="a-sound"),
        pytest.param("8,0,9,0,0,0,0,C", {"action": "drop-zone-flare", "waypoint": 2}, id="only-a-waypoint"),
        pytest.param("30,0,1,0,0,0,0,A", {"action": "auto-base-building", "enabled": True}, id="on-or-off"),
        pytest.param("35,0,9,0,0,0,0,A", {"action": "prefer-target", "target": "power-plants"}, id="a-word"),
        pytest.param(
            "40,0,0,5,6,70,80,A", {"action": "resize-view", "rectangle": [5, 6, 70, 80]}, id="a-rectangle"
        ),
        pytest.param(
            "41,0,0,0,0,0,0,D",
            {"action": "play-animation", "animation": "TBOOM", "waypoint": 3},
            id="an-animation",
        ),
        pytest.param(
            "43,0,0,0,0,0,0,D", {"action": "voxel-animation", "voxel": "TDebris", "waypoint": 3}, id="a-voxel"
        ),
        pytest.param(
            "106,9,TTANK,0,0,0,0,3",
            {"action": "set-tech-level-of", "type": "TTANK", "tech-level": 3},
            id="a-type",
        ),
        pytest.param(
            "115,9,17,0,0,0,0,30", {"action": "flash-cameo", "type": 17, "frames": 30}, id="a-type-s-number"
        ),
        pytest.param(
            "125,10,TPOWER,0,0,0,0,B",
            {"action": "create-building", "type": "TPOWER", "waypoint": 1},
            id="to-build",
        ),
        pytest.param(
            "129,11,0,0,0,0,0,50",
            {"action": "set-superweapon-charge", "superweapon": "TStormSpecial", "percent": 50},
            id="a-second-number",
        ),
    ],
)
def test_an_action_names_what_it_acts_on(line: str, action: t.Json) -> None:
    assert _reader(f"[Actions]\nT1=1,{line}\n").actions("T1") == [action]


@pytest.mark.parametrize(
    ("line", "step"),
    [
        pytest.param("4,20011", {"step": "move-to-cell", "cell": [11, 20]}, id="a-cell"),
        pytest.param("37,0", {"step": "delete-team"}, id="no-value"),
        pytest.param("42,3", {"step": "face", "facing": "south-east"}, id="a-word"),
        pytest.param("20,1", {"step": "change-house", "house": "Redland"}, id="a-house"),
        pytest.param(
            "47,0", {"step": "move-to-building", "building": "TPOWER", "which": "least-threat"}, id="first"
        ),
        pytest.param(
            "58,196609",
            {"step": "move-to-own-building", "building": "TTOWER", "which": "farthest"},
            id="last",
        ),
    ],
)
def test_a_step_names_what_the_team_does(line: str, step: t.Json) -> None:
    assert _reader(f"[S1]\nName=Walk\n0={line}\n").script("S1") == {"name": "Walk", "steps": [step]}


@pytest.mark.parametrize(
    ("section", "line"),
    [
        pytest.param("Events", "T1=1,13,0", id="an-event-cut-short"),
        pytest.param("Events", "T1=1,13,0,90,5", id="a-field-too-many"),
        pytest.param("Events", "T1=x,13,0,90", id="a-count-that-is-no-number"),
        pytest.param("Events", "T1=1,13,0,soon", id="a-value-that-is-no-number"),
        pytest.param("Events", "T1=1,99,0,0", id="an-unknown-event"),
        pytest.param("Events", "T1=1,19,0,9", id="a-building-past-the-list"),
        pytest.param("Events", "T1=1,19,0,-1", id="a-building-before-the-list"),
        pytest.param("Events", "T1=1,60,2,3", id="a-type-cut-off"),
        pytest.param("Events", "T1=1,60,0,3", id="a-type-left-out"),
        pytest.param("Events", "T1=1,13,2,90,TTANK", id="a-type-nothing-reads"),
        pytest.param("Actions", "T1=1,1,0,0,0,0,0,0", id="an-action-cut-short"),
        pytest.param("Actions", "T1=1,1,0,0,0,0,0,0,A,7", id="an-action-too-long"),
        pytest.param("Actions", "T1=1,999,0,0,0,0,0,0,A", id="an-unknown-action"),
        pytest.param("Actions", "T1=1,8,0,0,0,0,0,0,7", id="a-waypoint-in-digits"),
        pytest.param("Actions", "T1=1,108,0,19,0,0,0,0,A", id="a-word-the-table-lacks"),
        pytest.param("Actions", "T1=1,30,0,2,0,0,0,0,A", id="neither-on-nor-off"),
        pytest.param("Triggers", "T1=Blueland,<none>,A,B,0,1,1,1,0", id="a-comma-in-a-name"),
        pytest.param("Triggers", "T1=Blueland,<none>,A,2,1,1,1,0", id="half-disabled"),
        pytest.param("Triggers", "T2=Blueland,<none>,A,0,1,1,1,0", id="a-trigger-without-events"),
        pytest.param("Tags", "G1=3,The gate,T1", id="an-unknown-repeat"),
        pytest.param("TeamTypes", "0=M1", id="a-team-without-its-section"),
        pytest.param("Waypoints", "0=here", id="a-waypoint-nowhere"),
        pytest.param("Map", "Size=0,0,40", id="a-size-cut-short"),
        pytest.param("Map", "Size=2,0,40,60", id="a-map-that-starts-elsewhere"),
        pytest.param("VariableNames", "0=Gate open", id="a-variable-without-its-start"),
        pytest.param("Units", "0=Blue,TTANK,256,30,31,0,Guard", id="an-object-cut-short"),
        pytest.param(
            "AITriggerTypes", "A1=Rush,M1,<all>,3,0,TTOWER,02,50,20,70,1,0,2,0,<none>,0,1,1", id="digits"
        ),
    ],
)
def test_a_line_the_game_wouldnt_write_is_refused_by_its_place(section: str, line: str) -> None:
    lines = {
        "Map": "Size=0,0,40,60",
        "Triggers": "T1=Blueland,<none>,A,0,1,1,1,0",
        "Events": "T1=0",
        "Actions": "T1=0",
        section: line,
    }
    mission = "".join(f"[{name}]\n{text}\n" for name, text in lines.items())
    place = f"tmission: [{'Events' if line.startswith('T2') else section}] {line.partition('=')[0]}: "
    with pytest.raises(t.TriggerError, match=f"^{re.escape(place)}"):
        _reader(mission).graph()


@pytest.mark.parametrize(
    ("old", "new", "missing"),
    [
        pytest.param("Script=01000020\n", "Script=01000021\n", {"scripts": ["01000021"]}, id="a-script"),
        pytest.param(
            "TaskForce=01000030\n", "TaskForce=01000031\n", {"task-forces": ["01000031"]}, id="a-task-force"
        ),
        pytest.param(
            ",<none>,0,1,1\n", ",0400000G,0,1,1\n", {"teams": ["0400000G"]}, id="an-ai-trigger-s-team"
        ),
        pytest.param("53,2,01000099", "70,3,02000009", {"tags": ["02000009"]}, id="a-tag"),
        pytest.param("53,2,01000099", "53,2,01000001", {}, id="nothing"),
    ],
)
def test_an_id_the_map_doesnt_hold_is_listed_as_missing(
    old: str, new: str, missing: dict[str, t.Json]
) -> None:
    whole = {} if "01000099" in old else {"triggers": ["01000099"]}
    assert _reader(_changed(old, new)).graph()["missing"] == {**whole, **missing}


ANOTHER_TEAM = "[0400000G]\nTaskForce=0400000F\n[0400000F]\n0=1,TPLANE\n[TPLANE]\nTechLevel=8\n"


@pytest.mark.parametrize(
    ("own_rules", "second_team", "level"),
    [
        pytest.param("", "<none>", 6, id="the-highest-of-its-members"),
        pytest.param("TechLevel=5\n", "<none>", 5, id="the-map-s-own"),
        pytest.param("TechLevel=-1\n", "<none>", 4, id="what-nobody-builds-asks-for-none"),
        pytest.param("", "0400000G", 8, id="the-second-team-s"),
        pytest.param("", "0400000H", 6, id="a-team-that-isn-t-there"),
    ],
)
def test_an_ai_trigger_asks_for_the_technology_of_its_teams(
    own_rules: str, second_team: str, level: int
) -> None:
    """The line's own level is 3: the game passes over it."""
    mission = _changed(",<none>,0,1,1\n", f",{second_team},0,1,1\n") + ANOTHER_TEAM
    mission = mission.replace("[TTANK]\n", f"[TTANK]\n{own_rules}")
    assert _reader(mission).ai_trigger("03000001")["tech-level"] == level


def test_a_team_of_types_without_a_level_asks_for_no_technology() -> None:
    mission = _changed("1=4,TSOLDIER\n", "").replace("0=2,TTANK\n", "0=2,TPLANE\n")
    assert _reader(mission).ai_trigger("03000001")["tech-level"] == -1


def test_a_level_that_is_no_number_is_refused_by_its_place() -> None:
    mission = _changed("[TTANK]\n", "[TTANK]\nTechLevel=high\n")
    place = "tmission: [AITriggerTypes] 03000001: [TTANK] TechLevel: 'high' is no number"
    with pytest.raises(t.TriggerError, match=f"^{re.escape(place)}$"):
        _reader(mission).ai_trigger("03000001")


def test_a_team_may_leave_out_its_script_and_where_it_comes_in() -> None:
    mission = _changed("Script=01000020\n", "").replace("Waypoint=AB\n", "")
    team = _reader(mission).team("01000010")
    assert (team["script"], team["waypoint"]) == (None, None)


@pytest.mark.parametrize(
    ("team", "task_force", "group"),
    [
        pytest.param("Group=3\n", "Group=4\n", 3, id="its-own"),
        pytest.param("Group=-2\n", "Group=4\n", -2, id="any"),
        pytest.param("Group=-1\n", "Group=4\n", 4, id="its-task-force-s"),
        pytest.param("", "Group=4\n", 4, id="its-task-force-s-where-it-says-nothing"),
        pytest.param("Group=-1\n", "Group=-1\n", -1, id="none"),
        pytest.param("Group=-1\n", "", -1, id="none-where-neither-says"),
    ],
)
def test_a_team_s_group_is_its_own_or_its_task_force_s(team: str, task_force: str, group: int) -> None:
    mission = _changed("Priority=4\nGroup=-1\n", f"Priority=4\n{team}").replace(
        "1=4,TSOLDIER\nGroup=-1\n", f"1=4,TSOLDIER\n{task_force}"
    )
    assert _reader(mission).team("01000010")["group"] == group


def test_a_team_without_its_task_force_is_of_no_group_by_itself() -> None:
    assert _reader(_changed("TaskForce=01000030\n", "")).team("01000010")["group"] == -1


@pytest.mark.parametrize(
    ("skill", "automatic"),
    [
        pytest.param("IQ=1\n", [], id="below-the-least"),
        pytest.param("IQ=2\n", ["TGuardArea"], id="one-s-least"),
        pytest.param("IQ=4\n", ["TGuardArea"], id="between-two"),
        pytest.param("", [], id="none-given"),
    ],
)
def test_a_house_does_by_itself_what_its_skill_allows(skill: str, automatic: list[t.Json]) -> None:
    houses = _reader(_changed("IQ=5\n", skill)).graph()["houses"]
    assert isinstance(houses, dict)
    house = houses["Red Base"]
    assert isinstance(house, dict)
    assert house["automatic"] == automatic


def test_a_house_does_nothing_by_itself_where_the_rules_say_nothing_of_it() -> None:
    assert t.NumberedNames(parse_ini(""), parse_ini(""), parse_ini("")).automatic(5) == []


@pytest.mark.parametrize(
    ("letters", "number"), [("A", 0), ("Z", 25), ("AA", 26), ("AZ", 51), ("BA", 52), ("ZZ", 701)]
)
def test_waypoints_count_on_from_z_to_aa(letters: str, number: int) -> None:
    assert t.waypoint_number(letters) == number


@pytest.mark.parametrize("letters", ["", "a", "7", "A1", "A "])
def test_only_capital_letters_name_a_waypoint(letters: str) -> None:
    with pytest.raises(ValueError, match="waypoint"):
        t.waypoint_number(letters)


def test_the_committed_table_names_every_number_once() -> None:
    for table, count in ((TYPES.events, 62), (TYPES.actions, 146), (TYPES.script_actions, 65)):
        assert sorted(table) == list(range(count))
        names = [meaning.name for meaning in table.values()]
        assert len(set(names)) == len(names)


# The kinds that stay plain numbers. A kind misspelled in the table would become one without a word.
NUMBERS = frozenset(
    (
        "animation-number",
        "behavior",
        "count",
        "credits",
        "frames",
        "global",
        "group",
        "line",
        "local",
        "percent",
        "particles",
        "script-number",
        "seconds",
        "size",
        "sound-number",
        "speech-number",
        "speed",
        "tab",
        "team-number",
        "tech-level",
        "theme-number",
        "time",
        "value",
        "weapon",
        "zoom",
    )
)


def test_every_kind_in_the_committed_table_is_one_the_note_lists() -> None:
    tables = (TYPES.events, TYPES.actions, TYPES.script_actions)
    kinds = {kind for table in tables for meaning in table.values() for kind in meaning.kinds}
    known = {
        "-",
        "cell",
        "enabled",
        "rectangle",
        "wanted-building",
        "waypoint",
        *t.LISTS,
        *t.REFERENCES,
        *t.NAMES,
    }
    assert kinds - known - set(TYPES.values) == NUMBERS


@pytest.mark.parametrize("line", ['one = ["never"]', "1 = []", '1 = "never"', "1 = [1]"])
def test_a_table_that_isnt_one_of_numbers_and_names_is_refused(line: str) -> None:
    text = f"[map]\nsections = []\n[values]\n[events]\n[actions]\n{line}\n[script-actions]\n"
    with pytest.raises(t.TriggerError, match=rf"^\[actions\] {line.partition(' ')[0]}: "):
        t.load_types(text)


def test_the_json_reads_back_and_keeps_short_things_on_one_line() -> None:
    text = t.render(GRAPH)
    assert json.loads(text) == GRAPH
    assert all(len(line) <= t.WIDTH for line in text.splitlines())
    assert ' "waypoints": {"0": [10, 20], "27": [7, 31]},' in text.splitlines()
    assert text.startswith('{\n "map": "tmission",\n')


def _extract(folder: pathlib.Path) -> pathlib.Path:
    """An extract folder whose two games count their countries in a different order."""
    folder.mkdir()
    for suffix, rules in (
        ("md", RULES),
        ("", RULES.replace("0=Blueland\n1=Redland", "0=Redland\n1=Blueland")),
    ):
        (folder / f"rules{suffix}.ini").write_text(rules, encoding="cp1252")
        (folder / f"art{suffix}.ini").write_text(ART, encoding="cp1252")
    return folder


@pytest.mark.parametrize(("name", "winner"), [("TWOMD.MAP", "Blueland"), ("two.map", "Redland")])
def test_a_map_counts_in_the_rules_of_its_own_game(tmp_path: pathlib.Path, name: str, winner: str) -> None:
    (tmp_path / name).write_text(MISSION, encoding="cp1252")
    graph = t.dump(tmp_path / name, _extract(tmp_path / "extract"), TYPES)
    expected = copy.deepcopy(GRAPH["triggers"])
    assert isinstance(expected, dict) and isinstance(graph["triggers"], dict)
    assert graph["map"] == name.partition(".")[0].lower()
    assert graph["triggers"]["01000001"]["actions"] == [{"action": "win", "house": winner}]  # type: ignore[index, call-overload]


def _run(tmp_path: pathlib.Path, *arguments: str) -> int:
    extract = _extract(tmp_path / "extract")
    return t.main([*arguments, "--extract", str(extract), "--output", str(tmp_path / "missions")])


def test_each_map_is_written_to_a_folder_of_its_own(tmp_path: pathlib.Path) -> None:
    for name in ("tmission.map", "other.map"):
        (tmp_path / name).write_text(MISSION, encoding="cp1252")
    assert _run(tmp_path, str(tmp_path / "tmission.map"), str(tmp_path / "other.map")) == 0
    written = sorted(path.relative_to(tmp_path) for path in tmp_path.glob("missions/*/*"))
    assert written == [
        pathlib.Path("missions/other/triggers.json"),
        pathlib.Path("missions/tmission/triggers.json"),
    ]


def test_a_dry_run_reads_the_maps_and_writes_nothing(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "tmission.map").write_text(MISSION, encoding="cp1252")
    assert _run(tmp_path, str(tmp_path / "tmission.map"), "--dry-run") == 0
    assert not (tmp_path / "missions").exists()
    assert "would write" in capsys.readouterr().out


def test_one_map_that_doesnt_read_keeps_every_map_from_being_written(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "tmission.map").write_text(MISSION, encoding="cp1252")
    (tmp_path / "broken.map").write_text(
        _changed("01000002=1,1,0,-1\n", "01000002=1,99,0,-1\n"), encoding="cp1252"
    )
    assert _run(tmp_path, str(tmp_path / "tmission.map"), str(tmp_path / "broken.map")) == 1
    assert "broken: [Events] 01000002: " in capsys.readouterr().err
    assert not (tmp_path / "missions").exists()


def test_a_map_that_isnt_there_is_an_error(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(tmp_path, str(tmp_path / "none.map")) == 1
    assert "none.map" in capsys.readouterr().err


def test_nothing_is_written_where_git_would_see_it(tmp_path: pathlib.Path) -> None:
    (tmp_path / "tmission.map").write_text(MISSION, encoding="cp1252")
    extract = _extract(tmp_path / "extract")
    output = t.REPO_ROOT / "mods" / "yr" / "missions"
    code = t.main([str(tmp_path / "tmission.map"), "--extract", str(extract), "--output", str(output)])
    assert code == 1
    assert not (output / "tmission").exists()
