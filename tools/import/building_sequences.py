"""The frames of listed buildings' build-ups and looping animations, and the animations' speeds, from the art
rules and the files' frame counts, and the offset that places their images, from their foundations.

See docs/design/m3a-rules.md ("Building animations from the art rules").
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import footprints
import miniyaml
from conversions import ConversionError, ini_bool, integer
from effect_sequences import frame_milliseconds
from ini import IniFile, IniSection
from particles import ParticleError

# The art key whose sequence is a build-up; every other listed key names an animation's art section.
BUILDUP_KEY = "Buildup"

# Keys of our own, not the art rules', for a still part laid out as the building's image is: its file holds
# the part's frames, then as many shadows, and as upstream's structure template has it, frame 0 is the part
# and frame 1 its damage. The image itself is such a part, and so are a bib and a factory's doors.
BODY_FRAMES: dict[str, int] = {"Body": 0, "DamagedBody": 1}

# The key of an animation's art section for the first frame it plays, 0 if it has none. Its loop may start
# later.
START_KEY = "Start"

# The key of an animation that shows its frames for a random time each time it plays. The engine's sequences
# have one speed, so the import refuses a listed one: its speed is to be decided by hand.
RANDOM_RATE_KEY = "RandomRate"

# The art key that gives a building's size, from which the import places its image.
FOUNDATION_KEY = "Foundation"

# The sequence format's node whose fields every sequence of an image inherits; it isn't a sequence itself.
DEFAULTS_KEY = "Defaults"


class BuildingSequenceError(ValueError):
    """A listed building whose art rules or files the importer can't use."""


@dataclass(frozen=True)
class BuildingSequence:
    """One imported sequence: its name, the art key that drives it, and the file whose frames it plays.

    An animation plays its loop, or, when it is `whole`, the frames before its loop too. A part whose building
    isn't drawn as one block, such as a wall with a vehicle behind it, names its own `depth`: how many pixels
    nearer the viewer than the foundation's centre it is drawn.
    """

    name: str
    key: str
    file: str
    whole: bool = False
    depth: int | None = None


@dataclass(frozen=True)
class Building:
    """A listed building: its image, its art section, and its imported sequences."""

    image: str
    art: str
    sequences: tuple[BuildingSequence, ...]


def files(buildings: tuple[Building, ...]) -> tuple[str, ...]:
    """Every file the listed sequences play, each once, in list order, for the extract step to take out."""
    return tuple(dict.fromkeys(sequence.file for building in buildings for sequence in building.sequences))


def sequence_frames(
    art: IniFile, building: Building, sequence: BuildingSequence, frames: int
) -> dict[str, int]:
    """The sequence's frame fields, from the art rules and the frame count of the file it plays.

    A build-up's file holds its frames, then as many shadows: `Length` and `ShadowStart` are half of `frames`.
    Any other key names an animation's art section: `Start` is its `LoopStart`, or, when the sequence is
    `whole`, the section's own `Start`, 0 if it has none, and `Length` is the frames from there to `LoopEnd`.
    When the section's `Shadow` is true, shadows follow all of the file's frames, so `ShadowStart` is half
    of `frames` past `Start`, and the frames must fit in the first half. `Tick` is how long its `Rate` shows
    each frame. A `BODY_FRAMES` key plays that frame of a still part: `Start` is the frame and `ShadowStart`
    half of `frames` past it.
    A missing art section or key, a bound that isn't an integer, a rate that shows no frame, a `RandomRate`,
    frames that are none, start below 0 or don't fit, a body frame among the shadows, or an odd frame count
    where shadows follow is a `BuildingSequenceError` naming the building and the sequence.
    """
    where = f"{building.image} {sequence.name}: "
    section = _section(art, building.art, where)
    if sequence.key in BODY_FRAMES:
        frame = BODY_FRAMES[sequence.key]
        half = _half(frames, where)
        if frame >= half:
            raise BuildingSequenceError(f"{where}{sequence.file} has no frame {frame} before its shadows")

        return {"Start": frame, "ShadowStart": half + frame}

    value = section.get(sequence.key)
    if value is None:
        raise BuildingSequenceError(f"{where}[{section.name}] has no {sequence.key}")

    if sequence.key == BUILDUP_KEY:
        half = _half(frames, where)
        return {"Length": half, "ShadowStart": half}

    animation = _section(art, value.text.strip(), where)
    start_key = START_KEY if sequence.whole else "LoopStart"
    start = _bound(animation, start_key, where)
    end = _bound(animation, "LoopEnd", where)
    if start < 0:
        raise BuildingSequenceError(
            f"{where}[{animation.name}] {start_key} {start} is before the first frame"
        )

    plays = f"{where}[{animation.name}] {'plays' if sequence.whole else 'loops'} from {start} to {end}"
    if end <= start:
        raise BuildingSequenceError(f"{plays}: no frames")

    shadows = _has_shadows(animation)
    available = _half(frames, where) if shadows else frames
    if end > available:
        before = " before their shadows" if shadows else ""
        raise BuildingSequenceError(f"{plays}, but {sequence.file} has {available} frames{before}")

    fields = {"Start": start, "Length": end - start}
    if shadows:
        fields["ShadowStart"] = available + start

    if RANDOM_RATE_KEY in animation:
        raise BuildingSequenceError(f"{where}[{animation.name}] {RANDOM_RATE_KEY}: not converted")
    try:
        fields["Tick"] = frame_milliseconds(animation)
    except ParticleError as error:
        raise BuildingSequenceError(f"{where}{error}") from error

    return fields


