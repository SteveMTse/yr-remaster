"""Tests of the TMP (TS) decoder on synthetic templates."""

from __future__ import annotations

import dataclasses
import pathlib
import struct
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from art_builders import TmpTileSpec, make_tmp
from tmp_ts import TmpError, TmpTile, read_tmp

# An 8 x 4 tile: its diamond rows are 4, 8, 4 and 0 pixels wide, 16 bytes in all.
DIAMOND = bytes(range(1, 17))
DEPTH = bytes([2]) * 16
FLAT = TmpTileSpec(DIAMOND, DEPTH)
# The same with an extra image of 2 by 1 pixels on its left corner.
WITH_EXTRA = TmpTileSpec(
    DIAMOND, DEPTH, extra_y=1, extra_width=2, extra_height=1, extra=b"\x09\x09", extra_depth=b"\x1f\x20"
)
# Where the flags of a file's first tile stand, if it has one cell: after the header and the cell's offset.
FLAGS = 16 + 4 + 36


def pixel(tile: TmpTile, x: int, y: int) -> int:
    """The palette index at (x, y) relative to the cell's top-left."""
    return tile.pixels[(y - tile.top) * tile.width + (x - tile.left)]


def depth(tile: TmpTile, x: int, y: int) -> int:
    """The depth byte at (x, y) relative to the cell's top-left."""
    return tile.depth[(y - tile.top) * tile.width + (x - tile.left)]


def test_diamond_placement() -> None:
    """The diamond's stored bytes land in the tile's bounds, and an empty row stays 0."""
    tile = read_tmp(make_tmp(1, 1, 8, 4, [TmpTileSpec(DIAMOND, DEPTH)])).cells[0]
    assert tile is not None
    assert (tile.left, tile.top, tile.width, tile.height) == (0, 0, 8, 4)
    assert pixel(tile, 2, 0) == 1
    assert pixel(tile, 5, 0) == 4
    assert pixel(tile, 1, 0) == 0
    assert pixel(tile, 0, 1) == 5
    assert pixel(tile, 7, 1) == 12
    assert pixel(tile, 2, 2) == 13
    assert pixel(tile, 5, 2) == 16
    assert [pixel(tile, x, 3) for x in range(8)] == [0] * 8


def test_diamond_depth() -> None:
    """The diamond's depth bytes follow its pixels, and an empty row stays 0."""
    tile = read_tmp(make_tmp(1, 1, 8, 4, [TmpTileSpec(DIAMOND, DEPTH)])).cells[0]
    assert tile is not None
    assert depth(tile, 3, 1) == 2
    assert depth(tile, 0, 0) == 0


def test_template_fields() -> None:
    """The template reports the geometry its header stores and one cell per column."""
    template = read_tmp(make_tmp(1, 1, 8, 4, [TmpTileSpec(DIAMOND, DEPTH)]))
    assert template.columns == 1
    assert template.rows == 1
    assert template.tile_width == 8
    assert template.tile_height == 4
    assert len(template.cells) == 1


def test_empty_cell() -> None:
    """A cell whose offset is 0 decodes to None, and its neighbour still decodes to a tile."""
    template = read_tmp(make_tmp(2, 1, 8, 4, [None, TmpTileSpec(DIAMOND, DEPTH)]))
    assert template.cells[0] is None
    assert isinstance(template.cells[1], TmpTile)


def test_cell_attributes() -> None:
    """The tile carries the height level, terrain type and ramp type its header stores."""
    tile = read_tmp(
        make_tmp(1, 1, 8, 4, [TmpTileSpec(DIAMOND, DEPTH, height_level=3, terrain_type=7, ramp_type=2)])
    ).cells[0]
    assert tile is not None
    assert tile.height_level == 3
    assert tile.terrain_type == 7
    assert tile.ramp_type == 2


def test_extra_grows_bounds() -> None:
    """An extra image at a negative y grows the tile's bounds and its rows around the diamond."""
    spec = TmpTileSpec(
        DIAMOND,
        DEPTH,
        extra_x=6,
        extra_y=-3,
        extra_width=4,
        extra_height=3,
        extra=bytes([9]) * 12,
        extra_depth=bytes([1]) * 12,
    )
    tile = read_tmp(make_tmp(1, 1, 8, 4, [spec])).cells[0]
    assert tile is not None
    assert (tile.left, tile.top, tile.width, tile.height) == (0, -3, 10, 7)
    assert pixel(tile, 9, -3) == 9
    assert pixel(tile, 2, 0) == 1
    assert depth(tile, 9, -1) == 1


def test_extra_zero_keeps_diamond() -> None:
    """An extra pixel of 0 is transparent, so the diamond shows through it."""
    spec = TmpTileSpec(
        DIAMOND,
        DEPTH,
        extra_x=0,
        extra_y=1,
        extra_width=2,
        extra_height=1,
        extra=bytes([0, 9]),
        extra_depth=bytes([40, 5]),
    )
    tile = read_tmp(make_tmp(1, 1, 8, 4, [spec])).cells[0]
    assert tile is not None
    assert pixel(tile, 0, 1) == 5
    assert pixel(tile, 1, 1) == 9
    assert depth(tile, 0, 1) == 2
    assert depth(tile, 1, 1) == 5


