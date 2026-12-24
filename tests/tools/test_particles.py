"""Tests for the gas particle reader in tools/import/particles.py, on made-up rules."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import particles
from ini import IniSection, parse_ini

GAS_A = "[GasA]\nBehavesLike=Gas\nImage=puffa\n"


def _frames(**values: str) -> str:
    """A particle's frame keys: its first frame 2, its end 9 and four frames a state, or those given."""
    keys = {"StartFrame": "2", "EndStateAI": "9", "StateAIAdvance": "4"} | values
    return "".join(f"{key}={value}\n" for key, value in keys.items())


FRAMES = _frames()


def _gas(text: str) -> IniSection:
    """The section GasA of rules of the text."""
    section = parse_ini(text).section("GasA")
    assert section is not None
    return section


# --- spawned_count ---


@pytest.mark.parametrize("value", ["1", "3", "12"])
def test_spawned_count_returns_the_animations_num_particles(value: str) -> None:
    """spawned_count returns the animation's NumParticles as an int."""
    art = parse_ini(f"[PuffAnim]\nSpawnsParticle=GasA\nNumParticles={value}\n")
    assert particles.spawned_count(art, "PuffAnim") == int(value)


def test_spawned_count_raises_when_the_art_has_no_such_section() -> None:
    """spawned_count raises when the art has no section for the animation."""
    art = parse_ini("[BareAnim]\nSpawnsParticle=GasA\n")
    with pytest.raises(particles.ParticleError, match="no art section"):
        particles.spawned_count(art, "PuffAnim")


@pytest.mark.parametrize("line", ["", "NumParticles=two\n", "NumParticles=-3\n", "NumParticles=0\n"])
def test_spawned_count_raises_without_a_count_of_one_or_more(line: str) -> None:
    """spawned_count raises when NumParticles is missing, isn't a whole number, or is 0."""
    art = parse_ini(f"[PuffAnim]\nSpawnsParticle=GasA\n{line}")
    with pytest.raises(particles.ParticleError, match="NumParticles"):
        particles.spawned_count(art, "PuffAnim")


# --- particle_section ---


def test_particle_section_returns_the_spawned_particle() -> None:
    """particle_section returns the section SpawnsParticle names, for SPAWNED, whatever its letter case."""
    art = parse_ini("[PuffAnim]\nSpawnsParticle=gasa\n")
    rules = parse_ini("[GasA]\nBehavesLike=Gas\n")
    assert particles.particle_section(art, rules, "puffanim", particles.SPAWNED).name == "GasA"


def test_particle_section_follows_next_particle_for_left_behind() -> None:
    """particle_section returns the section NextParticle names, for LEFT_BEHIND."""
    art = parse_ini("[PuffAnim]\nSpawnsParticle=GasA\n")
    rules = parse_ini("[GasA]\nBehavesLike=Gas\nNextParticle=GasB\n[GasB]\nBehavesLike=Gas\n")
    assert particles.particle_section(art, rules, "PuffAnim", particles.LEFT_BEHIND).name == "GasB"


@pytest.mark.parametrize("link", [0, 3])
def test_particle_section_raises_on_a_link_other_than_one_or_two(link: int) -> None:
    """particle_section raises for a link other than SPAWNED or LEFT_BEHIND."""
    art = parse_ini("[PuffAnim]\nSpawnsParticle=GasA\n")
    rules = parse_ini("[GasA]\nBehavesLike=Gas\n")
    with pytest.raises(particles.ParticleError, match="link"):
        particles.particle_section(art, rules, "PuffAnim", link)


@pytest.mark.parametrize(
    ("art_text", "rules_text", "link", "named"),
    [
        ("[BareAnim]\nLayer=ground\n", "[GasA]\nBehavesLike=Gas\n", particles.SPAWNED, "SpawnsParticle"),
        ("[BareAnim]\nSpawnsParticle=GasA\n", "[GasB]\nBehavesLike=Gas\n", particles.SPAWNED, "GasA"),
        (
            "[BareAnim]\nSpawnsParticle=GasA\n",
            "[GasA]\nBehavesLike=Gas\n",
            particles.LEFT_BEHIND,
            "NextParticle",
        ),
        ("[BareAnim]\nSpawnsParticle=GasA\n", "[GasA]\nNextParticle=GasB\n", particles.LEFT_BEHIND, "GasB"),
    ],
)
def test_particle_section_raises_on_a_broken_chain(
    art_text: str, rules_text: str, link: int, named: str
) -> None:
    """particle_section raises when a link of the chain is missing, naming the key or the section."""
    with pytest.raises(particles.ParticleError, match=named):
        particles.particle_section(parse_ini(art_text), parse_ini(rules_text), "BareAnim", link)


# --- gas_frames ---


