"""Tests for tools/macos/check_app.py: what it finds in apps whose libraries Apple's compiler builds."""

from __future__ import annotations

import pathlib
import plistlib
import re
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "macos"))

import check_app

REPO = pathlib.Path(__file__).resolve().parents[2]
NEEDS_COMPILER = pytest.mark.skipif(sys.platform != "darwin", reason="builds and reads macOS libraries")
MOD = "Contents/Resources/mods/yr/mod.yaml"
START_SCRIPT = "Contents/MacOS/apphost-arm64"
PARTS = [
    "Contents/Info.plist",
    "Contents/MacOS/Launcher",
    "Contents/MacOS/game-host",
    START_SCRIPT,
    "Contents/MacOS/arm64/OpenRA.dll",
    "Contents/MacOS/arm64/OpenRA.Game.dll",
    "Contents/MacOS/arm64/OpenRA.Mods.Common.dll",
    "Contents/MacOS/arm64/OpenRA.Mods.Cnc.dll",
    "Contents/MacOS/arm64/OpenRA.Mods.RA2.dll",
    "Contents/MacOS/arm64/OpenRA.Mods.YR.dll",
    "Contents/MacOS/arm64/OpenRA.Platforms.Metal.dll",
    "Contents/MacOS/arm64/SDL2.dylib",
    "Contents/MacOS/arm64/freetype6.dylib",
    "Contents/MacOS/arm64/libhostfxr.dylib",
    "Contents/MacOS/arm64/libyrmetal.dylib",
    "Contents/MacOS/arm64/lua51.dylib",
    "Contents/MacOS/arm64/soft_oal.dylib",
    "Contents/MacOS/arm64/yrmetal/common.metal",
    MOD,
]
CODE = sorted(part for part in PARTS if part.endswith((".dylib", "Launcher", "game-host")))


def build_library(
    path: pathlib.Path, name: str, *options: str, target: str = "arm64-apple-macos15.0"
) -> pathlib.Path:
    """Compile a library that calls itself `name`."""
    command = ["/usr/bin/clang", "-target", target, "-dynamiclib", "-install_name", name, *options]
    source = "int answer(void) { return 42; }\n"
    subprocess.run([*command, "-o", str(path), "-x", "c", "-"], input=source, check=True, text=True)
    return path


@pytest.fixture
def parts(tmp_path: pathlib.Path) -> pathlib.Path:
    """An app that has every part, but whose programs and libraries are no code."""
    app = tmp_path / "Test Game.app"
    for part in PARTS:
        (app / part).parent.mkdir(parents=True, exist_ok=True)
        (app / part).write_bytes(b"MZ")
    for program in ["Launcher", "game-host"]:
        (app / "Contents" / "MacOS" / program).chmod(0o755)
    shutil.copy2(REPO / "platform" / "macos" / "start-game.sh", app / START_SCRIPT)
    describe(app)
    return app


def describe(app: pathlib.Path, mod: str = "yr", oldest_macos: str = "15.0") -> None:
    """Write the app's Info.plist."""
    info = {"ModId": mod, "LSMinimumSystemVersion": oldest_macos}
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(info))


