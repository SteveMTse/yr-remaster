"""Tests for tools/import/building_sequences.py, with art rules of our own making."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
import building_sequences as b
import ini
import miniyaml

ERROR = r"^tbldg dish: "

BUILDUP_ART = "[TBLDG]\nBuildup=TBLDGMK\n"
NO_BUILDING_SECTION = "[TBLDGMK]\nRate=500\n"
ANIMATION_ONLY = "[TBLDG_A]\nLoopStart=3\nLoopEnd=9\n"
NO_LISTED_KEY = "[TBLDG]\nRate=500\n"
NO_ANIMATION_SECTION = "[TBLDG]\nActiveAnim=TBLDG_B\n"


def frames(text: str, key: str = b.BUILDUP_KEY, count: int = 20, *, whole: bool = False) -> dict[str, int]:
    """The frame fields of the listed building's one sequence over `text`'s art rules."""
    sequence = b.BuildingSequence(name="dish", key=key, file="tbldg_a.shp", whole=whole)
    building = b.Building(image="tbldg", art="TBLDG", sequences=(sequence,))
    return b.sequence_frames(ini.parse_ini(text, "artmd.ini"), building, sequence, count)


def anim(
    loop_start: str | None = "3",
    loop_end: str | None = "9",
    shadow: str | None = None,
    start: str | None = None,
) -> str:
    """Art rules whose `[TBLDG_A]` loops over the given bounds, with a `Shadow` and a `Start` key when set."""
    lines = ["[TBLDG]", "ActiveAnim=TBLDG_A", "", "[TBLDG_A]"]
    if start is not None:
        lines.append(f"Start={start}")
    if loop_start is not None:
        lines.append(f"LoopStart={loop_start}")
    if loop_end is not None:
        lines.append(f"LoopEnd={loop_end}")
    if shadow is not None:
        lines.append(f"Shadow={shadow}")
    return "\n".join(lines) + "\n"


def test_buildup_halves_its_frames_and_shadows() -> None:
    assert frames(BUILDUP_ART, count=40) == {"Length": 20, "ShadowStart": 20}


def test_body_shadows_follow_half_the_frames() -> None:
    assert frames(NO_LISTED_KEY, key="Body", count=8) == {"Start": 0, "ShadowStart": 4}


def test_damaged_body_is_the_second_frame() -> None:
    assert frames(NO_LISTED_KEY, key="DamagedBody", count=8) == {"Start": 1, "ShadowStart": 5}


def test_body_with_an_odd_frame_count_is_refused() -> None:
    with pytest.raises(
        b.BuildingSequenceError, match=ERROR + "7 frames can't be half frames and half shadows"
    ):
        frames(NO_LISTED_KEY, key="Body", count=7)


def test_damaged_body_needs_a_second_frame() -> None:
    with pytest.raises(
        b.BuildingSequenceError, match=ERROR + "tbldg_a.shp has no frame 1 before its shadows"
    ):
        frames(NO_LISTED_KEY, key="DamagedBody", count=2)


@pytest.mark.parametrize("shadow", [None, "no"], ids=["no-shadow-key", "shadow-no"])
def test_animation_without_shadows(shadow: str | None) -> None:
    text = anim(loop_start="2", loop_end="7", shadow=shadow)
    assert frames(text, key="ActiveAnim", count=10) == {"Start": 2, "Length": 5, "Tick": 40}


@pytest.mark.parametrize("shadow", ["yes", "true"], ids=["shadow-yes", "shadow-true"])
def test_animation_with_shadows(shadow: str) -> None:
    text = anim(loop_start="3", loop_end="9", shadow=shadow)
    assert frames(text, key="ActiveAnim", count=20) == {
        "Start": 3,
        "Length": 6,
        "ShadowStart": 13,
        "Tick": 40,
    }


@pytest.mark.parametrize(
    ("start", "end", "shadow", "count", "expected"),
    [
        pytest.param("2", "10", None, 10, {"Start": 2, "Length": 8, "Tick": 40}, id="last-frame"),
        pytest.param(
            "3", "10", "yes", 20, {"Start": 3, "Length": 7, "ShadowStart": 13, "Tick": 40}, id="first-half"
        ),
        pytest.param("0", "9", None, 9, {"Start": 0, "Length": 9, "Tick": 40}, id="odd-count"),
    ],
)
def test_a_loop_that_just_fits(
    start: str, end: str, shadow: str | None, count: int, expected: dict[str, int]
) -> None:
    text = anim(loop_start=start, loop_end=end, shadow=shadow)
    assert frames(text, key="ActiveAnim", count=count) == expected


@pytest.mark.parametrize(
    ("text", "key", "count"),
    [
        pytest.param(NO_BUILDING_SECTION, b.BUILDUP_KEY, 40, id="no-art-section"),
        pytest.param(ANIMATION_ONLY, "ActiveAnim", 20, id="animation-no-art-section"),
        pytest.param(NO_LISTED_KEY, b.BUILDUP_KEY, 40, id="section-lacks-buildup-key"),
        pytest.param(BUILDUP_ART, "ActiveAnim", 20, id="section-lacks-animation-key"),
        pytest.param(NO_ANIMATION_SECTION, "ActiveAnim", 20, id="key-names-no-section"),
        pytest.param(BUILDUP_ART, b.BUILDUP_KEY, 41, id="odd-buildup-count"),
    ],
)
def test_bad_art_rules_are_refused(text: str, key: str, count: int) -> None:
    with pytest.raises(b.BuildingSequenceError, match=ERROR):
        frames(text, key=key, count=count)


@pytest.mark.parametrize(
    ("text", "count"),
    [
        pytest.param(anim(loop_start=None), 20, id="no-loop-start"),
        pytest.param(anim(loop_end=None), 20, id="no-loop-end"),
        pytest.param(anim(loop_start="1_0"), 20, id="loop-start-underscore"),
        pytest.param(anim(loop_start=""), 20, id="loop-start-empty"),
        pytest.param(anim(loop_start="1.5"), 20, id="loop-start-decimal"),
        pytest.param(anim(loop_end="x"), 20, id="loop-end-text"),
        pytest.param(anim(loop_start="-1"), 20, id="loop-start-negative"),
        pytest.param(anim(loop_start="3", loop_end="3"), 20, id="empty-loop"),
        pytest.param(anim(loop_start="9", loop_end="3"), 20, id="loop-backwards"),
        pytest.param(anim(loop_start="2", loop_end="11"), 10, id="past-the-end"),
        pytest.param(anim(loop_start="3", loop_end="11", shadow="yes"), 20, id="past-the-first-half"),
        pytest.param(anim(loop_start="3", loop_end="9", shadow="yes"), 21, id="odd-count-with-shadows"),
    ],
)
def test_bad_loops_are_refused(text: str, count: int) -> None:
    with pytest.raises(b.BuildingSequenceError, match=ERROR):
        frames(text, key="ActiveAnim", count=count)


@pytest.mark.parametrize(
    ("start", "end"), [(" +2 ", "7 "), ("+2", " 7 ")], ids=["spaced-both", "signed-start"]
)
def test_spaced_and_signed_bounds_read_as_integers(start: str, end: str) -> None:
    text = anim(loop_start=start, loop_end=end)
    assert frames(text, key="ActiveAnim", count=10) == {"Start": 2, "Length": 5, "Tick": 40}


@pytest.mark.parametrize(
    ("start", "shadow", "expected"),
    [
        pytest.param(None, None, {"Start": 0, "Length": 8, "Tick": 40}, id="no-start-key"),
        pytest.param("2", None, {"Start": 2, "Length": 6, "Tick": 40}, id="start-key"),
        pytest.param("2", "yes", {"Start": 2, "Length": 6, "ShadowStart": 12, "Tick": 40}, id="with-shadows"),
    ],
)
def test_a_whole_animation_plays_the_frames_before_its_loop_too(
    start: str | None, shadow: str | None, expected: dict[str, int]
) -> None:
    text = anim(loop_start="7", loop_end="8", shadow=shadow, start=start)
    assert frames(text, key="ActiveAnim", count=20, whole=True) == expected


@pytest.mark.parametrize(
    ("rate", "tick"),
    [("900", 40), ("300", 120), ("400", 80), ("1", 36000)],
    ids=["full", "third", "cut", "slowest"],
)
def test_an_animations_rate_says_how_long_a_frame_shows(rate: str, tick: int) -> None:
    text = f"{anim()}Rate={rate}\n"
    assert frames(text, key="ActiveAnim")["Tick"] == tick


def test_a_random_rate_is_refused_since_the_engine_has_none() -> None:
    with pytest.raises(b.BuildingSequenceError, match=ERROR + r"\[TBLDG_A\] RandomRate"):
        frames(f"{anim()}Rate=300\nRandomRate=200,400\n", key="ActiveAnim")


@pytest.mark.parametrize("rate", ["0", "901", "fast"])
def test_a_rate_that_shows_no_frame_is_refused(rate: str) -> None:
    with pytest.raises(b.BuildingSequenceError, match=ERROR + r"TBLDG_A: Rate"):
        frames(f"{anim()}Rate={rate}\n", key="ActiveAnim")


def test_a_whole_animation_needs_no_loop_start() -> None:
    text = anim(loop_start=None, loop_end="8")
    assert frames(text, key="ActiveAnim", count=20, whole=True) == {"Start": 0, "Length": 8, "Tick": 40}


def test_an_animation_that_isnt_whole_plays_its_loop_wherever_it_starts() -> None:
    text = anim(loop_start="7", loop_end="8", start="2")
    assert frames(text, key="ActiveAnim", count=20) == {"Start": 7, "Length": 1, "Tick": 40}


@pytest.mark.parametrize(
    ("text", "count", "message"),
    [
        pytest.param(
            anim(start="-1"), 20, r"\[TBLDG_A\] Start -1 is before the first frame", id="negative-start"
        ),
        pytest.param(
            anim(start="9"), 20, r"\[TBLDG_A\] plays from 9 to 9: no frames", id="starts-at-its-end"
        ),
        pytest.param(
            anim(start="2", shadow="yes"),
            16,
            r"\[TBLDG_A\] plays from 2 to 9, but tbldg_a\.shp has 8 frames before their shadows",
            id="past-the-first-half",
        ),
        pytest.param(anim(start="x"), 20, r"\[TBLDG_A\] Start: ", id="start-text"),
        pytest.param(anim(loop_end=None), 20, r"\[TBLDG_A\] has no LoopEnd", id="no-loop-end"),
    ],
)
def test_a_whole_animation_that_cant_be_played_is_refused(text: str, count: int, message: str) -> None:
    with pytest.raises(b.BuildingSequenceError, match=ERROR + message):
        frames(text, key="ActiveAnim", count=count, whole=True)


# Whole buildings

TWO_BUILDINGS = (
    b.Building(
        "tb",
        "TB",
        (
            b.BuildingSequence("make", b.BUILDUP_KEY, "tbmk.shp"),
            b.BuildingSequence("dish", "ActiveAnim", "tb_a.shp"),
        ),
    ),
    b.Building("ta", "TA", (b.BuildingSequence("make", b.BUILDUP_KEY, "tamk.shp"),)),
)

TWO_BUILDINGS_ART = """\
[TB]
Buildup=TBMK
ActiveAnim=TB_A
Foundation=2x3