def building_offset(art: IniFile, building: Building, depth: int | None = None) -> str:
    """The sequences' `Offset` for the building's image, from its art section's `Foundation`.

    Its depth is as much as the image rises over the foundation, or the `depth` named.
    A missing art section or `Foundation`, or one `footprints` can't read, is a `BuildingSequenceError` naming
    the building.
    """
    where = f"{building.image}: "
    section = _section(art, building.art, where)
    value = section.get(FOUNDATION_KEY)
    if value is None:
        raise BuildingSequenceError(f"{where}[{section.name}] has no {FOUNDATION_KEY}")

    try:
        size = footprints.parse_foundation(value.text, f"{where}[{section.name}] {FOUNDATION_KEY}")
    except footprints.FootprintError as error:
        raise BuildingSequenceError(str(error)) from error

    return footprints.sprite_offset(*size, depth)


def import_buildings(
    art: IniFile, buildings: tuple[Building, ...], frame_counts: Mapping[str, int]
) -> miniyaml.Tree:
    """Each listed building's offset and sequences, with their frame fields, by image and in list order.

    A part with a depth of its own has an offset of its own, which differs from the building's in that depth.
    `frame_counts` holds the frame count of every file the list names; a file missing from it is a
    `BuildingSequenceError`, and so is a building whose foundation `building_offset` can't read.
    """
    tree: miniyaml.Tree = {}
    for building in buildings:
        sequences: miniyaml.Tree = {
            DEFAULTS_KEY: miniyaml.Node(None, {"Offset": miniyaml.Node(building_offset(art, building), {})})
        }
        for sequence in building.sequences:
            frames = frame_counts.get(sequence.file)
            if frames is None:
                raise BuildingSequenceError(
                    f"{building.image} {sequence.name}: no frame count for {sequence.file}"
                )

            fields = {
                name: miniyaml.Node(str(number), {})
                for name, number in sequence_frames(art, building, sequence, frames).items()
            }
            if sequence.depth is not None:
                fields["Offset"] = miniyaml.Node(building_offset(art, building, sequence.depth), {})

            sequences[sequence.name] = miniyaml.Node(None, fields)

        tree[building.image] = miniyaml.Node(None, sequences)

    return tree


def placeholder_tree(buildings: tuple[Building, ...]) -> miniyaml.Tree:
    """Every listed building with each of its sequences and no fields.

    Without the game's files, the mod's lint still finds each sequence the buildings' traits name.
    """
    return {
        building.image: miniyaml.Node(
            None, {sequence.name: miniyaml.Node(None, {}) for sequence in building.sequences}
        )
        for building in buildings
    }


def _section(art: IniFile, name: str, where: str) -> IniSection:
    """The named art section."""
    section = art.section(name)
    if section is None:
        raise BuildingSequenceError(f"{where}no art section {name}")

    return section


def _bound(animation: IniSection, key: str, where: str) -> int:
    """`Start`, `LoopStart` or `LoopEnd`; the end is the first frame after the loop."""
    value = animation.get(key)
    if value is None:
        if key == START_KEY:
            return 0

        raise BuildingSequenceError(f"{where}[{animation.name}] has no {key}")

    try:
        return integer(value.text)
    except ConversionError as error:
        raise BuildingSequenceError(f"{where}[{animation.name}] {key}: {error}") from error


def _has_shadows(animation: IniSection) -> bool:
    """Whether the animation's shadows follow all of its file's frames."""
    value = animation.get("Shadow")
    return value is not None and ini_bool(value.text)


def _half(frames: int, where: str) -> int:
    """Half of a file's frames, the other half being their shadows."""
    if frames % 2:
        raise BuildingSequenceError(f"{where}{frames} frames can't be half frames and half shadows")

    return frames // 2
