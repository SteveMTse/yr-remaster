"""tools/import/particle_systems.py: our actors of the particle systems a mission plays, from made-up ones."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import particle_systems
from ini import parse_ini
from miniyaml import Node, render

RULES = """
[ParticleSystems]
0=TestSmokeSys
1=TestSparkSys
[AudioVisual]
Gravity=5
[TestSmokeSys]
HoldsWhat=TestSmoke
BehavesLike=Smoke
Spawns=yes
SpawnFrames=4
SpawnRadius=30
ParticleCap=9
Lifetime=200
[TestSmoke]
BehavesLike=Smoke
Image=PUFFX
StartFrame=2
EndStateAI=14
StateAIAdvance=3
MaxEC=50
Velocity=1.5
Deacc=0.035
Translucency=25
WindEffect=0
[TestSparkSys]
HoldsWhat=TestSpark
BehavesLike=Spark
SparkSpawnFrames=6
SpawnSparkPercentage=.3
ParticleCap=12
[TestSpark]
BehavesLike=Spark
MaxEC=20
XVelocity=7
YVelocity=2.5
MinZVelocity=11
ZVelocityRange=3
ColorSpeed=0.125
ColorList=(255,250,240),(200,100,0),(10,0,0)
"""

SMOKE = (
    "\ntestsmokesys:\n\tInherits: ^SmokeSystem\n\tSmokeSystem:\n\t\tSpawnInterval: 4\n\t\tSpawnRadius: 120\n"
    "\t\tLimit: 9\n\t\tLifetime: 200\n\t\tImage: testsmokesys\n\t\tParticleLifetime: 50\n\t\tRiseSpeed: 6\n"
    "\t\tSlowing: 35\n\t\tTranslucency: 25\n"
)
SPARKS = (
    "\ntestsparksys:\n\tInherits: ^SparkSystem\n\tSparkSystem:\n\t\tSpawnTicks: 6\n\t\tChance: 30\n"
    "\t\tLimit: 12\n\t\tCellSpeedX: 28\n\t\tCellSpeedY: 10\n\t\tUpSpeed: 44\n\t\tUpSpeedRange: 12\n"
    "\t\tGravity: 20\n"
    "\t\tColors: FFFAF0, C86400, 0A0000\n\t\tColorSpeed: 125\n\t\tSparkLifetime: 20\n"
)
IMAGE = "\ntestsmokesys:\n\tidle:\n\t\tFilename: puffx.shp\n\t\tStart: 2\n\t\tLength: 12\n\t\tTick: 120\n"


def _changed(section: str, key: str, value: str | None, rules: str = RULES) -> str:
    """The rules with the section's key set to `value`, added where it is missing, or taken away for None."""
    lines = rules.splitlines()
    start = lines.index(f"[{section}]")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    at = next((i for i in range(start + 1, end) if lines[i].startswith(f"{key}=")), None)
    if at is None:
        assert value is not None, f"{section} has no {key} to take away"
        lines.insert(end, f"{key}={value}")
    elif value is None:
        del lines[at]
    else:
        lines[at] = f"{key}={value}"
    return "\n".join(lines) + "\n"


def _imported(rules: str) -> particle_systems.Imported:
    return particle_systems.import_systems(parse_ini(rules))


def _smoke_fields(rules: str) -> dict[str, str | None]:
    """The fields of the smoke system's trait that the rules give."""
    trait = _imported(rules).actors["testsmokesys"].nodes["SmokeSystem"]
    return {key: node.value for key, node in trait.nodes.items()}


def _spark_fields(rules: str) -> dict[str, str | None]:
    """The fields of the spark system's trait that the rules give."""
    trait = _imported(rules).actors["testsparksys"].nodes["SparkSystem"]
    return {key: node.value for key, node in trait.nodes.items()}


def test_the_systems_become_actors_with_their_numbers_in_ours() -> None:
    imported = _imported(RULES)
    assert render(imported.actors, "") == SMOKE + SPARKS
    assert render(imported.images, "") == IMAGE
    assert imported.left_out == []


