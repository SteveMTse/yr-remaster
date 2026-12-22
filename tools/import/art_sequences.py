"""Convert the infantry animations of Red Alert 2 style art rules into OpenRA sprite-sequence fields.

An art section's `Sequence=` names a section whose entries are `start,count,stride`, sometimes followed by
the compass direction an animation turns to first. `start` is the first frame, `count` the frames of one
facing and `stride` the distance from one facing's first frame to the next one's; a stride of 0 means one
facing. `sequences_from_art.py` reads the INI and writes the YAML; this module is the conversion between.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

# The animations the engine plays for soldiers, by their names in the art rules, in the order the
# imported YAML lists them.
INFANTRY_SEQUENCES: Final[Mapping[str, str]] = {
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

# Known entries with no sequence: the engine draws these deaths with effect files and has no guard or
# panic animation for soldiers, and the reversed deploy replaces the art rules' undeploy.
IGNORED: Final[frozenset[str]] = frozenset(
    {"Guard", "Die3", "Die4", "Die5", "DeployedIdle", "Undeploy", "Panic"}
)

# What follows an animation's name in the entry of the sounds that it plays. Those wait for the sound
# import, as the original's other sounds do.
_SOUNDS: Final = "sounds"

# Every soldier in the original's art faces eight ways.
_FACINGS: Final = 8
_DIRECTIONS: Final = frozenset({"N", "NE", "E", "SE", "S", "SW", "W", "NW"})
# An entry is start, count and stride, sometimes followed by a direction.
_FIELDS: Final = 3
_FIELDS_WITH_DIRECTION: Final = 4
_BY_FOLDED_NAME: Final = {name.casefold(): name for name in INFANTRY_SEQUENCES}
_IGNORED_FOLDED: Final = frozenset(name.casefold() for name in IGNORED)
_KNOWN_FOLDED: Final = _IGNORED_FOLDED | _BY_FOLDED_NAME.keys()

_Sequence = dict[str, int | list[int]]


class ArtSequenceError(ValueError):
    """An art sequence section this module can't convert."""


def _number(field: str, where: str, key: str, text: str) -> int:
    """One whole, non-negative field of an entry."""
    stripped = field.strip()
    if not stripped.isdigit() or not stripped.isascii():
        raise ArtSequenceError(f"{where}: {key}: expected whole numbers of frames, got {text!r}")
    return int(stripped)


def _parse_entry(text: str, where: str, key: str) -> tuple[int, int, int]:
    """The start, count and stride of one entry; a trailing direction is checked and dropped."""
    fields = text.split(",")
    if len(fields) not in (_FIELDS, _FIELDS_WITH_DIRECTION):
        raise ArtSequenceError(f"{where}: {key}: expected start,count,stride, got {text!r}")
    if len(fields) == _FIELDS_WITH_DIRECTION and fields[-1].strip() not in _DIRECTIONS:
        raise ArtSequenceError(f"{where}: {key}: expected a compass direction last, got {text!r}")
    start, count, stride = (_number(field, where, key, text) for field in fields[:_FIELDS])
    return start, count, stride


def _sequence(start: int, count: int, stride: int) -> _Sequence:
    """The OpenRA fields of one entry."""
    if stride == 0:
        return {"Start": start, "Length": count}
    sequence: _Sequence = {"Start": start, "Length": count, "Facings": _FACINGS}
    if stride != count:
        sequence["Stride"] = stride
    return sequence


def convert(section: Mapping[str, str], where: str) -> dict[str, _Sequence]:
    """The OpenRA sequences of one art sequence section, `where` naming it in errors.

    Entries with no frames are left out, and a deploy gets an undeploy that plays it backwards.
    """
    entries: dict[str, tuple[int, int, int]] = {}
    spelled: dict[str, str] = {}
    for key, text in section.items():
        folded = key.casefold()
        if folded in spelled:
            raise ArtSequenceError(f"{where}: {key}: the section also has {spelled[folded]}")
        spelled[folded] = key
        if folded in _IGNORED_FOLDED or _is_sounds(folded):
            continue
        name = _BY_FOLDED_NAME.get(folded)
        if name is None:
            raise ArtSequenceError(f"{where}: {key}: not an animation the engine plays")
        entries[name] = _parse_entry(text, where, key)

    result: dict[str, _Sequence] = {}
    for name, openra_name in INFANTRY_SEQUENCES.items():
        entry = entries.get(name)
        if entry is None or entry[1] == 0:
            continue
        start, count, stride = entry
        result[openra_name] = _sequence(start, count, stride)
        if name == "Deploy":
            result["undeploy"] = _backwards(start, count, stride)
    return result


def _is_sounds(folded: str) -> bool:
    """Whether a folded key gives the sounds of an animation rather than one's frames."""
    return folded.endswith(_SOUNDS) and folded.removesuffix(_SOUNDS) in _KNOWN_FOLDED


def _backwards(start: int, count: int, stride: int) -> _Sequence:
    """An entry played backwards: each facing's frames in reverse order, facing after facing."""
    firsts = [start + facing * stride for facing in range(_FACINGS)] if stride else [start]
    frames = [first + count - 1 - frame for first in firsts for frame in range(count)]
    if not stride:
        return {"Frames": frames, "Length": count}
    # The list holds each facing's frames in turn, so the engine's default stride, Length, finds them.
    return {"Frames": frames, "Length": count, "Facings": _FACINGS}
