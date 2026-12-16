# FILE: tools/art/palette.py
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


def read_palette(data: bytes) -> Palette:
    """The palette in `data`: 768 bytes of 6-bit levels, each widened as the engine does, `level << 2`
    in 8 bits. Any other length raises PaletteError."""
    if len(data) != FILE_SIZE:
        raise PaletteError(f"a palette is {FILE_SIZE} bytes, not {len(data)}")

    return Palette(
        tuple(
            ((data[i] << 2) & 0xFF, (data[i + 1] << 2) & 0xFF, (data[i + 2] << 2) & 0xFF)
            for i in range(0, FILE_SIZE, 3)
        )
    )
