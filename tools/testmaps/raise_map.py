"""Raise a rectangle of an OpenRA map's cells to one height.

Upstream's blank map, from which the test maps start, is flat, and some cases need a cliff. Units drive up one
step and no more, so a rectangle two steps higher than its neighbours has one on every side. The tool copies
every other byte of ``map.bin`` unchanged, the cells' tiles included.

    python tools/testmaps/raise_map.py map.bin raised.bin --rect 10 2 18 8 --height 4
"""

from __future__ import annotations

import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

from map_cells import MapBinError, cells_count, map_index, read_header, rectangle, tool_parser

# The steps of height that the isometric maps know, the mod's `MapGrid.MaximumTerrainHeight`.
_MAX_HEIGHT = 16


class HeightError(MapBinError):
    """Raised for what only raising refuses: a height the maps don't know, or a map without its heights."""


def raise_cells(data: bytes, cells: Iterable[tuple[int, int]], height: int) -> bytes:
    """Return a copy of ``data`` whose every cell of ``cells`` lies ``height`` steps high."""
    if not 0 <= height <= _MAX_HEIGHT:
        raise HeightError(f"height {height} is outside the maps' 0 to {_MAX_HEIGHT}")
    header = read_header(data)
    if header.heights_offset == 0:
        raise HeightError("the map has no heights")
    needed = header.heights_offset + header.width * header.height
    if len(data) < needed:
        raise HeightError(
            f"map data too short for its {header.width}x{header.height} heights: "
            f"{len(data)} bytes, need {needed}"
        )

    out = bytearray(data)
    for x, y in cells:
        out[header.heights_offset + map_index(header, x, y)] = height
    return bytes(out)


def main(argv: Sequence[str] | None = None) -> int:
    """Raise the rectangle given on the command line; return a process exit code."""
    parser = tool_parser(
        "raise_map.py",
        "Raise a rectangle of an OpenRA map's cells to one height.",
        "the rectangle of cells to raise",
    )
    parser.add_argument(
        "--height",
        type=int,
        required=True,
        help=f"the cells' height, 0 to {_MAX_HEIGHT}; units drive up one step and no more",
    )
    args = parser.parse_args(argv)

    try:
        cells = rectangle(*args.rect)
        raised = raise_cells(Path(args.source).read_bytes(), cells, args.height)
        verb = "would raise" if args.dry_run else "raised"
        if not args.dry_run:
            Path(args.output).write_bytes(raised)
        print(f"{verb} {cells_count(len(cells))} of {args.source} to {args.height} into {args.output}")
    except (MapBinError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
