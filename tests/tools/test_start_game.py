"""Tests for platform/macos/start-game.sh: what the packaged app's game is started with."""

from __future__ import annotations

import pathlib
import platform
import plistlib
import shutil
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "platform" / "macos" / "start-game.sh"
ENGINE_SOURCES = REPO / "engine" / "packaging" / "macos"
NEEDS_ENGINE = pytest.mark.skipif(
    sys.platform != "darwin" or platform.machine() != "arm64" or not ENGINE_SOURCES.is_dir(),
    reason="needs the engine's sources and a Mac with Apple silicon",
)
# Stands in for the host: it records its process, the folder it runs in and its arguments, and ends with
# a code of its own.
RECORDER = """#!/bin/sh
{ echo "$$"; pwd; printf '%s\\n' "$@"; } >"$(dirname "$0")/started"
exit 7
"""
# Stands in for the .NET host library, which the engine's host loads: a game that ends with a code of its own.
RUNTIME = """#include <stdint.h>
int32_t hostfxr_initialize_for_dotnet_command_line(int argc, char **argv, void *parameters, void **context)
{
	*context = 0;
	return 0;
}

int32_t hostfxr_run_app(void *context) { return 7; }
int32_t hostfxr_close(void *context) { return 0; }
"""


def install(folder: pathlib.Path, recorder: str = RECORDER) -> pathlib.Path:
    """The script in an app's folder for programs, by the name that the launcher starts, beside a recorder."""
    programs = folder / "Test Game.app" / "Contents" / "MacOS"
    programs.mkdir(parents=True)
    shutil.copy2(SCRIPT, programs / "apphost-arm64")
    (programs / "game-host").write_text(recorder, encoding="utf-8")
    (programs / "game-host").chmod(0o755)
    return programs


def started(programs: pathlib.Path) -> list[str]:
    """What the recorder wrote: its process, its folder and its arguments."""
    return (programs / "started").read_text(encoding="utf-8").splitlines()


def test_the_renderer_comes_before_the_games_other_arguments(tmp_path: pathlib.Path) -> None:
    """So the player's choice wins, and the host finds its library and the assembly where it looks."""
    programs = install(tmp_path)
    given = ["/a b/libhostfxr.dylib", "/a b/OpenRA.dll", "Game.Mod=yr", "", "*", "Game.Platform=Default"]
    subprocess.run([str(programs / "apphost-arm64"), *given], check=False, cwd=tmp_path)
    assert started(programs)[2:] == [*given[:2], "Game.Platform=Metal", *given[2:]]


def test_the_script_becomes_the_host(tmp_path: pathlib.Path) -> None:
    """The launcher watches the process that it started, and offers the logs when that ends with an error."""
    programs = install(tmp_path)
    with subprocess.Popen([str(programs / "apphost-arm64"), "library", "assembly"], cwd=tmp_path) as process:
        assert process.wait() == 7
    assert started(programs) == [
        str(process.pid),
        str(tmp_path),
        "library",
        "assembly",
        "Game.Platform=Metal",
    ]


def build_program(source: str, program: pathlib.Path) -> None:
    """Compile a program of the engine's as the packaging script does."""
    target = ["-framework", "AppKit", "-target", "arm64-apple-macos10.15"]
    subprocess.run(["/usr/bin/clang", str(ENGINE_SOURCES / source), "-o", str(program), *target], check=True)


@NEEDS_ENGINE
def test_the_app_ends_with_the_games_exit_code(tmp_path: pathlib.Path) -> None:
    """After any other than 0 the launcher offers the logs, so neither the script nor the host may lose it."""
    programs = install(tmp_path)
    build_program("apphost.c", programs / "game-host")
    library = ["-dynamiclib", "-o", str(programs / "libhostfxr.dylib"), "-x", "c", "-"]
    subprocess.run(["/usr/bin/clang", *library], input=RUNTIME, check=True, text=True)
    command = [str(programs / "apphost-arm64"), str(programs / "libhostfxr.dylib"), "OpenRA.dll"]
    assert subprocess.run(command, check=False).returncode == 7


@NEEDS_ENGINE
def test_the_engines_launcher_starts_the_game_through_the_script(tmp_path: pathlib.Path) -> None:
    """The game restarts itself through Engine.LaunchPath, which is the launcher and so leads here again."""
    programs = install(tmp_path, RECORDER.replace("exit 7", "exit 0"))
    launcher = programs / "Launcher"
    build_program("launcher.m", launcher)
    (programs.parent / "Resources").mkdir()
    info = {"CFBundleExecutable": "Launcher", "ModId": "yr"}
    (programs.parent / "Info.plist").write_bytes(plistlib.dumps(info))

    subprocess.run([str(launcher), "Game.Platform=Default"], check=True, capture_output=True, timeout=60)
    folder, *arguments = started(programs)[1:]
    assert folder.endswith("/Test Game.app/Contents/Resources")
    assert arguments[:-2] == [
        str(programs / "arm64" / "libhostfxr.dylib"),
        str(programs / "arm64" / "OpenRA.dll"),
        "Game.Platform=Metal",
        f'Engine.LaunchPath="{launcher}"',
        "Engine.EngineDir=../../Resources",
        "Game.Mod=yr",
    ]
    # The launcher passes all of its command line on, its own name too.
    assert arguments[-2].endswith("/Test Game.app/Contents/MacOS/Launcher")
    assert arguments[-1] == "Game.Platform=Default"
