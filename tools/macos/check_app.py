"""Checks a packaged app for faults that a trial run on the Mac that built it hides, or doesn't explain.

    python3 tools/macos/check_app.py "build/YR Remaster.app"

There a library that the app lacks is found where the build left it, code for Intel runs under Rosetta, and
every file is the player's own. Without its renderer the game draws with OpenGL and says nothing. The faults:

- One of these is missing or empty: Info.plist, the launcher, the start script, the game's host, the .NET host
  library, the engine's native libraries, the assemblies of the game and those that our mods name, the Metal
  renderer with its library and shaders, the manifest of the mod that the app starts.
- The start script isn't platform/macos/start-game.sh, which asks for the Metal renderer.
- Not every account of the Mac can read the files, open the folders, and run the launcher, the script and the
  host.
- The app holds an archive of the original game, which each player installs.
- A program or library has no code for Apple silicon, needs a newer macOS than Info.plist names, or loads a
  library that neither the app nor macOS holds. These are looked for once the app has no other fault.

Each fault is a line on standard error, and the exit code is then 1. Like building the app, the check needs
Xcode's command-line tools.
"""

from __future__ import annotations

import argparse
import pathlib
import plistlib
import re
import subprocess
import sys
from collections.abc import Iterator, Sequence

START_SCRIPT_SOURCE = pathlib.Path(__file__).resolve().parents[2] / "platform" / "macos" / "start-game.sh"
INFO = pathlib.Path("Contents/Info.plist")
PROGRAMS = pathlib.Path("Contents/MacOS")
ASSEMBLIES = PROGRAMS / "arm64"
MODS = pathlib.Path("Contents/Resources/mods")
LAUNCHER = PROGRAMS / "Launcher"
HOST = PROGRAMS / "game-host"
START_SCRIPT = PROGRAMS / "apphost-arm64"
# These must be code, whatever the file looks like.
CODE = (
    LAUNCHER,
    HOST,
    ASSEMBLIES / "libhostfxr.dylib",
    ASSEMBLIES / "libyrmetal.dylib",
    ASSEMBLIES / "SDL2.dylib",
    ASSEMBLIES / "freetype6.dylib",
    ASSEMBLIES / "lua51.dylib",
    ASSEMBLIES / "soft_oal.dylib",
)
PARTS = (
    INFO,
    *CODE,
    START_SCRIPT,
    ASSEMBLIES / "OpenRA.dll",
    ASSEMBLIES / "OpenRA.Game.dll",
    ASSEMBLIES / "OpenRA.Mods.Common.dll",
    ASSEMBLIES / "OpenRA.Mods.Cnc.dll",
    ASSEMBLIES / "OpenRA.Mods.RA2.dll",
    ASSEMBLIES / "OpenRA.Mods.YR.dll",
    ASSEMBLIES / "OpenRA.Platforms.Metal.dll",
    ASSEMBLIES / "yrmetal" / "common.metal",
)
# What chmod a+r and a+rx give. The group's permissions count as well: a Mac's accounts share a group.
READABLE = 0o444
RUNNABLE = 0o555
ORIGINAL_ARCHIVES = {".mix", ".mmx", ".yro", ".bag", ".idx", ".bik", ".csf"}
SYSTEM_FOLDERS = ("/usr/lib/", "/System/Library/")
# How a file of 64-bit code starts, and the two kinds that hold code for several processors.
CODE_MARKS = (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf")
# In otool's listing: the load commands that name a file or a folder, and the oldest macOS that code runs on.
NAMED = re.compile(r"^ *cmd (LC_\w+)\n *cmdsize \d+\n *(?:name|path) (.+) \(offset \d+\)$", re.MULTILINE)
OLDEST_MACOS = re.compile(r"^ *minos ([\d.]+)$", re.MULTILINE)


def part_faults(app: pathlib.Path) -> Iterator[str]:
    """The parts that aren't as they should be, the mod among them that Info.plist has the launcher start."""
    parts = list(PARTS)
    info = app / INFO
    if info.is_file() and info.stat().st_size > 0:
        parts.append(MODS / plistlib.loads(info.read_bytes())["ModId"] / "mod.yaml")
    for part in parts:
        path = app / part
        if not path.is_file():
            yield f"{part} is missing"
        elif path.stat().st_size == 0:
            yield f"{part} is empty"
        elif part == START_SCRIPT and path.read_bytes() != START_SCRIPT_SOURCE.read_bytes():
            yield f"{part} isn't platform/macos/start-game.sh"


def access_faults(app: pathlib.Path) -> Iterator[str]:
    """What is closed to accounts other than the one that built the app. A copy keeps its permissions."""
    for path in [app, *sorted(app.rglob("*"))]:
        if path.is_symlink():
            continue
        part = path.relative_to(app)
        runs = part in (LAUNCHER, START_SCRIPT, HOST)
        needed = RUNNABLE if runs or path.is_dir() else READABLE
        if path.stat().st_mode & needed != needed:
            yield f"{part} can't be {'run' if runs else 'read'} by every account of the Mac"


def archive_faults(app: pathlib.Path) -> Iterator[str]:
    """The original game's archives in the app, known by their extensions."""
    for path in sorted(app.rglob("*")):
        if path.suffix.lower() in ORIGINAL_ARCHIVES:
            part = path.relative_to(app)
            yield f"{part} is one of the original game's archives, which each player installs"


def code_files(app: pathlib.Path) -> Iterator[pathlib.Path]:
    """The app's programs and libraries, known by how they start: a program has no extension."""
    for path in sorted((app / PROGRAMS).rglob("*")):
        if path.is_file():
            with path.open("rb") as file:
                if path.relative_to(app) in CODE or file.read(4) in CODE_MARKS:
                    yield path


def load_commands(binary: pathlib.Path) -> str:
    """What tells macOS how to load a binary's arm64 code, as otool lists it."""
    command = ["/usr/bin/otool", "-arch", "arm64", "-l", str(binary)]
    # Without such code otool fails for a file made for several processors, but not for one made for a single
    # processor. Neither listing names anything, and that is what tells.
    return subprocess.run(command, check=False, stdout=subprocess.PIPE, text=True).stdout  # noqa: S603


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


def version_number(version: str) -> tuple[int, ...]:
    """A version as numbers to compare, so that 15 is 15.0 and comes before 15.1."""
    return tuple(int(number) for number in f"{version}.0.0".split(".")[:3])


def code_faults(app: pathlib.Path, binary: pathlib.Path, promised: str) -> Iterator[str]:
    """What would keep a program or library from loading, on the oldest macOS promised too."""
    listing = load_commands(binary)
    commands = NAMED.findall(listing)
    if not commands:
        yield "has no code for Apple silicon"
    for oldest in OLDEST_MACOS.findall(listing):
        if version_number(oldest) > version_number(promised):
            yield f"needs macOS {oldest}, but Info.plist names {promised}"
    rpaths = [name for kind, name in commands if kind == "LC_RPATH"]
    for kind, library in commands:
        # LC_ID_DYLIB is the library's own name, which may harmlessly be a path on the machine that built it.
        if not kind.endswith("_DYLIB") or kind == "LC_ID_DYLIB" or library.startswith(SYSTEM_FOLDERS):
            continue
        if not in_app(app, binary, library, rpaths):
            yield f"loads {library}, which the app doesn't hold"


def faults(app: pathlib.Path) -> list[str]:
    """Everything that is wrong with the app, a line each."""
    found = [*part_faults(app), *access_faults(app), *archive_faults(app)]
    if not found:
        promised = plistlib.loads((app / INFO).read_bytes())["LSMinimumSystemVersion"]
        for binary in code_files(app):
            found += [f"{binary.relative_to(app)} {fault}" for fault in code_faults(app, binary, promised)]
    return found


def main(argv: Sequence[str] | None = None) -> int:
    """Check the app and report what is wrong with it."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("app", type=pathlib.Path, help="the app to check")
    found = faults(parser.parse_args(argv).app.resolve())
    for fault in found:
        print(f"check_app: {fault}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
