"""Tests for tools/import/footprints.py."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
import footprints

WHERE = "[TEST]"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("3x2", (3, 2)),
        ("1X1", (1, 1)),
        (" 4x3\t", (4, 3)),
        ("16x16", (16, 16)),
    ],
    ids=["lowercase", "uppercase-separator", "padded-with-spaces-and-tab", "largest-allowed"],
)
def test_parse_foundation_reads_a_rectangular_size(text: str, expected: tuple[int, int]) -> None:
    """The importer must read every plain WxH spelling the art rules can hold."""
    assert footprints.parse_foundation(text, WHERE) == expected


@pytest.mark.parametrize("text", ["Custom", "custom"], ids=["title-case", "lower-case"])
def test_parse_foundation_refuses_a_custom_size(text: str) -> None:
    """A custom foundation has no rectangle the importer could write."""
    with pytest.raises(footprints.FootprintError) as caught:
        footprints.parse_foundation(text, WHERE)
    assert str(caught.value) == "[TEST]: a custom foundation can't be imported"


@pytest.mark.parametrize(
    "text",
    ["3x", "x2", "3x2x1", "-3x2", "3*2", "\uff13x2", "3 x 2", ""],
    ids=[
        "missing-height",
        "missing-width",
        "extra-separator",
        "signed-width",
        "star-separator",
        "full-width-digit",
        "interior-spaces",
        "empty",
    ],
)
def test_parse_foundation_refuses_a_malformed_size(text: str) -> None:
    """Anything that is not two ASCII numbers around one separator must be refused."""
    with pytest.raises(footprints.FootprintError) as caught:
        footprints.parse_foundation(text, WHERE)
    assert str(caught.value) == f"[TEST]: expected a foundation such as 3x2, got {text!r}"


@pytest.mark.parametrize(
    "text,reported",
    [("0x2", "0x2"), ("3x0", "3x0"), ("17x1", "17x1"), ("1x17", "1x17")],
    ids=["zero-width", "zero-height", "too-wide", "too-deep"],
)
def test_parse_foundation_refuses_an_out_of_range_size(text: str, reported: str) -> None:
    """A cell count the game cannot display must be refused with a clear message."""
    with pytest.raises(footprints.FootprintError) as caught:
        footprints.parse_foundation(text, WHERE)
    assert str(caught.value) == f"[TEST]: a foundation of {reported} is outside 1x1 to 16x16"


@pytest.mark.parametrize(
    "width,height,expected",
    [(1, 1, "x"), (3, 2, "xxx xxx"), (2, 3, "xx xx xx")],
    ids=["single-cell", "three-wide-two-deep", "two-wide-three-deep"],
)
def test_footprint_writes_one_row_of_cells_per_depth(width: int, height: int, expected: str) -> None:
    """OpenRA wants the footprint as one row of x characters per depth."""
    assert footprints.footprint(width, height) == expected


@pytest.mark.parametrize(
    "width,height,expected",
    [(1, 1, "1,1"), (3, 2, "3,2"), (2, 3, "2,3")],
    ids=["single-cell", "three-wide-two-deep", "two-wide-three-deep"],
)
def test_dimensions_put_the_width_first(width: int, height: int, expected: str) -> None:
    """OpenRA reads a building's Dimensions as its width, then its depth."""
    assert footprints.dimensions(width, height) == expected


@pytest.mark.parametrize(
    "width,height,expected",
    [
        (1, 1, ("-512, -512", "512, 512")),
        (3, 2, ("-1536, -1024", "1536, 1024")),
        (2, 3, ("-1024, -1536", "1024, 1536")),
        (4, 4, ("-2048, -2048", "2048, 2048")),
    ],
    ids=["single-cell", "three-wide-two-deep", "two-wide-three-deep", "four-square"],
)
def test_hit_shape_corners_cover_the_footprint_around_its_centre(
    width: int, height: int, expected: tuple[str, str]
) -> None:
    """A building must be hit anywhere on its footprint and nowhere off it, as upstream's shapes are."""
    assert footprints.hit_shape_corners(width, height) == expected


