"""Decodes a terrain template in Tiberian Sun's TMP format, which RA2's terrain uses.

The format is specified in docs/design/classic-art-formats.md ("TMP (TS)").
"""

from __future__ import annotations

import struct
from dataclasses import dataclass


class TmpError(ValueError):
    """Data that isn't a well-formed TMP (TS) file."""


@dataclass(frozen=True)
class TmpTile:
    """One cell's tile: its bounds relative to the cell's top-left, which take in the extra image and
    so may start at negative coordinates, with the bounds' palette indices and depth bytes, row by
    row from the top, 0 where nothing is drawn."""

    left: int
    top: int
    width: int
    height: int
    pixels: bytes
    depth: bytes
    height_level: int
    terrain_type: int
    ramp_type: int


@dataclass(frozen=True)
class TmpTemplate:
    """A template of `columns` by `rows` cells, each `tile_width` by `tile_height` pixels; `cells`
    holds one entry per cell, row by row, None for an empty cell."""

    columns: int
    rows: int
    tile_width: int
    tile_height: int
    cells: tuple[TmpTile | None, ...]


_HEADER = struct.Struct("<IIii")
_TILE_HEADER = struct.Struct("<5i4iIBBB9x")
_OFFSET = struct.Struct("<I")

# The smallest diamond: two rows, of 4 pixels and of none.
_MIN_TILE_HEIGHT = 2
# An extra depth byte from here up leaves the diamond's depth (the engine's rule, from XCC).
_IGNORED_DEPTH = 32


def _diamond_row_widths(tile_height: int) -> list[int]:
    """The widths of the diamond's rows, top to bottom: 4, growing by 4 to the middle, then shrinking."""
    widths = [4]
    for j in range(tile_height - 1):
        widths.append(widths[j] + 4 if j < tile_height // 2 - 1 else widths[j] - 4)
    return widths


def _read_tile(data: bytes, offset: int, tile_size: tuple[int, int], cell: tuple[int, int]) -> TmpTile:
    """The tile at `offset` of a template whose cells are `tile_size` (width, height), for the cell `cell`
    (column, row)."""
    tile_width, tile_height = tile_size
    u, v = cell
    where = f"cell {u},{v}: "
    # The header's x, y and extra offsets are ignored: every position below is relative to `offset`.
    if offset + _TILE_HEADER.size > len(data):
        raise TmpError(f"{where}tile header at offset {offset} runs past the end of the file")
    fields = _TILE_HEADER.unpack_from(data, offset)
    depth_offset = fields[3]
    extra_x, extra_y, extra_width, extra_height, flags, height_level, terrain_type, ramp_type = fields[5:]
    size = tile_width * tile_height // 2
    if depth_offset != _TILE_HEADER.size + size:
        raise TmpError(f"{where}depth offset is {depth_offset}, not {_TILE_HEADER.size + size}")
    needed = offset + _TILE_HEADER.size + 2 * size
    if flags & 1:
        if extra_width < 0 or extra_height < 0:
            raise TmpError(f"{where}extra image is {extra_width}x{extra_height}, which is not allowed")
        needed += 2 * extra_width * extra_height
    if needed > len(data):
        raise TmpError(f"{where}tile data runs past the end of the file")

    # The diamond's rows have different widths and are stored back to back: a running position walks
    # the pixels, and the depth, `size` bytes on, has the same shape.
    row_widths = _diamond_row_widths(tile_height)
    left, top = 0, 0
    right, bottom = tile_width, tile_height
    if flags & 1:
        # The extra image is placed relative to the cell's top-left, shifted by the cell's isometric offset.
        ex = extra_x - (u - v) * tile_width // 2
        ey = extra_y - (u + v) * tile_height // 2
        left, top, right, bottom = (
            min(0, ex),
            min(0, ey),
            max(tile_width, ex + extra_width),
            max(tile_height, ey + extra_height),
        )

    width, height = right - left, bottom - top
    pixels = bytearray(width * height)
    depth = bytearray(width * height)
    pos = offset + _TILE_HEADER.size
    for j, row in enumerate(row_widths):
        at = (j - top) * width + (tile_width - row) // 2 - left
        pixels[at : at + row] = data[pos : pos + row]
        depth[at : at + row] = data[pos + size : pos + size + row]
        pos += row

    # An extra pixel of 0 leaves the diamond's pixel, as an ignored depth byte leaves its depth.
    if flags & 1 and extra_width > 0 and extra_height > 0:
        start = offset + _TILE_HEADER.size + 2 * size
        for j in range(extra_height):
            for c in range(extra_width):
                index = (ey + j - top) * width + (ex + c - left)
                pixel = data[start + j * extra_width + c]
                if pixel != 0:
                    pixels[index] = pixel
                level = data[start + extra_width * extra_height + j * extra_width + c]
                if level < _IGNORED_DEPTH:
                    depth[index] = level

    return TmpTile(
        left, top, width, height, bytes(pixels), bytes(depth), height_level, terrain_type, ramp_type
    )


def read_tmp(data: bytes) -> TmpTemplate:
    """The template in the TMP (TS) file `data`; TmpError names what is wrong with a malformed file."""
    if len(data) < _HEADER.size:
        raise TmpError("file is too short to hold a TMP header")
    columns, rows, tile_width, tile_height = _HEADER.unpack_from(data, 0)
    if tile_height < _MIN_TILE_HEIGHT or tile_height % 2 or tile_width != 2 * tile_height:
        raise TmpError(f"bad diamond geometry: {tile_width}x{tile_height}")
    if len(data) < _HEADER.size + columns * rows * 4:
        raise TmpError("file is too short to hold the offset table")
    cells: list[TmpTile | None] = []
    for v in range(rows):
        for u in range(columns):
            offset = _OFFSET.unpack_from(data, _HEADER.size + (v * columns + u) * 4)[0]
            cells.append(None if offset == 0 else _read_tile(data, offset, (tile_width, tile_height), (u, v)))
    return TmpTemplate(columns, rows, tile_width, tile_height, tuple(cells))
