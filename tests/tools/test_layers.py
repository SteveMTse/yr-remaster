"""Tests of the layer split that feeds the HD upscalers, on synthetic frames."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from layers import bleed, scale_nearest, split_layers
from palette import Palette

# Index i is the colour (i, 255 - i, 7).
PALETTE = Palette(tuple((i, 255 - i, 7) for i in range(256)))


def rgba(colour: bytes, p: int) -> tuple[int, ...]:
    """Pixel p of an RGBA image as (r, g, b, a)."""
    return tuple(colour[p * 4 : p * 4 + 4])


FRAME = bytes([0, 1, 16, 40])


def test_masks() -> None:
    """Opacity, remap and shadow masks mark the right pixels."""
    layers = split_layers(FRAME, 4, 1, PALETTE, remap=frozenset({16}), shadow=frozenset({1}))
    assert layers.opacity == bytes([0, 0, 255, 255])
    assert layers.remap == bytes([0, 0, 255, 0])
    assert layers.shadow == bytes([0, 255, 0, 0])


def test_opaque_colours() -> None:
    """Opaque pixels keep their palette colours."""
    layers = split_layers(FRAME, 4, 1, PALETTE, remap=frozenset({16}), shadow=frozenset({1}))
    assert rgba(layers.colour, 2) == (16, 239, 7, 255)
    assert rgba(layers.colour, 3) == (40, 215, 7, 255)


def test_transparent_pixels_take_nearest_colour() -> None:
    """Transparent pixels borrow the colour of the nearest opaque pixel."""
    layers = split_layers(FRAME, 4, 1, PALETTE, remap=frozenset({16}), shadow=frozenset({1}))
    assert rgba(layers.colour, 1) == (16, 239, 7, 255)
    assert rgba(layers.colour, 0) == (16, 239, 7, 255)


def test_wrong_length() -> None:
    """Indices that are not width * height pixels are refused."""
    with pytest.raises(ValueError):
        split_layers(bytes(3), 2, 2, PALETTE, remap=frozenset(), shadow=frozenset())


def test_bleed_tie_goes_to_earlier_pixel() -> None:
    """A tie between two opaque neighbours is won by the earlier pixel."""
    result = bleed(bytes([10, 10, 10, 255, 0, 0, 0, 0, 20, 20, 20, 255]), bytes([255, 0, 255]), 3, 1)
    assert rgba(result, 1) == (10, 10, 10, 0)


def test_bleed_vertical() -> None:
    """Bleeding works down a column as well as across a row."""
    result = bleed(bytes([0, 0, 0, 0, 5, 6, 7, 255, 0, 0, 0, 0]), bytes([0, 255, 0]), 1, 3)
    assert rgba(result, 0) == (5, 6, 7, 0)
    assert rgba(result, 2) == (5, 6, 7, 0)


def test_bleed_without_opaque_pixels() -> None:
    """With no opaque pixels the colour buffer is returned unchanged."""
    colour = bytes([1, 2, 3, 4]) * 2
    result = bleed(colour, bytes(2), 2, 1)
    assert result == colour


def test_bleed_keeps_opaque_pixels() -> None:
    """Opaque pixels keep their own colour after bleeding."""
    result = bleed(bytes([10, 10, 10, 255, 0, 0, 0, 0, 20, 20, 20, 255]), bytes([255, 0, 255]), 3, 1)
    assert rgba(result, 0) == (10, 10, 10, 255)
    assert rgba(result, 2) == (20, 20, 20, 255)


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
