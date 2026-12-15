"""Turn a rectangle of an OpenRA map into open water.

A self-checking test map for a ship needs water under its hull, and the test maps start from upstream's blank
map, which has none. The tool gives one rectangle of cells a single template (one-cell open water by default)
and copies every other byte of ``map.bin`` unchanged, the cells' heights included.

    python tools/testmaps/flood_map.py map.bin flooded.bin --rect 2 3 10 9 --template 322
"""

from __future__ import annotations

import argparse
import struct
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

from map_cells import TILES_OFFSET, MapBinError, cells_count, map_index, read_header, rectangle

# The temperate tileset's one-cell open water, which the test maps' tileset has.
_DEFAULT_TEMPLATE = 322
# A tile stores its template in two bytes.
_MAX_TEMPLATE = 0xFFFF


class FloodError(MapBinError):
    """Raised for what only flooding refuses: a template outside 0 to 65535, or tiles cut short."""


def flood(data: bytes, cells: Iterable[tuple[int, int]], template: int) -> bytes:
    """Return a copy of ``data`` whose tile at every cell is ``(template, 0)``."""
    if not 0 <= template <= _MAX_TEMPLATE:
        raise FloodError(f"template {template} doesn't fit a tile, which holds 0 to {_MAX_TEMPLATE}")
    header = read_header(data)
    needed = TILES_OFFSET + 3 * header.width * header.height
    if len(data) < needed:
        raise FloodError(
            f"map data too short for its {header.width}x{header.height} tiles: "
            f"{len(data)} bytes, need {needed}"
        )

    out = bytearray(data)
    for x, y in cells:
        struct.pack_into("<HB", out, TILES_OFFSET + 3 * map_index(header, x, y), template, 0)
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
        print(f"{verb} {cells_count(len(cells))} of {args.source} into {args.output}")
    except (MapBinError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
