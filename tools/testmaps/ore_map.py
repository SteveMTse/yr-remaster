"""Lay resources on rectangles of an OpenRA map.

A self-checking test map for a harvester needs ore to gather, and the test maps start from upstream's blank
map, which has none. The tool gives every cell of one or more rectangles the same resource type and density
(the RA2 world's ore at its greatest density by default) and copies every other byte of ``map.bin`` unchanged.

    python tools/testmaps/ore_map.py map.bin ored.bin --rect 10 2 18 8 --density 8
"""

from __future__ import annotations

import struct
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

from map_cells import MapBinError, cells_count, map_index, read_header, rectangle, tool_parser

# The RA2 world's resource layer's ore and its greatest density there.
_DEFAULT_TYPE = 1
_DEFAULT_DENSITY = 12
# A cell stores its type and its density in one byte each.
_MAX_BYTE = 0xFF


def lay(data: bytes, cells: Iterable[tuple[int, int]], resource_type: int, density: int) -> bytes:
    """Return a copy of ``data`` whose resources at every cell are ``(resource_type, density)``."""
    if not 0 <= resource_type <= _MAX_BYTE:
        raise MapBinError(f"resource type {resource_type} doesn't fit a cell, which holds 0 to {_MAX_BYTE}")
    if not 0 <= density <= _MAX_BYTE:
        raise MapBinError(f"density {density} doesn't fit a cell, which holds 0 to {_MAX_BYTE}")
    header = read_header(data)
    if header.resources_offset == 0:
        raise MapBinError("the map has no resources layer")
    needed = header.resources_offset + 2 * header.width * header.height
    if len(data) < needed:
        raise MapBinError(
            f"map data too short for its {header.width}x{header.height} resources: "
            f"{len(data)} bytes, need {needed}"
        )

    out = bytearray(data)
    for x, y in cells:
        offset = header.resources_offset + 2 * map_index(header, x, y)
        struct.pack_into("<BB", out, offset, resource_type, density)
    return bytes(out)


def main(argv: Sequence[str] | None = None) -> int:
    """Lay resources on the rectangles given on the command line; return a process exit code."""
    parser = tool_parser(
        "ore_map.py",
        "Lay resources on rectangles of an OpenRA map.",
        "a rectangle of cells to lay resources on, of which there may be several",
        several=True,
    )
    parser.add_argument(
        "--type", type=int, default=_DEFAULT_TYPE, help=f"resource type (default {_DEFAULT_TYPE})"
    )
    parser.add_argument(
        "--density", type=int, default=_DEFAULT_DENSITY, help=f"density (default {_DEFAULT_DENSITY})"
    )
    args = parser.parse_args(argv)

    try:
        given = [cell for rect in args.rect for cell in rectangle(*rect)]
        cells: list[tuple[int, int]] = list(dict.fromkeys(given))
        laid = lay(Path(args.source).read_bytes(), cells, args.type, args.density)
        verb = "would lay" if args.dry_run else "laid"
        if not args.dry_run:
            Path(args.output).write_bytes(laid)
        print(f"{verb} {cells_count(len(cells))} of {args.source} into {args.output}")
    except (MapBinError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