@pytest.mark.parametrize(
    ("section", "key", "field"),
    [
        ("TestSmokeSys", "SpawnRadius", "SpawnRadius"),
        ("TestSmokeSys", "Lifetime", "Lifetime"),
        ("TestSmoke", "Velocity", "RiseSpeed"),
        ("TestSmoke", "Deacc", "Slowing"),
        ("TestSmoke", "Translucency", "Translucency"),
    ],
)
def test_a_missing_smoke_key_leaves_the_traits_default(section: str, key: str, field: str) -> None:
    fields = _smoke_fields(_changed(section, key, None))
    assert field not in fields
    assert len(fields) == 8


@pytest.mark.parametrize(
    ("key", "field"),
    [
        ("SpawnSparkPercentage", "Chance"),
        ("XVelocity", "CellSpeedX"),
        ("YVelocity", "CellSpeedY"),
        ("MinZVelocity", "UpSpeed"),
        ("ZVelocityRange", "UpSpeedRange"),
        ("ColorSpeed", "ColorSpeed"),
    ],
)
def test_a_missing_spark_key_leaves_the_traits_default(key: str, field: str) -> None:
    section = "TestSparkSys" if key == "SpawnSparkPercentage" else "TestSpark"
    fields = _spark_fields(_changed(section, key, None))
    assert field not in fields
    assert len(fields) == 10


def test_a_particle_that_ends_with_its_last_frame_needs_no_lifetime() -> None:
    rules = _changed("TestSmoke", "MaxEC", None, _changed("TestSmoke", "DeleteOnStateLimit", "yes"))
    fields = _smoke_fields(rules)
    assert fields["EndsWithLastFrame"] == "true"
    assert list(fields)[4:6] == ["Image", "EndsWithLastFrame"]
    assert "ParticleLifetime" not in fields


def test_a_particle_that_ends_with_its_last_frame_keeps_its_lifetime() -> None:
    fields = _smoke_fields(_changed("TestSmoke", "DeleteOnStateLimit", "yes"))
    assert (fields["EndsWithLastFrame"], fields["ParticleLifetime"]) == ("true", "50")


def test_a_particle_that_doesnt_end_with_its_last_frame_writes_no_flag() -> None:
    assert "EndsWithLastFrame" not in _smoke_fields(_changed("TestSmoke", "DeleteOnStateLimit", "no"))


@pytest.mark.parametrize(
    ("section", "key", "value", "field", "ours"),
    [
        ("TestSmoke", "Velocity", "0.625", "RiseSpeed", "3"),
        ("TestSmoke", "Velocity", "0.1", "RiseSpeed", "0"),
        ("TestSmoke", "Deacc", "0.0125", "Slowing", "13"),
        ("TestSmoke", "Deacc", "0", "Slowing", "0"),
        ("TestSmoke", "Deacc", "1", "Slowing", "1000"),
        ("TestSmokeSys", "Lifetime", "-1", "Lifetime", "-1"),
        ("TestSmokeSys", "Spawns", "Yes", "Limit", "9"),
        ("TestSmoke", "BehavesLike", "smoke", "Limit", "9"),
    ],
)
def test_smoke_numbers_are_rounded_as_the_design_says(
    section: str, key: str, value: str, field: str, ours: str
) -> None:
    assert _smoke_fields(_changed(section, key, value))[field] == ours


@pytest.mark.parametrize(
    ("section", "key", "value", "field", "ours"),
    [
        ("TestSparkSys", "SpawnSparkPercentage", "45%", "Chance", "45"),
        ("TestSparkSys", "SpawnSparkPercentage", "1.0", "Chance", "100"),
        ("TestSpark", "ColorList", "(0,0,0)", "Colors", "000000"),
        ("TestSpark", "ColorList", " ( 1, 2,3 ) , (4,5,6)", "Colors", "010203, 040506"),
        ("TestSpark", "BehavesLike", "SPARK", "Limit", "12"),
    ],
)
def test_spark_numbers_are_read_as_the_design_says(
    section: str, key: str, value: str, field: str, ours: str
) -> None:
    assert _spark_fields(_changed(section, key, value))[field] == ours


