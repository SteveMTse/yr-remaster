#!/usr/bin/env python3
"""Estimates the texture memory that a mod's sprites and terrain take in each of its tilesets: as the classic
art, and as HD art of two and of four times its size in the same palettes, before anything is upscaled
(docs/design/hd-art.md, "Memory").

The classic sprites are counted by the engine, whose utility writes out the sheets that it packs them on:
those of every sequence of the mod, whatever a map uses. The terrain is counted here, from the sizes of its
tiles (sheet_memory.py), as the engine has no such command for it. So build the engine first, and run
`make import`, which writes some of the sequences.

Example:
    python3 tools/art/art_memory.py --mod yr

prints the table.

Exit codes: 0, the table is printed; 1, the art can't be listed, extracted or counted; 2, the engine isn't
built.
"""

from __future__ import annotations

import argparse
import pathlib
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "import"))

from art_files import mod_files, tileset_uses
from content_spec import ContentSpecError, parse_miniyaml
from extract_game_files import ExtractError, extract, run_utility
from sheet_memory import BYTES_PER_TEXEL, sheets_for_planes, sheets_needed
from text_files import read_utf8
from tmp_ts import TmpError, read_tmp

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCALES = (1, 2, 4)
# The width and height of a sheet of sprites in a mod that doesn't set them (DefaultSpriteSequence.cs).
SPRITE_SHEET = 2048
# What the engine draws for a tile that a tileset lacks, the last on its sheets (DefaultTileCache.cs).
MISSING_TILE = (1, 1)
PALETTE_BYTES = 768
MEBIBYTE = 1 << 20

Size = tuple[int, int]


@dataclass(frozen=True)
class Tileset:
    """A tileset's id, the size of its sheets, and its terrain files in the order the engine loads them."""

    name: str
    sheet: int
    files: tuple[str, ...]


def read_tileset(text: str, filename: str) -> Tileset:
    """The tileset that a file describes."""
    uses = [use for use in tileset_uses(text, filename) if use.kind == "terrain"]
    general = next((node.children for node in parse_miniyaml(text, filename) if node.key == "General"), [])
    sheet = next((node.value for node in general if node.key == "SheetSize"), None)
    if not uses or not uses[0].tileset or sheet is None or not sheet.isdecimal():
        raise ContentSpecError(f"{filename}: it names no terrain, or no SheetSize under General")
    return Tileset(uses[0].tileset, int(sheet), tuple(use.file for use in uses))


def sprite_sheet(text: str, filename: str) -> int:
    """The width and height of a sheet of sprites, in a mod whose `mod.yaml` this is."""
    nodes = parse_miniyaml(text, filename)
    settings = next((node.children for node in nodes if node.key == "SpriteSequenceFormat"), [])
    size = next((node.value for node in settings if node.key == "IndexedSheetSize"), str(SPRITE_SHEET))
    if size is None or not size.isdecimal():
        raise ContentSpecError(f"{filename}: IndexedSheetSize is not a number of texels")
    return int(size)


def sprite_planes(folder: pathlib.Path) -> int:
    """How many planes the classic sprites fill, by the files that `--dump-sequence-sheets` wrote: one for
    each plane, `<sheet>.<channel>.png`, and `<sheet>.png` for a sheet in full colour, which no classic sprite
    is on."""
    return sum(1 for _ in folder.glob("*.*.png"))


def sprite_memory(planes: int, scale: int, sheet: int) -> int:
    """The bytes of texture that sprites which fill so many planes of sheets of `sheet` by `sheet` texels take
    at the scale, on sheets as much larger as they are, where they fit as before."""
    return sheets_for_planes(planes) * (sheet * scale) ** 2 * BYTES_PER_TEXEL


def tile_sizes(data: bytes) -> list[Size]:
    """The width and height that each cell of a terrain file takes on a sheet, an empty one none."""
    return [(0, 0) if tile is None else (tile.width, tile.height) for tile in read_tmp(data).cells]


def terrain_memory(sizes: Sequence[Size], scale: int, sheet: int) -> int:
    """The bytes of texture that tiles of these classic sizes take at the scale, on sheets of `sheet` by
    `sheet` texels. The engine packs each tile and then its depths, which are as large."""
    packed = [(width * scale, height * scale) for width, height in sizes for _ in range(2)]
    return sheets_needed([*packed, MISSING_TILE], sheet) * sheet**2 * BYTES_PER_TEXEL


def table_rows(tileset: Tileset, planes: int, sprite_sheet: int, sizes: Sequence[Size]) -> list[str]:
    """The Markdown table's rows for a tileset, whose sprites fill so many planes of sheets of that size and
    whose tiles have these sizes."""
    taken = {
        "sprites": [sprite_memory(planes, scale, sprite_sheet) for scale in SCALES],
        "terrain": [terrain_memory(sizes, scale, tileset.sheet) for scale in SCALES],
    }
    return [
        f"| {tileset.name} | {art} | {' | '.join(f'{memory // MEBIBYTE} MiB' for memory in at_scales)} |"
        for art, at_scales in taken.items()
    ]


def count(mod: str, tilesets: Sequence[Tileset], scratch: pathlib.Path, dotnet: str) -> list[str]:
    """The rows of every tileset. `scratch` is an empty folder that git ignores, as it is to hold the game's
    art."""
    description = REPO_ROOT / "mods" / mod / "mod.yaml"
    sheet = sprite_sheet(read_utf8(description), str(description))
    files = dict.fromkeys(file for tileset in tilesets for file in tileset.files)
    extract(REPO_ROOT, mod, list(files), scratch / "terrain", dotnet=dotnet)
    palette = scratch / "blank.pal"  # The command draws the sheets with it; only their number matters here.
    palette.write_bytes(bytes(PALETTE_BYTES))

    rows = []
    for tileset in tilesets:
        sheets = scratch / tileset.name
        sheets.mkdir()
        arguments = ["--dump-sequence-sheets", str(palette), tileset.name]
        run_utility(REPO_ROOT, mod, arguments, sheets, dotnet=dotnet)
        sizes: list[Size] = []
        for file in tileset.files:
            try:
                sizes += tile_sizes((scratch / "terrain" / file).read_bytes())
            except TmpError as error:
                raise ValueError(f"{file}: {error}") from error
        rows.extend(table_rows(tileset, sprite_planes(sheets), sheet, sizes))
    return rows


def main(argv: Sequence[str] | None = None) -> int:
    """The command, which the module's docstring describes."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--mod", default="yr", help="the mod whose art to count (default: yr)")
    parser.add_argument("--dotnet", default="dotnet", help="the dotnet command (default: dotnet)")
    args = parser.parse_args(argv)

    if not (REPO_ROOT / "engine" / "bin" / "OpenRA.Utility.dll").exists():
        print("art_memory: the engine is not built; run make first", file=sys.stderr)
        return 2

    generated = REPO_ROOT / "generated"
    generated.mkdir(exist_ok=True)
    try:
        tilesets = [
            read_tileset(read_utf8(path), str(path))
            for path in mod_files(REPO_ROOT / "mods", args.mod, "TileSets")
        ]
        with tempfile.TemporaryDirectory(dir=generated, prefix=".art-memory-") as scratch:
            rows = count(args.mod, tilesets, pathlib.Path(scratch), args.dotnet)
    except (ExtractError, OSError, ValueError) as error:
        print(f"art_memory: {error}", file=sys.stderr)
        return 1

    print("| Tileset | Art | " + " | ".join(f"x{scale}" for scale in SCALES) + " |")
    print("|---|---|" + "---:|" * len(SCALES))
    print("\n".join(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
