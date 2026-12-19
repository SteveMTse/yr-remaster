"""Tests for tools/macos/check_app.py: what it finds in apps whose libraries Apple's compiler builds."""

from __future__ import annotations

import pathlib
import plistlib
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "macos"))

import check_app

NEEDS_COMPILER = pytest.mark.skipif(sys.platform != "darwin", reason="builds and reads macOS libraries")
MOD = "Contents/Resources/mods/yr/mod.yaml"
PARTS = [
    "Contents/Info.plist",
    "Contents/MacOS/Launcher",
    "Contents/MacOS/game-host",
    "Contents/MacOS/apphost-arm64",
    "Contents/MacOS/arm64/OpenRA.dll",
    "Contents/MacOS/arm64/OpenRA.Platforms.Metal.dll",
    "Contents/MacOS/arm64/libhostfxr.dylib",
    "Contents/MacOS/arm64/libyrmetal.dylib",
    "Contents/MacOS/arm64/yrmetal/common.metal",
    MOD,
]
CODE = [part for part in PARTS if part.endswith((".dylib", "Launcher", "game-host"))]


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
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"ModId": "yr"}))
    return app


@pytest.fixture(scope="session")
def library(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """A library that loads nothing but macOS's own."""
    return build_library(tmp_path_factory.mktemp("library") / "library", "library")


@pytest.fixture
def app(parts: pathlib.Path, library: pathlib.Path) -> pathlib.Path:
    """An app with nothing wrong."""
    for part in CODE:
        shutil.copy2(library, parts / part)
    return parts


def check(app: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, list[str]]:
    """The exit code of the command, and the lines it writes to standard error."""
    code = check_app.main([str(app)])
    return code, capsys.readouterr().err.splitlines()


@NEEDS_COMPILER
def test_an_app_with_every_part_is_right(app: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Beside its programs it holds assemblies, shaders and texts, which aren't read as code."""
    (app / "Contents" / "MacOS" / "arm64" / "OpenRA.runtimeconfig.json").write_text("{}", encoding="utf-8")
    assert check(app, capsys) == (0, [])


@pytest.mark.parametrize("part", PARTS)
def test_a_missing_part_is_reported(
    parts: pathlib.Path, capsys: pytest.CaptureFixture[str], part: str
) -> None:
    """A folder in its place is no part either."""
    (parts / part).unlink()
    (parts / part).mkdir()
    assert check(parts, capsys) == (1, [f"check_app: {part} is missing"])


def test_the_mod_is_the_one_that_the_launcher_starts(
    parts: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The launcher takes its name from Info.plist."""
    (parts / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"ModId": "other"}))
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
@pytest.mark.parametrize("content", [b"", b"#!/bin/sh\n"])
def test_a_program_or_library_that_is_no_code_is_reported(
    app: pathlib.Path, capsys: pytest.CaptureFixture[str], part: str, content: bytes
) -> None:
    """What a build that ran out of disk space leaves has the right name."""
    (app / part).write_bytes(content)
    assert check(app, capsys) == (1, [f"check_app: {part} has no code for Apple silicon"])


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
