"""Reads a palette (PAL) of the game's 2D art, as the engine does.

The format is specified in docs/design/classic-art-formats.md ("PAL: a palette").
"""

from __future__ import annotations

from dataclasses import dataclass

ENTRIES = 256
FILE_SIZE = ENTRIES * 3


class PaletteError(ValueError):
    """Data that isn't a palette."""


@dataclass(frozen=True)
class Palette:
    """256 colours as (red, green, blue), each 0 to 255, in index order."""

    colours: tuple[tuple[int, int, int], ...]


def widened(level: int) -> int:
    """A 6-bit level in 8 bits, as the engine widens it: its highest two bits fill the lowest two, so that
    63 is 255."""
    shifted = (level << 2) & 0xFF
    return shifted | shifted >> 6


def read_palette(data: bytes) -> Palette:
    """The palette in `data`: 768 bytes of 6-bit levels, each widened. Any other length raises
    PaletteError."""
    if len(data) != FILE_SIZE:
        raise PaletteError(f"a palette is {FILE_SIZE} bytes, not {len(data)}")

    levels = [widened(level) for level in data]
    return Palette(tuple(zip(levels[0::3], levels[1::3], levels[2::3], strict=True)))