def test_gas_frames_reads_the_particle() -> None:
    """gas_frames returns the image, the frames and the frames a state lasts of the section it reads."""
    frames = particles.gas_frames(_gas(GAS_A + FRAMES))
    assert frames == particles.ParticleFrames(
        image="puffa", start_frame=2, end_frame=9, frames_per_state=4, ends_on_last_frame=False
    )


def test_gas_frames_starts_on_frame_zero_without_a_start_frame() -> None:
    """gas_frames reads StartFrame as 0 when the section has none."""
    assert particles.gas_frames(_gas(GAS_A + "EndStateAI=9\nStateAIAdvance=4\n")).start_frame == 0


@pytest.mark.parametrize(("value", "ends"), [("yes", True), ("true", True), ("no", False), (None, False)])
def test_gas_frames_reads_delete_on_state_limit_by_its_first_letter(value: str | None, ends: bool) -> None:
    """gas_frames reads DeleteOnStateLimit by its first letter, and as false when the section has none."""
    line = "" if value is None else f"DeleteOnStateLimit={value}\n"
    assert particles.gas_frames(_gas(GAS_A + FRAMES + line)).ends_on_last_frame is ends


@pytest.mark.parametrize("value", ["Smoke", "s"])
def test_gas_frames_raises_when_the_particle_is_no_gas(value: str) -> None:
    """gas_frames raises when BehavesLike isn't Gas."""
    with pytest.raises(particles.ParticleError, match="not Gas"):
        particles.gas_frames(_gas(f"[GasA]\nBehavesLike={value}\nImage=puffa\n{FRAMES}"))


def test_gas_frames_reads_gas_in_any_letter_case() -> None:
    """gas_frames accepts BehavesLike=gas."""
    assert particles.gas_frames(_gas("[GasA]\nBehavesLike=gas\nImage=puffa\n" + FRAMES)).image == "puffa"


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("[GasA]\nImage=puffa\n" + FRAMES, "BehavesLike"),
        ("[GasA]\nBehavesLike=Gas\n" + FRAMES, "Image"),
        ("[GasA]\nBehavesLike=Gas\nImage=\n" + FRAMES, "Image"),
        (GAS_A + "StateAIAdvance=4\n", "EndStateAI"),
        (GAS_A + "EndStateAI=9\n", "StateAIAdvance"),
    ],
)
def test_gas_frames_raises_without_a_key_it_needs(text: str, named: str) -> None:
    """gas_frames raises when the section lacks BehavesLike, Image, EndStateAI or StateAIAdvance."""
    with pytest.raises(particles.ParticleError, match=named):
        particles.gas_frames(_gas(text))


@pytest.mark.parametrize("key", ["StartFrame", "EndStateAI", "StateAIAdvance"])
@pytest.mark.parametrize("value", ["two", "-3"])
def test_gas_frames_raises_on_a_frame_value_that_isnt_whole(key: str, value: str) -> None:
    """gas_frames raises when a frame value isn't a whole number."""
    with pytest.raises(particles.ParticleError, match=key):
        particles.gas_frames(_gas(GAS_A + _frames(**{key: value})))


@pytest.mark.parametrize(
    ("frames", "named"),
    [
        ("StartFrame=2\nEndStateAI=9\nStateAIAdvance=0\n", "StateAIAdvance"),
        ("StartFrame=9\nEndStateAI=2\nStateAIAdvance=4\n", "shows no frame"),
        ("StartFrame=2\nEndStateAI=2\nStateAIAdvance=4\n", "shows no frame"),
        ("StartFrame=2\nEndStateAI=2\nStateAIAdvance=4\nDeleteOnStateLimit=yes\n", "shows no frame"),
    ],
)
def test_gas_frames_raises_on_frames_it_cant_show(frames: str, named: str) -> None:
    """gas_frames raises when a state lasts no frame, or the end frame doesn't come after the first, whether
    the particle loops or ends there."""
    with pytest.raises(particles.ParticleError, match=named):
        particles.gas_frames(_gas(GAS_A + frames))


@pytest.mark.parametrize(("ends", "lifetime"), [("no", 0), ("yes", 4)])
def test_a_particle_may_show_one_frame(ends: str, lifetime: int) -> None:
    """A particle whose end frame comes right after its first shows that one frame, for a state if it ends
    there."""
    keys = f"StartFrame=2\nEndStateAI=3\nStateAIAdvance=4\nDeleteOnStateLimit={ends}\n"
    frames = particles.gas_frames(_gas(GAS_A + keys))
    assert (frames.length, frames.max_lifetime) == (1, lifetime)


# --- ParticleFrames ---


