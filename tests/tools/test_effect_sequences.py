"""Tests for the effect sequences in tools/import/effect_sequences.py, on made-up rules."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import effect_sequences as es
import miniyaml
from ini import parse_ini
from particles import AnimationKey

# The section of the made-up rules whose keys name the made-up animations.
KEYS = "General"


def ini_text(sections: dict[str, dict[str, str | int]]) -> str:
    """The INI text of the given sections, in the order given."""
    lines: list[str] = []
    for name, entries in sections.items():
        lines.append(f"[{name}]")
        lines.extend(f"{key}={value}" for key, value in entries.items())
        lines.append("")
    return "\n".join(lines)


def effect(image: str, animation: str, link: int = es.ANIMATION) -> es.Effect:
    """An effect whose rules key, the animation's name and `Key`, names the animation, so that an effect that
    read the key's own name as the animation's would find none."""
    return es.Effect(image, AnimationKey(KEYS, f"{animation}Key"), link)


def imported(
    art_sections: dict[str, dict[str, str | int]],
    rules_sections: dict[str, dict[str, str | int]],
    effects: tuple[es.Effect, ...],
) -> miniyaml.Tree:
    """The tree import_effects gives the given art, rules and effects, with the rules keys that name the
    effects' animations."""
    names = [e.animation.key for e in effects if e.animation is not None]
    keys: dict[str, str | int] = {name: name.removesuffix("Key") for name in names}
    art = parse_ini(ini_text(art_sections), "<art>")
    rules = parse_ini(ini_text({KEYS: keys} | rules_sections), "<rules>")
    return es.import_effects(art, rules, effects)


def fields(tree: miniyaml.Tree, image: str) -> dict[str, str | None]:
    """The fields of the image's idle node, as key to value."""
    node = tree[image].nodes["idle"]
    return {key: child.value for key, child in node.nodes.items()}


def test_animation_link_shows_its_images_section() -> None:
    """An effect with link=0 shows the art section its animation names."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa"}},
        {},
        (effect("puff", "PuffAnim"),),
    )
    assert fields(tree, "puff") == {"Filename": "puffa.shp", "Length": "*", "Tick": "40"}


def test_an_effect_follows_its_rules_key_to_its_animation() -> None:
    """The rules key's value, not its name, is the animation the effect shows."""
    art = parse_ini(ini_text({"DeathAnim": {"Image": "deatha"}}), "<art>")
    rules = parse_ini(ini_text({"AudioVisual": {"DeathKey": "DeathAnim"}}), "<rules>")
    tree = es.import_effects(art, rules, (es.Effect("death", AnimationKey("AudioVisual", "DeathKey"), 0),))
    assert fields(tree, "death") == {"Filename": "deatha.shp", "Length": "*", "Tick": "40"}


@pytest.mark.parametrize("rules_text", ["", "[AudioVisual]\n", "[AudioVisual]\nDeathKey=\n"])
def test_a_rules_key_that_names_no_animation_is_refused(rules_text: str) -> None:
    """Without the section, the key or a value, the effect has no animation to show."""
    art = parse_ini(ini_text({"DeathAnim": {"Image": "deatha"}}), "<art>")
    with pytest.raises(
        es.EffectSequenceError, match=r"^death: \[AudioVisual\] DeathKey: names no animation$"
    ):
        es.import_effects(
            art,
            parse_ini(rules_text, "<rules>"),
            (es.Effect("death", AnimationKey("AudioVisual", "DeathKey"), 0),),
        )


def test_animation_without_image_uses_its_own_name() -> None:
    """When the animation section has no Image, the section name lowercased is used."""
    tree = imported({"FlashAnim": {"Layer": "ground"}}, {}, (effect("flash", "FlashAnim"),))
    assert fields(tree, "flash") == {"Filename": "flashanim.shp", "Length": "*", "Tick": "40"}


@pytest.mark.parametrize("key", ["Start", "End", "RandomRate", "Reverse"])
def test_refused_animation_keys(key: str) -> None:
    """An animation section that sets a refused key is rejected."""
    with pytest.raises(es.EffectSequenceError, match=rf"\b{key}\b"):
        imported({"PuffAnim": {"Image": "puffa", key: "1"}}, {}, (effect("puff", "PuffAnim"),))


