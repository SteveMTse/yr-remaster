"""How many sheets the engine fills with sprites of given sizes.

A port of the packing in OpenRA's `SheetBuilder.Allocate` (OpenRA.Game/Graphics/SheetBuilder.cs),
Copyright (c) The OpenRA Developers and Contributors, under the GNU General Public License, version 3
or later. See docs/design/hd-art.md ("Memory").
"""

from __future__ import annotations

from collections.abc import Iterable

# The texels the engine leaves between two sprites.
MARGIN = 1
# A sheet of palette entries holds another sprite in each colour channel of a texel, a byte each.
PLANES_PER_SHEET = 4
BYTES_PER_TEXEL = 4


def sheets_needed(sizes: Iterable[tuple[int, int]], sheet: int) -> int:
    """How many sheets of `sheet` by `sheet` texels the engine allocates for frames of these (width,
    height) sizes, packed in this order.

    The engine starts with a sheet even for no frames, and an empty frame takes its margin. It would write
    outside its texture for a frame larger than a sheet, so such a frame is refused.
    """
    planes = 1
    x = y = row_height = 0
    for w, h in sizes:
        if w + MARGIN > sheet or h + MARGIN > sheet:
            raise ValueError(f"a {w}x{h} frame does not fit a {sheet}x{sheet} sheet")
        if x + w + MARGIN > sheet:
            x = 0
            y += row_height + MARGIN
            row_height = h
        row_height = max(row_height, h)
        if y + h + MARGIN > sheet:
            planes += 1
            x = y = 0
            row_height = h
        x += w + MARGIN
    return sheets_for_planes(planes)


def sheets_for_planes(planes: int) -> int:
    """How many sheets hold so many planes."""
    return -(-planes // PLANES_PER_SHEET)