[TB_A]
LoopStart=4
LoopEnd=8

[TA]
Buildup=TAMK
Foundation=1x1
"""


def leaf(number: int) -> miniyaml.Node:
    """A field holding a number."""
    return miniyaml.Node(str(number), {})


def offset(text: str) -> miniyaml.Node:
    """A building's `Defaults` holding its offset."""
    return miniyaml.Node(None, {"Offset": miniyaml.Node(text, {})})


def test_files_lists_each_file_once_in_list_order() -> None:
    """The extract step takes each file out once, however many sequences play it."""
    shared = b.Building("tc", "TC", (b.BuildingSequence("glow", "ActiveAnim", "tb_a.shp"),))
    assert b.files((*TWO_BUILDINGS, shared)) == ("tbmk.shp", "tb_a.shp", "tamk.shp")


def test_import_writes_each_buildings_sequences_in_list_order() -> None:
    art = ini.parse_ini(TWO_BUILDINGS_ART, "artmd.ini")
    counts = {"tbmk.shp": 30, "tb_a.shp": 16, "tamk.shp": 12}
    assert b.import_buildings(art, TWO_BUILDINGS, counts) == {
        "tb": miniyaml.Node(
            None,
            {
                "Defaults": offset("15, -37, 37"),
                "make": miniyaml.Node(None, {"Length": leaf(15), "ShadowStart": leaf(15)}),
                "dish": miniyaml.Node(None, {"Start": leaf(4), "Length": leaf(4), "Tick": leaf(40)}),
            },
        ),
        "ta": miniyaml.Node(
            None,
            {
                "Defaults": offset("0, -15, 15"),
                "make": miniyaml.Node(None, {"Length": leaf(6), "ShadowStart": leaf(6)}),
            },
        ),
    }


