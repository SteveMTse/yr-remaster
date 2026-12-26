"""tools/import/sounds_from_ini.py: which files our voices, shared sounds and reports play."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import sounds_from_ini
from ini import IniFile, parse_ini
from miniyaml import Node, Tree
from rules_from_ini import Mapping, RulesImportError, load_mapping
from sounds_from_ini import SoundImportError, files, import_sounds, load_table
from text_files import read_utf8

SOUNDS = """
[Hello]
Sounds=$one $Two
Control=random

[Go]
Sounds=$go

[Cry]
Sounds=cry

[Silent]
Volume=80

[Engine]
Sounds=$start $run1 $run2 $stop
Control=loop attack decay

[Wound]
Sounds=$a $b $c $d
Control=loop attack
Attack=2
"""

TABLE = """
[[voice]]
name = "Select"
keys = ["VoiceSelect"]

[[voice]]
name = "Attack"
keys = ["VoiceAttack", "VoiceSelect"]

[[voice]]
name = "Die"
keys = ["DieSound"]
optional = true

[[shared]]
section = "AudioVisual"
ini = "TakeSound"
trait = "Taker"
field = "Sounds"
"""

RULES = """
[InfantryTypes]
1=MAN
2=MUTE
3=STRANGER

[VehicleTypes]
1=CAR

[AudioVisual]
TakeSound=Go

[MAN]
VoiceSelect=Hello
VoiceAttack=Go
DieSound=Cry

[MUTE]
VoiceAttack=Go

[STRANGER]
VoiceSelect=Hello

[CAR]
VoiceSelect=Hello
VoiceAttack=Unlisted

[Gun]
Warhead=Bullet
Report=Go

[Knife]
Warhead=Bullet

