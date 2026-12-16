"""Tests of the TMP (TS) decoder on synthetic templates."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from art_builders import TmpTileSpec, make_tmp
from tmp_ts import TmpError, TmpTile, read_tmp

# An 8 x 4 tile: its diamond rows are 4, 8, 4 and 0 pixels wide, 16 bytes in all.
DIAMOND = bytes(range(1, 17))
DEPTH = bytes([2]) * 16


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


def test_bad_depth_offset() -> None:
    """A depth offset that does not point at the depth bytes is a malformed file."""
    with pytest.raises(TmpError):
        read_tmp(make_tmp(1, 1, 8, 4, [TmpTileSpec(DIAMOND, DEPTH, depth_offset=99)]))


def test_tile_size_must_be_a_diamond() -> None:
    """A tile whose width is not twice its height cannot hold the diamond."""
    with pytest.raises(TmpError):
        read_tmp(make_tmp(1, 1, 6, 4, [None]))


def test_truncated_tile() -> None:
    """A tile cut short of its stored size names the cell it belongs to."""
    data = make_tmp(1, 1, 8, 4, [TmpTileSpec(DIAMOND, DEPTH)])[:-1]
    with pytest.raises(TmpError, match="cell 0,0"):
        read_tmp(data)


def test_negative_extra_size() -> None:
    """An extra image of negative size, flagged as present, is a malformed file."""
    with pytest.raises(TmpError):
        read_tmp(
            make_tmp(
                1, 1, 8, 4, [TmpTileSpec(DIAMOND, DEPTH, extra_width=-1, extra_height=1, extra_flag=True)]
            )
        )