def test_a_part_with_a_depth_of_its_own_has_the_buildings_offset_at_that_depth() -> None:
    plate = b.BuildingSequence("idle", "Body", "tbbb.shp", depth=3)
    building = b.Building("tb", "TB", (b.BuildingSequence("make", b.BUILDUP_KEY, "tbmk.shp"), plate))
    art = ini.parse_ini(TWO_BUILDINGS_ART, "artmd.ini")
    assert b.import_buildings(art, (building,), {"tbmk.shp": 30, "tbbb.shp": 6}) == {
        "tb": miniyaml.Node(
            None,
            {
                "Defaults": offset("15, -37, 37"),
                "make": miniyaml.Node(None, {"Length": leaf(15), "ShadowStart": leaf(15)}),
                "idle": miniyaml.Node(
                    None,
                    {"Start": leaf(0), "ShadowStart": leaf(3), "Offset": miniyaml.Node("15, -37, 3", {})},
                ),
            },
        )
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("[TA]\nFoundation=1x1\n", r"^tb: no art section TB$", id="no-art-section"),
        pytest.param("[TB]\nBuildup=TBMK\n", r"^tb: \[TB\] has no Foundation$", id="no-foundation"),
        pytest.param(
            "[TB]\nFoundation=Custom\n",
            r"^tb: \[TB\] Foundation: a custom foundation can't be imported$",
            id="custom",
        ),
        pytest.param(
            "[TB]\nFoundation=3by2\n",
            r"^tb: \[TB\] Foundation: expected a foundation such as 3x2, got '3by2'$",
            id="unreadable",
        ),
    ],
)
def test_a_building_whose_foundation_cant_be_read_is_refused(text: str, message: str) -> None:
    with pytest.raises(b.BuildingSequenceError, match=message):
        b.building_offset(ini.parse_ini(text, "artmd.ini"), TWO_BUILDINGS[0])


