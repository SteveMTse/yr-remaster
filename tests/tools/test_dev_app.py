"""Tests for platform/macos/dev-app.sh: the dev app it builds and the arguments its launcher passes."""

from __future__ import annotations

import os
import pathlib
import plistlib
import re
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
DEV_APP = REPO / "platform" / "macos" / "dev-app.sh"
METAL_PACKAGE = REPO / "platform" / "apple" / "metal" / "Package.swift"
APP_NAME = "YR Remaster (dev).app"

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="the dev app is a macOS bundle")


@pytest.fixture(scope="module")
def app(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """The dev app, built once in a folder of its own."""
    output = tmp_path_factory.mktemp("dev-app")
    subprocess.run([str(DEV_APP), "--output", str(output)], check=True, capture_output=True)
    return output / APP_NAME


@pytest.fixture
def fake_dotnet(tmp_path: pathlib.Path) -> pathlib.Path:
    """A folder whose `dotnet` prints its arguments, one per line, instead of starting the game."""
    folder = tmp_path / "bin"
    folder.mkdir()
    dotnet = folder / "dotnet"
    dotnet.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    dotnet.chmod(0o755)
    return folder


def launch(app: pathlib.Path, fake_dotnet: pathlib.Path, *arguments: str) -> list[str]:
    """The arguments the app's launcher hands to dotnet when started with `arguments`."""
    environment = {**os.environ, "PATH": f"{fake_dotnet}:/usr/bin:/bin"}
    environment.pop("DOTNET_ROOT", None)
    result = subprocess.run(
        [str(app / "Contents" / "MacOS" / "launch"), *arguments],
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.splitlines()


def platforms(lines: list[str]) -> list[str]:
    """The renderer choices among the arguments."""
    return [line for line in lines if line.startswith("Game.Platform=")]


def test_metal_is_the_default(app: pathlib.Path, fake_dotnet: pathlib.Path) -> None:
    """With no arguments the launcher defaults to the Metal renderer and passes the base game args."""
    lines = launch(app, fake_dotnet)
    assert lines[:2] == ["bin/OpenRA.dll", "Game.Mod=yr"]
    assert platforms(lines) == ["Game.Platform=Metal"]
    assert lines[-1] == "Game.Platform=Metal"


def test_the_players_arguments_come_after_the_renderer(app: pathlib.Path, fake_dotnet: pathlib.Path) -> None:
    """User-supplied arguments must arrive after the renderer default, so they can override it."""
    lines = launch(app, fake_dotnet, "Debug.PerfText=true", "Launch.Map=x")
    assert lines[-3:] == ["Game.Platform=Metal", "Debug.PerfText=true", "Launch.Map=x"]


@pytest.mark.parametrize("choice", ["Game.Platform=Default", "Game.Platform=Metal"])
def test_a_chosen_renderer_replaces_metal(app: pathlib.Path, fake_dotnet: pathlib.Path, choice: str) -> None:
    """An explicit Game.Platform argument replaces the default rather than being appended."""
    lines = launch(app, fake_dotnet, choice)
    assert platforms(lines) == [choice]
    assert lines[-1] == choice


def test_an_argument_that_only_mentions_the_renderer_keeps_metal(
    app: pathlib.Path, fake_dotnet: pathlib.Path
) -> None:
    """An argument that merely contains the renderer key in its value is not a renderer choice."""
    lines = launch(app, fake_dotnet, "Launch.Map=Game.Platform=Default")
    assert platforms(lines) == ["Game.Platform=Metal"]


def test_an_argument_with_spaces_arrives_whole(app: pathlib.Path, fake_dotnet: pathlib.Path) -> None:
    """An argument containing spaces must arrive as a single unbroken line."""
    lines = launch(app, fake_dotnet, "Launch.Replay=/a b/c.orarep")
    assert lines[-1] == "Launch.Replay=/a b/c.orarep"


def test_the_app_is_listed_as_a_strategy_game(app: pathlib.Path) -> None:
    """macOS offers Game Mode to the categories it knows as games, so the spelling matters."""
    info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
    assert info["LSApplicationCategoryType"] == "public.app-category.strategy-games"


def test_the_app_asks_for_the_macos_its_renderer_needs(app: pathlib.Path) -> None:
    """On an older macOS the renderer's library wouldn't load, so the app must not start there."""
    package = re.search(r"\.macOS\(\.v(\d+)\)", METAL_PACKAGE.read_text(encoding="utf-8"))
    assert package is not None
    info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
    assert info["LSMinimumSystemVersion"] == f"{package[1]}.0"


def test_the_app_is_ad_hoc_signed(app: pathlib.Path) -> None:
    """The built app bundle must be ad-hoc signed so macOS will run it."""
    result = subprocess.run(["/usr/bin/codesign", "--verify", str(app)], capture_output=True, check=False)
    assert result.returncode == 0


def test_a_dry_run_builds_nothing(tmp_path: pathlib.Path) -> None:
    """A dry run reports the app path it would build without creating any files."""
    output = tmp_path / "out"
    result = subprocess.run(
        [str(DEV_APP), "--dry-run", "--output", str(output)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert f"would build: {output / APP_NAME}" in result.stdout
    assert not output.exists()


@pytest.mark.parametrize("option", [["--output"], ["--frobnicate"]])
def test_a_bad_option_is_a_usage_error(option: list[str]) -> None:
    """An unknown option or a missing value for --output must print usage and exit with code 2."""
    result = subprocess.run(
        [str(DEV_APP), *option],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "Usage:" in result.stderr
