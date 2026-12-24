"""The sounds, the speeches and the music that a mission's triggers name, as its rules hold them
(docs/design/mission-player.md, "From the dump to `triggers.yaml`").

The original lists each in a file of the player's, `soundmd.ini`, `evamd.ini` and `thememd.ini`, with a
section for every one.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from conversions import ConversionError, integer
from ini import IniFile, IniSection
from miniyaml import Node, Tree
from music_from_ini import tracks_of

SIDES = ("Allied", "Russian", "Yuri")  # whose announcer speaks, by the names of a speech's keys
TICK_MS = 40
FULL_VOLUME = 100


@dataclass(frozen=True)
class SoundLists:
    """The original's lists of sounds, of speeches and of music, the side whose announcer speaks, and the art
    rules, which say what each animation sounds as it starts."""

    sounds: IniFile
    speeches: IniFile
    themes: IniFile
    side: str
    art: IniFile


def animation_sounds(art: IniFile, animation: str) -> list[str]:
    """The sounds of which the original plays one as an animation starts: those of its `StartSound`, else
    those of its `Report` (ModEnc's StartSound); none if the art rules don't have the animation."""
    section = art.section(animation)
    if section is None:
        return []
    return section.names("StartSound") or section.names("Report")


def sound_nodes(names: Iterable[str], sounds: IniFile) -> Tree:
    """A node for each of these sounds, by the name it is given here and in the order they are first named.

    A sound that the list doesn't hold, or that has no files, is left out.
    """
    defaults = sounds.section("Defaults")
    nodes: Tree = {}
    for name in dict.fromkeys(names):
        section = sounds.section(name)
        if section is not None and "Sounds" in section:
            nodes[name] = _sound(section, defaults)
    return nodes


def speech_nodes(names: Iterable[str], speeches: IniFile, side: str) -> Tree:
    """A node with the file of each of these speeches, as `sound_nodes` has the sounds. A speech that the
    list doesn't hold, or that the side has no file for, is left out."""
    nodes: Tree = {}
    for name in dict.fromkeys(names):
        section = speeches.section(name)
        if section is not None and side in section:
            nodes[name] = _leaf(_file(section.require(side).text))
    return nodes


def music_keys(names: Iterable[str], themes: IniFile) -> dict[str, str]:
    """The key of each of these tracks in our list of music. One that the original's list doesn't hold, or
    that has no file, is left out."""
    keys = {track.name.casefold(): track.key for track in tracks_of(themes)[0]}
    return {name: keys[name.casefold()] for name in names if name.casefold() in keys}


def _sound(section: IniSection, defaults: IniSection | None) -> Node:
    """What our rules say of a sound. The original's list says more of it, such as how far it carries and
    which sounds go first, which the engine has no use for."""
    nodes = {"Files": _leaf(*(_file(name) for name in _words(section, "Sounds")))}

    volume = _numbers(_holder(section, defaults, "Volume"), "Volume")
    if volume not in ([], [FULL_VOLUME]):
        nodes["Volume"] = _leaf(*volume)

    if "loop" in _words(section, "Control"):
        nodes["IsLooped"] = _leaf("true")
        pause = [milliseconds // TICK_MS for milliseconds in _numbers(section, "Delay")]
        if any(pause):
            nodes["Pause"] = _leaf(*pause)

    if "global" in _words(_holder(section, defaults, "Type"), "Type"):
        nodes["IsHeardEverywhere"] = _leaf("true")
    return Node(None, nodes)


def _holder(section: IniSection, defaults: IniSection | None, key: str) -> IniSection:
    """Where a sound has a setting from: its own section, or what the list says of every sound."""
    return section if defaults is None or key in section else defaults


def _words(section: IniSection, key: str) -> list[str]:
    """The words of a setting in lower case, as the original compares them; none if it isn't there."""
    value = section.get(key)
    return value.text.lower().split() if value is not None else []


def _numbers(section: IniSection, key: str) -> list[int]:
    """The numbers of a setting; none if it isn't there."""
    try:
        return [integer(word) for word in _words(section, key)]
    except ConversionError as error:
        raise ConversionError(f"[{section.name}] {key}: {error}") from error


def _file(name: str) -> str:
    """The file that a list means: the engine names those in the game's sound bank with an ending."""
    return f"{name.removeprefix('$').lower()}.wav"


def _leaf(*values: object) -> Node:
    return Node(", ".join(str(value) for value in values), {})