def test_length_counts_the_frames_from_the_first_up_to_the_end() -> None:
    """ParticleFrames.length is the number of frames it shows: from its first up to, not including, its
    end."""
    assert particles.gas_frames(_gas(GAS_A + FRAMES)).length == 7


def test_max_lifetime_lasts_until_the_last_frame_when_the_particle_ends_there() -> None:
    """ParticleFrames.max_lifetime is (end - start) * frames per state when the particle ends on its last
    frame."""
    assert particles.gas_frames(_gas(GAS_A + FRAMES + "DeleteOnStateLimit=yes\n")).max_lifetime == 28


def test_max_lifetime_is_no_limit_when_the_particle_loops() -> None:
    """ParticleFrames.max_lifetime is 0 when the particle loops its frames."""
    assert particles.gas_frames(_gas(GAS_A + FRAMES)).max_lifetime == 0


# --- the rules key that names an animation ---


@pytest.mark.parametrize(
    ("section", "key", "expected"),
    [
        ("General", "InfantryVirus", "[General] InfantryVirus"),
        ("Combat_Damage2", "Drain_Anim3", "[Combat_Damage2] Drain_Anim3"),
    ],
)
def test_animation_key_str(section: str, key: str, expected: str) -> None:
    """A rules key reads as the import tables write it."""
    assert str(particles.AnimationKey(section, key)) == expected


@pytest.mark.parametrize(
    ("text", "section", "key"),
    [
        ("[General] InfantryVirus", "General", "InfantryVirus"),
        ("[Combat_Damage2] Drain_Anim3", "Combat_Damage2", "Drain_Anim3"),
    ],
)
def test_animation_key_valid(text: str, section: str, key: str) -> None:
    """`[Section] Key` gives the section and the key."""
    assert particles.animation_key(text) == particles.AnimationKey(section, key)


@pytest.mark.parametrize(
    "text",
    [
        "InfantryVirus",
        "General InfantryVirus",
        "[General]InfantryVirus",
        "[General]  InfantryVirus",
        " [General] InfantryVirus",
        "[General] InfantryVirus ",
        "[General] Infantry Virus",
        "[] InfantryVirus",
        "[General] ",
        "",
    ],
)
def test_animation_key_invalid(text: str) -> None:
    """Anything but a bracketed section, one space and a key is refused, quoting the text."""
    with pytest.raises(particles.ParticleError) as excinfo:
        particles.animation_key(text)
    assert str(excinfo.value) == f"expected a rules key as [Section] Key, found {text!r}"


@pytest.mark.parametrize(
    ("rules", "section", "key", "expected"),
    [
        ("[General]\nInfantryVirus=VirusAnim\n", "General", "InfantryVirus", "VirusAnim"),
        ("[General]\nInfantryVirus=  VirusAnim  ; a comment\n", "General", "InfantryVirus", "VirusAnim"),
    ],
)
def test_animation_name_valid(rules: str, section: str, key: str, expected: str) -> None:
    """The key's value, trimmed of spaces and its comment, names the animation."""
    assert particles.animation_name(parse_ini(rules), particles.AnimationKey(section, key)) == expected


@pytest.mark.parametrize(
    "rules",
    [
        "[Other]\nInfantryVirus=VirusAnim\n",
        "[General]\nWindDirection=2\n",
        "[General]\nInfantryVirus=\n",
        "[General]\nInfantryVirus= ; none\n",
    ],
)
def test_animation_name_invalid(rules: str) -> None:
    """Without the section, the key or a value, the rules name no animation."""
    with pytest.raises(particles.ParticleError) as excinfo:
        particles.animation_name(parse_ini(rules), particles.AnimationKey("General", "InfantryVirus"))
    assert str(excinfo.value) == "[General] InfantryVirus: names no animation"


@pytest.mark.parametrize("value", ["YES", "Y", "yeah"])
def test_gas_frames_reads_delete_on_state_limit_by_its_first_letter_alone(value: str) -> None:
    """gas_frames reads DeleteOnStateLimit by its first letter, whatever the word behind it is."""
    line = f"DeleteOnStateLimit={value}\n"
    assert particles.gas_frames(_gas(GAS_A + FRAMES + line)).ends_on_last_frame is True


def test_gas_frames_reads_an_empty_delete_on_state_limit() -> None:
    """gas_frames reads an empty DeleteOnStateLimit as no limit, without taking a first letter."""
    assert particles.gas_frames(_gas(GAS_A + FRAMES + "DeleteOnStateLimit=\n")).ends_on_last_frame is False


# --- smoke_frames ---

SMOKE_A = "[SmokeA]\nBehavesLike=Smoke\nImage=puffa\n"


def _smoke(text: str) -> IniSection:
    """The section SmokeA of rules of the text."""
    section = parse_ini(text).section("SmokeA")
    assert section is not None
    return section


