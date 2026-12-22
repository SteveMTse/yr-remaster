"""Tests of how many sheets the engine fills, on made-up sizes."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from sheet_memory import sheets_for_planes, sheets_needed


@pytest.mark.parametrize(
    ("sizes", "sheets"),
    [
        ([], 1),
        ([(3, 3)] * 16, 1),
        ([(3, 3)] * 17, 2),
        ([(3, 3)] * 32, 2),
        ([(3, 3)] * 33, 3),
        # The third of each three starts a row below the tallest of the first two, where it no longer fits.
        ([(2, 2), (2, 5), (3, 2)] * 4, 2),
        ([(7, 7)] * 4, 1),
        ([(7, 7)] * 5, 2),
        # Two rows of 2 fill a plane, as there is a texel between rows as well.
        ([(7, 2)] * 8, 1),
        ([(7, 2)] * 9, 2),
        # A new row is as high as its own frames: the tall one of the first no longer counts.
        ([(7, 3), (7, 1), (7, 1)] * 4, 1),
        # The third of each four starts a plane, at its left edge, and the fourth fits beside it.
        ([(7, 3), (2, 2), (2, 6), (4, 6)] * 2, 1),
        ([(7, 3), (2, 2), (2, 6), (4, 6)] * 2 + [(1, 1)], 2),
        # An empty frame takes its margin, and here the plane that the next frame needs whole.
        ([(0, 0), (7, 7)] * 2, 1),
        ([(0, 0), (7, 7)] * 2 + [(0, 0)], 2),
    ],
)
def test_sheets_needed(sizes: list[tuple[int, int]], sheets: int) -> None:
    """Frames fill rows, then planes, with a texel between them; a sheet of 8 holds four planes."""
    assert sheets_needed(sizes, 8) == sheets


@pytest.mark.parametrize(("planes", "sheets"), [(1, 1), (4, 1), (5, 2), (8, 2)])
def test_four_planes_share_a_sheet(planes: int, sheets: int) -> None:
    """Palette entries take one channel of a texel each."""
    assert sheets_for_planes(planes) == sheets


@pytest.mark.parametrize("size", [(8, 3), (3, 8)])
def test_a_frame_larger_than_a_sheet_is_refused(size: tuple[int, int]) -> None:
    """The engine would write such a frame outside its texture."""
    with pytest.raises(ValueError, match=f"a {size[0]}x{size[1]} frame does not fit a 8x8 sheet"):
        sheets_needed([size], 8)
