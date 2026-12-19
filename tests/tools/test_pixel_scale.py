"""Tests of Scale2x on synthetic index images."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from pixel_scale import scale2x, scale_indices


def test_diagonal_is_smoothed() -> None:
    """A two-pixel diagonal becomes a staircase one HD texel wide, worked out by hand from the rule."""
    rows = (bytes([1, 1, 0, 0]), bytes([1, 0, 1, 0]), bytes([0, 1, 0, 1]), bytes([0, 0, 1, 1]))
    assert scale2x(bytes([1, 0, 0, 1]), 2, 2) == b"".join(rows)


def test_uniform_image_stays_uniform() -> None:
    """Without edges there is nothing to smooth: every texel keeps its index."""
    assert scale2x(bytes([7]) * 6, 3, 2) == bytes([7]) * 24


def test_single_pixel_is_repeated() -> None:
    """A lone pixel's neighbours are itself, so it becomes a 2 x 2 block."""
    assert scale2x(bytes([9]), 1, 1) == bytes([9]) * 4


def test_vertical_edge_stays_straight() -> None:
    """A straight edge has no corner to fill: each pixel doubles in place."""
    assert scale2x(bytes([1, 2, 1, 2]), 2, 2) == bytes([1, 1, 2, 2] * 4)


def test_a_pixel_between_two_alike_is_kept() -> None:
    """The pixels above and below the middle one are alike, so it lies on no edge, though its left one is the
    same as they are and its right one isn't."""
    scaled = scale2x(bytes([0, 1, 0, 1, 5, 2, 0, 1, 0]), 3, 3)
    assert [scaled[y * 6 + x] for y in (2, 3) for x in (2, 3)] == [5] * 4


@pytest.mark.parametrize(("scale", "size"), [(1, 4), (2, 16), (4, 64)])
def test_scales(scale: int, size: int) -> None:
    """x1 is the image itself; x4 is Scale2x twice."""
    image = bytes([1, 0, 0, 1])
    assert len(scale_indices(image, 2, 2, scale)) == size
    if scale == 4:
        assert scale_indices(image, 2, 2, 4) == scale2x(scale2x(image, 2, 2), 4, 4)


def test_refusals() -> None:
    """A scale other than 1, 2 or 4, and a wrong number of indices, are refused."""
    with pytest.raises(ValueError, match="scale 3"):
        scale_indices(bytes(4), 2, 2, 3)
    with pytest.raises(ValueError, match="3 indices"):
        scale2x(bytes(3), 2, 2)
