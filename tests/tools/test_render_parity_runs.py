"""Tests for the file lookups and game runs of tools/testmaps/render_parity.py."""

from __future__ import annotations

import os
import pathlib
import sys
from typing import BinaryIO

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import render_parity as rp
import run_test_map as rt


class FakeGame:
    """A game process that quits with `code` at its `polls`-th poll, or never when `code` is None."""

    def __init__(self, code: int | None, polls: int = 1) -> None:
        self.code = code
        self.polls = polls
        self.stopped = 0

    def poll(self) -> int | None:
        self.polls -= 1
        return self.code if self.polls <= 0 else None


class Launcher:
    """Stands in for rt.start_game and rt.stop: starts `game`, which writes a line to its log."""

    def __init__(self, game: FakeGame) -> None:
        self.game = game
        self.arguments: list[list[str]] = []

    def start(self, arguments: list[str], output: BinaryIO) -> FakeGame:
        self.arguments.append(arguments)
        output.write(b"game output\n")
        return self.game

    def stop(self, process: FakeGame) -> None:
        process.stopped += 1
        process.code = -15


def launcher(monkeypatch: pytest.MonkeyPatch, game: FakeGame) -> Launcher:
    """Make the next game started by render_parity be `game`."""
    fake = Launcher(game)
    monkeypatch.setattr(rt, "start_game", fake.start)
    monkeypatch.setattr(rt, "stop", fake.stop)
    monkeypatch.setattr(rt, "POLL_SECONDS", 0.001)
    return fake


def touch(path: pathlib.Path, mtime: float = 1.0) -> pathlib.Path:
    """Create an empty file and its folders, with the given modification time."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    os.utime(path, (mtime, mtime))
    return path


def test_captures_finds_screenshots_by_tick(tmp_path: pathlib.Path) -> None:
    folder = tmp_path / "screenshots"
    touch(folder / "tick-50.png")
    touch(folder / "tick-200.png")
    assert rp.captures(folder) == {
        50: folder / "tick-50.png",
        200: folder / "tick-200.png",
    }


def test_captures_ignores_other_names(tmp_path: pathlib.Path) -> None:
    folder = tmp_path / "screenshots"
    touch(folder / "tick-5.PNG")
    touch(folder / "tick-.png")
    touch(folder / "tick-5.png.tmp")
    touch(folder / "notes.txt")
    (folder / "tick-7.png").mkdir()
    assert rp.captures(folder) == {}


def test_captures_ignores_subfolders(tmp_path: pathlib.Path) -> None:
    folder = tmp_path / "screenshots"
    touch(folder / "sub" / "tick-50.png")
    assert rp.captures(folder) == {}


def test_captures_of_a_missing_folder_is_empty(tmp_path: pathlib.Path) -> None:
    assert rp.captures(tmp_path / "nope") == {}


def test_newest_replay_finds_the_newest_in_nested_folders(tmp_path: pathlib.Path) -> None:
    support = tmp_path / "support"
    touch(support / "Replays" / "a.orarep", mtime=1.0)
    touch(support / "Replays" / "yr" / "b.orarep", mtime=3.0)
    touch(support / "Replays" / "yr" / "v1" / "c.orarep", mtime=2.0)
    assert rp.newest_replay(support) == support / "Replays" / "yr" / "b.orarep"


def test_newest_replay_ignores_other_files(tmp_path: pathlib.Path) -> None:
    support = tmp_path / "support"
    touch(support / "Replays" / "a.orarep", mtime=1.0)
    touch(support / "Replays" / "notes.txt", mtime=5.0)
    assert rp.newest_replay(support) == support / "Replays" / "a.orarep"


def test_newest_replay_without_replays_raises(tmp_path: pathlib.Path) -> None:
    support = tmp_path / "support"
    (support / "Replays").mkdir(parents=True)
    with pytest.raises(rp.ParityError):
        rp.newest_replay(support)


def test_newest_replay_without_a_replays_folder_raises(tmp_path: pathlib.Path) -> None:
    support = tmp_path / "support"
    with pytest.raises(rp.ParityError):
        rp.newest_replay(support)


def test_game_args(tmp_path: pathlib.Path) -> None:
    support = tmp_path / "support"
    assert rp.game_args(support, "Metal") == [
        *rt.game_args(support),
        "Game.Platform=Metal",
        "Graphics.WindowedSize=1600,1000",
        "Debug.PerfText=False",
        "Debug.ReproducibleCosmetics=True",
        "Sound.Mute=True",
    ]


def test_run_game_waits_for_the_game_to_quit(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = FakeGame(0, polls=3)
    fake = launcher(monkeypatch, game)
    log = tmp_path / "logs" / "game.log"
    rp.run_game(["a", "b"], log, 9.0)
    assert log.read_bytes() == b"game output\n"
    assert fake.arguments == [["a", "b"]]
    assert game.stopped == 1


def test_run_game_reports_a_failed_game(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = FakeGame(3)
    launcher(monkeypatch, game)
    log = tmp_path / "logs" / "game.log"
    with pytest.raises(rp.ParityError, match="quit with code 3") as caught:
        rp.run_game(["a"], log, 9.0)
    assert str(log) in str(caught.value)
    assert game.stopped == 1


def test_run_game_reports_a_game_that_never_quits(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    game = FakeGame(None)
    launcher(monkeypatch, game)
    log = tmp_path / "logs" / "game.log"
    with pytest.raises(rp.ParityError, match=r"did not quit within 0\.05 seconds"):
        rp.run_game(["a"], log, 0.05)
    assert game.stopped == 1


def test_record_runs_the_map_and_returns_its_replay(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    support = tmp_path / "support"
    log = tmp_path / "logs" / "game.log"
    calls: list[tuple[list[str], pathlib.Path, float]] = []

    def fake(arguments: list[str], log: pathlib.Path, timeout: float) -> None:
        calls.append((arguments, log, timeout))
        touch(support / "Replays" / "yr" / "x.orarep")

    monkeypatch.setattr(rp, "run_game", fake)
    assert rp.record(support, "Default", log, 9.0) == support / "Replays" / "yr" / "x.orarep"
    assert calls == [([*rp.game_args(support, "Default"), "Launch.Map=render-parity"], log, 9.0)]
