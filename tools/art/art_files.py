#!/usr/bin/env python3
"""Lists every art file that a mod's sequences and tilesets name, and where they name it, so that the HD
batch knows its jobs and a person can give each file its palettes (docs/design/hd-art.md, "The batch").

It reads YAML only, never the art. Inheritance isn't resolved: a file is listed under the node that names it.
Some of the YAML is written by the art importer, so run `make import` first.

Example:
    python3 tools/art/art_files.py --mod yr

writes generated/art/files.json, a list of objects with `file`, `where`, `tileset` and `kind`, and prints how
many files there are of each kind.

Exit codes: 0, the list is written; 1, a file is missing or says something this tool can't list; 2, the output
would go where git could track it.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "import"))

from content_spec import ContentSpecError, YamlNode, parse_miniyaml
from output_paths import OutputPathError, check_output_path, write_bytes_atomically
from text_files import TextFileError, read_utf8

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
KINDS = ("sprite", "terrain", "depth")
# The keys that name files by a pattern. No sequence uses them; the list would lack those files if one did.
PATTERNS = ("FilenamePattern", "TilesetFilenamesPattern")


@dataclass(frozen=True)
class ArtUse:
    """One line of YAML that names a file.

    `where` is `image.sequence` in a sequence file and the template's key in a tileset. `tileset` is None for
    a file that serves every tileset. `kind` is one of `KINDS`.
    """

    file: str
    where: str
    tileset: str | None
    kind: str


def sequence_uses(text: str, filename: str) -> list[ArtUse]:
    """The files that a sequence file's images name, in the file's order."""
    uses: list[ArtUse] = []
    for image in parse_miniyaml(text, filename):
        for sequence in image.children:
            if sequence.key == "Inherits" or sequence.key.startswith(("Inherits@", "-")):
                continue
            where = f"{image.key}.{sequence.key}"
            parts = [sequence, *(p for c in sequence.children if c.key == "Combine" for p in c.children)]
            for part in parts:
                uses.extend(_part_uses(part, where, filename))
    return uses


def _part_uses(part: YamlNode, where: str, filename: str) -> list[ArtUse]:
    """The files that a sequence, or one of the parts it combines, names itself."""
    uses: list[ArtUse] = []
    for node in part.children:
        if node.key in PATTERNS:
            raise ContentSpecError(f"{filename}:{node.line}: {node.key} is not supported")
        if node.key == "Filename":
            uses.append(ArtUse(_named_file(node, filename), where, None, "sprite"))
        elif node.key == "DepthSprite" and node.value:  # An empty one removes the depth sprite it inherits.
            uses.append(ArtUse(node.value, where, None, "depth"))
        elif node.key == "TilesetFilenames":
            uses.extend(ArtUse(_named_file(n, filename), where, n.key, "sprite") for n in node.children)
    return uses


def _named_file(node: YamlNode, filename: str) -> str:
    """The node's value, which must not be empty."""
    if not node.value:
        raise ContentSpecError(f"{filename}:{node.line}: {node.key} names no file")
    return node.value


def tileset_uses(text: str, filename: str) -> list[ArtUse]:
    """The files that a tileset's templates name, in the file's order."""
    nodes = parse_miniyaml(text, filename)
    tileset = next((node.value for node in _children(nodes, "General") if node.key == "Id"), None)
    if not tileset:
        raise ContentSpecError(f"{filename}: no tileset Id under General")

    uses: list[ArtUse] = []
    for template in _children(nodes, "Templates"):
        for node in template.children:
            kind = {"Images": "terrain", "DepthImages": "depth"}.get(node.key)
            if kind is None:
                continue
            names = [name.strip() for name in _named_file(node, filename).split(",")]
            if not all(names):
                raise ContentSpecError(f"{filename}:{node.line}: {node.key} names no file")
            uses.extend(ArtUse(name, template.key, tileset, kind) for name in names)
    return uses


def _children(nodes: list[YamlNode], key: str) -> list[YamlNode]:
    """The children of the first node with this key, none if there is no such node."""
    return next((node.children for node in nodes if node.key == key), [])


def mod_files(mods_dir: pathlib.Path, mod_id: str, section: str) -> list[pathlib.Path]:
    """The files that a section of a mod's `mod.yaml`, such as `Sequences`, lists as `<mod>|<path>`."""
    path = mods_dir / mod_id / "mod.yaml"
    entries = _children(parse_miniyaml(read_utf8(path), str(path)), section)
    if not entries:
        raise ContentSpecError(f"{path}: {section} lists no file")

    files: list[pathlib.Path] = []
    for entry in entries:
        package, bar, name = entry.key.partition("|")
        if not bar:
            raise ContentSpecError(f"{path}:{entry.line}: {entry.key} names no mod")
        files.append(mods_dir / package / name)
    return files


def by_file(uses: Iterable[ArtUse]) -> dict[str, list[ArtUse]]:
    """The uses of each file in their order, by its name, the names sorted.

    Two spellings of one name that differ in case alone are refused: the engine ignores case in its archives,
    but the file system of an iPhone doesn't.
    """
    grouped: dict[str, list[ArtUse]] = {}
    spelling: dict[str, str] = {}
    for use in uses:
        first = spelling.setdefault(use.file.lower(), use.file)
        if first != use.file:
            raise ContentSpecError(f"{first} and {use.file} are one file in two spellings")
        grouped.setdefault(use.file, []).append(use)
    return dict(sorted(grouped.items()))


def mod_uses(mod_id: str) -> dict[str, list[ArtUse]]:
    """Every use that the mod's sequences and tilesets make of a file, by file."""
    uses: list[ArtUse] = []
    for section, read in (("Sequences", sequence_uses), ("TileSets", tileset_uses)):
        for path in mod_files(REPO_ROOT / "mods", mod_id, section):
            uses.extend(read(read_utf8(path), str(path)))
    return by_file(uses)


def main(argv: Sequence[str] | None = None) -> int:
    """The command, which the module's docstring describes."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--mod", default="yr", help="the mod whose files to list (default: yr)")
    parser.add_argument(
        "--out",
        type=pathlib.Path,
        default=REPO_ROOT / "generated/art/files.json",
        help="the list to write (default: generated/art/files.json)",
    )
    args = parser.parse_args(argv)

    try:
        check_output_path(args.out, REPO_ROOT)
        files = mod_uses(args.mod)
        listing = json.dumps([asdict(use) for uses in files.values() for use in uses], indent=1)
        write_bytes_atomically(args.out, listing.encode("utf-8") + b"\n")
    except OutputPathError as error:
        print(error, file=sys.stderr)
        return 2
    except (ContentSpecError, OSError, TextFileError) as error:
        print(error, file=sys.stderr)
        return 1

    kinds = Counter(uses[0].kind for uses in files.values())
    print(f"{len(files)} files: {', '.join(f'{kinds[kind]} {kind}' for kind in KINDS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
