"""Tests for metal_validation.run and game_arguments, written from their specification only."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Mapping, Sequence
from typing import BinaryIO

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "perf"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import metal_validation as mv
import run_test_map as rt


class FakeGame:
    """A game whose poll() answers `codes` one by one, then the last of them forever."""

    def __init__(self, codes: Sequence[int | None], output: bytes) -> None:
        self.codes = list(codes)
        self.output = output
        self.polls = 0
        self.arguments: list[str] = []
        self.env: Mapping[str, str] | None = None

    def start(
        self, arguments: Sequence[str], handle: BinaryIO, env: Mapping[str, str] | None = None
    ) -> FakeGame:
        """Stands in for rt.start_game: records how it was started and writes its output."""
        self.arguments = list(arguments)
        self.env = env
        handle.write(self.output)
        return self

    def poll(self) -> int | None:
        code = self.codes[min(self.polls, len(self.codes) - 1)]
        self.polls += 1
        return code


def use(monkeypatch: pytest.MonkeyPatch, game: FakeGame) -> list[object]:
    """Make rt start `game` instead of the real one, polling without sleeping; the processes stop() got."""
    stopped: list[object] = []
    monkeypatch.setattr(rt, "POLL_SECONDS", 0.0)
    monkeypatch.setattr(rt, "start_game", game.start)
    monkeypatch.setattr(rt, "stop", stopped.append)
    return stopped


def test_run_returns_the_exit_code_and_the_log_text(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The caller sees a run only through what it returns: the exit code and the decoded log."""
    game = FakeGame([None, None, 0], b"Metal API Validation Enabled\nok\n")
    stopped = use(monkeypatch, game)
    code, text = mv.run(["a"], tmp_path / "Metal.log", 60.0)
    assert (code, text) == (0, "Metal API Validation Enabled\nok\n")
    assert game.arguments == ["a"]
    assert game.env == mv.VALIDATION_ENV
    assert stopped == [game]


def test_run_reports_a_non_zero_exit_code(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A crashing game must surface its real exit code instead of looking like a success."""
    game = FakeGame([134], b"x\n")
    use(monkeypatch, game)
    assert mv.run(["a"], tmp_path / "Metal.log", 60.0) == (134, "x\n")


def test_run_raises_when_the_game_never_quits(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A game that outlives the timeout must fail loudly, and still be stopped."""
    game = FakeGame([None], b"")
    stopped = use(monkeypatch, game)
    with pytest.raises(mv.ValidationError, match="did not quit within 0 seconds"):
        mv.run(["a"], tmp_path / "Metal.log", 0.0)
    assert stopped == [game]


def test_run_creates_the_folders_the_log_needs(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The log path may point into folders that do not exist yet, and run must not be the thing that fails."""
    game = FakeGame([0], b"ok\n")
    use(monkeypatch, game)
    log = tmp_path / "a" / "b" / "Metal.log"
    mv.run(["a"], log, 60.0)
    assert log.read_bytes() == b"ok\n"


def test_run_replaces_undecodable_bytes_with_replacement_characters(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A game that writes non-UTF-8 bytes must not make the whole run blow up while reading its log."""
    game = FakeGame([0], b"\xff ok\n")
    use(monkeypatch, game)
    _code, text = mv.run(["a"], tmp_path / "Metal.log", 60.0)
    assert text == "\ufffd ok\n"


def test_game_arguments_put_the_metal_and_replay_flags_last(tmp_path: pathlib.Path) -> None:
    """The base game arguments must be kept and the Metal validation flags appended after them."""
    assert mv.game_arguments(tmp_path, tmp_path / "r.orarep") == [
        *rt.game_args(tmp_path),
        "Game.Platform=Metal",
        "Sound.Mute=True",
        f"Launch.Replay={tmp_path / 'r.orarep'}",
    ]