[Horn]
Warhead=Bullet
Report=Silent
"""


def _node(**children: Node) -> Node:
    return Node(None, dict(children))


def _imported(
    rules: str = RULES, *, table: str = TABLE, actors: Tree | None = None, weapons: Tree | None = None
) -> sounds_from_ini.Imported:
    """The import of the rules above into actors and weapons of ours."""
    voiced = _node(Voiced=_node(VoiceSet=Node("Ours", {})))
    if actors is None:
        actors = {"man": voiced, "mute": voiced, "car": voiced, "silent": _node(Taker=_node())}
    if weapons is None:
        weapons = {"gun": _node(Report=Node("ours.wav", {})), "Knife": _node(), "Horn": _node()}
    return import_sounds(
        parse_ini(rules), _sounds(), load_table(table), _mapping(), actors=actors, weapons=weapons
    )


def _mapping() -> Mapping:
    return load_mapping(read_utf8(sounds_from_ini.REPO_ROOT / "tools" / "import" / "ini_mapping.toml"))


def _sounds() -> IniFile:
    return parse_ini(SOUNDS)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Hello", ("one", "two")),
        ("hello", ("one", "two")),
        ("Cry", ("cry",)),
        ("Silent", ()),
        ("Unlisted", ()),
    ],
)
def test_a_sound_plays_the_files_the_list_gives_it(name: str, expected: tuple[str, ...]) -> None:
    assert files(_sounds(), name) == expected


def test_a_looping_sound_leaves_out_how_it_starts_and_ends() -> None:
    assert files(_sounds(), "Engine") == ("run1", "run2")
    assert files(_sounds(), "Wound") == ("c", "d")


def test_a_sound_with_nothing_between_its_start_and_its_end_plays_them() -> None:
    assert files(parse_ini("[X]\nSounds=a b\nControl=attack decay\n"), "X") == ("a", "b")


def test_an_end_longer_than_the_list_leaves_the_whole_list() -> None:
    long_end = parse_ini("[X]\nSounds=a b c\nControl=attack decay\nDecay=4\n")
    assert files(long_end, "X") == ("a", "b", "c")


def test_a_start_and_an_end_take_one_file_each_unless_a_count_says_more() -> None:
    counted = parse_ini("[X]\nSounds=a b c d\nControl=decay\nDecay=2\n")
    assert files(counted, "X") == ("a", "b")


def test_a_count_that_is_no_number_is_refused() -> None:
    with pytest.raises(SoundImportError, match=r"\[X\] Attack=two"):
        files(parse_ini("[X]\nSounds=a b\nControl=attack\nAttack=two\n"), "X")


def test_each_speaking_type_gets_a_voice_set_of_its_own() -> None:
    result = _imported()
    man = result.voices["Imported.man"].nodes
    assert {name: node.value for name, node in man["Voices"].nodes.items()} == {
        "Select": "one, two",
        "Attack": "go",
        "Die": "cry",
    }
    assert result.rules["man"].nodes["Voiced"].nodes["VoiceSet"].value == "Imported.man"


def test_the_engine_finds_a_phrases_files_as_it_adds_their_type_itself() -> None:
    man = _imported().voices["Imported.man"].nodes
    assert man["DefaultVariant"].value == ".wav"
    spoken = [part for node in man["Voices"].nodes.values() for part in (node.value or "").split(", ")]
    assert spoken
    assert not any(part.endswith(".wav") for part in spoken)


def test_a_soldier_keeps_the_cries_that_all_soldiers_share() -> None:
    voices = _imported().voices
    assert voices["Imported.man"].nodes["Inherits"].value == "^InfantryDeath"
    assert "Inherits" not in voices["Imported.car"].nodes


def test_a_phrase_whose_sound_is_not_listed_comes_from_the_next_key() -> None:
    phrases = _imported().voices["Imported.car"].nodes["Voices"].nodes
    assert phrases["Attack"].value == "one, two"
    assert "Die" not in phrases


def test_a_type_without_a_voice_keeps_ours() -> None:
    """The voice is written out, as an actor that ours inherits may get another."""
    result = _imported()
    assert result.rules["mute"].nodes["Voiced"].nodes["VoiceSet"].value == "Ours"
    assert "Imported.mute" not in result.voices
    assert any(line.startswith("mute:") for line in result.kept)


@pytest.mark.parametrize(
    ("trait", "keeps"),
    [
        pytest.param("DeathSounds", True, id="speaks it by default"),
        pytest.param("DeathSounds@burned", True, id="an instance"),
        pytest.param("Other: Die", True, id="names it"),
        pytest.param("DeathSounds: Burned", False, id="names another"),
        pytest.param("Other", False, id="speaks nothing"),
    ],
)
def test_an_actor_that_speaks_a_phrase_the_game_lacks_keeps_our_voice(trait: str, keeps: bool) -> None:
    name, _, phrase = trait.partition(": ")
    speaker = _node(Voiced=_node(VoiceSet=Node("Ours", {})))
    speaker.nodes[name] = _node(Voice=Node(phrase, {})) if phrase else _node()
    result = _imported(actors={"car": speaker})
    voice = result.rules["car"].nodes["Voiced"].nodes["VoiceSet"].value
    assert voice == ("Ours" if keeps else "Imported.car")
    assert (
        any(line == "car: the game gives it no Die, so it keeps our voice" for line in result.kept) == keeps
    )


def test_a_type_that_doesnt_speak_gets_no_voice() -> None:
    assert _imported(actors={"man": _node(Health=_node())}).voices == {}


def test_a_shared_sound_reaches_every_actor_with_the_trait() -> None:
    result = _imported()
    assert result.rules["silent"].nodes["Taker"].nodes["Sounds"].value == "go.wav"
    assert "Taker" not in result.rules["man"].nodes


def test_a_shared_sound_the_game_lacks_is_kept_and_reported() -> None:
    result = _imported(RULES.replace("TakeSound=Go", "Other=1"))
    assert "silent" not in result.rules
    assert any("TakeSound" in line for line in result.kept)


def test_a_shared_sound_whose_trait_nobody_has_is_reported() -> None:
    result = _imported(actors={})
    assert "[AudioVisual] TakeSound: no actor has Taker, so its sound plays nowhere" in result.kept


def test_a_field_of_one_file_takes_no_sound_of_several() -> None:
    single = TABLE + "single = true\n"
    assert _imported(table=single).rules["silent"].nodes["Taker"].nodes["Sounds"].value == "go.wav"
    several = _imported(RULES.replace("TakeSound=Go", "TakeSound=Hello"), table=single)
    assert "silent" not in several.rules
    assert any("several files" in line for line in several.kept)


def test_a_sound_that_the_list_lacks_is_reported() -> None:
    assert "[CAR] VoiceAttack: the sound list has no files for Unlisted" in _imported().kept


def test_a_sound_that_several_phrases_fall_back_on_is_reported_once() -> None:
    fallback = '[[voice]]\nname = "Guard"\nkeys = ["VoiceAttack"]\noptional = true\n\n'
    kept = _imported(table=fallback + TABLE).kept
    assert kept.count("[CAR] VoiceAttack: the sound list has no files for Unlisted") == 1


def test_a_weapon_gets_the_report_of_its_namesake() -> None:
    result = _imported()
    assert {name: node.nodes["Report"].value for name, node in result.weapons.items()} == {"gun": "go.wav"}
    assert any(line.startswith("Horn:") for line in result.kept)
    assert any(line.startswith("Knife:") for line in result.kept)


def test_a_weapon_without_a_report_in_the_game_keeps_ours_whatever_it_inherits() -> None:
    result = _imported(weapons={"Knife": _node(Report=Node("ours.wav", {}))})
    assert result.weapons["Knife"].nodes["Report"].value == "ours.wav"
    assert "Knife: the game gives [Knife] no report, so it keeps ours" in result.kept


def test_a_weapons_report_comes_from_the_first_of_two_names_that_differ_in_case() -> None:
    result = _imported(RULES + "\n[GUN]\nWarhead=Bullet\nReport=Hello\n")
    assert result.weapons["gun"].nodes["Report"].value == "go.wav"


def test_a_weapon_that_a_unit_has_of_its_own_takes_the_same_report() -> None:
    """The committed mapping table names such weapons of ours."""
    row = _mapping().unit_weapon_rows[0]
    unit, ours = row.actor, row.weapon
    rules = f"[VehicleTypes]\n1={unit}\n[{unit}]\n{row.ini}=Gun\n[Gun]\nWarhead=Bullet\nReport=Go\n"
    result = _imported(rules, actors={unit: _node()}, weapons={ours: _node()})
    assert result.weapons[ours].nodes["Report"].value == "go.wav"


@pytest.mark.parametrize(
    ("table", "message"),
    [
        ("nonsense", "not TOML"),
        ("[[noise]]\nname = 'x'", "unknown: noise"),
        ("voice = 1", r"\[\[voice\]\]: expected tables"),
        ("[[voice]]\nname = 'x'", "missing keys"),
        ("[[voice]]\nname = 'x'\nkeys = ['a']\nloud = 1", "unknown loud"),
        ("[[shared]]\nsection = 'a'\nini = 'b'\ntrait = 'c'\nfield = 'd'\nsingle = 1", "true or false"),
        ("[[voice]]\nname = 'x'\nkeys = []", "at least one name"),
        ("[[voice]]\nname = 1\nkeys = ['a']", "expected a text"),
        ("[[shared]]\nsection = 'a'\nini = 'b'\ntrait = 'c'\nfield = 1", "expected texts"),
    ],
)
def test_a_table_that_makes_no_sense_is_refused(table: str, message: str) -> None:
    with pytest.raises(SoundImportError, match=message):
        load_table(table)


def test_the_real_tables_keys_are_the_games() -> None:
    """A misspelt key would leave its sound out without a word but for a line in the import's output."""
    table = load_table(read_utf8(sounds_from_ini.REPO_ROOT / "tools" / "import" / "sounds.toml"))
    move = ("VoiceMove", "VoiceSelect")
    attack = ("VoiceAttack", *move)
    assert {row.name: row.keys for row in table.voices} == {
        "Select": ("VoiceSelectEnslaved", "VoiceSelect"),
        "Move": move,
        "Attack": attack,
        "SpecialAttack": ("VoiceSpecialAttack", *attack),
        "Action": ("VoiceCapture", "VoiceSpecialAttack", *attack),
        "Deploy": ("VoiceDeploy", *move),
        "Feedback": ("VoiceFeedback",),
        "Build": ("CreateSound",),
        "Die": ("DieSound", "VoiceCrashing", "CrashingSound"),
    }
    assert {row.ini for row in table.shared} == {
        "UpgradeVeteranSound",
        "UpgradeEliteSound",
        "YuriMindControlSound",
        "MindClearedSound",
        "EnterGrinderSound",
        "PsychicDominatorActivateSound",
        "GeneticMutatorActivateSound",
        "PsychicRevealActivateSound",
    }


