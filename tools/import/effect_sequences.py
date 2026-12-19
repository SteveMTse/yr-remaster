"""Convert the game's effect animations, and the gas particles they spawn, into sprite sequences (D-126).

An effect row of tools/import/art_sequences.toml gives one of our images the animation a key of the game's
rules names, or a particle of that animation's chain (particles.py). Each image gets one sequence, `idle`,
which an explosion plays once and an overlay or a puff of gas loops. An animation that loops for as long as it
lasts gives its loop's frames, without the frames it shows once before the loop starts. sequences_from_art.py
reads the INI files and writes the YAML.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import miniyaml
import particles
from ini import IniFile, IniSection
from particles import AnimationKey, GasFrames, ParticleError

# An effect's link of the chain: the animation itself, rather than a particle it spawns.
ANIMATION: Final = 0
SEQUENCE: Final = "idle"
# One of the game's frames lasts one of the engine's ticks, of 40 ms.
TICK_MILLISECONDS: Final = 40
# Keys that change which frames an animation plays, or how fast, none of which the conversion reads.
UNREAD_ANIMATION_KEYS: Final = ("Start", "End", "RandomRate", "Reverse")
# The keys of an animation's loop, which only an endless loop's conversion reads.
LOOP_KEYS: Final = ("LoopStart", "LoopEnd")
# The LoopCount of an animation that loops for as long as it lasts, and the default, of one that plays once.
ENDLESS: Final = "-1"
ONCE: Final = "1"
# An animation's Rate shows each of its frames for FULL_RATE // Rate of the game's frames (ModEnc's Rate).
FULL_RATE: Final = 900


class EffectSequenceError(ValueError):
    """An effect this module can't convert."""


@dataclass(frozen=True)
class Effect:
    """One of our images, and the animation, or the link of its chain of particles, that it shows."""

    image: str
    animation: AnimationKey
    link: int


def import_effects(art: IniFile, rules: IniFile, effects: tuple[Effect, ...]) -> miniyaml.Tree:
    """Each effect's image with its one sequence."""
    tree: miniyaml.Tree = {}
    for effect in effects:
        try:
            animation = particles.animation_name(rules, effect.animation)
            if effect.link == ANIMATION:
                fields = _animation_fields(art, animation)
            else:
                section = particles.particle_section(art, rules, animation, effect.link)
                fields = _particle_fields(particles.gas_frames(section))
        except ParticleError as error:
            raise EffectSequenceError(f"{effect.image}: {error}") from error
        tree[effect.image] = miniyaml.Node(None, {SEQUENCE: _sequence_node(fields)})
    return tree


def placeholder_tree(effects: tuple[Effect, ...]) -> miniyaml.Tree:
    """Every effect's image with its sequence, which names a file of the image's name and nothing else.

    Without the game's files, the mod's lint still finds each sequence the effects' weapons name. The engine
    refuses a sequence that names no file, but the lint never opens the file.
    """
    return {
        effect.image: miniyaml.Node(None, {SEQUENCE: _sequence_node({"Filename": f"{effect.image}.shp"})})
        for effect in effects
    }


def _animation_fields(art: IniFile, animation: str) -> dict[str, str]:
    """The sequence fields of an animation: its loop's frames if it loops for as long as it lasts, else every
    frame of its file, each for as many ticks as its rate shows it the game's frames."""
    section = art.section(animation)
    if section is None:
        raise ParticleError(f"{animation}: no art section")
    for key in UNREAD_ANIMATION_KEYS:
        if key in section:
            raise ParticleError(f"{animation}: sets {key}, which the conversion doesn't read")
    value = section.get("Image")
    name = value.text.strip() if value is not None else ""
    if not name:
        name = section.name
    ticks = _frame_ticks(section)
    return {"Filename": f"{name.lower()}.shp", **_frames(section), "Tick": str(ticks * TICK_MILLISECONDS)}


def _frames(section: IniSection) -> dict[str, str]:
    """The frames an animation's sequence plays: its loop's, from `LoopStart` up to `LoopEnd`, if it loops
    for as long as it lasts, else every frame."""
    value = section.get("LoopCount")
    count = value.text.strip() if value is not None else ONCE
    if count not in (ENDLESS, ONCE):
        raise ParticleError(
            f"{section.name}: LoopCount {count}: a sequence loops for as long as it shows, or plays once"
        )
    if count == ONCE:
        for key in LOOP_KEYS:
            if key in section:
                raise ParticleError(f"{section.name}: sets {key} but doesn't loop for as long as it lasts")
        return {"Length": "*"}

    start = particles.whole_number(section, "LoopStart", default=0)
    frames = {"Start": str(start)} if start else {}
    if "LoopEnd" not in section:
        return frames | {"Length": "*"}
    end = particles.whole_number(section, "LoopEnd", default=None)
    if end <= start:
        raise ParticleError(f"{section.name}: LoopEnd {end} doesn't come after LoopStart {start}")
    return frames | {"Length": str(end - start)}


def _frame_ticks(section: IniSection) -> int:
    """How many of the game's frames, each a tick, the animation shows each of its frames for."""
    rate = particles.whole_number(section, "Rate", default=FULL_RATE)
    if not 1 <= rate <= FULL_RATE:
        raise ParticleError(
            f"{section.name}: Rate {rate}: expected 1 to {FULL_RATE}, since a frame shows for"
            f" {FULL_RATE} // Rate of the game's frames"
        )
    return FULL_RATE // rate


def _particle_fields(frames: GasFrames) -> dict[str, str]:
    """The sequence fields of the gas particle's frames."""
    return {
        "Filename": f"{frames.image.lower()}.shp",
        "Start": str(frames.start_frame),
        "Length": str(frames.length),
        "Tick": str(frames.frames_per_state * TICK_MILLISECONDS),
    }


def _sequence_node(fields: dict[str, str]) -> miniyaml.Node:
    """A sequence: no value, and each field in the order given."""
    return miniyaml.Node(None, {key: miniyaml.Node(value, {}) for key, value in fields.items()})
