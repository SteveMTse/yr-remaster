"""The gas particles an animation of the game's art rules spawns, as the importers read them (D-128).

A key of the game's rules names the animation, as `[General] InfantryVirus` names the one a virus kill plays;
the import tables write the key, never the animation, whose name is a fact of the game's files. An animation's
art section names the particle it spawns, `SpawnsParticle`, and how many, `NumParticles`. That
particle's section, in the rules, may name the particle it leaves behind where it ends, `NextParticle`. A gas
particle shows the frames of its `Image` from `StartFrame` up to `EndStateAI`, the limit of its states, which
it never shows; each lasts `StateAIAdvance` of the game's frames. One with `DeleteOnStateLimit` ends when its
state reaches the limit, and any other shows its frames again from the first until its time runs out.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from conversions import ini_bool
from ini import IniFile, IniSection

# A link of an animation's chain of particles: the one it spawns, and the one that one leaves behind.
SPAWNED: Final = 1
LEFT_BEHIND: Final = 2
_ANIMATION_KEY: Final = re.compile(r"\[(?P<section>\w+)\] (?P<key>\w+)")


class ParticleError(ValueError):
    """An animation or a particle the importers can't read."""


@dataclass(frozen=True)
class AnimationKey:
    """A key of the game's rules that names an animation of the art rules."""

    section: str
    key: str

    def __str__(self) -> str:
        return f"[{self.section}] {self.key}"


def animation_key(text: str) -> AnimationKey:
    """The rules key an import table writes as `[Section] Key`."""
    match = _ANIMATION_KEY.fullmatch(text)
    if match is None:
        raise ParticleError(f"expected a rules key as [Section] Key, found {text!r}")
    return AnimationKey(match["section"], match["key"])


def animation_name(rules: IniFile, key: AnimationKey) -> str:
    """The name of the animation the rules key names."""
    section = rules.section(key.section)
    entry = section.get(key.key) if section is not None else None
    name = entry.text.strip() if entry is not None else ""
    if not name:
        raise ParticleError(f"{key}: names no animation")
    return name


@dataclass(frozen=True)
class ParticleFrames:
    """The frames a particle of gas or smoke shows, and when it ends, in the game's frames.

    Like a range's end, its end frame is the first frame it doesn't show.
    """

    image: str
    start_frame: int
    end_frame: int
    frames_per_state: int
    ends_on_last_frame: bool

    @property
    def length(self) -> int:
        """How many frames the particle shows: from its first up to its end."""
        return self.end_frame - self.start_frame

    @property
    def max_lifetime(self) -> int:
        """The frames the particle lives at most: until its state reaches its end frame if it ends there,
        else 0, for no limit."""
        if self.ends_on_last_frame:
            return (self.end_frame - self.start_frame) * self.frames_per_state
        return 0


def spawned_count(art: IniFile, animation: str) -> int:
    """How many particles the animation spawns: its `NumParticles`, at least 1."""
    section = _animation(art, animation)
    count = whole_number(section, "NumParticles", default=None)
    if count < 1:
        raise ParticleError(f"{animation}: NumParticles must be at least 1, got {count}")
    return count


def particle_section(art: IniFile, rules: IniFile, animation: str, link: int) -> IniSection:
    """The rules section of the particle at `link` of the animation's chain, `SPAWNED` or `LEFT_BEHIND`."""
    if link not in (SPAWNED, LEFT_BEHIND):
        raise ParticleError(f"{animation}: no particle link {link}, only {SPAWNED} or {LEFT_BEHIND}")
    spawns = _animation(art, animation).get("SpawnsParticle")
    if spawns is None:
        raise ParticleError(f"{animation}: names no SpawnsParticle")
    name = spawns.text.strip()
    section = rules.section(name)
    if section is None:
        raise ParticleError(f"{animation}: no rules section {name}")
    if link == LEFT_BEHIND:
        next_particle = section.get("NextParticle")
        if next_particle is None:
            raise ParticleError(f"{name}: names no NextParticle")
        following = next_particle.text.strip()
        section = rules.section(following)
        if section is None:
            raise ParticleError(f"{name}: no rules section {following}")
    return section


def gas_frames(section: IniSection) -> ParticleFrames:
    """The frames of the gas particle `section` describes."""
    return _particle_frames(section, "Gas")


def smoke_frames(section: IniSection) -> ParticleFrames:
    """The frames of the smoke particle `section` describes."""
    return _particle_frames(section, "Smoke")


def _particle_frames(section: IniSection, behaves_like: str) -> ParticleFrames:
    """The frames of the particle `section` describes, which must behave like `behaves_like`."""
    where = section.name
    behaves = section.get("BehavesLike")
    if behaves is None:
        raise ParticleError(f"{where}: names no BehavesLike")
    text = behaves.text.strip()
    if text.casefold() != behaves_like.casefold():
        raise ParticleError(f"{where}: behaves like {text!r}, not {behaves_like}")
    value = section.get("Image")
    image = value.text.strip() if value is not None else ""
    if not image:
        raise ParticleError(f"{where}: names no Image")
    start = whole_number(section, "StartFrame", default=0)
    end = whole_number(section, "EndStateAI", default=None)
    per_state = whole_number(section, "StateAIAdvance", default=None)
    if per_state < 1:
        raise ParticleError(f"{where}: StateAIAdvance must be at least 1, got {per_state}")
    if end <= start:
        raise ParticleError(
            f"{where}: shows no frame, as EndStateAI {end} doesn't come after StartFrame {start}"
        )
    ends_value = section.get("DeleteOnStateLimit")
    ends = ini_bool(ends_value.text) if ends_value is not None else False
    return ParticleFrames(
        image=image,
        start_frame=start,
        end_frame=end,
        frames_per_state=per_state,
        ends_on_last_frame=ends,
    )


def _animation(art: IniFile, animation: str) -> IniSection:
    """The animation's section in the art rules."""
    section = art.section(animation)
    if section is None:
        raise ParticleError(f"{animation}: no art section")
    return section


def whole_number(section: IniSection, key: str, *, default: int | None) -> int:
    """The key's value as a whole number, or `default` when the section has none."""
    value = section.get(key)
    if value is None:
        if default is None:
            raise ParticleError(f"{section.name}: names no {key}")
        return default
    stripped = value.text.strip()
    if not (stripped.isascii() and stripped.isdigit()):
        raise ParticleError(f"{section.name}: {key}: expected a whole number, got {value.text!r}")
    return int(stripped)
