#!/usr/bin/env python3
"""Decide what device-test.sh's ImportTests keeps of the game's files, and check its copies (D-304).

The import's test takes the archives that the import installs out of the game's Documents. A Mac can't
take one file out of an app on an iPhone or iPad: devicectl's removal empties the app's whole container
(D-281). So the script keeps the rest of Documents on the Mac, copies that back as the whole of Documents,
and later copies the archives back from the game's folder. This tool reads yr-content's packages for the
archives, and devicectl's listing of the game's Documents (`devicectl device info files --json-output`) for
what to keep, and checks each copy against a listing, file by file and by size. On a simulator a folder
stands in for a listing.

  archives MOD_YAML                    the archives: what yr-content's required packages test for
  keep LISTING ARCHIVE...              what to copy from the device to keep Documents but the archives
  compare LISTING FOLDER [PATH...]     the paths that the listing, but for those given, and the folder
                                       don't hold alike
  sources LISTING ORIGINAL ARCHIVE...  the archives that the game's folder doesn't hold as the device does

Each prints paths below Documents, one a line.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from collections.abc import Collection, Iterable, Mapping
from typing import Any

EXIT_OK = 0
EXIT_DIFFERENT = 1
EXIT_ERROR = 2

# The engine's name for the folder of the app's data, which is Documents on iOS.
SUPPORT_DIR = "^SupportDir|"
PACKAGE = "\t\tContentPackage@"
PACKAGE_FIELD = "\t\t\t"
# MiniYaml's comment: from a # that no backslash escapes to the end of the line.
COMMENT = re.compile(r"(?<!\\)#")


class StageError(Exception):
    """A file that the tool can't read as device-test.sh expects it."""


def required_test_files(lines: Iterable[str]) -> list[str]:
    """The paths below Documents of the files that the required packages of a mod.yaml's ModContent test for.

    A package is a `ContentPackage@` block two tabs deep, whose fields are the lines one tab deeper. A blank
    line or a deeper line leaves the block open; any other line ends it. The engine looks for a test file in
    the folder that its root names: each must be in the app's data, where the import puts it.
    """
    packages: list[dict[str, str]] = []
    package: dict[str, str] | None = None
    for line in lines:
        if line.startswith(PACKAGE):
            package = {}
            packages.append(package)
        elif package is not None and (not line.strip() or line.startswith(PACKAGE_FIELD)):
            if line.strip() and not line.startswith(PACKAGE_FIELD + "\t"):
                key, _, value = line.strip().partition(":")
                package[key] = COMMENT.split(value, maxsplit=1)[0].strip()
        else:
            package = None

    paths = []
    for fields in packages:
        if fields.get("Required", "").lower() != "true":
            continue
        for path in (item.strip() for item in fields.get("TestFiles", "").split(",")):
            if not path:
                continue
            if not path.startswith(SUPPORT_DIR):
                raise StageError(f"{path} isn't in the app's data, as {SUPPORT_DIR} would put it")
            paths.append(path.removeprefix(SUPPORT_DIR))
    return paths


def listed_files(listing: Any) -> dict[str, int]:
    """The files of a devicectl listing of a folder, by their paths in it, with their sizes in bytes."""
    try:
        return {
            str(entry["relativePath"]): int(entry["metadata"]["size"])
            for entry in listing["result"]["files"]
            if not entry["resources"]["isDirectory"]
        }
    except (KeyError, TypeError, ValueError) as err:
        raise StageError(f"not a listing of devicectl's: {err!r}") from err


def folder_files(folder: pathlib.Path) -> dict[str, int]:
    """The files below a folder, hidden ones too, by their paths in it, with their sizes in bytes."""
    if not folder.is_dir():
        raise StageError(f"{folder} isn't a folder")
    return {
        path.relative_to(folder).as_posix(): path.stat().st_size
        for path in folder.rglob("*")
        if path.is_file()
    }


def read_files(path: pathlib.Path) -> dict[str, int]:
    """The files that a listing names, or on a simulator those of the folder that stands in for it."""
    if path.is_dir():
        return folder_files(path)
    try:
        with path.open(encoding="utf-8") as listing:
            return listed_files(json.load(listing))
    except (OSError, json.JSONDecodeError) as err:
        raise StageError(f"{path} can't be read as a listing: {err}") from err


