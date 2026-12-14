"""Tests for tools/perf/metal_validation.py, written from its specification only."""

from __future__ import annotations

import pathlib
import sys
import time
from collections.abc import Mapping, Sequence
from typing import BinaryIO, NoReturn

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "perf"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import metal_validation as mv
import run_test_map as rt

BANNER = "Metal API Validation Enabled\n"
# What the engine prints when Metal fails to start and it tries the next platform.
FALLBACK = "Renderer initialization failed. Check graphics.log for details.\n"
# What the Metal context logs when it is disposed, after a run whose window showed.
SHOWN = "Metal: 500 of 512 frames were shown in the window\n"


def use_output(
    monkeypatch: pytest.MonkeyPatch, text: str, *, code: int = 0, graphics: str | None = SHOWN
) -> list[Sequence[str]]:
    """Fake every step before the game, and the game, which quits with `code` after printing `text`.

    The game leaves `graphics` as its graphics log, or none at all when it is None.
    """
    runs: list[Sequence[str]] = []

    def fake_run(arguments: Sequence[str], log: pathlib.Path, _timeout: float) -> tuple[int, str]:
        runs.append(arguments)
        if graphics is not None:
            graphics_log = log.parent / mv.SUPPORT_NAME / mv.GRAPHICS_LOG
            graphics_log.parent.mkdir(parents=True)
            graphics_log.write_text(graphics, encoding="utf-8")

        return code, text

    monkeypatch.setattr(rt, "dotnet_on_path", lambda: True)
    monkeypatch.setattr(rt, "game_is_running", lambda: False)
    monkeypatch.setattr(rt, "prepare_support_dir", lambda *_: None)
    monkeypatch.setattr(mv, "run", fake_run)
    return runs


def run_main(tmp_path: pathlib.Path, *extra: str) -> int:
    """main() on an existing replay, writing under tmp_path."""
    replay = tmp_path / "x.orarep"
    replay.write_bytes(b"replay")
    return mv.main([str(replay), "--output", str(tmp_path / "out"), *extra])


def test_validation_messages_keeps_both_markers_in_order() -> None:
    """Both marker lines are reported, in order, while the plain lines between them are dropped."""
    text = "a: failed assertion `x'\nplain\nplain\n-[MTLDebugDevice y]\n"
    assert mv.validation_messages(text) == ["a: failed assertion `x'", "-[MTLDebugDevice y]"]


def test_validation_messages_ignores_clean_output() -> None:
    """Output without either marker yields no messages, so a clean run is not flagged."""
    assert mv.validation_messages(BANNER + "ok") == []


def test_every_system_log_line_but_the_banner_starts_a_message() -> None:
    """Few warnings name an MTLDebug object; each starts a system-log line, which the game never writes."""
    prefix = "2026-12-12 18:23:21.868 dotnet[95220:7791459] "
    text = (
        f"{prefix}Metal API Validation Enabled\n"
        "Using window scale 2.00\n"
        f"{prefix}Set Scissor Rect Validation\n"
        "redundant setScissorRect.\n"
        f"{prefix}redundant setting of <AGXG17XFamilyTexture: 0x774c43aa80>\n"
        "    label = <none>\n"
    )
    assert mv.validation_messages(text) == [
        f"{prefix}Set Scissor Rect Validation",
        f"{prefix}redundant setting of <AGXG17XFamilyTexture: 0x774c43aa80>",
    ]


class FakeGame:
    """A game process that has quit with `code`, or still runs when it is None."""

    def __init__(self, code: int | None) -> None:
        self.code = code

    def poll(self) -> int | None:
        return self.code


def use_game(monkeypatch: pytest.MonkeyPatch, code: int | None, output: bytes) -> list[object]:
    """Make rt.start_game start a FakeGame that has written `output`; the processes rt.stop is given."""
    stopped: list[object] = []

    def start(_arguments: Sequence[str], log: BinaryIO, env: Mapping[str, str] | None = None) -> FakeGame:
        assert env == mv.VALIDATION_ENV
        log.write(output)
        log.flush()
        return FakeGame(code)

    monkeypatch.setattr(rt, "start_game", start)
    monkeypatch.setattr(rt, "stop", stopped.append)
    monkeypatch.setattr(time, "sleep", lambda _seconds: None)
    return stopped


def test_run_gives_the_exit_code_and_output_of_a_game_that_quit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """A game that quits is still stopped, which reaches what its launcher left running."""
    stopped = use_game(monkeypatch, 0, b"ok\n")

    assert mv.run(["a"], tmp_path / "Metal.log", 60) == (0, "ok\n")
    assert len(stopped) == 1


