"""Tests of what the upscalers get to see of a frame, and of the planes scaled without them."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from entries import file_colours
from layers import bleed, colour_layer, nearest_opaque, scale_nearest
from palette import Palette

# Index i is the colour (i, 255 - i, 7).
PALETTE = Palette(tuple((i, 255 - i, 7) for i in range(256)))


def rgba(colour: bytes, p: int) -> tuple[int, ...]:
    """Pixel p of an RGBA image as (r, g, b, a)."""
    return tuple(colour[p * 4 : p * 4 + 4])


def layer(
    entries: bytes, width: int, height: int, *, remap: frozenset[int] = frozenset()
) -> list[tuple[int, ...]]:
    """The colours of a frame's colour layer, whose entry 1 is shadow."""
    colours = file_colours([PALETTE], remap=remap, shadow=frozenset({1}))
    picture = colour_layer(entries, (width, height), colours, PALETTE)
    return [rgba(picture, p) for p in range(width * height)]


def test_the_colour_layer_has_no_holes() -> None:
    """A body pixel has its palette colour, or grey if it takes the player's; nothing and shadow have the
    colour of the nearest body pixel."""
    assert layer(bytes([0, 1, 16, 40]), 4, 1, remap=frozenset({16})) == [(239, 239, 239, 255)] * 3 + [
        (40, 215, 7, 255)
    ]


def test_colour_of_a_tie_comes_from_the_earlier_pixel() -> None:
    """A transparent pixel as near to two opaque ones takes the first one's colour; they keep theirs."""
    assert layer(bytes([40, 0, 50]), 3, 1) == [(40, 215, 7, 255), (40, 215, 7, 255), (50, 205, 7, 255)]


def test_colour_spreads_up_and_down() -> None:
    """The fill works along a column as well as across a row."""
    assert layer(bytes([0, 40, 0]), 1, 3) == [(40, 215, 7, 255)] * 3


def test_a_frame_without_a_body_is_black() -> None:
    """Shadow alone has no colour to give."""
    assert layer(bytes([1, 0]), 2, 1) == [(0, 0, 0, 255)] * 2


def test_the_colours_are_of_the_palette_asked_for() -> None:
    """A file with two palettes has a picture in each."""
    snow = Palette(tuple((255, 255, i) for i in range(256)))
    colours = file_colours([PALETTE, snow])
    pictures = [colour_layer(bytes([40]), (1, 1), colours, palette) for palette in (PALETTE, snow)]
    assert pictures == [bytes([40, 215, 7, 255]), bytes([255, 255, 40, 255])]


def test_bleeding() -> None:
    """Nothing takes the nearest pixel's entry, shadow included, and a frame of nothing stays one."""
    assert bleed(bytes([0, 1, 16, 0]), 4, 1) == bytes([1, 1, 16, 16])
    assert bleed(bytes([0, 5, 0, 0]), 2, 2) == bytes([5, 5, 5, 5])
    assert bleed(bytes(4), 2, 2) == bytes(4)


def test_scale_nearest_one_channel() -> None:
    """A one-channel plane is scaled by duplicating each pixel."""
    assert scale_nearest(bytes([1, 2]), 2, 1, 1, 2) == bytes([1, 1, 2, 2, 1, 1, 2, 2])


def test_scale_nearest_four_channels() -> None:
    """A four-channel plane is scaled by repeating each pixel."""
    assert scale_nearest(bytes([1, 2, 3, 4]), 1, 1, 4, 3) == bytes([1, 2, 3, 4]) * 9


def test_scale_nearest_identity() -> None:
    """A scale of 1 returns the plane unchanged."""
    assert scale_nearest(bytes([5, 6, 7, 8]), 2, 2, 1, 1) == bytes([5, 6, 7, 8])


@pytest.mark.parametrize(
    "plane, width, height, channels, scale",
    [(bytes([1]), 1, 1, 1, 0), (bytes([1, 2]), 1, 1, 1, 2)],
)
def test_scale_nearest_refuses(plane: bytes, width: int, height: int, channels: int, scale: int) -> None:
    """A scale below 1, or a plane whose length does not match its size, is refused."""
    with pytest.raises(ValueError):
        scale_nearest(plane, width, height, channels, scale)


def test_nearest_opaque_line() -> None:
    """A transparent pixel takes the earlier opaque pixel's position."""
    assert nearest_opaque(bytes([0, 0, 255, 0]), 4, 1) == [2, 2, 2, 2]


def test_nearest_opaque_three_pixels() -> None:
    """An opaque pixel is its own, and a tie goes to the earlier one."""
    assert nearest_opaque(bytes([255, 0, 255]), 3, 1) == [0, 0, 2]


def test_nearest_opaque_square() -> None:
    """A 2x2 frame with one opaque pixel."""
    assert nearest_opaque(bytes([0, 255, 0, 0]), 2, 2) == [1, 1, 1, 1]


def test_nearest_opaque_all_transparent() -> None:
    """No opaque pixels means all positions are -1."""
    assert nearest_opaque(bytes(4), 2, 2) == [-1, -1, -1, -1]