def test_smoke_frames_reads_the_particle() -> None:
    """smoke_frames returns the image, the frames and the frames a state lasts of the section it reads."""
    frames = particles.smoke_frames(_smoke(SMOKE_A + FRAMES))
    assert frames == particles.ParticleFrames(
        image="puffa", start_frame=2, end_frame=9, frames_per_state=4, ends_on_last_frame=False
    )


def test_smoke_frames_starts_on_frame_zero_without_a_start_frame() -> None:
    """smoke_frames reads StartFrame as 0 when the section has none."""
    assert particles.smoke_frames(_smoke(SMOKE_A + "EndStateAI=9\nStateAIAdvance=4\n")).start_frame == 0


@pytest.mark.parametrize(("value", "ends"), [("yes", True), ("true", True), ("no", False), (None, False)])
def test_smoke_frames_reads_delete_on_state_limit_by_its_first_letter(value: str | None, ends: bool) -> None:
    """smoke_frames reads DeleteOnStateLimit by its first letter, and as false when the section has none."""
    line = "" if value is None else f"DeleteOnStateLimit={value}\n"
    assert particles.smoke_frames(_smoke(SMOKE_A + FRAMES + line)).ends_on_last_frame is ends


@pytest.mark.parametrize("value", ["Gas", "g"])
def test_smoke_frames_raises_when_the_particle_is_no_smoke(value: str) -> None:
    """smoke_frames raises when BehavesLike isn't Smoke."""
    with pytest.raises(particles.ParticleError, match="not Smoke"):
        particles.smoke_frames(_smoke(f"[SmokeA]\nBehavesLike={value}\nImage=puffa\n{FRAMES}"))


def test_smoke_frames_reads_smoke_in_any_letter_case() -> None:
    """smoke_frames accepts BehavesLike=smoke."""
    text = "[SmokeA]\nBehavesLike=smoke\nImage=puffa\n" + FRAMES
    assert particles.smoke_frames(_smoke(text)).image == "puffa"


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("[SmokeA]\nImage=puffa\n" + FRAMES, "BehavesLike"),
        ("[SmokeA]\nBehavesLike=Smoke\n" + FRAMES, "Image"),
        ("[SmokeA]\nBehavesLike=Smoke\nImage=\n" + FRAMES, "Image"),
        (SMOKE_A + "StateAIAdvance=4\n", "EndStateAI"),
        (SMOKE_A + "EndStateAI=9\n", "StateAIAdvance"),
    ],
)
def test_smoke_frames_raises_without_a_key_it_needs(text: str, named: str) -> None:
    """smoke_frames raises when the section lacks BehavesLike, Image, EndStateAI or StateAIAdvance."""
    with pytest.raises(particles.ParticleError, match=named):
        particles.smoke_frames(_smoke(text))


@pytest.mark.parametrize("key", ["StartFrame", "EndStateAI", "StateAIAdvance"])
@pytest.mark.parametrize("value", ["two", "-3"])
def test_smoke_frames_raises_on_a_frame_value_that_isnt_whole(key: str, value: str) -> None:
    """smoke_frames raises when a frame value isn't a whole number."""
    with pytest.raises(particles.ParticleError, match=key):
        particles.smoke_frames(_smoke(SMOKE_A + _frames(**{key: value})))


@pytest.mark.parametrize(
    ("frames", "named"),
    [
        ("StartFrame=2\nEndStateAI=9\nStateAIAdvance=0\n", "StateAIAdvance"),
        ("StartFrame=9\nEndStateAI=2\nStateAIAdvance=4\n", "shows no frame"),
        ("StartFrame=2\nEndStateAI=2\nStateAIAdvance=4\n", "shows no frame"),
        ("StartFrame=2\nEndStateAI=2\nStateAIAdvance=4\nDeleteOnStateLimit=yes\n", "shows no frame"),
    ],
)
def test_smoke_frames_raises_on_frames_it_cant_show(frames: str, named: str) -> None:
    """smoke_frames raises when a state lasts no frame, or the end frame doesn't come after the first, whether
    the particle loops or ends there."""
    with pytest.raises(particles.ParticleError, match=named):
        particles.smoke_frames(_smoke(SMOKE_A + frames))


@pytest.mark.parametrize(("ends", "lifetime"), [("no", 0), ("yes", 4)])
def test_a_smoke_particle_may_show_one_frame(ends: str, lifetime: int) -> None:
    """A smoke particle whose end frame comes right after its first shows that one frame."""
    keys = f"StartFrame=2\nEndStateAI=3\nStateAIAdvance=4\nDeleteOnStateLimit={ends}\n"
    frames = particles.smoke_frames(_smoke(SMOKE_A + keys))
    assert (frames.length, frames.max_lifetime) == (1, lifetime)
