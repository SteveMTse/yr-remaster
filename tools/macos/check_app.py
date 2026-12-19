"""Checks that a packaged app holds all it needs but macOS itself, and none of the original game's archives.

    python3 tools/macos/check_app.py "build/YR Remaster.app"

An app is checked before it is signed, because a trial run on the Mac that built it hides what is wrong: a
library is found where the build left it, code for Intel runs under Rosetta, and without its Metal renderer
the game draws with OpenGL. Each problem is a line on standard error, and the exit code is then 1. The app's
code is read only once its files are right. Like building the app, that needs Xcode's command-line tools.
"""

from __future__ import annotations

import argparse
import pathlib
import plistlib
import re
import subprocess
import sys
from collections.abc import Iterator, Sequence

INFO = pathlib.Path("Contents/Info.plist")
PROGRAMS = pathlib.Path("Contents/MacOS")
ASSEMBLIES = PROGRAMS / "arm64"
MODS = pathlib.Path("Contents/Resources/mods")
# The parts that the engine's launcher, its host and the game load by name: without one of them the game
# doesn't start, or draws with OpenGL. The first four are code, whatever the file looks like.
CODE = (
    PROGRAMS / "Launcher",
    PROGRAMS / "game-host",
    ASSEMBLIES / "libhostfxr.dylib",
    ASSEMBLIES / "libyrmetal.dylib",
)
PARTS = (
    INFO,
    *CODE,
    PROGRAMS / "apphost-arm64",
    ASSEMBLIES / "OpenRA.dll",
    ASSEMBLIES / "OpenRA.Platforms.Metal.dll",
    ASSEMBLIES / "yrmetal" / "common.metal",
)
ORIGINAL_ARCHIVES = {".mix", ".mmx", ".yro", ".bag", ".idx", ".bik", ".csf"}
SYSTEM_FOLDERS = ("/usr/lib/", "/System/Library/")
# How a file of 64-bit code starts, and the two kinds that hold code for several processors.
CODE_MARKS = (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf")
# The load commands in otool's listing that name a file or a folder.
NAMED = re.compile(r"^ *cmd (LC_\w+)\n *cmdsize \d+\n *(?:name|path) (.+) \(offset \d+\)$", re.MULTILINE)


def missing_parts(app: pathlib.Path) -> Iterator[pathlib.Path]:
    """The parts that the app lacks, the mod among them that its Info.plist has the launcher start."""
    parts = list(PARTS)
    if (app / INFO).is_file():
        parts.append(MODS / plistlib.loads((app / INFO).read_bytes())["ModId"] / "mod.yaml")
    for part in parts:
        if not (app / part).is_file():
            yield part


def original_archives(app: pathlib.Path) -> Iterator[pathlib.Path]:
    """The original game's archives in the app, known by their extensions."""
    for path in sorted(app.rglob("*")):
        if path.suffix.lower() in ORIGINAL_ARCHIVES:
            yield path.relative_to(app)


def code_files(app: pathlib.Path) -> Iterator[pathlib.Path]:
    """The app's programs and libraries, known by how they start: a program has no extension."""
    for path in sorted((app / PROGRAMS).rglob("*")):
        if path.is_file():
            with path.open("rb") as file:
                if path.relative_to(app) in CODE or file.read(4) in CODE_MARKS:
                    yield path


def load_commands(binary: pathlib.Path) -> list[tuple[str, str]]:
    """The files and folders that a binary's arm64 code names, each after the kind of command naming it."""
    command = ["/usr/bin/otool", "-arch", "arm64", "-l", str(binary)]
    # Without such code otool fails for a file made for several processors and prints nothing for one made for
    # a single processor, so an empty listing is what tells.
    listing = subprocess.run(command, check=False, stdout=subprocess.PIPE, text=True)  # noqa: S603
    return NAMED.findall(listing.stdout)


def in_app(app: pathlib.Path, binary: pathlib.Path, library: str, rpaths: Sequence[str]) -> bool:
    """Whether the library that a binary of the app loads by this name is found inside the app."""
    for rpath in rpaths if library.startswith("@rpath/") else ("",):
        name = library.replace("@rpath", rpath)
        name = name.replace("@loader_path", str(binary.parent))
        name = name.replace("@executable_path", str(app / PROGRAMS))
        path = pathlib.Path(name).resolve()
        if path.is_file() and path.is_relative_to(app):
            return True
    return False


def code_problems(app: pathlib.Path, binary: pathlib.Path) -> Iterator[str]:
    """What would keep one of the app's programs or libraries from loading."""
    commands = load_commands(binary)
    if not commands:
        yield "has no code for Apple silicon"
    rpaths = [name for kind, name in commands if kind == "LC_RPATH"]
    for kind, library in commands:
        # LC_ID_DYLIB is the library's own name, which may harmlessly be a path on the machine that built it.
        if not kind.endswith("_DYLIB") or kind == "LC_ID_DYLIB" or library.startswith(SYSTEM_FOLDERS):
            continue
        if not in_app(app, binary, library, rpaths):
            yield f"loads {library}, which the app doesn't hold"


def problems(app: pathlib.Path) -> list[str]:
    """Everything that is wrong with the app, a line each."""
    found = [f"{part} is missing" for part in missing_parts(app)]
    found += [
        f"{path} is one of the original game's archives, which each player installs"
        for path in original_archives(app)
    ]
    if not found:
        for binary in code_files(app):
            found += [f"{binary.relative_to(app)} {problem}" for problem in code_problems(app, binary)]
    return found


def main(argv: Sequence[str] | None = None) -> int:
    """Check the app and report what is wrong with it."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("app", type=pathlib.Path, help="the app to check")
    found = problems(parser.parse_args(argv).app.resolve())
    for problem in found:
        print(f"check_app: {problem}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
