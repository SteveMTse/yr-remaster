"""Reads and writes terrain templates in Tiberian Sun's TMP format, which RA2's terrain uses.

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

# Runs of pixels in a tile's data: where each begins, and how many it has.
Spans = list[tuple[int, int]]

# The smallest diamond: two rows, of 4 pixels and of none.
_MIN_TILE_HEIGHT = 2
# An extra depth byte from here up leaves the diamond's depth (the engine's rule, from XCC).
_IGNORED_DEPTH = 32
# No texture on a Mac has more pixels each way, so no tile with its extra image can.
_LARGEST_TILE = 16384


def _check_diamond(tile_width: int, tile_height: int) -> None:
    """Raise TmpError unless a diamond can have this size."""
    if tile_height < _MIN_TILE_HEIGHT or tile_height % 2 or tile_width != 2 * tile_height:
        raise TmpError(f"bad diamond geometry: {tile_width}x{tile_height}")


def _diamond_row_widths(tile_height: int) -> list[int]:
    """The widths of the diamond's rows, top to bottom: 4, growing by 4 to the middle, then shrinking."""
    widths = [4]
    for j in range(tile_height - 1):
        widths.append(widths[j] + 4 if j < tile_height // 2 - 1 else widths[j] - 4)
    return widths


def diamond_spans(tile_size: tuple[int, int], bounds: tuple[int, int, int, int]) -> Spans:
    """Where each row of the diamond, top to bottom, begins in the data of a tile with the bounds (left, top,
    width, height), and how wide the row is."""
    tile_width, tile_height = tile_size
    left, top, width, _ = bounds
    return [
        ((j - top) * width + (tile_width - row) // 2 - left, row)
        for j, row in enumerate(_diamond_row_widths(tile_height))
    ]


def _union(tile_size: tuple[int, int], extra: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """The bounds (left, top, width, height) of a tile whose extra image has the bounds `extra`."""
    x, y, width, height = extra
    left, top = min(0, x), min(0, y)
    return left, top, max(tile_size[0], x + width) - left, max(tile_size[1], y + height) - top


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

    # The extra image is placed relative to the cell's top-left, shifted by the cell's isometric offset.
    ex = extra_x - (u - v) * tile_width // 2
    ey = extra_y - (u + v) * tile_height // 2
    extra = (ex, ey, extra_width, extra_height) if flags & 1 else (0, 0, 0, 0)
    left, top, width, height = _union(tile_size, extra)
    if max(width, height) > _LARGEST_TILE:
        raise TmpError(f"{where}tile and extra image are {width}x{height} together, larger than a texture")
    pixels = bytearray(width * height)
    depth = bytearray(width * height)
    # The diamond's rows have different widths and are stored back to back: a running position walks
    # the pixels, and the depth, `size` bytes on, has the same shape.
    pos = offset + _TILE_HEADER.size
    for at, row in diamond_spans(tile_size, (left, top, width, height)):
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
    _check_diamond(tile_width, tile_height)
    if len(data) < _HEADER.size + columns * rows * 4:
        raise TmpError("file is too short to hold the offset table")
    cells: list[TmpTile | None] = []
    for v in range(rows):
        for u in range(columns):
            offset = _OFFSET.unpack_from(data, _HEADER.size + (v * columns + u) * 4)[0]
            cells.append(None if offset == 0 else _read_tile(data, offset, (tile_width, tile_height), (u, v)))
    return TmpTemplate(columns, rows, tile_width, tile_height, tuple(cells))


def write_tmp(template: TmpTemplate) -> bytes:
    """The TMP (TS) file that holds `template`; TmpError names what the format can't hold."""
    tile_size = (template.tile_width, template.tile_height)
    _check_diamond(*tile_size)
    if len(template.cells) != template.columns * template.rows:
        raise TmpError(f"{len(template.cells)} cells for {template.columns}x{template.rows}")

    header = _HEADER.pack(template.columns, template.rows, *tile_size)
    index = bytearray()
    tiles = bytearray()
    tiles_start = _HEADER.size + len(template.cells) * _OFFSET.size
    for i, tile in enumerate(template.cells):
        if tile is None:
            index += _OFFSET.pack(0)
            continue

        v, u = divmod(i, template.columns)
        index += _OFFSET.pack(tiles_start + len(tiles))
        tiles += _tile_data(tile, tile_size, (u, v))
    return header + bytes(index + tiles)


def _tile_data(tile: TmpTile, tile_size: tuple[int, int], cell: tuple[int, int]) -> bytes:
    """A tile's header, the pixels and depths of its diamond, and those of its extra image if it needs one."""
    _check_planes(tile, tile_size, cell)
    tile_width, tile_height = tile_size
    u, v = cell
    x, y = (u - v) * tile_width // 2, (u + v) * tile_height // 2
    spans = diamond_spans(tile_size, (tile.left, tile.top, tile.width, tile.height))
    diamond = b"".join(plane[at : at + row] for plane in (tile.pixels, tile.depth) for at, row in spans)
    depth_offset = _TILE_HEADER.size + len(diamond) // 2

    pixels, depth = _blank_rows(tile.pixels, spans, 0), _blank_rows(tile.depth, spans, 0)
    deepest = max(depth)
    if deepest >= _IGNORED_DEPTH:
        raise TmpError(f"cell {u},{v}: a depth of {deepest} outside the diamond, not below {_IGNORED_DEPTH}")

    has_extra = (tile.width, tile.height) != tile_size or any(pixels) or any(depth)
    extra = b""
    offsets = (0, depth_offset, 0)
    rectangle = (0, 0, 0, 0)
    if has_extra:
        extra = pixels + _blank_rows(tile.depth, spans, _IGNORED_DEPTH)
        extra_offset = _TILE_HEADER.size + len(diamond)
        offsets = (extra_offset, depth_offset, extra_offset + len(pixels))
        rectangle = (x + tile.left, y + tile.top, tile.width, tile.height)
    kinds = (tile.height_level, tile.terrain_type, tile.ramp_type)
    return _TILE_HEADER.pack(x, y, *offsets, *rectangle, has_extra, *kinds) + diamond + extra


def _check_planes(tile: TmpTile, tile_size: tuple[int, int], cell: tuple[int, int]) -> None:
    """Raise TmpError unless the tile's bounds hold the diamond and its planes fill its bounds."""
    where = f"cell {cell[0]},{cell[1]}: "
    right, bottom = tile.left + tile.width, tile.top + tile.height
    if tile.left > 0 or tile.top > 0 or right < tile_size[0] or bottom < tile_size[1]:
        raise TmpError(f"{where}its bounds don't hold the diamond")
    for name, plane in (("pixels", tile.pixels), ("depths", tile.depth)):
        if len(plane) != tile.width * tile.height:
            raise TmpError(f"{where}{len(plane)} {name} for {tile.width}x{tile.height}")


def _blank_rows(plane: bytes, spans: Spans, blank: int) -> bytes:
    """A tile's plane with `blank` all over the diamond's rows."""
    rest = bytearray(plane)
    for at, row in spans:
        rest[at : at + row] = bytes([blank]) * row
    return bytes(rest)
