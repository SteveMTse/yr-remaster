"""Convert the game's effect animations, and the gas particles they spawn, into sprite sequences (D-126).

An effect row of tools/import/art_sequences.toml gives one of our images the animation a key of the game's
rules names, or a particle of that animation's chain (particles.py). A row without a key is for an animation
that a mission's trigger names itself, and so the image has its name. Each image gets one sequence, `idle`,
which an explosion plays once and an overlay or a puff of gas loops. An animation that loops for as long as it
lasts gives its loop's frames, without the frames it shows once before the loop starts; one that loops so many
times gives its frames as often. sequences_from_art.py reads the INI files and writes the YAML.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import miniyaml
import particles
from conversions import ini_bool
from ini import IniFile, IniSection
from particles import AnimationKey, ParticleError, ParticleFrames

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
# The alpha of an animation that Translucency draws so many percent see-through, for each value the
# game knows.
TRANSLUCENCY_ALPHAS: Final = {"0": None, "25": "0.75", "50": "0.5", "75": "0.25"}


class EffectSequenceError(ValueError):
    """An effect this module can't convert."""


@dataclass(frozen=True)
class Effect:
    """One of our images, and the animation, or the link of its chain of particles, that it shows; without a
    key, the animation of the image's own name."""

    image: str
    animation: AnimationKey | None
    link: int


def import_effects(art: IniFile, rules: IniFile, effects: tuple[Effect, ...]) -> miniyaml.Tree:
    """Each effect's image with its one sequence."""
    tree: miniyaml.Tree = {}
    for effect in effects:
        try:
            key = effect.animation
            animation = effect.image if key is None else particles.animation_name(rules, key)
            if effect.link == ANIMATION:
                fields = _animation_fields(art, animation)
            else:
                section = particles.particle_section(art, rules, animation, effect.link)
                fields = particle_fields(particles.gas_frames(section))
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
    frames = _frames(section)
    return {
        "Filename": f"{name.lower()}.shp",
        **frames,
        "Tick": str(frame_milliseconds(section)),
        **_see_through(section),
    }


def _see_through(section: IniSection) -> dict[str, str]:
    """How see-through the animation is drawn. `Translucent` fades it out in steps of a quarter over its
    frames, which our sequences do for a stepped alpha fade; `Translucency` draws it so many percent
    see-through for as long as it lasts (ModEnc's Translucent and Translucency)."""
    fades = section.get("Translucent")
    percent = section.get("Translucency")
    if fades is not None and percent is not None:
        raise ParticleError(f"{section.name}: sets Translucent and Translucency, which aren't read together")
    if fades is not None and ini_bool(fades.text):
        # The original's steps go with the frames of the file, which an animation that doesn't loop plays once
        # in order; no source says how it fades a loop, even one of every frame.
        if _loop_count(section) != ONCE:
            raise ParticleError(f"{section.name}: sets Translucent but doesn't play each of its frames once")
        return {"SteppedAlphaFade": "true"}
    if percent is None:
        return {}
    text = percent.text.strip()
    if text not in TRANSLUCENCY_ALPHAS:
        raise ParticleError(f"{section.name}: Translucency {text}: expected 0, 25, 50 or 75")
    alpha = TRANSLUCENCY_ALPHAS[text]
    return {"Alpha": alpha} if alpha is not None else {}


def _frames(section: IniSection) -> dict[str, str]:
    """The frames an animation's sequence plays: its loop's, from `LoopStart` up to `LoopEnd`, if it loops
    for as long as it lasts; those up to `LoopEnd` so many times if it counts its loops; else every frame."""
    count = _loop_count(section)
    if count not in (ENDLESS, ONCE):
        return _counted_frames(section)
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


def _loop_count(section: IniSection) -> str:
    """How often the animation loops, as its section writes it: `ENDLESS`, `ONCE`, the default, or a count."""
    value = section.get("LoopCount")
    return value.text.strip() if value is not None else ONCE


def _counted_frames(section: IniSection) -> dict[str, str]:
    """The frames of an animation that loops so many times and then ends, one loop after the other."""
    if "LoopStart" in section:
        raise ParticleError(
            f"{section.name}: sets LoopStart and counts its loops, which aren't read together"
        )
    count = particles.whole_number(section, "LoopCount", default=None)
    end = particles.whole_number(section, "LoopEnd", default=None)
    if not count or not end:
        raise ParticleError(
            f"{section.name}: LoopCount {count} and LoopEnd {end}: expected at least 1 of each"
        )
    frames = [str(frame) for _ in range(count) for frame in range(end)]
    return {"Frames": ", ".join(frames), "Length": str(len(frames))}


def frame_milliseconds(section: IniSection) -> int:
    """How long the animation shows each of its frames: some of the game's frames, each a tick."""
    rate = particles.whole_number(section, "Rate", default=FULL_RATE)
    if not 1 <= rate <= FULL_RATE:
        raise ParticleError(
            f"{section.name}: Rate {rate}: expected 1 to {FULL_RATE}, since a frame shows for"
            f" {FULL_RATE} // Rate of the game's frames"
        )
    return FULL_RATE // rate * TICK_MILLISECONDS


def particle_fields(frames: ParticleFrames) -> dict[str, str]:
    """The sequence fields of a particle's frames."""
    return {
        "Filename": f"{frames.image.lower()}.shp",
        "Start": str(frames.start_frame),
        "Length": str(frames.length),
        "Tick": str(frames.frames_per_state * TICK_MILLISECONDS),
    }


def _sequence_node(fields: dict[str, str]) -> miniyaml.Node:
    """A sequence: no value, and each field in the order given."""
    return miniyaml.Node(None, {key: miniyaml.Node(value, {}) for key, value in fields.items()})
