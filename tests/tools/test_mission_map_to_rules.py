"""From a made-up mission's map to the rules it plays by: triggers_dump.py and mission_data.py in turn."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import mission_data
import triggers_dump

RULES = """\
[Countries]
0=Blueland
1=Redland
[BuildingTypes]
0=TPOWER
[VehicleTypes]
0=TTANK
[IQ]
MaxIQLevels=5
Production=4
"""

MAP = """\
[Basic]
Player=Blue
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
Credits=25
TechLevel=10
IQ=0
Edge=South
Color=TBlue
PercentBuilt=0
NodeCount=0
[Red Base]
Country=Redland
PlayerControl=no
Allies=Red Base
Credits=50
TechLevel=9
IQ=5
Edge=East
Color=TRed
PercentBuilt=100
NodeCount=1
000=TPOWER,52,77
[VariableNames]
0=Gate open,1
[Waypoints]
7=85032
[CellTags]
83033=02000001
[Triggers]
01000001=Redland,<none>,The gate is crossed,0,1,1,1,0
01000002=Blueland,<none>,Red is beaten,0,0,1,1,0
01000003=<none>,<none>,Nothing yet,0,1,1,1,0
[Events]
01000001=1,1,0,0
01000002=2,11,0,1,61,2,0,TTANK
01000003=0
[Actions]
01000001=4,56,0,0,0,0,0,0,A,80,1,01000010,0,0,0,0,H,99,7,THorn,0,0,0,0,H,20,8,TWaltz,0,0,0,0,A
01000002=1,1,0,0,0,0,0,0,A
01000003=0
[Tags]
02000001=2,The gate,01000001
02000002=0,Red is beaten,01000002
02000003=0,Nothing yet,01000003
[TeamTypes]
0=01000010
1=01000011
[01000010]
Name=Red wave
House=Redland
Script=01000020
TaskForce=01000030
Waypoint=H
Max=5
Priority=4
Group=-1
TechLevel=0
VeteranLevel=1
Aggressive=yes
Recruiter=no
[01000011]
Name=Forgotten
House=Redland
Script=01000020
TaskForce=01000030
[ScriptTypes]
0=01000020
[01000020]
Name=To the gate
0=3,7
1=58,131072
[TaskForces]
0=01000030
[01000030]
Name=Two tanks
0=2,TTANK
Group=-1
[Structures]
4=Red Base,TPOWER,256,30,80,64,02000001,0,0,0,0,0,0,0,0,0,0
"""

TRIGGERS = """\
World:
	MissionTriggers:
		Locals: 0
		Waypoints:
			7: 40,52
		Tags:
			02000001:
				Repeat: Always
				Cells: 41,50
				Actors: Structure4
				Triggers:
					01000001:
						Name: The gate is crossed
						House: Red Base
						Events:
							0: EnteredBy
								House: Blue
						Actions:
							0: SetLocal
								Variable: 0
							1: ReinforceAt
								Team: 01000010
								Waypoint: 7
							2: PlaySoundAt
								Sound: THorn
								Waypoint: 7
							3: PlayMusic
								Music: twaltz01
			02000002:
				Triggers:
					01000002:
						Name: Red is beaten
						House: Blue
						Difficulties: medium, hard
						Events:
							0: AllDestroyed
								House: Red Base
							1: TypeGone
								Type: ttank
						Actions:
							0: Win
								House: Blue
	MissionTeams:
		Scripts:
			01000020:
				Name: To the gate
				Steps:
					0: MoveTo
						Waypoint: 7
					1: MoveToOwnBuilding
						Type: tpower
						Which: Nearest
		Types:
			01000010:
				Name: Red wave
				House: Red Base
				Members: ttank, ttank
				Script: 01000020
				Waypoint: 7
				Max: 5
				Priority: 4
				IsAggressive: true
	MissionHouses:
		Houses:
			Blue:
				Cash: 2500
				TechLevel: 10
				Edge: South
			Red Base:
				Cash: 5000
				TechLevel: 9
				Edge: East
				Base:
					0: tpower
						Cell: 60,44
				Produces: true
	MissionSounds:
		Sounds:
			THorn:
				Files: thorna.wav
"""


def test_a_map_becomes_rules_whose_classes_there_are(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """What the first tool writes is what the second reads, and our sources play every name of it."""
    extract = tmp_path / "extract"
    extract.mkdir()
    files = {
        "rules.ini": f"{RULES}[TPOWER]\nPower=10\n",
        "art.ini": "",
        "ai.ini": "",
        "soundmd.ini": "[THorn]\nSounds=thorna\n",
        "evamd.ini": "",
        "thememd.ini": "[Themes]\n1=TWaltz\n[TWaltz]\nSound=TWaltz01\n",
    }
    for name, text in files.items():
        (extract / name).write_text(text, encoding="cp1252")
    (tmp_path / "tmission.map").write_text(MAP, encoding="cp1252")

    folder = tmp_path / "missions"
    dump, rules = folder / "tmission" / "triggers.json", folder / "triggers.yaml"
    arguments = [str(tmp_path / "tmission.map"), "--extract", str(extract), "--output", str(folder)]
    assert triggers_dump.main(arguments) == 0

    lists = {
        "--sounds": "soundmd.ini",
        "--speeches": "evamd.ini",
        "--themes": "thememd.ini",
        "--art": "art.ini",
    }
    options = [text for option, name in lists.items() for text in (option, str(extract / name))]
    assert mission_data.main([str(dump), str(rules), "--side", "Allied", "--allow-missing", *options]) == 0

    assert capsys.readouterr().out.splitlines() == [
        f"wrote {dump}",
        "left out: trigger 01000003: it waits for nothing and does nothing",
        "left out: tag 02000003: it has no trigger",
        "left out: team 01000011: nothing makes it",
        f"wrote {rules}",
    ]
    assert rules.read_text(encoding="utf-8").partition("\n\n")[2] == TRIGGERS