def test_run_stops_a_game_whose_output_floods_the_log(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """A game logging past the cap is stopped before it fills the disk, and has no exit code."""
    monkeypatch.setattr(mv, "MAX_LOG_BYTES", 10)
    stopped = use_game(monkeypatch, None, b"x" * 11)

    assert mv.run(["a"], tmp_path / "Metal.log", 60) == (None, "x" * 11)
    assert len(stopped) == 1


def test_run_reports_a_game_that_does_not_quit_in_time(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """A game still running at the deadline, its output under the cap, can't be judged."""
    stopped = use_game(monkeypatch, None, b"ok\n")

    with pytest.raises(mv.ValidationError, match="did not quit within 0 seconds"):
        mv.run(["a"], tmp_path / "Metal.log", 0)
    assert len(stopped) == 1


def test_a_stopped_run_with_messages_fails_and_says_why(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The messages are the verdict; the note explains why the replay did not finish."""
    text = BANNER + "a: failed assertion `x'\n"

    assert mv.verdict(None, text, tmp_path / "Metal.log", shown=mv.FrameCounts(1, 1)) == mv.EXIT_FAILED
    assert "stopped when its output passed 100 MB" in capsys.readouterr().out


def test_a_stopped_run_without_messages_is_an_error(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Output that flooded the log without a message can't be judged either way."""
    shown = mv.FrameCounts(1, 1)
    assert mv.verdict(None, BANNER + "x" * 10, tmp_path / "Metal.log", shown=shown) == mv.EXIT_ERROR
    assert "so it was stopped" in capsys.readouterr().err


def test_main_reports_no_validation_messages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A clean run exits 0 and says so on stdout, which is what a passing replay looks like."""
    use_output(monkeypatch, BANNER + "ok\n")
    assert run_main(tmp_path) == 0
    captured = capsys.readouterr()
    assert "no validation messages" in captured.out
    assert "500 of 512 frames reached the window" in captured.out


def test_a_run_whose_window_showed_nothing_is_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Behind a locked screen the game never draws its window's pass, so the layer checked only part of it."""
    use_output(monkeypatch, BANNER + "ok\n", graphics="Metal: 0 of 512 frames were shown in the window\n")
    assert run_main(tmp_path) == 2
    captured = capsys.readouterr()
    assert "only 0 of 512 frames reached the game's window" in captured.err
    assert "no validation messages" not in captured.out


@pytest.mark.parametrize(("shown", "code"), [(899, 2), (900, 0)])
def test_nine_in_ten_frames_must_reach_the_window(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, shown: int, code: int
) -> None:
    """A screen locked partway left the rest of the window's passes unchecked; one frame proves too little."""
    use_output(
        monkeypatch, BANNER + "ok\n", graphics=f"Metal: {shown} of 1000 frames were shown in the window\n"
    )
    assert run_main(tmp_path) == code


def test_a_run_that_drew_no_frames_is_an_error(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A game that drew nothing validated nothing, though none of its frames failed to show."""
    assert mv.verdict(0, BANNER + "ok\n", tmp_path / "Metal.log", shown=mv.FrameCounts(0, 0)) == mv.EXIT_ERROR
    assert "only 0 of 0 frames reached the game's window" in capsys.readouterr().err


def test_a_run_without_its_frame_count_is_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A game that never logged its frames (a build without the count, a crash) proves nothing."""
    use_output(monkeypatch, BANNER + "ok\n", graphics=None)
    assert run_main(tmp_path) == 2
    captured = capsys.readouterr()
    assert "never logged how many frames reached its window" in captured.err


def test_shown_frames_is_unknown_without_the_line() -> None:
    """Without the line nothing says whether the window showed, which must not read as zero frames."""
    assert mv.shown_frames("Metal: some other report\n") is None


def test_shown_frames_reads_the_line_among_others() -> None:
    """The graphics log holds the context's other reports too, before and after the count."""
    log = "Metal (Apple M5 Max)\n" + SHOWN + "Metal: a draw was skipped\n"
    assert mv.shown_frames(log) == mv.FrameCounts(shown=500, drawn=512)


def test_shown_frames_sums_every_context() -> None:
    """A game that made its context twice showed the frames of both."""
    assert mv.shown_frames(SHOWN + "Metal: 7 of 9 frames were shown in the window\n") == mv.FrameCounts(
        507, 521
    )


def test_shown_frames_keeps_a_zero() -> None:
    """Zero is the count the tool exists to catch, so it must not read as unknown."""
    assert mv.shown_frames("Metal: 0 of 9 frames were shown in the window\n") == mv.FrameCounts(0, 9)


def test_main_reports_validation_messages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Marker lines in the game's output make the run fail with a count and the offending lines."""
    use_output(monkeypatch, BANNER + "a: failed assertion `x'\n-[MTLDebugDevice y]\n")
    assert run_main(tmp_path) == 1
    captured = capsys.readouterr()
    assert "2 validation messages" in captured.out
    assert "a: failed assertion `x'" in captured.out
    assert "-[MTLDebugDevice y]" in captured.out


def test_main_reports_crash_with_validation_messages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A crashing game still fails on its validation messages, whatever the exit code."""
    use_output(
        monkeypatch, BANNER + "-[MTLDebugRenderCommandEncoder draw]:12: failed assertion `x'\n", code=134
    )
    assert run_main(tmp_path) == 1
    captured = capsys.readouterr()
    assert "-[MTLDebugRenderCommandEncoder draw]:12: failed assertion `x'" in captured.out


def test_main_reports_other_exit_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A non-zero exit code without marker lines fails with the code on stderr."""
    use_output(monkeypatch, BANNER + "ok\n", code=3)
    assert run_main(tmp_path) == 2
    captured = capsys.readouterr()
    assert "quit with code 3" in captured.err


def test_missing_banner_is_a_failure(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Output without the banner must not be reported as a clean run."""
    use_output(monkeypatch, "ok\n", code=0)
    assert run_main(tmp_path) == 2
    captured = capsys.readouterr()
    assert "never said it was enabled" in captured.err


def test_a_run_that_fell_back_to_another_renderer_is_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A replay the engine played with OpenGL after Metal failed to start must never pass as validated."""
    use_output(monkeypatch, BANNER + FALLBACK)
    assert run_main(tmp_path) == 2
    captured = capsys.readouterr()
    assert "Metal did not start" in captured.err
    assert "no validation messages" not in captured.out


def test_validation_messages_outrank_a_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """What the layer reported is the reason to show, even when Metal went on to fail."""
    use_output(monkeypatch, BANNER + FALLBACK + "-[MTLDebugDevice y]\n")
    assert run_main(tmp_path) == 1


def test_an_os_error_while_preparing_is_reported(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A folder that can't be prepared means a run that wasn't checked, not a traceback read as a failure."""
    use_output(monkeypatch, BANNER)

    def refuse(*_: object) -> NoReturn:
        raise PermissionError("denied")

    monkeypatch.setattr(rt, "prepare_support_dir", refuse)
    assert run_main(tmp_path) == 2
    captured = capsys.readouterr()
    assert captured.err == "metal_validation: denied\n"


def test_validation_error_is_reported(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A ValidationError raised while running the game is surfaced on stderr with exit code 2."""
    use_output(monkeypatch, "ok\n")

    def raiser(_arguments: Sequence[str], _log: pathlib.Path, _timeout: float) -> tuple[int, str]:
        raise mv.ValidationError("x")

    monkeypatch.setattr(mv, "run", raiser)
    assert run_main(tmp_path) == 2
    captured = capsys.readouterr()
    assert captured.err == "metal_validation: x\n"


@pytest.mark.parametrize(
    ("dotnet", "running", "text"), [(False, False, "dotnet"), (True, True, "already running")]
)
def test_environment_problems_are_reported(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    dotnet: bool,
    running: bool,
    text: str,
) -> None:
    """A missing dotnet or a game that is already running aborts before the game is started."""
    runs = use_output(monkeypatch, "ok\n")
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: dotnet)
    monkeypatch.setattr(rt, "game_is_running", lambda: running)
    assert run_main(tmp_path) == 2
    captured = capsys.readouterr()
    assert text in captured.err
    assert runs == []


def test_missing_replay_is_reported(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A replay path that does not exist fails with 'no replay at'."""
    assert mv.main([str(tmp_path / "none.orarep"), "--output", str(tmp_path / "out")]) == 2
    captured = capsys.readouterr()
    assert "no replay at" in captured.err


def test_dry_run_prints_the_launcher(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """--dry-run describes the launcher command and starts nothing."""
    runs = use_output(monkeypatch, "ok\n")
    assert run_main(tmp_path, "--dry-run") == 0
    captured = capsys.readouterr()
    assert "MTL_DEBUG_LAYER=1" in captured.out
    assert "Game.Platform=Metal" in captured.out
    assert "output: " in captured.out
    assert runs == []