def test_a_building_without_a_foundation_is_refused() -> None:
    """Without a foundation there is no offset to place the image by."""
    art = ini.parse_ini(TWO_BUILDINGS_ART.replace("Foundation=1x1\n", ""), "artmd.ini")
    counts = {"tbmk.shp": 30, "tb_a.shp": 16, "tamk.shp": 12}
    with pytest.raises(b.BuildingSequenceError, match=r"^ta: \[TA\] has no Foundation$"):
        b.import_buildings(art, TWO_BUILDINGS, counts)


def test_a_file_without_a_frame_count_is_refused() -> None:
    art = ini.parse_ini(TWO_BUILDINGS_ART, "artmd.ini")
    with pytest.raises(b.BuildingSequenceError, match=r"^tb dish: "):
        b.import_buildings(art, TWO_BUILDINGS, {"tbmk.shp": 30, "tamk.shp": 12})


def test_no_buildings_import_nothing() -> None:
    assert b.import_buildings(ini.parse_ini("", "artmd.ini"), (), {}) == {}


def test_placeholders_name_each_sequence_without_fields() -> None:
    """Without the game's files, the lint still finds every sequence the buildings' traits name."""
    empty = miniyaml.Node(None, {})
    assert b.placeholder_tree(TWO_BUILDINGS) == {
        "tb": miniyaml.Node(None, {"make": empty, "dish": empty}),
        "ta": miniyaml.Node(None, {"make": empty}),
    }