@pytest.fixture
def command(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> tuple[list[str], list[pathlib.Path]]:
    """The command's arguments for the small rules above and a mod of one actor, and the files it writes."""
    index = ({"man": _node(Voiced=_node())}, {"Gun": _node()})
    monkeypatch.setattr(sounds_from_ini, "load_index", lambda _root, **_options: index)
    monkeypatch.setattr(sounds_from_ini, "check_output_path", lambda _path, _root: None)
    (tmp_path / "rules.ini").write_text(RULES, encoding="cp1252")
    (tmp_path / "sounds.ini").write_text(SOUNDS, encoding="cp1252")
    (tmp_path / "sounds.toml").write_text(TABLE, encoding="utf-8")
    outputs = [tmp_path / f"{name}.yaml" for name in ("voices", "actors", "weapons")]
    arguments = ["--rules", str(tmp_path / "rules.ini"), "--sounds", str(tmp_path / "sounds.ini")]
    arguments += ["--table", str(tmp_path / "sounds.toml"), "--voices-output", str(outputs[0])]
    arguments += ["--rules-output", str(outputs[1]), "--weapons-output", str(outputs[2])]
    return arguments, outputs


Command = tuple[list[str], list[pathlib.Path]]


def test_the_command_writes_the_three_files(command: Command, capsys: pytest.CaptureFixture[str]) -> None:
    arguments, outputs = command
    assert sounds_from_ini.main(arguments) == 0
    voices, actors, weapons = (path.read_text(encoding="utf-8") for path in outputs)
    assert "Imported.man:" in voices
    assert "VoiceSet: Imported.man" in actors
    assert "Report: go.wav" in weapons
    assert "wrote 1 voices and 1 weapons' reports" in capsys.readouterr().out


def test_a_dry_run_writes_nothing(command: Command, capsys: pytest.CaptureFixture[str]) -> None:
    arguments, outputs = command
    assert sounds_from_ini.main([*arguments, "--dry-run"]) == 0
    assert not any(path.exists() for path in outputs)
    assert "would write" in capsys.readouterr().out


def test_a_file_that_cant_be_read_writes_nothing(
    command: Command, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments, outputs = command
    assert sounds_from_ini.main([*arguments, "--rules", str(outputs[0].parent / "none.ini")]) == 1
    assert not any(path.exists() for path in outputs)
    assert "sounds_from_ini:" in capsys.readouterr().err


def test_an_output_that_git_tracks_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    tracked = sounds_from_ini.REPO_ROOT / "mods" / "yr" / "mod.yaml"
    assert sounds_from_ini.main(["--rules-output", str(tracked)]) == 1
    assert "mod.yaml" in capsys.readouterr().err


def test_the_import_leaves_its_own_last_output_out_of_the_index(monkeypatch: pytest.MonkeyPatch) -> None:
    """Or a sound would outlive the trait or the weapon that it was for."""
    asked: list[dict[str, object]] = []

    def load_index(_root: pathlib.Path, **options: object) -> tuple[Tree, Tree]:
        asked.append(options)
        raise RulesImportError("seen enough")

    monkeypatch.setattr(sounds_from_ini, "load_index", load_index)
    assert sounds_from_ini.main([]) == 1
    assert asked[0]["with_imported"] is True
    manifest = read_utf8(sounds_from_ini.REPO_ROOT / "mods" / "yr" / "mod.yaml")
    left_out = asked[0]["without"]
    assert left_out == ("yr|rules/imported/sounds.yaml", "yr|weapons/imported/sounds.yaml")
    assert all(f"\t{entry}" in manifest for entry in left_out)