@pytest.mark.parametrize(
    ("width", "height", "offset"),
    [
        pytest.param(1, 1, "0, -15, 15", id="1x1"),
        pytest.param(2, 1, "-15, -22, 22", id="2x1"),
        pytest.param(1, 4, "45, -37, 37", id="1x4"),
        pytest.param(2, 2, "0, -30, 30", id="2x2"),
        pytest.param(2, 3, "15, -37, 37", id="2x3"),
        pytest.param(3, 2, "-15, -37, 37", id="3x2"),
        pytest.param(3, 3, "0, -45, 45", id="3x3"),
        pytest.param(4, 2, "-30, -45, 45", id="4x2"),
        pytest.param(4, 4, "0, -60, 60", id="4x4"),
        pytest.param(5, 4, "-15, -67, 67", id="5x4"),
        pytest.param(6, 4, "-30, -75, 75", id="6x4"),
        pytest.param(2, 6, "60, -60, 60", id="2x6"),
    ],
)
def test_sprite_offset_is_upstreams_for_the_foundation(width: int, height: int, offset: str) -> None:
    """The values are upstream's for buildings of these foundations (mods/ra2/sequences)."""
    assert footprints.sprite_offset(width, height) == offset


def test_a_sprite_offset_takes_the_depth_named() -> None:
    assert footprints.sprite_offset(2, 3, depth=4) == "15, -37, 4"


@pytest.mark.parametrize(
    ("text", "point"),
    [("-12,30", (-12, 30)), ("5,-6", (5, -6)), (" +7 ,\t8 ", (7, 8)), ("0,0", (0, 0))],
)
def test_parse_point_reads_a_position_in_pixels(text: str, point: tuple[int, int]) -> None:
    assert footprints.parse_point(text, "[TART] Key0") == point


@pytest.mark.parametrize("text", ["", "12", "1,2,3", "1.5,2", "a,b", "1 2", "- 1,2", "\u0661,2"])
def test_parse_point_refuses_anything_else(text: str) -> None:
    with pytest.raises(footprints.FootprintError) as caught:
        footprints.parse_point(text, "[TART] Key0")
    assert str(caught.value).startswith("[TART] Key0: expected a position")


@pytest.mark.parametrize(
    ("width", "height", "point", "offset"),
    [
        # A building's centre lies a quarter of a cell's height below the foundation's top corner for each
        # cell of width and height, and a quarter of its width to the right for each of width beyond height.
        # A cell is 60 pixels wide and 30 high, and its diagonal is 1448 units.
        # On the front corner's foot, then above it: the corner stays where it is.
        (1, 1, (0, 30), "-724,0,0"),
        (1, 1, (0, 15), "-724,0,724"),
        (2, 2, (0, 0), "-1448,0,2896"),
        # On the walls beside it, which lie farther back the farther they are to the side.
        (2, 2, (-30, -60), "-724,-724,5068"),
        (2, 2, (30, 30), "-724,724,724"),
        (1, 2, (0, 0), "-362,362,1448"),
        (2, 1, (0, 0), "-362,-362,1448"),
        (4, 2, (30, 45), "-1448,0,1448"),
        # At a side corner, and past it.
        (1, 1, (30, 15), "0,724,0"),
        (1, 1, (60, 0), "0,1448,724"),
        # Below the walls' feet it lies on the ground.
        (1, 1, (0, 45), "-1448,0,0"),
        # A pixel across is 24.13 units, and one down 48.27.
        (1, 1, (1, 7), "-700,24,1086"),
    ],
)
def test_local_offset_stands_on_the_front_walls(
    width: int, height: int, point: tuple[int, int], offset: str
) -> None:
    """A point is as high up the wall as it is drawn over the wall's foot."""
    assert footprints.local_offset(width, height, point) == offset