@pytest.mark.parametrize(
    ("section", "key", "value", "why"),
    [
        ("TestSmokeSys", "BehavesLike", "Gas", "TestSmokeSys: behaves like 'Gas', which ours don't show"),
        ("TestSmokeSys", "BehavesLike", None, "TestSmokeSys: names no BehavesLike"),
        ("TestSmokeSys", "HoldsWhat", None, "TestSmokeSys: names no HoldsWhat"),
        ("TestSmokeSys", "HoldsWhat", "Nowhere", "TestSmokeSys: HoldsWhat 'Nowhere' names no section"),
        ("TestSmokeSys", "Spawns", None, "TestSmokeSys: doesn't spawn its particles"),
        ("TestSmokeSys", "Spawns", "no", "TestSmokeSys: doesn't spawn its particles"),
        ("TestSmoke", "WindEffect", "2", "TestSmokeSys: TestSmoke: the wind moves it, by WindEffect 2"),
        (
            "TestSmoke",
            "Translucency",
            "30",
            "TestSmokeSys: TestSmoke: Translucency: a translucency is one of 0, 25, 50, 75, not 30",
        ),
        (
            "TestSmoke",
            "Deacc",
            "1.5",
            "TestSmokeSys: TestSmoke: Deacc 1.5 gives Slowing 1500, which can't be over 1000",
        ),
        (
            "TestSmokeSys",
            "SpawnFrames",
            "0",
            "TestSmokeSys: SpawnFrames 0 gives SpawnInterval 0, which can't be below 1",
        ),
        ("TestSmokeSys", "SpawnFrames", None, "TestSmokeSys: names no SpawnFrames"),
        (
            "TestSmokeSys",
            "ParticleCap",
            "0",
            "TestSmokeSys: ParticleCap 0 gives Limit 0, which can't be below 1",
        ),
        (
            "TestSmokeSys",
            "Lifetime",
            "0",
            "TestSmokeSys: Lifetime: a lifetime is more than 0 frames, or -1 for ever, not 0",
        ),
        (
            "TestSmokeSys",
            "Lifetime",
            "-2",
            "TestSmokeSys: Lifetime: a lifetime is more than 0 frames, or -1 for ever, not -2",
        ),
        ("TestSmokeSys", "SpawnRadius", "-1", "TestSmokeSys: SpawnRadius: not a count of leptons: '-1'"),
        (
            "TestSmoke",
            "MaxEC",
            None,
            "TestSmokeSys: TestSmoke: names no MaxEC, and doesn't end with its last frame",
        ),
        (
            "TestSmoke",
            "MaxEC",
            "0",
            "TestSmokeSys: TestSmoke: MaxEC 0 gives ParticleLifetime 0, which can't be below 1",
        ),
        ("TestSmoke", "BehavesLike", "Gas", "TestSmokeSys: TestSmoke: behaves like 'Gas', not Smoke"),
        ("TestSmoke", "Image", None, "TestSmokeSys: TestSmoke: names no Image"),
    ],
)
def test_a_smoke_system_ours_cant_show_is_left_out_saying_why(
    section: str, key: str, value: str | None, why: str
) -> None:
    imported = _imported(_changed(section, key, value))
    assert imported.left_out == [why]
    assert list(imported.actors) == ["testsparksys"]
    assert imported.images == {}


