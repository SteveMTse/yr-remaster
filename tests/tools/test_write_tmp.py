"""Tests for the writer of RA2's TMP (TS) terrain templates."""

from __future__ import annotations

import dataclasses
import pathlib
import re
import struct
import sys
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from tmp_ts import TmpError, TmpTemplate, TmpTile, read_tmp, write_tmp

# An 8 by 4 tile, flat: the rows of its diamond are 4, 8, 4 and 0 pixels wide.
PIXELS = bytes.fromhex("0000010203040000 05060708090a0b0c 00000d0e0f100000 0000000000000000")
DEPTH = bytes.fromhex("0000020202020000 0202020202020202 0000020202020000 0000000000000000")
FLAT = TmpTile(0, 0, 8, 4, PIXELS, DEPTH, height_level=3, terrain_type=7, ramp_type=2)
# The same tile with a cliff three rows high above its diamond, and two pixels wide beside it.
CLIFF = dataclasses.replace(
    FLAT,
    top=-3,
    width=10,
    height=7,
    pixels=bytes([9]) * 30 + b"".join(PIXELS[row : row + 8] + bytes([0, 9]) for row in range(0, 32, 8)),
    depth=bytes([1]) * 30 + b"".join(DEPTH[row : row + 8] + bytes([0, 1]) for row in range(0, 32, 8)),
)


def flat(**changes: Any) -> TmpTile:
    """The flat tile with some of its fields changed."""
    return dataclasses.replace(FLAT, **changes)


def template(*cells: TmpTile | None, columns: int = 1) -> TmpTemplate:
    """A template of 8 by 4 cells in so many columns."""
    return TmpTemplate(columns, len(cells) // columns, 8, 4, cells)


def test_a_template_of_one_flat_tile_to_the_byte() -> None:
    """The header, the index of one cell, then the tile: its header and the diamond's pixels and depths."""
    header = struct.pack("<IIii", 1, 1, 8, 4)
    tile_header = struct.pack("<5i4iI3B9x", 0, 0, 0, 68, 0, 0, 0, 0, 0, 0, 3, 7, 2)
    diamond = bytes(range(1, 17)) + bytes([2]) * 16
    assert write_tmp(template(FLAT)) == header + struct.pack("<I", 20) + tile_header + diamond


@pytest.mark.parametrize(
    "cells",
    [
        template(FLAT),
        template(CLIFF),
        template(None),
        template(None, CLIFF, FLAT, CLIFF, columns=2),
        template(None, CLIFF, FLAT, CLIFF, columns=4),
    ],
    ids=["flat", "cliff", "empty", "square", "row"],
)
def test_the_reader_gives_back_the_template(cells: TmpTemplate) -> None:
    """Flat tiles, tiles with a cliff and empty cells come back as they were, wherever they lie."""
    assert read_tmp(write_tmp(cells)) == cells


def test_a_cliffs_header_counts_from_the_templates_top_left() -> None:
    """The cell's place and the extra image's count from the template's top-left, not from the cell's."""
    data = write_tmp(template(None, CLIFF, columns=2))
    assert struct.unpack_from("<5i4iI3B", data, 24) == (4, 2, 84, 68, 154, 4, -1, 10, 7, 1, 3, 7, 2)


@pytest.mark.parametrize(
    "tile",
    [flat(pixels=bytes([9]) + PIXELS[1:]), flat(depth=bytes([5]) + DEPTH[1:])],
    ids=["a pixel", "a depth"],
)
def test_what_lies_outside_the_diamond_needs_an_extra_image(tile: TmpTile) -> None:
    """A tile within its cell still has an extra image if it has a pixel or a depth in the cell's corners."""
    data = write_tmp(template(tile))
    assert struct.unpack_from("<I", data, 56) == (1,)
    assert read_tmp(data) == template(tile)


def test_a_diamonds_own_depth_has_no_limit() -> None:
    """Only the extra image's depths are ignored from 32 on."""
    deep = flat(pixels=bytes([9]) + PIXELS[1:], depth=DEPTH.replace(b"\x02", b"\xc8"))
    assert read_tmp(write_tmp(template(deep))) == template(deep)


def test_an_empty_cell_takes_no_room() -> None:
    """Its offset is 0, and the next tile follows the index directly."""
    data = write_tmp(template(None, FLAT, columns=2))
    assert data[16:24] == struct.pack("<2I", 0, 24)


@pytest.mark.parametrize(
    ("refused", "message"),
    [
        (TmpTemplate(1, 1, 6, 4, (None,)), "bad diamond geometry: 6x4"),
        (TmpTemplate(2, 2, 8, 4, (None, None, None)), "3 cells for 2x2"),
        (
            template(None, flat(left=1, width=7, pixels=bytes(28), depth=bytes(28)), columns=2),
            "cell 1,0: its bounds don't hold the diamond",
        ),
        (
            template(flat(top=1, height=3, pixels=bytes(24), depth=bytes(24))),
            "cell 0,0: its bounds don't hold the diamond",
        ),
        (
            template(flat(width=7, pixels=bytes(28), depth=bytes(28))),
            "cell 0,0: its bounds don't hold the diamond",
        ),
        (
            template(flat(height=3, pixels=bytes(24), depth=bytes(24))),
            "cell 0,0: its bounds don't hold the diamond",
        ),
        (template(flat(pixels=bytes(5))), "cell 0,0: 5 pixels for 8x4"),
        (template(flat(depth=bytes(5))), "cell 0,0: 5 depths for 8x4"),
        (
            template(flat(depth=bytes([32]) + DEPTH[1:])),
            "cell 0,0: a depth of 32 outside the diamond, not below 32",
        ),
    ],
)
def test_what_the_format_cant_hold_is_refused(refused: TmpTemplate, message: str) -> None:
    """The error names the template's fault, or the cell's."""
    with pytest.raises(TmpError, match=f"^{re.escape(message)}$"):
        write_tmp(refused)


def test_the_deepest_depth_outside_the_diamond() -> None:
    """31 is the last depth that the reader takes from an extra image."""
    deepest = template(flat(depth=bytes([31]) + DEPTH[1:]))
    assert read_tmp(write_tmp(deepest)) == deepest
