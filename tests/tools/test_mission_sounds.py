"""Tests for tools/import/mission_sounds.py, on made-up lists of sounds, speeches and music."""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from conversions import ConversionError
from ini import parse_ini
from miniyaml import Node, Tree, render
from mission_sounds import SIDES, music_keys, sound_nodes, speech_nodes

SOUNDS = """[Defaults]
Volume=70
Type=local

[THorn]
Sounds=$thorna $tHornB thornc
Control=RANDOM

[TFire]
Sounds=tfirea tfireb
Control=all ambient LOOP random
Delay=1000 4020
Volume=40

[TSiren]
Sounds=tsiren
Type=GLOBAL
Volume=100

[TSilent]
Volume=50

"""

SPEECHES = """[TReady]
Allied=tall01
Russian=$TRUS01
Yuri=tyur01

[TAlliedOnly]
Allied=tall02

"""


def _sounds(*names: str, text: str = SOUNDS) -> Tree:
    return sound_nodes(names, parse_ini(text, "sounds.ini"))


def _speeches(*names: str, side: str = "Russian") -> Tree:
    return speech_nodes(names, parse_ini(SPEECHES, "speeches.ini"), side)


def _sound(*lines: str, defaults: str = "Volume=100") -> dict[str, str | None]:
    """What the rules say of a sound with these lines in its section, its files apart."""
    text = "\n".join(["[Defaults]", defaults, "", "[TTest]", "Sounds=ttest", *lines, ""])
    nodes = dict(_sounds("TTest", text=text)["TTest"].nodes)
    assert nodes.pop("Files") == Node("ttest.wav", {})
    return {key: node.value for key, node in nodes.items()}


def test_the_sounds_of_a_mission_are_written_with_what_the_list_says_of_them() -> None:
    assert render({"Sounds": Node(None, _sounds("TFire", "THorn", "TSiren"))}, "") == (
        "\n"
        "Sounds:\n"
        "\tTFire:\n"
        "\t\tFiles: tfirea.wav, tfireb.wav\n"
        "\t\tVolume: 40\n"
        "\t\tIsLooped: true\n"
        "\t\tPause: 25, 100\n"
        "\tTHorn:\n"
        "\t\tFiles: thorna.wav, thornb.wav, thornc.wav\n"
        "\t\tVolume: 70\n"
        "\tTSiren:\n"
        "\t\tFiles: tsiren.wav\n"
        "\t\tIsHeardEverywhere: true\n"
    )


def test_a_sound_is_written_once_in_the_order_the_mission_names_them() -> None:
    assert list(_sounds("TSiren", "TFire", "TSiren", "THorn", "TFire")) == ["TSiren", "TFire", "THorn"]


def test_a_sound_keeps_the_name_that_the_mission_gives_it_whatever_its_case() -> None:
    assert _sounds("thorn", "TSIREN") == {
        "thorn": _sounds("THorn")["THorn"],
        "TSIREN": _sounds("TSiren")["TSiren"],
    }


def test_a_sound_that_the_list_doesn_t_hold_or_that_has_no_files_is_left_out() -> None:
    assert list(_sounds("TNone", "THorn", "TSilent")) == ["THorn"]


@pytest.mark.parametrize(
    ("lines", "defaults", "volume"),
    [
        pytest.param(["Volume=40"], "Volume=70", "40", id="its-own"),
        pytest.param([], "Volume=70", "70", id="the-list-s"),
        pytest.param(["Volume=100"], "Volume=70", None, id="its-own-in-full"),
        pytest.param([], "Type=local", None, id="none"),
        pytest.param(["Volume=0"], "Volume=70", "0", id="not-heard"),
    ],
)
def test_a_sound_is_as_loud_as_it_says_or_else_the_list(
    lines: list[str], defaults: str, volume: str | None
) -> None:
    assert _sound(*lines, defaults=defaults).get("Volume") == volume


