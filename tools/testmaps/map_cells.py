"""What the test-map tools share about an OpenRA ``map.bin``.

The self-checking test maps start from upstream's blank map, and each tool rewrites rectangles of its
cells. They all take the same command line, read the same header, turn isometric cells into map positions
and find a cell in a layer, which is done here once.
"""

from __future__ import annotations

import argparse
import struct
from dataclasses import dataclass

# The map.bin format this reads and the size of its header.
_FORMAT = 2
_HEADER_SIZE = 17
# Where a map.bin's tile layer starts, right after the header.
TILES_OFFSET = 17


class MapBinError(ValueError):
    """Raised when map data cannot be read, a rectangle is empty or a cell is off the map."""


@dataclass(frozen=True)
class MapHeader:
    """The parts of a ``map.bin`` header the test-map tools need."""

    width: int
    height: int
    heights_offset: int
    resources_offset: int


def tool_parser(
    prog: str, description: str, rect_help: str, *, several: bool = False
) -> argparse.ArgumentParser:
    """Return a command line with what every tool takes: two files, rectangles of cells and ``--dry-run``."""
    parser = argparse.ArgumentParser(prog=prog, description=description)
    parser.add_argument("source", help="the map.bin to read")
    parser.add_argument("output", help="where to write the changed map")
    parser.add_argument(
        "--rect",
        nargs=4,
        metavar=("X0", "Y0", "X1", "Y1"),
        type=int,
        required=True,
        action="append" if several else "store",
        help=f"{rect_help}, without the column X1 and the row Y1",
    )
    parser.add_argument("--dry-run", action="store_true", help="write nothing")
    return parser


def _truncating_div(a: int, b: int) -> int:
    """Divide ``a`` by ``b`` rounding toward zero, the way C# integer division does."""
    quotient = abs(a) // abs(b)
    return -quotient if (a < 0) != (b < 0) else quotient


def read_header(data: bytes) -> MapHeader:
    """Return the header of ``data``, which is a whole ``map.bin``'s first 17 bytes."""
    if len(data) < _HEADER_SIZE:
        raise MapBinError(f"map data too short for its header: {len(data)} bytes, need {_HEADER_SIZE}")
    fmt, width, height, tiles_offset, heights_offset, resources_offset = struct.unpack_from("<BHHIII", data)
    if fmt != _FORMAT:
        raise MapBinError(f"map format is {fmt}, expected {_FORMAT}")
    if tiles_offset != TILES_OFFSET:
        raise MapBinError(f"tiles offset is {tiles_offset}, expected {TILES_OFFSET}")
    return MapHeader(
        width=width, height=height, heights_offset=heights_offset, resources_offset=resources_offset
    )


def cell_to_map(x: int, y: int) -> tuple[int, int]:
    """Return the map position ``(u, v)`` of the isometric cell ``(x, y)``."""
    return (_truncating_div(x - y, 2), x + y)


def rectangle(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    """Return the cells with ``x0 <= x < x1`` and ``y0 <= y < y1``, ordered by ``y`` then ``x``."""
    if x1 <= x0:
        raise MapBinError(f"the rectangle is empty: x1 ({x1}) must be greater than x0 ({x0})")
    if y1 <= y0:
        raise MapBinError(f"the rectangle is empty: y1 ({y1}) must be greater than y0 ({y0})")
    return [(x, y) for y in range(y0, y1) for x in range(x0, x1)]


def cells_count(count: int) -> str:
    """Return ``count`` cells in words, as the tools report how many they changed: "1 cell", "3 cells"."""
    return f"{count} cell" if count == 1 else f"{count} cells"


def map_index(header: MapHeader, x: int, y: int) -> int:
    """Return the place of the cell ``(x, y)`` in a layer, which stores each column ``u`` in turn."""
    # A cell one step left of the map rounds to the position of one that is on it: (0, 1) to that of (1, 0).
    if x < y:
        raise MapBinError(f"cell ({x}, {y}) lies left of the map, where no x is less than its y")
    u, v = cell_to_map(x, y)
    if not (u < header.width and 0 <= v < header.height):
        raise MapBinError(
            f"cell ({x}, {y}) is map position ({u}, {v}), outside the {header.width}x{header.height} map"
        )
    return u * header.height + v
