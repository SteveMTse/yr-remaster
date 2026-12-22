"""Tests for tools/import/art_sequences.py, written from its specification (task 0207)."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
import art_sequences


def convert(**entries: str) -> dict[str, dict[str, int | list[int]]]:
    """Convert a section made of `entries`, under a name the error messages can show."""
    return art_sequences.convert(entries, "TestSequence")


@pytest.mark.parametrize(("ini_name", "openra_name"), list(art_sequences.INFANTRY_SEQUENCES.items()))
def test_every_entry_of_the_table_converts(ini_name: str, openra_name: str) -> None:
    """Each animation the engine draws must reach its OpenRA name, or the soldier shows a missing sequence."""
    assert convert(**{ini_name: "40,3,0"})[openra_name] == {"Start": 40, "Length": 3}


def test_the_table_is_the_specified_one() -> None:
    """The importer's YAML names these sequences, so the table must not drift from the specification."""
    assert dict(art_sequences.INFANTRY_SEQUENCES) == {
        "Ready": "stand",
        "Walk": "run",
        "FireUp": "shoot",
        "Prone": "prone-stand",
        "Crawl": "prone-run",
        "FireProne": "prone-shoot",
        "Down": "liedown",
        "Up": "standup",
        "Idle1": "idle1",
        "Idle2": "idle2",
        "Die1": "die1",
        "Die2": "die2",
        "Deploy": "deploy",
        "Deployed": "deployed",
        "DeployedFire": "shoot-deployed",
        "Paradrop": "paradrop",
        "Cheer": "cheer",
        "SecondaryFire": "shoot-secondary",
        "SecondaryProne": "prone-shoot-secondary",
        "Shovel": "harvest",
        "Carry": "carry",
    }
    ignored = {"Guard", "Die3", "Die4", "Die5", "DeployedIdle", "Undeploy", "Panic"}
    assert set(art_sequences.IGNORED) == ignored


def test_a_stride_of_zero_is_one_facing() -> None:
    """Idles and deaths play in one direction, so they must not be split into eight facings."""
    assert convert(Idle1="60,12,0") == {"idle1": {"Start": 60, "Length": 12}}


def test_a_stride_equal_to_the_count_gives_eight_facings_without_a_stride() -> None:
    """OpenRA's stride defaults to the length, so writing it again would only add noise."""
    assert convert(Walk="10,6,6") == {"run": {"Start": 10, "Length": 6, "Facings": 8}}


def test_a_stride_other_than_the_count_is_written() -> None:
    """Prone frames sit one per block of six, and without the stride every facing would show the wrong one."""
    assert convert(Prone="90,1,6") == {"prone-stand": {"Start": 90, "Length": 1, "Facings": 8, "Stride": 6}}


def test_a_count_of_zero_is_left_out() -> None:
    """An empty animation in the art rules means the soldier has none, not one of no frames."""
    assert convert(Cheer="0,0,0", Ready="0,1,1") == {"stand": {"Start": 0, "Length": 1, "Facings": 8}}


def test_undeploy_plays_the_deploy_backwards() -> None:
    """The deploy animation reversed is what packs the soldier up again."""
    assert convert(Deploy="300,4,0") == {
        "deploy": {"Start": 300, "Length": 4},
        "undeploy": {"Frames": [303, 302, 301, 300], "Length": 4},
    }


def test_undeploy_reverses_each_facing_of_a_deploy_with_facings() -> None:
    """Each facing packs up again from its own last frame, not from the first facing's."""
    undeploy = convert(Deploy="40,2,3")["undeploy"]
    assert undeploy == {
        "Frames": [41, 40, 44, 43, 47, 46, 50, 49, 53, 52, 56, 55, 59, 58, 62, 61],
        "Length": 2,
        "Facings": 8,
    }


def test_an_empty_deploy_has_no_undeploy() -> None:
    """Reversing no frames would give the engine a sequence it can't play."""
    assert convert(Deploy="0,0,0") == {}


def test_the_ignored_names_give_nothing() -> None:
    """The engine draws these deaths with effects, has no guard or panic animation, and no sounds yet."""
    section = dict.fromkeys(art_sequences.IGNORED, "5,2,0")
    assert art_sequences.convert(section, "TestSequence") == {}


@pytest.mark.parametrize("key", ["FireUpSounds", "Idle2Sounds", "die3sounds"])
def test_the_sounds_of_an_animation_give_nothing(key: str) -> None:
    """Their entries hold names of sounds, which would not parse as frames."""
    assert convert(**{"Ready": "0,1,1", key: "4,SomeSound"}) == convert(Ready="0,1,1")


def test_sounds_of_no_animation_are_an_error() -> None:
    """A misspelt entry must not vanish just because it ends like one of sounds."""
    with pytest.raises(art_sequences.ArtSequenceError, match="JumpSounds"):
        convert(JumpSounds="4,SomeSound")


def test_keys_are_read_whatever_their_case() -> None:
    """The original reads keys without regard to case, so art rules in another case must still load."""
    assert convert(wALK="10,6,6", DEPLOY="20,2,0", undeploy="1,1,1") == {
        "run": {"Start": 10, "Length": 6, "Facings": 8},
        "deploy": {"Start": 20, "Length": 2},
        "undeploy": {"Frames": [21, 20], "Length": 2},
    }


def test_a_direction_and_spaces_are_accepted() -> None:
    """Idles carry a facing to turn to first, which the engine has no use for, and entries may be spaced."""
    assert convert(Idle2=" 71 , 15 , 0 , E ") == {"idle2": {"Start": 71, "Length": 15}}


def test_the_result_follows_the_table_with_undeploy_after_deploy() -> None:
    """The written YAML follows this order, so an import that changes nothing leaves the file as it was."""
    result = convert(Cheer="9,1,0", Deployed="8,1,1", Deploy="6,2,0", Walk="1,1,1", Ready="0,1,1")
    assert list(result) == ["stand", "run", "deploy", "undeploy", "deployed", "cheer"]


@pytest.mark.parametrize(
    ("entries", "key"),
    [
        ({"Walk": "1,2"}, "Walk"),
        ({"Walk": "1,2,3,N,5"}, "Walk"),
        ({"Walk": "1,x,3"}, "Walk"),
        ({"Walk": "1,2.5,3"}, "Walk"),
        ({"Walk": "-1,2,3"}, "Walk"),
        ({"Idle1": "1,2,0,Q"}, "Idle1"),
        ({"Fly": "1,2,3"}, "Fly"),
        ({"Walk": "1,2,2", "WALK": "1,2,2"}, "WALK"),
    ],
)
def test_malformed_sections_are_refused(entries: dict[str, str], key: str) -> None:
    """A wrong entry would draw the wrong frames, so the import must stop and say where."""
    with pytest.raises(art_sequences.ArtSequenceError) as error:
        art_sequences.convert(entries, "TestSequence")
    message = str(error.value)
    assert message.startswith("TestSequence")
    assert key.casefold() in message.casefold()


def test_the_error_is_a_value_error() -> None:
    """The importer's command line reports ValueErrors as bad input rather than crashing."""
    assert issubclass(art_sequences.ArtSequenceError, ValueError)