@pytest.fixture(scope="session")
def library(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """A library that loads nothing but macOS's own, from both of their folders."""
    path = tmp_path_factory.mktemp("library") / "library"
    return build_library(path, "library", "-Wl,-needed_framework,CoreFoundation")


@pytest.fixture
def app(parts: pathlib.Path, library: pathlib.Path) -> pathlib.Path:
    """An app with nothing wrong."""
    for part in CODE:
        shutil.copyfile(library, parts / part)
    return parts


def check(app: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, list[str]]:
    """The exit code of the command, and the lines it writes to standard error."""
    code = check_app.main([str(app)])
    return code, capsys.readouterr().err.splitlines()


@NEEDS_COMPILER
def test_an_app_with_every_part_is_right(app: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Assemblies and texts lie beside its programs and aren't read as code. Nobody needs to write to them."""
    (app / "Contents" / "MacOS" / "arm64" / "OpenRA.runtimeconfig.json").write_text("{}", encoding="utf-8")
    (app / MOD).chmod(0o444)
    (app / START_SCRIPT).chmod(0o555)
    assert check(app, capsys) == (0, [])


@pytest.mark.parametrize("part", PARTS)
def test_a_missing_part_is_reported(
    parts: pathlib.Path, capsys: pytest.CaptureFixture[str], part: str
) -> None:
    """A folder in its place is no part either."""
    (parts / part).unlink()
    (parts / part).mkdir()
    assert check(parts, capsys) == (1, [f"check_app: {part} is missing"])


@pytest.mark.parametrize("part", PARTS)
def test_an_empty_part_is_reported(
    parts: pathlib.Path, capsys: pytest.CaptureFixture[str], part: str
) -> None:
    """What a build that ran out of disk space leaves has the right name."""
    (parts / part).write_bytes(b"")
    assert check(parts, capsys) == (1, [f"check_app: {part} is empty"])


@pytest.mark.parametrize("mod", ["yr", "yr-content"])
def test_the_parts_hold_every_assembly_that_our_mods_name(mod: str) -> None:
    """The game stops at the first one that it doesn't find."""
    manifest = (REPO / "mods" / mod / "mod.yaml").read_text(encoding="utf-8")
    named = re.search(r"^Assemblies: (.+)$", manifest, re.MULTILINE)
    assert named is not None
    assert {f"Contents/MacOS/arm64/{name}" for name in named[1].split(", ")} <= set(PARTS)


def test_a_start_script_that_isnt_ours_is_reported(
    parts: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The engine's host has this name in its own apps, and would start the game with OpenGL."""
    shutil.copyfile(parts / "Contents" / "MacOS" / "game-host", parts / START_SCRIPT)
    assert check(parts, capsys) == (1, [f"check_app: {START_SCRIPT} isn't platform/macos/start-game.sh"])


@pytest.mark.parametrize(
    ("part", "mode", "can"),
    [
        (MOD, 0o640, "read"),
        (MOD, 0o604, "read"),
        ("Contents/Resources", 0o750, "read"),
        ("Contents/Resources", 0o744, "read"),
        (".", 0o705, "read"),
        ("Contents/MacOS/Launcher", 0o644, "run"),
        ("Contents/MacOS/game-host", 0o754, "run"),
        (START_SCRIPT, 0o705, "run"),
    ],
)
def test_what_is_closed_to_another_account_is_reported(
    parts: pathlib.Path, capsys: pytest.CaptureFixture[str], part: str, mode: int, can: str
) -> None:
    """The accounts of a Mac share a group, so both the group and the others need the permission."""
    (parts / part).chmod(mode)
    assert check(parts, capsys) == (
        1,
        [f"check_app: {part} can't be {can} by every account of the Mac"],
    )


@NEEDS_COMPILER
def test_links_are_left_to_the_signing(app: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """It refuses one that leads out of the app, or nowhere."""
    (app / "Contents" / "Resources" / "outside").symlink_to("/nowhere")
    assert check(app, capsys) == (0, [])


def test_the_mod_is_the_one_that_the_launcher_starts(
    parts: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The launcher takes its name from Info.plist."""
    describe(parts, mod="other")
    assert check(parts, capsys) == (
        1,
        ["check_app: Contents/Resources/mods/other/mod.yaml is missing"],
    )


@pytest.mark.parametrize(
    "archive",
    [
        "Contents/Resources/mods/yr/bits/a.mix",
        "Contents/Resources/mods/yr/B.MIX",
        "Contents/Resources/mods/yr/maps/a.mmx",
        "Contents/Resources/mods/yr/maps/a.yro",
        "Contents/Resources/mods/ra2/audio.bag",
        "Contents/Resources/mods/ra2/audio.idx",
        "Contents/Resources/a.Bik",
        "Contents/MacOS/arm64/a.csf",
    ],
)
def test_an_original_archive_is_refused_wherever_it_lies(
    parts: pathlib.Path, capsys: pytest.CaptureFixture[str], archive: str
) -> None:
    """One that lay among the mods, for a trial say, would come along and be handed on with the app."""
    (parts / archive).parent.mkdir(parents=True, exist_ok=True)
    (parts / archive).write_bytes(b"x")
    assert check(parts, capsys) == (
        1,
        [f"check_app: {archive} is one of the original game's archives, which each player installs"],
    )


@NEEDS_COMPILER
@pytest.mark.parametrize("part", CODE)
def test_a_program_or_library_that_is_no_code_is_reported(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str], part: str
) -> None:
    """Whatever else has its name."""
    (app / part).write_bytes(b"#!/bin/sh\n")
    assert check(app, capsys) == (1, [f"check_app: {part} has no code for Apple silicon"])


@NEEDS_COMPILER
@pytest.mark.parametrize("oldest_macos", ["15", "15.0", "15.0.1", "26.0"])
def test_code_for_the_oldest_macos_is_right(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str], oldest_macos: str
) -> None:
    """It is built for macOS 15.0."""
    describe(app, oldest_macos=oldest_macos)
    assert check(app, capsys) == (0, [])


@NEEDS_COMPILER
def test_code_that_needs_a_newer_macos_is_reported(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The app would start there and stop at the first such library."""
    describe(app, oldest_macos="14.7.1")
    reported = [f"check_app: {part} needs macOS 15.0, but Info.plist names 14.7.1" for part in CODE]
    assert check(app, capsys) == (1, reported)


@NEEDS_COMPILER
def test_the_numbers_of_a_version_are_compared_one_by_one(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """15.10 comes after 15.9, though not as text or as a decimal number."""
    describe(app, oldest_macos="15.9")
    build_library(app / "Contents" / "MacOS" / "newer", "newer", target="arm64-apple-macos15.10")
    reported = ["check_app: Contents/MacOS/newer needs macOS 15.10, but Info.plist names 15.9"]
    assert check(app, capsys) == (1, reported)


@NEEDS_COMPILER
@pytest.mark.parametrize(
    ("name", "rpaths"),
    [
        ("@rpath/libinner.dylib", ["/nowhere", "@loader_path"]),
        ("@rpath/libinner.dylib", ["@executable_path/arm64"]),
        ("@loader_path/libinner.dylib", []),
        ("@executable_path/arm64/libinner.dylib", []),
    ],
)
def test_a_library_that_the_app_holds_is_found(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str], name: str, rpaths: list[str]
) -> None:
    """Whichever way it is named, and whatever path its user's own name holds."""
    assemblies = app / "Contents" / "MacOS" / "arm64"
    inner = build_library(assemblies / "libinner.dylib", name)
    options = [f"-Wl,-rpath,{rpath}" for rpath in rpaths]
    build_library(assemblies / "user", "/build/machine/user", f"-Wl,-needed_library,{inner}", *options)
    assert check(app, capsys) == (0, [])


@NEEDS_COMPILER
@pytest.mark.parametrize(
    ("name", "rpaths"),
    [
        ("{outside}/libouter.dylib", []),
        ("@rpath/libouter.dylib", ["{outside}", "@loader_path"]),
        ("@loader_path/../../../../libouter.dylib", []),
        ("@rpath/libouter.dylib", []),
        ("libouter.dylib", []),
    ],
)
def test_a_library_outside_the_app_is_reported(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str], name: str, rpaths: list[str]
) -> None:
    """It is there on the Mac that built the app, which is why a trial run doesn't show it."""
    outside = app.parent
    name = name.format(outside=outside)
    outer = build_library(outside / "libouter.dylib", name)
    options = [f"-Wl,-rpath,{rpath.format(outside=outside)}" for rpath in rpaths]
    user = app / "Contents" / "MacOS" / "arm64" / "user"
    build_library(user, "user", f"-Wl,-needed_library,{outer}", *options)
    code, lines = check(app, capsys)
    assert code == 1
    assert lines == [f"check_app: Contents/MacOS/arm64/user loads {name}, which the app doesn't hold"]


@NEEDS_COMPILER
@pytest.mark.parametrize("way", ["weak_library", "reexport_library"])
def test_a_missing_library_is_reported_however_it_is_loaded(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str], way: str
) -> None:
    """The game would run without a weakly linked one, but not as it was built to."""
    outer = build_library(app.parent / "libouter.dylib", "@rpath/libouter.dylib")
    build_library(app / "Contents" / "MacOS" / "user", "user", f"-Wl,-{way},{outer}")
    code, lines = check(app, capsys)
    assert code == 1
    assert lines == ["check_app: Contents/MacOS/user loads @rpath/libouter.dylib, which the app doesn't hold"]


@NEEDS_COMPILER
def test_the_app_may_be_named_from_the_current_folder(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """As the packaging script names it."""
    programs = app / "Contents" / "MacOS"
    inner = build_library(programs / "libinner.dylib", "@loader_path/libinner.dylib")
    build_library(programs / "user", "user", f"-Wl,-needed_library,{inner}")
    monkeypatch.chdir(app.parent)
    assert check(pathlib.Path(app.name), capsys) == (0, [])


@NEEDS_COMPILER
def test_code_for_intel_alone_is_reported(
    app: pathlib.Path, library: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """In a file for one processor or for several; one that also holds code for Apple silicon is fine."""
    programs = app / "Contents" / "MacOS"
    intel = build_library(programs / "intel", "intel", target="x86_64-apple-macos15.0")
    newer_intel = build_library(app.parent / "newer-intel", "intel", target="x86_64h-apple-macos15.0")
    for name, other, *options in [
        ("intel-only", newer_intel),
        ("intel-only-64", newer_intel, "-fat64"),
        ("universal", library),
        ("universal-64", library, "-fat64"),
    ]:
        command = ["/usr/bin/lipo", "-create", intel, other, *options, "-output", programs / name]
        subprocess.run(command, check=True)
    code, lines = check(app, capsys)
    assert code == 1
    assert lines == [
        "check_app: Contents/MacOS/intel has no code for Apple silicon",
        "check_app: Contents/MacOS/intel-only has no code for Apple silicon",
        "check_app: Contents/MacOS/intel-only-64 has no code for Apple silicon",
    ]