def test_extra_of_second_column() -> None:
    """An extra image of the second column's cell is measured from that cell's top-left."""
    spec = TmpTileSpec(
        DIAMOND,
        DEPTH,
        extra_x=4,
        extra_y=2,
        extra_width=1,
        extra_height=1,
        extra=bytes([9]),
        extra_depth=bytes([1]),
    )
    tile = read_tmp(make_tmp(2, 1, 8, 4, [None, spec])).cells[1]
    assert tile is not None
    assert (tile.left, tile.top) == (0, 0)
    assert pixel(tile, 0, 0) == 9


def test_extra_of_second_row() -> None:
    """A cell of the second row lies half a tile left of the first row's and half a tile below it, so its
    extra image at the template's (-4, 2) lies at its own top-left."""
    spec = TmpTileSpec(
        DIAMOND,
        DEPTH,
        extra_x=-4,
        extra_y=2,
        extra_width=1,
        extra_height=1,
        extra=bytes([9]),
        extra_depth=bytes([1]),
    )
    tile = read_tmp(make_tmp(1, 2, 8, 4, [None, spec])).cells[1]
    assert tile is not None
    assert (tile.left, tile.top, tile.width, tile.height) == (0, 0, 8, 4)
    assert pixel(tile, 0, 0) == 9


def test_the_deepest_depth_an_extra_image_can_give() -> None:
    """The engine takes an extra depth of 31 and leaves the diamond's where it finds 32 or more."""
    tile = read_tmp(make_tmp(1, 1, 8, 4, [WITH_EXTRA])).cells[0]
    assert tile is not None
    assert [depth(tile, x, 1) for x in range(2)] == [31, 2]


def test_only_the_first_flag_means_an_extra_image() -> None:
    """The other bits say nothing about one. Without it nothing is made of what the header says of an extra
    image, and there needn't be one."""
    above = dataclasses.replace(WITH_EXTRA, extra_y=-1)
    data = bytearray(make_tmp(1, 1, 8, 4, [above]))
    struct.pack_into("<I", data, FLAGS, 0xFFFFFFFF)
    assert read_tmp(bytes(data)) == read_tmp(make_tmp(1, 1, 8, 4, [above]))

    struct.pack_into("<I", data, FLAGS, 0xFFFFFFFE)
    flat = read_tmp(make_tmp(1, 1, 8, 4, [FLAT]))
    assert read_tmp(bytes(data)) == read_tmp(bytes(data[:-4])) == flat


def test_bad_depth_offset() -> None:
    """A depth offset that does not point at the depth bytes is a malformed file."""
    with pytest.raises(TmpError):
        read_tmp(make_tmp(1, 1, 8, 4, [TmpTileSpec(DIAMOND, DEPTH, depth_offset=99)]))


def test_tile_size_must_be_a_diamond() -> None:
    """A tile whose width is not twice its height cannot hold the diamond."""
    with pytest.raises(TmpError):
        read_tmp(make_tmp(1, 1, 6, 4, [None]))


@pytest.mark.parametrize("last", [FLAT, WITH_EXTRA])
def test_a_file_that_is_cut_short_anywhere_is_refused(last: TmpTileSpec) -> None:
    """The last cell's data ends with the file, so no byte of it can be missing. The error names the cell."""
    data = make_tmp(2, 1, 8, 4, [FLAT, last])
    assert None not in read_tmp(data).cells
    for length in range(len(data)):
        with pytest.raises(TmpError):
            read_tmp(data[:length])
    with pytest.raises(TmpError, match=r"^cell 1,0: tile data runs past the end of the file$"):
        read_tmp(data[:-1])


@pytest.mark.parametrize(
    ("x", "y", "size"),
    [(2**30, 0, "1073741825x4"), (0, 2**30, "8x1073741825"), (-(2**30), 0, "1073741832x4")],
)
def test_an_extra_image_out_of_reach_is_refused(x: int, y: int, size: str) -> None:
    """Its place in the file says how large the tile's data gets, so a wrong one could ask for any size."""
    spec = TmpTileSpec(
        DIAMOND,
        DEPTH,
        extra_x=x,
        extra_y=y,
        extra_width=1,
        extra_height=1,
        extra=b"\x09",
        extra_depth=b"\x00",
    )
    with pytest.raises(TmpError, match=f"cell 0,0: tile and extra image are {size} together, larger"):
        read_tmp(make_tmp(1, 1, 8, 4, [spec]))


@pytest.mark.parametrize(("width", "height"), [(-1, 1), (1, -1)])
def test_negative_extra_size(width: int, height: int) -> None:
    """An extra image of negative size, flagged as present, is a malformed file."""
    spec = TmpTileSpec(DIAMOND, DEPTH, extra_width=width, extra_height=height, extra_flag=True)
    with pytest.raises(TmpError, match=f"extra image is {width}x{height}, which is not allowed"):
        read_tmp(make_tmp(1, 1, 8, 4, [spec]))