@pytest.mark.parametrize("control", ["loop", "LOOP", "all ambient Loop random"])
def test_a_sound_loops_if_its_control_says_so(control: str) -> None:
    assert _sound(f"Control={control}") == {"IsLooped": "true"}


@pytest.mark.parametrize("control", ["random", "all ambient", "looping", "predelay interrupt"])
def test_a_sound_with_another_control_plays_once(control: str) -> None:
    assert _sound(f"Control={control}") == {}


@pytest.mark.parametrize(
    ("delay", "pause"),
    [
        pytest.param("1000 4020", "25, 100", id="drawn-between-two"),
        pytest.param("1000", "25", id="always-the-same"),
        pytest.param("39 80", "0, 2", id="none-to-some"),
        pytest.param("0 39", None, id="less-than-a-tick"),
    ],
)
def test_a_looped_sound_pauses_for_the_ticks_that_fit_in_its_delay(delay: str, pause: str | None) -> None:
    assert _sound("Control=loop", f"Delay={delay}").get("Pause") == pause


def test_the_delay_of_a_sound_that_plays_once_counts_for_nothing() -> None:
    assert _sound("Control=random", "Delay=1000 4020") == {}


@pytest.mark.parametrize(
    ("lines", "defaults", "heard"),
    [
        pytest.param(["Type=GLOBAL"], "Type=local", "true", id="its-own"),
        pytest.param(["Type=shroud global"], "Type=local", "true", id="one-of-its-words"),
        pytest.param([], "Type=global", "true", id="the-list-s"),
        pytest.param(["Type=local"], "Type=global", None, id="only-near-by"),
        pytest.param([], "Volume=100", None, id="none"),
    ],
)
def test_a_global_sound_is_heard_everywhere(lines: list[str], defaults: str, heard: str | None) -> None:
    assert _sound(*lines, defaults=defaults).get("IsHeardEverywhere") == heard


def test_a_list_without_defaults_will_do() -> None:
    assert _sounds("TPlain", text="[TPlain]\nSounds=tplain\n") == {
        "TPlain": Node(None, {"Files": Node("tplain.wav", {})})
    }


@pytest.mark.parametrize(
    ("lines", "defaults", "message"),
    [
        pytest.param(["Volume=loud"], "Type=local", "[TTest] Volume: not an integer: 'loud'", id="volume"),
        pytest.param([], "Volume=loud", "[Defaults] Volume: not an integer: 'loud'", id="the-list-s-volume"),
        pytest.param(
            ["Control=loop", "Delay=10 1.5"], "Type=local", "[TTest] Delay: not an integer: '1.5'", id="delay"
        ),
    ],
)
def test_what_is_no_number_is_an_error_that_says_where(lines: list[str], defaults: str, message: str) -> None:
    with pytest.raises(ConversionError, match=f"^{re.escape(message)}$"):
        _sound(*lines, defaults=defaults)


@pytest.mark.parametrize(
    ("side", "file"), [("Allied", "tall01.wav"), ("Russian", "trus01.wav"), ("Yuri", "tyur01.wav")]
)
def test_a_speech_is_the_file_of_the_side_s_announcer(side: str, file: str) -> None:
    assert _speeches("TReady", side=side) == {"TReady": Node(file, {})}
    assert side in SIDES


def test_a_speech_that_the_side_doesn_t_have_is_left_out() -> None:
    assert list(_speeches("TNone", "TAlliedOnly", "tready", "tready")) == ["tready"]
    assert list(_speeches("TNone", "TAlliedOnly", side="Allied")) == ["TAlliedOnly"]


def test_a_track_is_known_by_the_key_in_our_list_whatever_the_case_of_its_name() -> None:
    themes = parse_ini(
        "[Themes]\n1=March\n2=Silent\n[March]\nSound=MarchGo\n[Stray]\nSound=stray\n", "themes.ini"
    )
    keys = music_keys(["march", "MARCH", "Silent", "Stray", "None"], themes)
    assert keys == {"march": "marchgo", "MARCH": "marchgo"}, (
        "one without a file or that isn't listed is no track"
    )
