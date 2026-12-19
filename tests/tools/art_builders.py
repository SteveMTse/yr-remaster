"""Builds synthetic files in the game's 2D art formats, for the tests of tools/art.

The tests never read the game's own files: every sprite, template and palette they decode is made
here, byte by byte, from docs/design/classic-art-formats.md.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence
from dataclasses import dataclass

SHP_HEADER = struct.Struct("<4H")
SHP_FRAME_HEADER = struct.Struct("<4HB11xI")
TMP_HEADER = struct.Struct("<IIii")
TMP_TILE_HEADER = struct.Struct("<5i4iIBBB9x")


@dataclass(frozen=True)
class ShpFrameSpec:
    """A frame to write: its rectangle on the canvas, its rows of palette indices and its format.

    `rows` must hold `height` rows of `width` indices each. `format` 0, 1, 2 or 3 stores them as the
    spec says; `raw` replaces the stored data with these exact bytes, for malformed files.
    """

    x: int
    y: int
    width: int
    height: int
    rows: tuple[bytes, ...] = ()
    format: int = 3
    raw: bytes | None = None
    empty: bool = False


def rle_zero(row: bytes) -> bytes:
    """`row` in format 3's RLE-zero coding: each run of transparent pixels as 0 and its length."""
    out = bytearray()
    i = 0
    while i < len(row):
        if row[i] != 0:
            out.append(row[i])
            i += 1
            continue
        run = 0
        while i < len(row) and row[i] == 0 and run < 255:
            run += 1
            i += 1
        out += bytes((0, run))
    return bytes(out)


def frame_data(spec: ShpFrameSpec) -> bytes:
    """The stored bytes of `spec`'s rows in its format."""
    if spec.raw is not None:
        return spec.raw
    if spec.format in (0, 1):
        return b"".join(spec.rows)
    coded = spec.rows if spec.format == 2 else tuple(rle_zero(row) for row in spec.rows)
    return b"".join(struct.pack("<H", len(row) + 2) + row for row in coded)


def make_shp(canvas_width: int, canvas_height: int, frames: Sequence[ShpFrameSpec]) -> bytes:
    """An SHP (TS) file of `frames` on a canvas of the given size, the data after all the headers."""
    data_start = SHP_HEADER.size + SHP_FRAME_HEADER.size * len(frames)
    headers = bytearray(SHP_HEADER.pack(0, canvas_width, canvas_height, len(frames)))
    body = bytearray()
    for spec in frames:
        offset = 0 if spec.empty else data_start + len(body)
        headers += SHP_FRAME_HEADER.pack(spec.x, spec.y, spec.width, spec.height, spec.format, offset)
        if not spec.empty:
            body += frame_data(spec)
    return bytes(headers + body)


def make_pal(colours: Sequence[tuple[int, int, int]]) -> bytes:
    """A palette file of 6-bit levels: `colours` first, the rest of the 256 entries black."""
    levels = list(colours) + [(0, 0, 0)] * (256 - len(colours))
    return b"".join(bytes(colour) for colour in levels)


def diamond_widths(tile_width: int, tile_height: int) -> list[int]:
    """The width of each of the diamond's rows, as the spec gives them."""
    widths = []
    width = 4
    for j in range(tile_height):
        widths.append(width)
        width += 4 if j < tile_height // 2 - 1 else -4
    assert sum(widths) == tile_width * tile_height // 2
    return widths


@dataclass(frozen=True)
class TmpTileSpec:
    """A tile to write: the diamond's bytes in stored order, its depth, and optionally an extra image.

    `extra` and `extra_depth` hold `extra_width * extra_height` bytes, row by row; the extra's
    position is relative to the template's top-left, as the file stores it. The extra flag is set
    when the extra has an area, unless `extra_flag` says otherwise; `depth_offset` replaces the
    stored depth offset. Both are for malformed files.
    """

    diamond: bytes
    diamond_depth: bytes
    extra_x: int = 0
    extra_y: int = 0
    extra_width: int = 0
    extra_height: int = 0
    extra: bytes = b""
    extra_depth: bytes = b""
    height_level: int = 0
    terrain_type: int = 0
    ramp_type: int = 0
    depth_offset: int | None = None
    extra_flag: bool | None = None


def make_tmp(
    columns: int, rows: int, tile_width: int, tile_height: int, cells: Sequence[TmpTileSpec | None]
) -> bytes:
    """A TMP (TS) file of `columns` by `rows` cells; `cells` gives each cell row by row, None for empty."""
    assert len(cells) == columns * rows
    index_end = TMP_HEADER.size + 4 * len(cells)
    offsets: list[int] = []
    body = bytearray()
    for cell in cells:
        if cell is None:
            offsets.append(0)
            continue
        offsets.append(index_end + len(body))
        diamond_size = tile_width * tile_height // 2
        has_extra = cell.extra_width > 0 and cell.extra_height > 0
        extra_flag = has_extra if cell.extra_flag is None else cell.extra_flag
        depth_offset = TMP_TILE_HEADER.size + diamond_size if cell.depth_offset is None else cell.depth_offset
        body += TMP_TILE_HEADER.pack(
            0,
            0,
            TMP_TILE_HEADER.size + 2 * diamond_size,
            depth_offset,
            TMP_TILE_HEADER.size + 2 * diamond_size + cell.extra_width * cell.extra_height,
            cell.extra_x,
            cell.extra_y,
            cell.extra_width,
            cell.extra_height,
            1 if extra_flag else 0,
            cell.height_level,
            cell.terrain_type,
            cell.ramp_type,
        )
        body += cell.diamond + cell.diamond_depth
        if has_extra:
            body += cell.extra + cell.extra_depth
    header = TMP_HEADER.pack(columns, rows, tile_width, tile_height)
    return header + b"".join(struct.pack("<I", offset) for offset in offsets) + bytes(body)