@pytest.mark.parametrize(
    ("section", "key", "value", "why"),
    [
        (
            "TestSpark",
            "XVelocity",
            "-7",
            "TestSparkSys: TestSpark: XVelocity: not a rate in leptons a frame: '-7'",
        ),
        (
            "TestSpark",
            "ColorList",
            "(255,250),(1,2,3)",
            "TestSparkSys: TestSpark: the colour (255,250) has 2 numbers, not 3",
        ),
        (
            "TestSpark",
            "ColorList",
            "(256,0,0)",
            "TestSparkSys: TestSpark: the colour (256,0,0) has a number outside 0 to 255",
        ),
        (
            "TestSpark",
            "ColorList",
            "(1,2,3) red",
            "TestSparkSys: TestSpark: ColorList '(1,2,3) red' isn't a list of (red,green,blue)",
        ),
        ("TestSpark", "ColorList", None, "TestSparkSys: TestSpark: names no ColorList"),
        ("TestSpark", "MaxEC", None, "TestSparkSys: TestSpark: names no MaxEC"),
        ("TestSpark", "BehavesLike", "Smoke", "TestSparkSys: TestSpark: isn't a spark, as BehavesLike says"),
        (
            "TestSparkSys",
            "SparkSpawnFrames",
            "0",
            "TestSparkSys: SparkSpawnFrames 0 gives SpawnTicks 0, which can't be below 1",
        ),
        (
            "TestSparkSys",
            "ParticleCap",
            "0",
            "TestSparkSys: ParticleCap 0 gives Limit 0, which can't be below 1",
        ),
        (
            "TestSparkSys",
            "SpawnSparkPercentage",
            "101%",
            "TestSparkSys: SpawnSparkPercentage 101% gives Chance 101, which can't be over 100",
        ),
    ],
)
def test_a_spark_system_ours_cant_show_is_left_out_saying_why(
    section: str, key: str, value: str | None, why: str
) -> None:
    imported = _imported(_changed(section, key, value))
    assert imported.left_out == [why]
    assert list(imported.actors) == ["testsmokesys"]


def test_without_gravity_every_spark_system_is_left_out_and_the_smoke_stays() -> None:
    rules = (
        _changed("AudioVisual", "Gravity", None).replace(
            "1=TestSparkSys\n", "1=TestSparkSys\n2=OtherSparkSys\n"
        )
        + "[OtherSparkSys]\nHoldsWhat=TestSpark\nBehavesLike=Spark\nSparkSpawnFrames=1\nParticleCap=1\n"
    )
    imported = _imported(rules)
    assert imported.left_out == [
        "TestSparkSys: [AudioVisual] names no Gravity",
        "OtherSparkSys: [AudioVisual] names no Gravity",
    ]
    assert list(imported.actors) == ["testsmokesys"]


def test_rules_without_audio_visual_leave_the_sparks_out() -> None:
    imported = _imported(RULES.replace("[AudioVisual]\nGravity=5\n", ""))
    assert imported.left_out == ["TestSparkSys: [AudioVisual] names no Gravity"]


def test_a_gravity_ours_cant_take_leaves_the_sparks_out() -> None:
    imported = _imported(_changed("AudioVisual", "Gravity", "-5"))
    assert imported.left_out == ["TestSparkSys: [AudioVisual] Gravity: not a count of leptons: '-5'"]


def test_a_listed_system_without_a_section_is_left_out() -> None:
    imported = _imported(RULES.replace("1=TestSparkSys\n", "1=TestSparkSys\n2=Missing\n"))
    assert imported.left_out == ["Missing: the rules have no section of that name"]


def test_a_system_named_twice_is_written_once() -> None:
    rules = RULES.replace("1=TestSparkSys\n", "1=TestSparkSys\n2=TestSmokeSys\n3=TESTSMOKESYS\n")
    rules += "[TESTSMOKESYS]\nBehavesLike=Gas\n"
    imported = _imported(rules)
    assert render(imported.actors, "") == SMOKE + SPARKS
    assert imported.left_out == []


def test_a_name_taken_by_a_system_left_out_is_not_tried_again() -> None:
    rules = _changed("TestSmokeSys", "Spawns", "no").replace(
        "1=TestSparkSys\n", "1=TestSparkSys\n2=TESTSMOKESYS\n"
    )
    rules += "[TESTSMOKESYS]\nBehavesLike=Spark\n"
    assert _imported(rules).left_out == ["TestSmokeSys: doesn't spawn its particles"]