def test_missing_animation_is_refused() -> None:
    """An animation the art lacks is refused."""
    with pytest.raises(es.EffectSequenceError, match="PuffAnim"):
        imported({}, {}, (effect("puff", "PuffAnim"),))


def test_spawned_particle() -> None:
    """An effect with link=1 shows the particle the animation's SpawnsParticle names."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
        {
            "GasA": {
                "BehavesLike": "Gas",
                "Image": "puffa",
                "StartFrame": 2,
                "EndStateAI": 9,
                "StateAIAdvance": 3,
            }
        },
        (effect("puff", "PuffAnim", 1),),
    )
    assert fields(tree, "puff") == {"Filename": "puffa.shp", "Start": "2", "Length": "7", "Tick": "120"}


def test_left_behind_particle() -> None:
    """An effect with link=2 shows the particle the first one's NextParticle names."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
        {
            "GasA": {"BehavesLike": "Gas", "Image": "puffa", "NextParticle": "GasB"},
            "GasB": {
                "BehavesLike": "Gas",
                "Image": "puffb",
                "StartFrame": 0,
                "EndStateAI": 5,
                "StateAIAdvance": 1,
            },
        },
        (effect("pufflate", "PuffAnim", 2),),
    )
    assert fields(tree, "pufflate") == {"Filename": "puffb.shp", "Start": "0", "Length": "5", "Tick": "40"}


def test_particle_without_start_frame_starts_at_zero() -> None:
    """A particle with no StartFrame shows its frames from 0."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
        {"GasA": {"BehavesLike": "Gas", "Image": "puffa", "EndStateAI": 4, "StateAIAdvance": 2}},
        (effect("puff", "PuffAnim", 1),),
    )
    assert fields(tree, "puff") == {"Filename": "puffa.shp", "Start": "0", "Length": "4", "Tick": "80"}


def test_particle_without_delete_on_state_limit_never_expires() -> None:
    """A looping particle shows its frames up to its end frame, as one that ends there does."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
        {"GasA": {"BehavesLike": "Gas", "Image": "puffa", "EndStateAI": 7, "StateAIAdvance": 1}},
        (effect("puff", "PuffAnim", 1),),
    )
    assert fields(tree, "puff")["Length"] == "7"


def test_particle_with_delete_on_state_limit_expires() -> None:
    """A particle that deletes on its state limit shows every frame up to its end frame."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
        {
            "GasA": {
                "BehavesLike": "Gas",
                "Image": "puffa",
                "StartFrame": 2,
                "EndStateAI": 9,
                "StateAIAdvance": 3,
                "DeleteOnStateLimit": "yes",
            }
        },
        (effect("puff", "PuffAnim", 1),),
    )
    assert fields(tree, "puff") == {"Filename": "puffa.shp", "Start": "2", "Length": "7", "Tick": "120"}


def test_missing_spawns_particle_is_refused() -> None:
    """An animation with link=1 and no SpawnsParticle is refused, naming the effect's image."""
    with pytest.raises(es.EffectSequenceError, match="puff"):
        imported({"PuffAnim": {"Image": "puffa"}}, {}, (effect("puff", "PuffAnim", 1),))