def entries_to_keep(files: Mapping[str, int], archives: Collection[str]) -> list[str]:
    """What to copy from a device to keep the game's Documents, all but the archives.

    An entry of Documents goes whole, in one copy, unless an archive lies below it: then its own entries go
    the same way, and the archives stay behind. So a folder of many files, as `Content/yr-hd` holds one a
    sprite, takes one copy. An empty folder goes nowhere, as devicectl won't copy one to where nothing is
    yet: the game makes the folders that it uses.
    """
    archive_folders = {
        "/".join(parts[:depth])
        for parts in (archive.split("/") for archive in archives)
        for depth in range(1, len(parts))
    }
    entries = set()
    for path in files:
        if path in archives:
            continue
        parts = path.split("/")
        depth = 1
        while depth < len(parts) and "/".join(parts[:depth]) in archive_folders:
            depth += 1
        entries.add("/".join(parts[:depth]))
    return sorted(entries)


def differing(on_device: Mapping[str, int], in_folder: Mapping[str, int]) -> list[str]:
    """The paths that the two don't hold alike: in one and not the other, or of another size."""
    return sorted(
        path for path in on_device.keys() | in_folder.keys() if on_device.get(path) != in_folder.get(path)
    )


def unmatched_sources(
    on_device: Mapping[str, int], original: pathlib.Path, archives: Iterable[str]
) -> list[str]:
    """The archives that the game's folder can't put back as the device has them.

    The folder holds each by its name alone. One that it doesn't hold, or holds at another size than the
    device's copy, would leave the device without its own after the test. An archive that the device lacks
    may come from any copy of the folder's.
    """
    unmatched = []
    for archive in archives:
        source = original / pathlib.PurePosixPath(archive).name
        if not source.is_file() or (archive in on_device and on_device[archive] != source.stat().st_size):
            unmatched.append(archive)
    return unmatched


def run(args: argparse.Namespace) -> tuple[list[str], bool]:
    """The command's lines, and whether they are differences, which fail the command."""
    if args.command == "archives":
        try:
            with args.mod_yaml.open(encoding="utf-8") as mod_yaml:
                paths = required_test_files(mod_yaml)
        except OSError as err:
            raise StageError(f"{args.mod_yaml} can't be read: {err}") from err
        if not paths:
            raise StageError(f"{args.mod_yaml} names no file that a required package tests for")
        return paths, False
    if args.command == "keep":
        return entries_to_keep(read_files(args.listing), set(args.archives)), False
    if args.command == "compare":
        left_out = set(args.left_out)
        on_device = {path: size for path, size in read_files(args.listing).items() if path not in left_out}
        return differing(on_device, folder_files(args.folder)), True
    return unmatched_sources(read_files(args.listing), args.original, args.archives), True


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point.

    Returns the exit code: 0 ok; 1 when compare or sources finds a difference, which it prints; 2 on a file
    that can't be read as the command expects.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    archives = commands.add_parser(
        "archives", help="the archives that yr-content's required packages test for"
    )
    archives.add_argument("mod_yaml", type=pathlib.Path, help="yr-content's mod.yaml")
    keep = commands.add_parser("keep", help="what to copy from the device to keep Documents but the archives")
    keep.add_argument("listing", type=pathlib.Path, help="devicectl's listing of the game's Documents")
    keep.add_argument("archives", nargs="*", help="the archives, as the archives command prints them")
    compare = commands.add_parser("compare", help="the paths that a listing and a folder don't hold alike")
    compare.add_argument("listing", type=pathlib.Path, help="a listing of the game's Documents, or a folder")
    compare.add_argument("folder", type=pathlib.Path, help="the folder that should hold the same files")
    compare.add_argument("left_out", nargs="*", help="paths of the listing's that the folder needn't hold")
    sources = commands.add_parser(
        "sources", help="the archives that the game's folder doesn't hold as the device"
    )
    sources.add_argument("listing", type=pathlib.Path, help="a listing of the game's Documents, or a folder")
    sources.add_argument(
        "original", type=pathlib.Path, help="the game's folder, which holds each archive by name"
    )
    sources.add_argument("archives", nargs="+", help="the archives, as the archives command prints them")
    args = parser.parse_args(argv)

    try:
        lines, are_differences = run(args)
    except StageError as err:
        print(f"import_stage: {err}", file=sys.stderr)
        return EXIT_ERROR

    if lines:
        print("\n".join(lines))
    return EXIT_DIFFERENT if are_differences and lines else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
