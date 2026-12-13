"""Turn a rectangle of an OpenRA map into open water.

A self-checking test map for a ship needs water under its hull, and the test maps start from
upstream's blank map, which has none. The tool gives one rectangle of cells a single template (one-cell
open water by default) and copies every other byte of ``map.bin`` unchanged, the cells' heights included.

    python tools/testmaps/flood_map.py map.bin flooded.bin --rect 2 3 10 9 --template 322
"""

from __future__ import annotations

import argparse
import struct
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

# The map.bin format this reads, and where its tiles start.
_FORMAT = 2
_TILES_OFFSET = 17
# The temperate tileset's one-cell open water, which the test maps' tileset has.
_DEFAULT_TEMPLATE = 322
# A tile stores its template in two bytes.
_MAX_TEMPLATE = 0xFFFF


class FloodError(ValueError):
    """Raised when a map cannot be flooded: a bad header, short data, a cell off the map or a bad template."""


def _truncating_div(a: int, b: int) -> int:
    """Divide ``a`` by ``b`` rounding toward zero, the way C# integer division does."""
    quotient = abs(a) // abs(b)
    return -quotient if (a < 0) != (b < 0) else quotient


def cell_to_map(x: int, y: int) -> tuple[int, int]:
    """Return the map position ``(u, v)`` of the isometric cell ``(x, y)``."""
    return (_truncating_div(x - y, 2), x + y)


def rectangle(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    """Return the cells with ``x0 <= x < x1`` and ``y0 <= y < y1``, ordered by ``y`` then ``x``."""
    if x1 <= x0:
        raise FloodError(f"the rectangle is empty: x1 ({x1}) must be greater than x0 ({x0})")
    if y1 <= y0:
        raise FloodError(f"the rectangle is empty: y1 ({y1}) must be greater than y0 ({y0})")
    return [(x, y) for y in range(y0, y1) for x in range(x0, x1)]


def flood(data: bytes, cells: Iterable[tuple[int, int]], template: int) -> bytes:
    """Return a copy of ``data`` whose tile at every cell is ``(template, 0)``."""
    if not 0 <= template <= _MAX_TEMPLATE:
        raise FloodError(f"template {template} doesn't fit a tile, which holds 0 to {_MAX_TEMPLATE}")
    if len(data) < _TILES_OFFSET:
        raise FloodError(f"map data too short for its header: {len(data)} bytes, need {_TILES_OFFSET}")
    fmt = data[0]
    if fmt != _FORMAT:
        raise FloodError(f"map format is {fmt}, expected {_FORMAT}")
    width, height = struct.unpack_from("<HH", data, 1)
    tiles_offset = struct.unpack_from("<I", data, 5)[0]
    if tiles_offset != _TILES_OFFSET:
        raise FloodError(f"tiles offset is {tiles_offset}, expected {_TILES_OFFSET}")
    needed = _TILES_OFFSET + 3 * width * height
    if len(data) < needed:
        raise FloodError(
            f"map data too short for its {width}x{height} tiles: {len(data)} bytes, need {needed}"
        )

    out = bytearray(data)
    for x, y in cells:
        u, v = cell_to_map(x, y)
        if not (0 <= u < width and 0 <= v < height):
            raise FloodError(f"cell ({x}, {y}) is map position ({u}, {v}), outside the {width}x{height} map")
        struct.pack_into("<HB", out, _TILES_OFFSET + 3 * (u * height + v), template, 0)
    return bytes(out)


def main(argv: Sequence[str] | None = None) -> int:
    """Flood the rectangle given on the command line; return a process exit code."""
    parser = argparse.ArgumentParser(
        prog="flood_map.py", description="Turn a rectangle of an OpenRA map into open water."
    )
    parser.add_argument("source", help="the map.bin to read")
    parser.add_argument("output", help="where to write the flooded map")
    parser.add_argument(
        "--rect",
        nargs=4,
        metavar=("X0", "Y0", "X1", "Y1"),
        type=int,
        required=True,
        help="the rectangle of cells to flood",
    )
    parser.add_argument(
        "--template", type=int, default=_DEFAULT_TEMPLATE, help=f"tile template (default {_DEFAULT_TEMPLATE})"
    )
    parser.add_argument("--dry-run", action="store_true", help="write nothing")
    args = parser.parse_args(argv)

    try:
        cells = rectangle(*args.rect)
        flooded = flood(Path(args.source).read_bytes(), cells, args.template)
        verb = "would flood" if args.dry_run else "flooded"
        if not args.dry_run:
            Path(args.output).write_bytes(flooded)
        print(f"{verb} {len(cells)} cells of {args.source} into {args.output}")
    except (FloodError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