def test_particle_that_is_not_gas_is_refused() -> None:
    """A particle section that is not gas is refused, naming the effect's image."""
    with pytest.raises(es.EffectSequenceError, match="puff"):
        imported(
            {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
            {"GasA": {"BehavesLike": "None", "Image": "puffa", "EndStateAI": 4, "StateAIAdvance": 1}},
            (effect("puff", "PuffAnim", 1),),
        )


def test_particle_without_end_state_ai_is_refused() -> None:
    """A gas particle with no EndStateAI is refused, naming the effect's image."""
    with pytest.raises(es.EffectSequenceError, match="puff"):
        imported(
            {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
            {"GasA": {"BehavesLike": "Gas", "Image": "puffa", "StateAIAdvance": 1}},
            (effect("puff", "PuffAnim", 1),),
        )


def test_effects_keep_their_order_in_the_tree() -> None:
    """The tree holds one entry per effect, in the order the effects are given."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa"}, "FlashAnim": {"Image": "flasha"}},
        {},
        (effect("puff", "PuffAnim"), effect("flash", "FlashAnim")),
    )
    assert list(tree) == ["puff", "flash"]


def test_empty_effects_give_an_empty_tree() -> None:
    """No effects gives an empty tree."""
    assert imported({}, {}, ()) == {}


def test_placeholder_tree_gives_idle_naming_a_file_of_the_images_name() -> None:
    """placeholder_tree gives each effect's image one idle sequence, which names a file of the image's name:
    the engine refuses a sequence that names none."""
    tree = es.placeholder_tree((effect("puff", "PuffAnim"), effect("flash", "FlashAnim")))

    def naming(filename: str) -> miniyaml.Node:
        return miniyaml.Node(None, {"idle": miniyaml.Node(None, {"Filename": miniyaml.Node(filename, {})})})

    assert tree == {"puff": naming("puff.shp"), "flash": naming("flash.shp")}


def test_placeholder_tree_of_no_effects_is_empty() -> None:
    """placeholder_tree of no effects is an empty tree."""
    assert es.placeholder_tree(()) == {}


def drain(**keys: str | int) -> dict[str, str | None]:
    """The fields of the drain animation's idle node, for the given art keys."""
    return fields(imported({"DrainAnim": dict(keys)}, {}, (effect("drain", "DrainAnim"),)), "drain")


def refused(**keys: str | int) -> str:
    """The message the import refuses the given art keys with."""
    with pytest.raises(es.EffectSequenceError) as excinfo:
        imported({"DrainAnim": dict(keys)}, {}, (effect("drain", "DrainAnim"),))
    return str(excinfo.value)


def test_loop_count_negative_with_loop_start_and_end_loops() -> None:
    """A LoopCount of -1 with a loop range plays the frames from LoopStart up to, not including, LoopEnd."""
    assert drain(LoopCount=-1, LoopStart=3, LoopEnd=9) == {
        "Filename": "drainanim.shp",
        "Start": "3",
        "Length": "6",
        "Tick": "40",
    }


@pytest.mark.parametrize("start", [{"LoopStart": 0}, {}])
def test_loop_count_negative_without_loop_start_defaults_to_zero(start: dict[str, int]) -> None:
    """A LoopCount of -1 whose loop starts at the first frame names no Start."""
    assert drain(LoopCount=-1, LoopEnd=5, **start) == {
        "Filename": "drainanim.shp",
        "Length": "5",
        "Tick": "40",
    }


def test_loop_count_negative_without_loop_end_runs_to_the_end() -> None:
    """A LoopCount of -1 with only a LoopStart plays the frames from LoopStart to the file's end."""
    assert drain(LoopCount=-1, LoopStart=4) == {
        "Filename": "drainanim.shp",
        "Start": "4",
        "Length": "*",
        "Tick": "40",
    }


# An empty section isn't stored, so the animation without a LoopCount sets a key the conversion doesn't read.
@pytest.mark.parametrize("count", [{"LoopCount": 1}, {"Layer": "ground"}])
def test_loop_count_one_plays_every_frame_once(count: dict[str, str | int]) -> None:
    """A LoopCount of 1, as no LoopCount, plays every frame once, from the file's start to its end."""
    assert drain(**count) == {"Filename": "drainanim.shp", "Length": "*", "Tick": "40"}


def test_an_animation_that_counts_its_loops_gives_its_frames_as_often() -> None:
    """Up to its LoopEnd, which it doesn't show."""
    assert drain(LoopCount=2, LoopEnd=3) == {
        "Filename": "drainanim.shp",
        "Frames": "0, 1, 2, 0, 1, 2",
        "Length": "6",
        "Tick": "40",
    }


@pytest.mark.parametrize(
    ("keys", "message"),
    [
        ({"LoopCount": "-2", "LoopEnd": 3}, "LoopCount: expected a whole number, got '-2'"),
        ({"LoopCount": "often", "LoopEnd": 3}, "LoopCount: expected a whole number, got 'often'"),
        ({"LoopCount": 0, "LoopEnd": 3}, "LoopCount 0 and LoopEnd 3: expected at least 1 of each"),
        ({"LoopCount": 2, "LoopEnd": 0}, "LoopCount 2 and LoopEnd 0: expected at least 1 of each"),
        ({"LoopCount": 2}, "names no LoopEnd"),
        (
            {"LoopCount": 2, "LoopStart": 1, "LoopEnd": 3},
            "sets LoopStart and counts its loops, which aren't read together",
        ),
    ],
)
def test_loops_that_cant_be_counted_are_refused(keys: dict[str, str | int], message: str) -> None:
    assert refused(**keys) == f"drain: DrainAnim: {message}"


def test_an_effect_without_a_rules_key_shows_the_animation_of_its_name() -> None:
    tree = imported({"ARROW": {"Rate": 300}}, {}, (es.Effect("arrow", None, es.ANIMATION),))
    assert fields(tree, "arrow") == {"Filename": "arrow.shp", "Length": "*", "Tick": "120"}


@pytest.mark.parametrize("count", [{}, {"LoopCount": 1}])
@pytest.mark.parametrize("key", ["LoopStart", "LoopEnd"])
def test_a_loop_key_of_an_animation_that_plays_once_is_refused(key: str, count: dict[str, int]) -> None:
    """LoopStart or LoopEnd on an animation that doesn't loop for as long as it lasts is refused by name."""
    message = refused(**{key: 2}, **count)
    assert message.startswith("drain: DrainAnim: ")
    assert key in message


@pytest.mark.parametrize(("loop_start", "loop_end"), [(5, 5), (6, 2)])
def test_loop_count_negative_with_loop_start_and_end_refuses(loop_start: int, loop_end: int) -> None:
    """A LoopCount of -1 whose LoopStart is not below its LoopEnd is refused, naming LoopEnd."""
    message = refused(LoopCount=-1, LoopStart=loop_start, LoopEnd=loop_end)
    assert message.startswith("drain: DrainAnim: ")
    assert "LoopEnd" in message


@pytest.mark.parametrize(("value", "key"), [("x", "LoopStart"), ("-3", "LoopEnd")])
def test_loop_start_and_end_not_numbers_refused(value: str, key: str) -> None:
    """A non-numeric LoopStart or LoopEnd is refused, naming that key."""
    message = refused(LoopCount=-1, **{key: value})
    assert message.startswith("drain: DrainAnim: ")
    assert key in message


@pytest.mark.parametrize(
    ("rate", "expected"),
    [(900, "40"), (899, "40"), (450, "80"), (360, "80"), (350, "80"), (300, "120"), (1, "36000")],
)
def test_rate_determines_tick_period(rate: int, expected: str) -> None:
    """A Rate makes each frame show for 900 // Rate game frames, at 40 ms each."""
    assert drain(Rate=rate) == {"Filename": "drainanim.shp", "Length": "*", "Tick": expected}


def test_rate_with_loop_sets_tick_and_length() -> None:
    """A rate with a loop range sets both the length and the tick period."""
    assert drain(Rate=450, LoopCount=-1, LoopEnd=4) == {
        "Filename": "drainanim.shp",
        "Length": "4",
        "Tick": "80",
    }


@pytest.mark.parametrize("rate", ["0", "901", "-1", "fast"])
def test_rate_other_than_a_positive_number_is_refused(rate: str) -> None:
    """A Rate of 0, a negative number, a number over 900 or a non-number is refused, naming Rate."""
    message = refused(Rate=rate)
    assert message.startswith("drain: DrainAnim: ")
    assert "Rate" in message


@pytest.mark.parametrize(("percent", "alpha"), [("25", "0.75"), ("50", "0.5"), ("75", "0.25")])
def test_translucency_draws_every_frame_as_see_through(percent: str, alpha: str) -> None:
    """Translucency draws the animation so many percent see-through for as long as it lasts."""
    assert drain(Translucency=percent) == {
        "Filename": "drainanim.shp",
        "Length": "*",
        "Tick": "40",
        "Alpha": alpha,
    }


def test_no_translucency_draws_the_animation_whole() -> None:
    """A Translucency of 0 is the default, which names no alpha."""
    assert drain(Translucency=0) == {"Filename": "drainanim.shp", "Length": "*", "Tick": "40"}


@pytest.mark.parametrize("value", ["yes", "True", "1"])
def test_translucent_fades_the_animation_out_in_steps(value: str) -> None:
    """Translucent fades the animation out in quarters of its frames, which our sequences do."""
    assert drain(Translucent=value) == {
        "Filename": "drainanim.shp",
        "Length": "*",
        "Tick": "40",
        "SteppedAlphaFade": "true",
    }


@pytest.mark.parametrize(
    "loop",
    [
        pytest.param({"LoopCount": 2, "LoopEnd": 3}, id="counted"),
        pytest.param({"LoopCount": -1, "LoopEnd": 3}, id="endless"),
        pytest.param({"LoopCount": -1, "LoopStart": 2}, id="endless-from-a-later-frame"),
        pytest.param({"LoopCount": -1}, id="endless-of-every-frame"),
        pytest.param({"LoopCount": -1, "LoopStart": 0}, id="endless-from-the-first-frame"),
    ],
)
def test_translucent_on_an_animation_that_doesn_t_play_its_frames_once_is_refused(
    loop: dict[str, int],
) -> None:
    """The original's steps go with the file's frames; no source says how it fades a loop, even one that
    plays the same frames as the animation that doesn't loop."""
    assert refused(Translucent="yes", **loop) == (
        "drain: DrainAnim: sets Translucent but doesn't play each of its frames once"
    )


def test_an_animation_that_loops_may_be_drawn_see_through() -> None:
    """Translucency draws every frame alike, however often it is played."""
    assert drain(Translucency=50, LoopCount=2, LoopEnd=3)["Alpha"] == "0.5"


@pytest.mark.parametrize("value", ["no", "false", "0"])
def test_translucent_no_draws_the_animation_whole(value: str) -> None:
    """No is the default, which fades nothing."""
    assert drain(Translucent=value) == {"Filename": "drainanim.shp", "Length": "*", "Tick": "40"}


@pytest.mark.parametrize("fades", ["yes", "no"])
def test_translucent_and_translucency_together_are_refused(fades: str) -> None:
    """No source says which of the two counts."""
    assert refused(Translucent=fades, Translucency=50) == (
        "drain: DrainAnim: sets Translucent and Translucency, which aren't read together"
    )


@pytest.mark.parametrize("percent", ["10", "100", "-25", "half"])
def test_a_translucency_the_game_doesnt_know_is_refused(percent: str) -> None:
    """The game draws an animation 0, 25, 50 or 75 percent see-through, and no other."""
    assert (
        refused(Translucency=percent) == f"drain: DrainAnim: Translucency {percent}: expected 0, 25, 50 or 75"
    )


def test_a_spawned_particle_shows_its_own_image() -> None:
    """An effect with link=1 names the file of the particle's Image, not the animation's."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
        {
            "GasA": {
                "BehavesLike": "Gas",
                "Image": "puffb",
                "StartFrame": 2,
                "EndStateAI": 9,
                "StateAIAdvance": 3,
            }
        },
        (effect("puff", "PuffAnim", 1),),
    )
    assert fields(tree, "puff") == {"Filename": "puffb.shp", "Start": "2", "Length": "7", "Tick": "120"}


def test_the_sequence_node_holds_its_fields_in_order_and_no_value() -> None:
    """The idle node has no value of its own, and lists each field in the order it is given."""
    tree = imported({"PuffAnim": {"Image": "puffa"}}, {}, (effect("puff", "PuffAnim"),))
    node = tree["puff"].nodes["idle"]
    assert list(node.nodes) == ["Filename", "Length", "Tick"]
    assert node.value is None


def test_an_animation_that_spawns_a_particle_shows_itself_at_link_zero() -> None:
    """An effect with link=0 shows the animation's own frames, though its section spawns a particle."""
    tree = imported(
        {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
        {
            "GasA": {
                "BehavesLike": "Gas",
                "Image": "puffa",
                "StartFrame": 2,
                "EndStateAI": 9,
                "StateAIAdvance": 3,
            }
        },
        (effect("puff", "PuffAnim"),),
    )
    assert fields(tree, "puff") == {"Filename": "puffa.shp", "Length": "*", "Tick": "40"}


def test_loop_count_negative_with_neither_loop_key_runs_to_the_end() -> None:
    """A LoopCount of -1 with no loop range plays every frame, from the file's start to its end."""
    assert drain(LoopCount=-1) == {"Filename": "drainanim.shp", "Length": "*", "Tick": "40"}


def test_a_left_behind_particle_that_is_not_gas_is_refused() -> None:
    """A left-behind particle that is not gas is refused, naming the effect's image."""
    with pytest.raises(es.EffectSequenceError, match="pufflate"):
        imported(
            {"PuffAnim": {"Image": "puffa", "SpawnsParticle": "GasA"}},
            {
                "GasA": {"BehavesLike": "Gas", "Image": "puffa", "NextParticle": "GasB"},
                "GasB": {"BehavesLike": "None", "Image": "puffb", "EndStateAI": 4, "StateAIAdvance": 1},
            },
            (effect("pufflate", "PuffAnim", 2),),
        )
