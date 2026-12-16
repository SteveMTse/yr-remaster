"""Tests of the palette reader on synthetic palettes."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from art_builders import make_pal
from palette import PaletteError, read_palette


def test_levels_widen_as_the_engine_does() -> None:
    """A 6-bit level is shifted left by two, so the brightest level is 252, not 255."""
    palette = read_palette(make_pal([(0, 1, 63), (32, 16, 8)]))
    assert palette.colours[0] == (0, 4, 252)
    assert palette.colours[1] == (128, 64, 32)


def test_every_entry_is_read() -> None:
    """All 256 entries come back in index order."""
    palette = read_palette(make_pal([(i % 64, 0, 0) for i in range(256)]))
    assert len(palette.colours) == 256
    assert palette.colours[255] == (252, 0, 0)


def test_high_bits_drop() -> None:
    """A byte above 63 keeps only the low eight bits of its shifted value, as the engine's cast does."""
    assert read_palette(make_pal([(64, 65, 255)])).colours[0] == (0, 4, 252)


@pytest.mark.parametrize("size", [0, 767, 769])
def test_wrong_size(size: int) -> None:
    """A palette is exactly 768 bytes."""
    with pytest.raises(PaletteError, match=str(size)):
        read_palette(bytes(size))