def test_rules_without_a_list_give_nothing() -> None:
    assert _imported("[AudioVisual]\nGravity=5\n") == particle_systems.Imported({}, {}, [])


def test_the_smoke_image_shows_the_frames_of_its_particle() -> None:
    particle = parse_ini(RULES).section("TestSmoke")
    assert particle is not None
    fields = {"Filename": "puffx.shp", "Start": "2", "Length": "12", "Tick": "120"}
    assert particle_systems.smoke_image(particle) == Node(
        None, {"idle": Node(None, {key: Node(value, {}) for key, value in fields.items()})}
    )


@pytest.fixture
def repo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A checkout with what the extract step takes out of the game's archives."""
    monkeypatch.setattr(particle_systems, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(particle_systems, "EXTRACTED", tmp_path / "generated/extract")
    monkeypatch.setattr(particle_systems, "RULES_OUTPUT", tmp_path / "mods/yr/rules/imported/ps.yaml")
    monkeypatch.setattr(particle_systems, "SEQUENCES_OUTPUT", tmp_path / "mods/yr/sequences/imported/p.yaml")
    extracted = tmp_path / "generated/extract"
    extracted.mkdir(parents=True)
    (extracted / "rulesmd.ini").write_text(RULES, encoding="utf-8")
    return tmp_path


def test_the_command_writes_both_files(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert particle_systems.main([]) == 0
    header = particle_systems.HEADER
    assert (repo / "mods/yr/rules/imported/ps.yaml").read_text(encoding="utf-8") == header + SMOKE + SPARKS
    assert (repo / "mods/yr/sequences/imported/p.yaml").read_text(encoding="utf-8") == header + IMAGE
    assert capsys.readouterr().out.splitlines() == ["wrote 2 systems, 1 of them smoke"]


def test_the_command_says_what_it_leaves_out(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "generated/extract/rulesmd.ini").write_text(
        _changed("TestSmoke", "WindEffect", "1"), encoding="utf-8"
    )
    assert particle_systems.main([]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "left out: TestSmokeSys: TestSmoke: the wind moves it, by WindEffect 1",
        "wrote 1 systems, 0 of them smoke",
    ]


def test_a_dry_run_writes_nothing(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert particle_systems.main(["--dry-run"]) == 0
    assert capsys.readouterr().out.splitlines() == ["would write 2 systems, 1 of them smoke"]
    assert not (repo / "mods").exists()


def test_missing_rules_return_one(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "generated/extract/rulesmd.ini").unlink()
    assert particle_systems.main([]) == 1
    error = capsys.readouterr().err
    assert error.startswith("particle_systems: ")
    assert "rulesmd.ini" in error
    assert not (repo / "mods").exists()


@pytest.mark.parametrize(
    ("rules", "message"),
    [
        pytest.param(
            RULES.replace("[TestSmoke]\n", "[TESTSMOKE]\nImage=other\n[testsmoke]\n"),
            "matches 'TESTSMOKE' and 'testsmoke' only by letter case",
            id="a particle with two sections",
        ),
        pytest.param(
            RULES.replace("1=TestSparkSys", "1=Test:Sys").replace("[TestSparkSys]", "[Test:Sys]"),
            "cannot write 'test:sys'",
            id="a name",
        ),
    ],
)
def test_what_cant_be_understood_is_an_error(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], rules: str, message: str
) -> None:
    (repo / "generated/extract/rulesmd.ini").write_text(rules, encoding="utf-8")
    assert particle_systems.main([]) == 1
    error = capsys.readouterr().err
    assert error.startswith("particle_systems: ")
    assert message in error
    assert not (repo / "mods").exists()


@pytest.mark.parametrize("option", ["--rules-output", "--sequences-output"])
def test_nothing_is_written_where_git_would_see_it(
    repo: pathlib.Path, capsys: pytest.CaptureFixture[str], option: str
) -> None:
    assert particle_systems.main([option, str(repo / "mods/yr/rules/particles.yaml")]) == 1
    assert "importers write only under" in capsys.readouterr().err
    assert not (repo / "mods").exists()
