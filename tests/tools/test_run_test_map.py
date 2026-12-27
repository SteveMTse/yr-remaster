"""Tests for tools/testmaps/run_test_map.py.

Task 0030 wrote the first of them from the runner's specification only; later tasks had the
runner in view.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Iterator, Sequence
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import headless
import run_test_map as rt

# The shell, looked up once, so no test starts a process by a bare name.
SH = shutil.which("sh") or "/bin/sh"

MAP = "mymap"
STAMP = "20240101-101112"


def touch(path: pathlib.Path, when: float) -> None:
    """Set a file's modification time to `when`."""
    os.utime(path, (when, when))


def write_log(path: pathlib.Path, text: str, mtime: float | None = None) -> pathlib.Path:
    """Write `text` to `path`, creating its folder, and optionally pin its modification time."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if mtime is not None:
        touch(path, mtime)
    return path


def launcher_in(tmp_path: pathlib.Path) -> pathlib.Path:
    """Create a file standing in for the game launcher and return its path."""
    path = tmp_path / "openra"
    path.write_text("#!/bin/sh\n", encoding="utf-8")
    return path


def fake_launcher(tmp_path: pathlib.Path, body: str) -> pathlib.Path:
    """Write an executable shell script standing in for the game launcher."""
    path = tmp_path / "fake-launcher"
    path.write_text(f"#!/bin/sh\n{body}", encoding="utf-8")
    path.chmod(0o755)
    return path


def result_of(
    started: bool,
    verdicts: tuple[rt.Verdict, ...],
    done: bool,
    lua_errors: tuple[str, ...] = (),
) -> rt.RunResult:
    """Build a RunResult with no Lua errors unless one is given."""
    return rt.RunResult(started, verdicts, done, lua_errors)


def passing_result(count: int = 2) -> rt.RunResult:
    """A result of `count` passing cases that started and finished."""
    return result_of(True, tuple(rt.Verdict(f"c{i}", True, "ok") for i in range(count)), True)


def failing_result() -> rt.RunResult:
    """A result of one case that started, finished and failed."""
    return result_of(True, (rt.Verdict("move", False, "stuck at x=4"),), True)


# --- run_prefix ---------------------------------------------------------------------


def test_run_prefix_stamps_the_map_and_the_run() -> None:
    assert rt.run_prefix(MAP, STAMP, 3) == f"{MAP}-{STAMP}-run3"


# --- launch_args --------------------------------------------------------------------


def test_launch_args_is_the_exact_command_line(tmp_path: pathlib.Path) -> None:
    assert rt.launch_args(MAP, tmp_path) == [
        "Game.Mod=yr",
        f"Engine.SupportDir={tmp_path}",
        "Graphics.VSync=False",
        "Graphics.Mode=Windowed",
        "Game.ViewportEdgeScroll=False",
        "Debug.PerfText=False",
        f"Launch.Map={MAP}",
    ]


def test_launch_args_puts_the_extra_ones_after_those_they_override(tmp_path: pathlib.Path) -> None:
    """The game takes the last value of an argument that it is given twice."""
    args = rt.launch_args(MAP, tmp_path, ["Game.Mod=/copy/yr"])
    assert args == [*rt.game_args(tmp_path), "Game.Mod=/copy/yr", f"Launch.Map={MAP}"]


# --- the touch window --------------------------------------------------------------


def test_extra_args_of_a_touch_window_lay_the_ui_out_for_touch_in_it_with_the_ios_hosts_input() -> None:
    assert rt.extra_args(headless_run=False, touch_window=(832, 419)) == [
        "Graphics.TouchLayout=True",
        "Graphics.WindowedSize=832,419",
        "Game.UseClassicMouseStyle=True",
        "Game.UseAlternateScrollButton=False",
        "Game.MouseScroll=Standard",
        "Game.ZoomModifier=None",
    ]


def test_a_touch_window_plays_with_every_game_setting_that_the_ios_host_gives() -> None:
    # Without the host's classic mouse style, for one, a drag of the right button doesn't move the view, and a
    # two-finger pan cancels a placing. The platform is the one the Mac picks by itself.
    host = (rt.REPO / "platform" / "ios" / "YRHost" / "Program.cs").read_text(encoding="utf-8")
    given = set(re.findall(r'"(Game\.\w+=\w+)"', host)) - {"Game.Platform=Metal"}
    extra = rt.extra_args(headless_run=False, touch_window=(832, 419))
    args = rt.launch_args("touch-placing", pathlib.Path("support"), extra)

    assert "Game.UseClassicMouseStyle=True" in given
    assert given <= set(args)


def test_extra_args_of_a_plain_run_are_none() -> None:
    assert rt.extra_args(headless_run=False) == []


@pytest.mark.parametrize(
    ("text", "size"),
    [("832x419", (832, 419)), ("594x433", (594, 433)), ("1210x814", (1210, 814)), ("100x9999", (100, 9999))],
)
def test_window_size_reads_width_by_height(text: str, size: tuple[int, int]) -> None:
    assert rt.window_size(text) == size


@pytest.mark.parametrize(
    "text", ["832", "832x", "x419", "832X419", "832 x 419", "99x419", "832x10000", "0832x419", ""]
)
def test_window_size_refuses_anything_else(text: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        rt.window_size(text)


def test_main_dry_run_of_a_touch_window_prints_its_arguments(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))

    assert rt.main([MAP, "--dry-run", "--touch-window", "594x433"]) == 0

    out = capsys.readouterr().out
    assert "Graphics.TouchLayout=True Graphics.WindowedSize=594,433" in out


@pytest.mark.parametrize("other", [["--headless"], ["--app", "/Applications/YR Remaster.app"]])
def test_main_refuses_a_touch_window_without_the_checkouts_window(
    other: list[str], tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))

    with pytest.raises(SystemExit) as raised:
        rt.main([MAP, "--touch-window", "832x419", *other])

    assert raised.value.code == 2


def test_main_gives_each_run_the_touch_window(monkeypatch: pytest.MonkeyPatch) -> None:
    given: list[tuple[int, int] | None] = []

    def fake_run_once(*_: object, touch_window: tuple[int, int] | None, **__: object) -> rt.RunResult:
        given.append(touch_window)
        return passing_result()

    monkeypatch.setattr(rt, "run_once", fake_run_once)
    monkeypatch.setattr(rt, "refused", lambda **_: False)
    monkeypatch.setattr(rt, "prepare_support_dir", lambda *_: None)

    assert rt.main([MAP, "--touch-window", "832x419"]) == 0
    assert given == [(832, 419)]


# --- start_game ---------------------------------------------------------------------


def test_start_game_runs_the_launcher_alone_in_its_process_group(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[tuple[list[str], dict[str, object]]] = []

    def fake_popen(argv: list[str], **kwargs: object) -> object:
        started.append((argv, kwargs))
        return object()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    with pathlib.Path(os.devnull).open("wb") as output:
        rt.start_game(["Game.Mod=yr", "Launch.Replay=a b.orarep"], output)

    [(argv, kwargs)] = started
    assert argv == [str(rt.LAUNCHER), "Game.Mod=yr", "Launch.Replay=a b.orarep"]
    assert kwargs["cwd"] == rt.REPO
    assert kwargs["start_new_session"] is True
    assert kwargs["env"] is None


def test_start_game_adds_variables_to_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """A tool can switch on a check such as Metal's validation layer without losing PATH and HOME."""
    started: list[dict[str, object]] = []
    monkeypatch.setattr(subprocess, "Popen", lambda _argv, **kwargs: started.append(kwargs))
    monkeypatch.setenv("YR_TEST_KEPT", "kept")
    with pathlib.Path(os.devnull).open("wb") as output:
        rt.start_game(["Game.Mod=yr"], output, env={"MTL_DEBUG_LAYER": "1"})

    [kwargs] = started
    env = kwargs["env"]
    assert isinstance(env, dict)
    assert env["MTL_DEBUG_LAYER"] == "1"
    assert env["YR_TEST_KEPT"] == "kept"
    assert "MTL_DEBUG_LAYER" not in os.environ


# --- prepare_support_dir ------------------------------------------------------------


def player_folder(
    tmp_path: pathlib.Path, *, settings: str | None = "Game:\n\tPlatform: Default\n"
) -> pathlib.Path:
    """Create a stand-in for the player's OpenRA folder, with one content file and optional settings."""
    folder = tmp_path / "player"
    write_log(folder / rt.CONTENT_NAME / "ra2" / "ra2.mix", "content\n")
    if settings is not None:
        write_log(folder / rt.SETTINGS_NAME, settings)
    return folder


def test_prepare_support_dir_links_the_content_and_copies_the_settings(tmp_path: pathlib.Path) -> None:
    player = player_folder(tmp_path)
    support = tmp_path / "build" / "support"

    rt.prepare_support_dir(support, player)

    content = support / rt.CONTENT_NAME
    assert content.is_symlink()
    assert content.resolve() == (player / rt.CONTENT_NAME).resolve()
    settings = support / rt.SETTINGS_NAME
    assert not settings.is_symlink()
    assert settings.read_text(encoding="utf-8") == "Game:\n\tPlatform: Default\n"


def test_prepare_support_dir_starts_fresh(tmp_path: pathlib.Path) -> None:
    player = player_folder(tmp_path)
    support = tmp_path / "support"
    rt.prepare_support_dir(support, player)
    write_log(support / rt.LOGS_NAME / "lua.log", "an earlier run\n")
    write_log(support / rt.SETTINGS_NAME, "changed by the game\n")

    rt.prepare_support_dir(support, player)

    assert sorted(path.name for path in support.iterdir()) == [rt.CONTENT_NAME, rt.SETTINGS_NAME]
    assert (support / rt.SETTINGS_NAME).read_text(encoding="utf-8") == "Game:\n\tPlatform: Default\n"


def test_prepare_support_dir_never_changes_the_players_folder(tmp_path: pathlib.Path) -> None:
    """Clearing the old folder removes the link to the content, never the content behind it."""
    player = player_folder(tmp_path)
    support = tmp_path / "support"
    rt.prepare_support_dir(support, player)
    write_log(support / rt.SETTINGS_NAME, "changed by the game\n")

    rt.prepare_support_dir(support, player)
    rt.prepare_support_dir(support, player)

    assert (player / rt.CONTENT_NAME / "ra2" / "ra2.mix").read_text(encoding="utf-8") == "content\n"
    assert (player / rt.SETTINGS_NAME).read_text(encoding="utf-8") == "Game:\n\tPlatform: Default\n"


def test_prepare_support_dir_without_settings_starts_from_the_defaults(tmp_path: pathlib.Path) -> None:
    support = tmp_path / "support"

    rt.prepare_support_dir(support, player_folder(tmp_path, settings=None))

    assert not (support / rt.SETTINGS_NAME).exists()
    assert (support / rt.CONTENT_NAME).is_symlink()


def test_prepare_support_dir_without_content_leaves_everything_alone(tmp_path: pathlib.Path) -> None:
    support = tmp_path / "support"
    write_log(support / rt.LOGS_NAME / "lua.log", "kept\n")

    with pytest.raises(FileNotFoundError, match="no game content"):
        rt.prepare_support_dir(support, tmp_path / "no-player")

    assert (support / rt.LOGS_NAME / "lua.log").read_text(encoding="utf-8") == "kept\n"


# --- parse_lua_log ------------------------------------------------------------------

PASSING_LOG = (
    "TEST mymap started\n"
    "TEST mymap move: PASS (jumped 3 cells)\n"
    "TEST mymap build: PASS (barracks built)\n"
    "TEST mymap done\n"
)


def test_parse_lua_log_of_a_full_passing_run() -> None:
    result = rt.parse_lua_log(PASSING_LOG, MAP)

    assert result.started is True
    assert result.done is True
    assert result.verdicts == (
        rt.Verdict("move", True, "jumped 3 cells"),
        rt.Verdict("build", True, "barracks built"),
    )
    assert result.lua_errors == ()


def test_parse_lua_log_of_a_failing_case() -> None:
    text = "TEST mymap started\nTEST mymap move: FAIL (stuck at x=4)\nTEST mymap done\n"

    result = rt.parse_lua_log(text, MAP)

    assert result.verdicts == (rt.Verdict("move", False, "stuck at x=4"),)
    assert result.passed is False


def test_parse_lua_log_ignores_other_maps() -> None:
    text = "TEST other started\nTEST mymap move: PASS (ok)\nTEST other build: FAIL (nope)\nTEST other done\n"

    result = rt.parse_lua_log(text, MAP)

    assert result.started is False
    assert result.done is False
    assert result.verdicts == (rt.Verdict("move", True, "ok"),)


def test_parse_lua_log_keeps_parentheses_in_the_detail() -> None:
    text = "TEST mymap started\nTEST mymap jump: PASS (jumped (11) cells)\nTEST mymap done\n"

    result = rt.parse_lua_log(text, MAP)

    assert result.verdicts == (rt.Verdict("jump", True, "jumped (11) cells"),)


def test_parse_lua_log_keeps_the_first_verdict_of_a_case() -> None:
    text = (
        "TEST mymap started\nTEST mymap move: PASS (first)\nTEST mymap move: FAIL (second)\nTEST mymap done\n"
    )

    result = rt.parse_lua_log(text, MAP)

    assert result.verdicts == (rt.Verdict("move", True, "first"),)


def test_parse_lua_log_collects_a_lua_error_without_test_lines() -> None:
    result = rt.parse_lua_log("Fatal Lua Error: boom\n", MAP)

    assert result.started is False
    assert result.done is False
    assert result.verdicts == ()
    assert result.lua_errors == ("Fatal Lua Error: boom",)


def test_parse_lua_log_of_empty_text() -> None:
    result = rt.parse_lua_log("", MAP)

    assert result.started is False
    assert result.done is False
    assert result.verdicts == ()
    assert result.lua_errors == ()


# --- RunResult ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("result", "expected_passed", "expected_reason"),
    [
        (passing_result(2), True, "every case passed (2)"),
        (result_of(False, (), False), False, "the script never started"),
        # A Lua error wins over the failed cases.
        (
            result_of(True, (rt.Verdict("a", False, "x"),), True, ("Fatal Lua Error: boom",)),
            False,
            "Lua error: boom",
        ),
        # All cases passed, but the script still hit a Lua error.
        (
            result_of(
                True,
                (rt.Verdict("a", True, "ok"), rt.Verdict("b", True, "ok")),
                True,
                ("Fatal Lua Error: boom",),
            ),
            False,
            "Lua error: boom",
        ),
        (
            result_of(
                True,
                (rt.Verdict("a", True, "ok"), rt.Verdict("b", False, "bad"), rt.Verdict("c", True, "ok")),
                True,
            ),
            False,
            "1 of 3 cases failed: b",
        ),
        # Started but never done.
        (
            result_of(True, (rt.Verdict("a", True, "ok"),), False),
            False,
            "no verdict for every case (crash or timeout)",
        ),
        # Every case passed, in a window that wasn't asked for.
        (
            rt.RunResult(True, (rt.Verdict("a", True, "ok"),), True, (), drawn=True),
            False,
            "the headless platform didn't start, so the game opened a window; its output says why",
        ),
        # Done with nothing to show for it; the last branch is the fallback text.
        (result_of(True, (), True), False, "no verdict for every case (crash or timeout)"),
    ],
)
def test_run_result_passed_and_reason(
    result: rt.RunResult, expected_passed: bool, expected_reason: str
) -> None:
    assert result.passed is expected_passed
    assert result.reason() == expected_reason


# --- test_lines ---------------------------------------------------------------------


def test_test_lines_keeps_order_and_drops_everything_else() -> None:
    text = (
        "some noise\n"
        "TEST mymap started\n"
        "TEST other started\n"
        "TEST mymap move: PASS (ok)\n"
        "Fatal Lua Error: boom\n"
        "TEST mymap done\n"
        "TEST other done\n"
    )

    assert rt.test_lines(text, MAP) == [
        "TEST mymap started",
        "TEST mymap move: PASS (ok)",
        "Fatal Lua Error: boom",
        "TEST mymap done",
    ]


# --- written_since ------------------------------------------------------------------


def test_written_since_filters_by_time_and_pattern_and_sorts(tmp_path: pathlib.Path) -> None:
    since = 1000.0
    before = write_log(tmp_path / "exception-a.log", "a\n", since - 5.0)
    equal = write_log(tmp_path / "exception-b.log", "b\n", since)
    after = write_log(tmp_path / "exception-c.log", "c\n", since + 5.0)
    write_log(tmp_path / "notes.txt", "n\n", since + 5.0)

    found = rt.written_since(tmp_path, rt.EXCEPTION_GLOB, since)

    assert found == [equal, after]
    assert before not in found


def test_written_since_skips_a_log_that_vanished(tmp_path: pathlib.Path) -> None:
    """A log the game deletes mid-scan must not crash the runner."""
    (tmp_path / "exception-gone.log").symlink_to(tmp_path / "missing")
    kept = write_log(tmp_path / "exception-kept.log", "k\n", 2000.0)

    found = rt.written_since(tmp_path, rt.EXCEPTION_GLOB, 1000.0)

    assert found == [kept]


# --- keep_logs ----------------------------------------------------------------------


def test_keep_logs_copies_with_stamped_names(tmp_path: pathlib.Path) -> None:
    lua_log = write_log(tmp_path / "logs" / "lua.log", "TEST mymap done\n")
    first = write_log(tmp_path / "logs" / "exception-1.log", "one\n")
    second = write_log(tmp_path / "logs" / "exception-2.log", "two\n")
    keep_dir = tmp_path / "kept" / "deep"

    kept = rt.keep_logs(lua_log, [first, second], keep_dir, map_name=MAP, stamp=STAMP, run=3)

    assert keep_dir.is_dir()
    assert kept == [
        keep_dir / f"{MAP}-{STAMP}-run3.lua.log",
        keep_dir / f"{MAP}-{STAMP}-run3-exception-1.log",
        keep_dir / f"{MAP}-{STAMP}-run3-exception-2.log",
    ]
    assert kept[0].read_text(encoding="utf-8") == "TEST mymap done\n"
    assert kept[1].read_text(encoding="utf-8") == "one\n"
    assert kept[2].read_text(encoding="utf-8") == "two\n"


def test_keep_logs_without_this_runs_lua_log(tmp_path: pathlib.Path) -> None:
    """A run that wrote no lua.log keeps only the exception logs."""
    first = write_log(tmp_path / "logs" / "exception-1.log", "one\n")
    keep_dir = tmp_path / "kept"

    kept = rt.keep_logs(None, [first], keep_dir, map_name=MAP, stamp=STAMP, run=3)

    assert keep_dir.is_dir()
    assert kept == [keep_dir / f"{MAP}-{STAMP}-run3-exception-1.log"]
    assert kept[0].read_text(encoding="utf-8") == "one\n"


def test_keep_logs_when_the_lua_log_does_not_exist(tmp_path: pathlib.Path) -> None:
    first = write_log(tmp_path / "logs" / "exception-1.log", "one\n")
    keep_dir = tmp_path / "kept"

    missing = tmp_path / "logs" / "missing.lua.log"
    kept = rt.keep_logs(missing, [first], keep_dir, map_name=MAP, stamp=STAMP, run=1)

    assert keep_dir.is_dir()
    assert kept == [keep_dir / f"{MAP}-{STAMP}-run1-exception-1.log"]
    assert kept[0].read_text(encoding="utf-8") == "one\n"


# --- wait_for_result ----------------------------------------------------------------


class FakeProcess:
    """A process whose `poll()` returns None until `exited` is set."""

    def __init__(self, exited: bool = False) -> None:
        self.exited = exited

    def poll(self) -> int | None:
        return 0 if self.exited else None


class FakeClock:
    """A wall clock whose `sleep()` advances it by the requested amount."""

    def __init__(self, start: float = 100.0) -> None:
        self.value = start
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.value

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.value += seconds


class DoneWhileWaitingClock(FakeClock):
    """A clock whose third `sleep()` writes `text` to `path` with a fresh modification time."""

    def __init__(self, path: pathlib.Path, text: str) -> None:
        super().__init__()
        self.path = path
        self.text = text

    def sleep(self, seconds: float) -> None:
        """Advance the clock and write the log on the third call."""
        super().sleep(seconds)
        if len(self.sleeps) == 3:
            write_log(self.path, self.text)


def wait(
    process: rt.Polled,
    lua_log: pathlib.Path,
    launched_at: float,
    timeout: float,
    clock: FakeClock,
    *,
    headless_output: pathlib.Path | None = None,
) -> rt.RunResult:
    """Call `rt.wait_for_result` with the fake clock and the fake sleep."""
    return rt.wait_for_result(
        process,
        lua_log,
        MAP,
        launched_at=launched_at,
        timeout=timeout,
        headless_output=headless_output,
        now=clock.now,
        sleep=clock.sleep,
    )


def test_wait_for_result_returns_as_soon_as_the_run_is_done(tmp_path: pathlib.Path) -> None:
    log = write_log(tmp_path / "lua.log", PASSING_LOG, 1005.0)
    clock = FakeClock()

    result = wait(FakeProcess(), log, 1000.0, 30.0, clock)

    assert result.done is True
    assert result.passed is True
    assert clock.sleeps == []


@pytest.mark.parametrize(
    "said", ["", f"{headless.PLATFORM_LINE}\n"], ids=["at once", "after its platform's line"]
)
def test_wait_for_result_gives_up_a_headless_game_that_opened_a_window(
    tmp_path: pathlib.Path, said: str
) -> None:
    """Nobody could watch it at that speed, and it isn't the run that was asked for."""
    log = write_log(tmp_path / "lua.log", "TEST mymap started\nTEST mymap move: PASS (ok)\n", 1005.0)
    output = write_log(tmp_path / "out.log", f"{said}{rt.FALLBACK_LINE}. Fallback in place.\n")
    clock = FakeClock()

    result = wait(FakeProcess(), log, 1000.0, 30.0, clock, headless_output=output)

    assert result.drawn is True
    assert clock.sleeps == []


def test_wait_for_result_waits_for_a_headless_game_that_draws_nothing(tmp_path: pathlib.Path) -> None:
    log = tmp_path / "lua.log"
    output = write_log(tmp_path / "out.log", f"{headless.PLATFORM_LINE}\n")
    clock = DoneWhileWaitingClock(log, PASSING_LOG)

    result = wait(FakeProcess(), log, 1000.0, 30.0, clock, headless_output=output)

    assert result.passed is True
    assert len(clock.sleeps) == 3


def test_wait_for_result_ignores_a_stale_log(tmp_path: pathlib.Path) -> None:
    log = write_log(tmp_path / "lua.log", PASSING_LOG, 995.0)

    result = wait(FakeProcess(exited=True), log, 1000.0, 30.0, FakeClock())

    assert result.started is False
    assert result.done is False
    assert result.verdicts == ()


def test_wait_for_result_returns_the_verdicts_when_the_process_exits(tmp_path: pathlib.Path) -> None:
    log = write_log(
        tmp_path / "lua.log",
        "TEST mymap started\nTEST mymap move: PASS (ok)\n",
        1005.0,
    )

    result = wait(FakeProcess(exited=True), log, 1000.0, 30.0, FakeClock())

    assert result.started is True
    assert result.done is False
    assert result.verdicts == (rt.Verdict("move", True, "ok"),)


def test_wait_for_result_times_out(tmp_path: pathlib.Path) -> None:
    log = write_log(tmp_path / "lua.log", "TEST mymap started\n", 1005.0)
    clock = FakeClock()
    start = clock.now()

    result = wait(FakeProcess(), log, start, 10.0, clock)

    assert result.done is False
    assert 10.0 < clock.value - start <= 10.0 + rt.POLL_SECONDS


def test_wait_for_result_sees_a_done_line_written_while_waiting(tmp_path: pathlib.Path) -> None:
    log = tmp_path / "lua.log"
    clock = DoneWhileWaitingClock(log, PASSING_LOG)

    result = wait(FakeProcess(), log, 1000.0, 30.0, clock)

    assert result.done is True
    assert result.passed is True
    assert len(clock.sleeps) == 3


def test_wait_for_result_reads_the_log_after_seeing_the_exit(tmp_path: pathlib.Path) -> None:
    """Lines the game writes just before it exits still count."""
    log = write_log(tmp_path / "lua.log", "TEST mymap started\n", 1005.0)

    class LastWordsProcess:
        """Writes the rest of the log, then reports its exit, all within one poll."""

        def poll(self) -> int | None:
            write_log(log, PASSING_LOG, 1006.0)
            return 0

    result = wait(LastWordsProcess(), log, 1000.0, 30.0, FakeClock())

    assert result.done is True
    assert result.passed is True


def test_wait_for_result_returns_at_a_lua_error(tmp_path: pathlib.Path) -> None:
    """A Lua error already failed the run, so polling on would only burn the timeout."""
    log = write_log(tmp_path / "lua.log", "TEST mymap started\nFatal Lua Error: boom\n")
    clock = FakeClock()

    result = wait(FakeProcess(), log, 0.0, 600.0, clock)

    assert result.lua_errors == ("Fatal Lua Error: boom",)
    assert clock.sleeps == []


def test_wait_for_result_returns_at_a_crash_while_the_launcher_waits(tmp_path: pathlib.Path) -> None:
    """An app's launcher holds a crash prompt after its game crashes, so the exception log ends the wait."""
    lua_log = write_log(tmp_path / "lua.log", "TEST mymap started\n", 1000.0)
    write_log(tmp_path / "exception-1.log", "crashed\n", 1000.0)
    clock = FakeClock()

    result = wait(FakeProcess(), lua_log, 999.0, 60.0, clock)

    assert result.done is False
    assert clock.sleeps == []


def test_wait_for_result_passes_over_an_earlier_runs_crash(tmp_path: pathlib.Path) -> None:
    lua_log = write_log(tmp_path / "lua.log", "TEST mymap started\n", 1000.0)
    write_log(tmp_path / "exception-0.log", "crashed\n", 900.0)
    clock = FakeClock()

    wait(FakeProcess(), lua_log, 999.0, 3.0, clock)

    assert sum(clock.sleeps) > 3.0


# --- _still_running, _group_alive --------------------------------------------------

GAME_GROUP = 4242


def test_still_running_asks_every_group_once_the_launcher_has_exited(monkeypatch: pytest.MonkeyPatch) -> None:
    """The game the launcher started can outlive it, so a run is over only once all its groups are gone."""
    process: subprocess.Popen[bytes] = subprocess.Popen([sys.executable, "-c", "pass"])
    process.wait()
    signals: list[tuple[int, int]] = []

    def only_the_game_left(pgid: int, sig: int) -> None:
        signals.append((pgid, sig))
        if pgid != GAME_GROUP:
            raise ProcessLookupError(3, "No such process")

    monkeypatch.setattr(os, "killpg", only_the_game_left)
    assert rt._still_running(process, [process.pid, GAME_GROUP]) is True
    assert signals == [(process.pid, 0), (GAME_GROUP, 0)]

    def gone(*_: object) -> None:
        raise ProcessLookupError(3, "No such process")

    monkeypatch.setattr(os, "killpg", gone)
    assert rt._still_running(process, [process.pid, GAME_GROUP]) is False


def test_still_running_while_the_launcher_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """A launcher that hasn't exited is enough, whatever its groups answer."""
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:

        def gone(*_: object) -> None:
            raise ProcessLookupError(3, "No such process")

        monkeypatch.setattr(os, "killpg", gone)
        assert rt._still_running(process, [process.pid]) is True
    finally:
        process.kill()
        process.wait()


def test_group_alive_counts_unreaped_processes_as_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    """A dead launcher must not keep the runner waiting on a group that only holds unreaped processes."""
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    process.wait()

    def eperm(*_: object) -> None:
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(os, "killpg", eperm)

    assert rt._group_alive(process.pid) is False


# --- game_groups, process_groups ---------------------------------------------------


def test_game_groups_start_with_the_launchers_own_then_the_others_in_its_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An app's launcher starts the game as a task in a group of its own, which stays in the launcher's
    session, and so may what the game starts."""
    listed = [(100, 100), (101, 101), (102, 101), (103, 103), (200, 200), (300, 300), (400, 400)]
    sessions = {100: 100, 101: 100, 102: 100, 103: 100, 200: 200, 400: 400}

    def getsid(pid: int) -> int:
        if pid == 400:
            raise PermissionError(1, "Operation not permitted")
        if pid not in sessions:
            raise ProcessLookupError(3, "No such process")
        return sessions[pid]

    monkeypatch.setattr(os, "getsid", getsid)
    monkeypatch.setattr(rt, "process_groups", lambda: listed)
    assert rt.game_groups(100) == [100, 101, 103]

    # Once the launcher has gone, its session still holds the game.
    monkeypatch.setattr(rt, "process_groups", lambda: listed[1:])
    assert rt.game_groups(100) == [100, 101, 103]


def test_process_groups_lists_this_process_with_its_group() -> None:
    assert (os.getpid(), os.getpgrp()) in rt.process_groups()


def test_process_groups_needs_ps(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _: None)

    with pytest.raises(RuntimeError, match="needs ps"):
        rt.process_groups()


# --- stop ---------------------------------------------------------------------------


@pytest.mark.skipif(not hasattr(os, "setsid"), reason="needs process groups")
def test_stop_terminates_the_process_group() -> None:
    proc = subprocess.Popen([SH, "-c", "exec sleep 30"], start_new_session=True)
    try:
        rt.stop(proc)
        assert proc.poll() is not None

        rt.stop(proc)  # harmless once it already exited
        assert proc.poll() is not None
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


@pytest.mark.skipif(not hasattr(os, "setsid"), reason="needs process groups")
def test_stop_escalates_to_sigkill(monkeypatch: pytest.MonkeyPatch) -> None:
    """A game that ignores SIGTERM is killed once the grace period runs out."""
    # The ignored TERM is inherited by `sleep`, so the group survives the first signal. The
    # script says when the trap is set, so that SIGTERM can't arrive before it.
    proc = subprocess.Popen(
        [SH, "-c", "trap '' TERM; echo ready; exec sleep 30"], stdout=subprocess.PIPE, start_new_session=True
    )
    monkeypatch.setattr(rt, "STOP_GRACE_SECONDS", 0.5)
    try:
        assert proc.stdout is not None
        assert proc.stdout.readline() == b"ready\n"

        rt.stop(proc)

        assert proc.returncode == -signal.SIGKILL
    finally:
        if proc.stdout is not None:
            proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def record_group_signals(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    """Record each signal sent to a process group, with the group, as the signals still go out.

    A test can then tell a SIGTERM that worked from a SIGKILL after the grace period.
    """
    sent: list[tuple[int, int]] = []
    real_killpg = os.killpg

    def recording_killpg(pgid: int, sig: int) -> None:
        # Signal 0 only asks whether the group is alive.
        if sig != 0:
            sent.append((pgid, sig))
        real_killpg(pgid, sig)

    monkeypatch.setattr(os, "killpg", recording_killpg)
    return sent


@contextlib.contextmanager
def game_left_by_its_launcher(*, ignores_sigterm: bool) -> Iterator[tuple[subprocess.Popen[bytes], int]]:
    """A launcher that started a game in its process group and exited; yields it and the game's pid."""
    # An ignored TERM is inherited by `sleep`. The game's output goes elsewhere, so the pipe closes
    # when the launcher exits.
    trap = "trap '' TERM; " if ignores_sigterm else ""
    launcher = subprocess.Popen(
        [SH, "-c", f"{trap}sleep 30 > /dev/null & echo $!"], stdout=subprocess.PIPE, start_new_session=True
    )
    game = 0
    try:
        assert launcher.stdout is not None
        game = int(launcher.stdout.readline())
        launcher.wait(timeout=10)
        yield launcher, game
    finally:
        if launcher.stdout is not None:
            launcher.stdout.close()
        if game:
            with contextlib.suppress(ProcessLookupError):
                os.kill(game, signal.SIGKILL)


@contextlib.contextmanager
def game_in_a_group_of_its_own() -> Iterator[tuple[subprocess.Popen[bytes], int]]:
    """A launcher in a session of its own that waits on a game it started in a process group of its own, as an
    app's launcher does; yields it and the game's pid."""
    starter = (
        "import subprocess; "
        "game = subprocess.Popen(['sleep', '30'], process_group=0, stdout=subprocess.DEVNULL); "
        "print(game.pid, flush=True); "
        "game.wait()"
    )
    launcher = subprocess.Popen(
        [sys.executable, "-c", starter], stdout=subprocess.PIPE, start_new_session=True
    )
    game = 0
    try:
        assert launcher.stdout is not None
        game = int(launcher.stdout.readline())
        yield launcher, game
    finally:
        if launcher.stdout is not None:
            launcher.stdout.close()
        for pid in (game, launcher.pid):
            if pid:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGKILL)
        launcher.wait(timeout=10)


def wait_until_gone(pid: int) -> None:
    """Fail unless process `pid` is gone within five seconds."""
    deadline = time.monotonic() + 5.0
    while True:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        if time.monotonic() >= deadline:
            pytest.fail(f"process {pid} survived its process group")
        time.sleep(0.1)


@pytest.mark.skipif(not hasattr(os, "setsid"), reason="needs process groups")
def test_stop_kills_a_game_that_outlives_its_launcher(monkeypatch: pytest.MonkeyPatch) -> None:
    """The signal goes to the whole group, so a game started by the launcher dies too."""
    sent = record_group_signals(monkeypatch)
    monkeypatch.setattr(rt, "STOP_GRACE_SECONDS", 0.5)
    with game_left_by_its_launcher(ignores_sigterm=False) as (launcher, game):
        rt.stop(launcher)

        assert [sig for _, sig in sent] == [signal.SIGTERM]
        wait_until_gone(game)


@pytest.mark.skipif(not hasattr(os, "setsid"), reason="needs process groups")
def test_stop_kills_a_game_that_its_launcher_started_in_a_group_of_its_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An app's launcher starts the game in a group of its own: both are stopped, the launcher's first, as the
    engine's Mac launcher shows a crash prompt when its game ends before it does."""
    sent = record_group_signals(monkeypatch)
    monkeypatch.setattr(rt, "STOP_GRACE_SECONDS", 0.5)
    with game_in_a_group_of_its_own() as (launcher, game):
        rt.stop(launcher)

        assert sent == [(launcher.pid, signal.SIGTERM), (game, signal.SIGTERM)]
        assert launcher.returncode is not None
        wait_until_gone(game)


@pytest.mark.skipif(not hasattr(os, "setsid"), reason="needs process groups")
def test_stop_signals_the_launcher_before_it_lists_its_session(monkeypatch: pytest.MonkeyPatch) -> None:
    """A launcher still running when its session is listed could start a game that the listing misses."""
    sent = record_group_signals(monkeypatch)
    monkeypatch.setattr(rt, "STOP_GRACE_SECONDS", 0.5)
    sent_when_listed: list[list[tuple[int, int]]] = []
    real_process_groups = rt.process_groups

    def recording_process_groups() -> list[tuple[int, int]]:
        sent_when_listed.append(list(sent))
        return real_process_groups()

    monkeypatch.setattr(rt, "process_groups", recording_process_groups)
    with game_in_a_group_of_its_own() as (launcher, game):
        rt.stop(launcher)

        assert sent_when_listed == [[(launcher.pid, signal.SIGTERM)]]
        wait_until_gone(game)


@pytest.mark.skipif(not hasattr(os, "setsid"), reason="needs process groups")
def test_stop_kills_a_game_in_a_group_of_its_own_whose_launcher_died(monkeypatch: pytest.MonkeyPatch) -> None:
    """The game stays in its launcher's session, where it is found once nothing leads to it."""
    sent = record_group_signals(monkeypatch)
    monkeypatch.setattr(rt, "STOP_GRACE_SECONDS", 0.5)
    with game_in_a_group_of_its_own() as (launcher, game):
        launcher.kill()
        launcher.wait(timeout=10)

        rt.stop(launcher)

        assert (game, signal.SIGTERM) in sent
        wait_until_gone(game)


@pytest.mark.skipif(not hasattr(os, "setsid"), reason="needs process groups")
def test_stop_kills_a_game_that_ignores_sigterm_after_its_launcher_exited(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A game that ignores SIGTERM is killed even when its launcher already exited."""
    sent = record_group_signals(monkeypatch)
    monkeypatch.setattr(rt, "STOP_GRACE_SECONDS", 0.5)
    with game_left_by_its_launcher(ignores_sigterm=True) as (launcher, game):
        rt.stop(launcher)

        assert [sig for _, sig in sent] == [signal.SIGTERM, signal.SIGKILL]
        wait_until_gone(game)


# --- run_once -----------------------------------------------------------------------

# It waits before writing: file timestamps on Linux come from a coarse clock, so a file written
# right after the launch could look older than the launch.
PASSING_LAUNCHER = """\
sleep 0.2
{
    echo "TEST mymap started"
    echo "TEST mymap move: PASS (ok)"
    echo "TEST mymap done"
} > "$FAKE_TESTMAP_LOGS/lua.log"
echo "launched with $*"
sleep 30
"""

CRASHING_LAUNCHER = """\
echo "the game died"
exit 3
"""

PICTURING_LAUNCHER = f"""\
sleep 0.2
mkdir -p "$FAKE_TESTMAP_LOGS/../{rt.PICTURES}"
echo "drawn" > "$FAKE_TESTMAP_LOGS/../{rt.PICTURES}/tab.png"
{PASSING_LAUNCHER}"""

# A packaged app's launcher: it starts its game as a task in a group of its own, as the engine's Mac launcher
# does. Then it writes what the game would, in its new account's home: a picture, and the verdicts last.
APP_LAUNCHER_SCRIPT = """\
import os
import pathlib
import subprocess
import sys
import time

time.sleep(0.2)
print("launched with", " ".join(sys.argv[1:]))
print("home", os.environ["HOME"], "path", os.environ["PATH"], "folder", os.getcwd())
game = subprocess.Popen(["sleep", "30"], process_group=0)
print("game", game.pid, flush=True)
support = pathlib.Path(os.environ["HOME"], {support!r})
pictures = support / {pictures!r}
pictures.mkdir(parents=True, exist_ok=True)
(pictures / "tab.png").write_text("drawn\\n")
logs = support / {logs!r}
logs.mkdir(parents=True, exist_ok=True)
(logs / "lua.log").write_text("TEST mymap started\\nTEST mymap move: PASS (ok)\\nTEST mymap done\\n")
game.wait()
"""


def run_with_fake_launcher(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    body: str,
    *,
    timeout: float = 30.0,
    headless_run: bool = False,
) -> rt.RunResult:
    """Point the runner at a fake launcher script and run `MAP` once in tmp_path's support folder."""
    logs = tmp_path / "support" / rt.LOGS_NAME
    logs.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("FAKE_TESTMAP_LOGS", str(logs))
    monkeypatch.setattr(rt, "LAUNCHER", fake_launcher(tmp_path, body))
    monkeypatch.setattr(rt, "POLL_SECONDS", 0.05)

    return rt.run_once(
        MAP,
        1,
        support=tmp_path / "support",
        keep=tmp_path / "kept",
        timeout=timeout,
        stamp=STAMP,
        headless_run=headless_run,
    )


def test_run_once_keeps_the_logs_of_a_passing_run(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A passing run keeps its lua.log and the launcher's own output."""
    result = run_with_fake_launcher(tmp_path, monkeypatch, PASSING_LAUNCHER)

    prefix = rt.run_prefix(MAP, STAMP, 1)
    keep_dir = tmp_path / "kept"
    out_log = keep_dir / f"{prefix}.out.log"

    assert result.passed is True
    assert (keep_dir / f"{prefix}.lua.log").is_file()
    assert out_log.is_file()
    expected = " ".join(rt.launch_args(MAP, tmp_path / "support"))
    assert f"launched with {expected}" in out_log.read_text(encoding="utf-8")

    out = capsys.readouterr().out
    assert "run 1: PASS - every case passed (1)" in out
    for line in ("TEST mymap started", "TEST mymap move: PASS (ok)", "TEST mymap done"):
        assert line in out
    assert out.count("kept ") == 2


def test_run_once_keeps_the_pictures_of_this_run(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The next run removes its support folder, and the pictures with it."""
    earlier = write_log(tmp_path / "support" / rt.PICTURES / "earlier.png", "old\n", time.time() - 100.0)

    result = run_with_fake_launcher(tmp_path, monkeypatch, PICTURING_LAUNCHER)

    prefix = rt.run_prefix(MAP, STAMP, 1)
    assert result.passed is True
    assert (tmp_path / "kept" / f"{prefix}-tab.png").read_text(encoding="utf-8") == "drawn\n"
    assert not (tmp_path / "kept" / f"{prefix}-{earlier.name}").exists()


def stand_in_app(tmp_path: pathlib.Path) -> pathlib.Path:
    """A packaged app whose launcher runs APP_LAUNCHER_SCRIPT."""
    bundle = app_in(tmp_path)
    script = tmp_path / "launcher.py"
    script.write_text(
        APP_LAUNCHER_SCRIPT.format(
            support=str(rt.HOME_SUPPORT), pictures=str(rt.PICTURES), logs=rt.LOGS_NAME
        ),
        encoding="utf-8",
    )
    launcher = bundle / rt.APP_LAUNCHER
    launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
    return bundle


@pytest.mark.skipif(not hasattr(os, "setsid"), reason="needs process groups")
def test_run_once_plays_an_app_as_a_new_account_and_stops_its_game(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The app's launcher gets the app's arguments, a new account's environment and the root folder, the
    run keeps the game's picture, and the game that the launcher started in a group of its own ends with the
    run."""
    monkeypatch.setattr(rt, "POLL_SECONDS", 0.05)
    home = tmp_path / "home"
    app = rt.AppRun(stand_in_app(tmp_path), home, rt.INSTALLED_CONTENT)

    result = rt.run_once(
        MAP, 1, support=home / rt.HOME_SUPPORT, keep=tmp_path / "kept", timeout=30.0, stamp=STAMP, app=app
    )

    assert result.passed is True
    prefix = rt.run_prefix(MAP, STAMP, 1)
    assert (tmp_path / "kept" / f"{prefix}-tab.png").read_text(encoding="utf-8") == "drawn\n"
    output = (tmp_path / "kept" / f"{prefix}{rt.OUTPUT_LOG_SUFFIX}").read_text(encoding="utf-8")
    assert f"launched with {' '.join(rt.app_args(MAP))}" in output
    assert f"home {home} path {rt.SYSTEM_PATH} folder {rt.FILESYSTEM_ROOT}" in output
    game = re.search(r"^game (\d+)$", output, re.MULTILINE)
    assert game is not None
    wait_until_gone(int(game[1]))
    assert "run 1: PASS" in capsys.readouterr().out


def test_run_once_hands_the_headless_arguments_to_the_game(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without them the game would open a window and play at its usual pace."""
    launcher = f'echo "{headless.PLATFORM_LINE}"\n{PASSING_LAUNCHER}'
    result = run_with_fake_launcher(tmp_path, monkeypatch, launcher, headless_run=True)

    assert result.passed is True
    expected = " ".join(rt.launch_args(MAP, tmp_path / "support", headless.game_args(rt.HEADLESS_MOD)))
    output = (tmp_path / "kept" / f"{rt.run_prefix(MAP, STAMP, 1)}.out.log").read_text(encoding="utf-8")
    assert f"launched with {expected}" in output


def test_run_once_fails_a_headless_run_that_opened_a_window(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = run_with_fake_launcher(tmp_path, monkeypatch, PASSING_LAUNCHER, headless_run=True)

    assert result.passed is False
    assert "run 1: FAIL - the headless platform didn't start" in capsys.readouterr().out


def test_run_once_keeps_no_log_from_an_earlier_run(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A crashing run keeps neither a lua.log nor an exception log that predates its launch."""
    logs = tmp_path / "support" / rt.LOGS_NAME
    logs.mkdir(parents=True)
    write_log(logs / "lua.log", PASSING_LOG, time.time() - 100.0)
    write_log(logs / "exception-old.log", "old\n", time.time() - 100.0)

    result = run_with_fake_launcher(tmp_path, monkeypatch, CRASHING_LAUNCHER)

    prefix = rt.run_prefix(MAP, STAMP, 1)

    assert result.passed is False
    assert result.reason() == "the script never started"
    out = capsys.readouterr().out
    assert "run 1: the game exited by itself with code 3" in out
    assert not (tmp_path / "kept" / f"{prefix}.lua.log").exists()
    assert not list((tmp_path / "kept").glob(f"{prefix}-exception-*.log"))


def test_run_once_stops_the_game_with_sigterm(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The launcher runs in its own process group, so stopping the run reaches it."""
    launched: list[subprocess.Popen[bytes]] = []
    real_launch = rt.launch

    def keeping_launch(*args: Any) -> subprocess.Popen[bytes]:
        launched.append(real_launch(*args))
        return launched[-1]

    monkeypatch.setattr(rt, "launch", keeping_launch)
    run_with_fake_launcher(tmp_path, monkeypatch, PASSING_LAUNCHER)

    assert [process.returncode for process in launched] == [-signal.SIGTERM]


def test_run_once_does_not_blame_a_game_it_stopped(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A game the runner stopped at the timeout didn't exit by itself."""
    result = run_with_fake_launcher(tmp_path, monkeypatch, "sleep 30\n", timeout=0.5)

    assert result.reason() == "the script never started"
    assert "exited by itself" not in capsys.readouterr().out


# --- main ---------------------------------------------------------------------------


def test_main_dry_run_launches_nothing(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))

    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("a dry run must not launch the game")

    monkeypatch.setattr(rt, "run_once", boom)
    monkeypatch.setattr(rt, "game_is_running", boom)
    monkeypatch.setattr(rt, "prepare_support_dir", boom)

    code = rt.main([MAP, "--dry-run", "--keep", str(tmp_path / "kept")])

    assert code == 0
    out = capsys.readouterr().out
    assert " ".join(rt.launch_args(MAP, rt.SUPPORT)) in out
    assert f"support folder: {rt.SUPPORT}" in out


def test_main_rejects_zero_runs(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))

    with pytest.raises(SystemExit) as raised:
        rt.main([MAP, "--runs", "0"])

    assert raised.value.code == 2


@pytest.mark.parametrize("quorum", ["0", "3"])
def test_main_rejects_a_quorum_outside_the_runs(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, quorum: str
) -> None:
    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))

    with pytest.raises(SystemExit) as raised:
        rt.main([MAP, "--runs", "2", "--min-passed", quorum])

    assert raised.value.code == 2


def test_main_without_a_launcher(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(rt, "LAUNCHER", tmp_path / "no-such-launcher")
    monkeypatch.setattr(rt, "game_is_running", lambda: False)

    assert rt.main([MAP]) == 2
    assert capsys.readouterr().err != ""


def test_main_without_dotnet(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Without `dotnet` on PATH the run stops before launching anything."""
    launched: list[str] = []

    def fake_launch(map_name: str, *_: object) -> subprocess.Popen[bytes]:
        launched.append(map_name)
        raise AssertionError("nothing may be launched without dotnet")

    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("the game check must come after the dotnet check")

    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: False)
    monkeypatch.setattr(rt, "game_is_running", boom)
    monkeypatch.setattr(rt, "launch", fake_launch)

    assert rt.main([MAP]) == 2
    assert capsys.readouterr().err != ""
    assert launched == []


def test_main_without_content(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Without installed content the run stops before preparing or launching anything."""

    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("nothing may run without content")

    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: True)
    monkeypatch.setattr(rt, "USER_SUPPORT", tmp_path / "no-player")
    monkeypatch.setattr(rt, "game_is_running", lambda: False)
    monkeypatch.setattr(rt, "prepare_support_dir", boom)
    monkeypatch.setattr(rt, "run_once", boom)

    assert rt.main([MAP]) == 2
    assert "no game content" in capsys.readouterr().err


@pytest.fixture
def ready(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A Mac with everything that a headless run needs, in a folder of its own, which it returns."""
    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: True)
    monkeypatch.setattr(rt, "USER_SUPPORT", player_folder(tmp_path))
    monkeypatch.setattr(rt, "game_is_running", lambda: False)
    monkeypatch.setattr(rt, "SUPPORT", tmp_path / "support")
    monkeypatch.setattr(rt, "HEADLESS_MOD", tmp_path / "headless" / "yr")
    monkeypatch.setattr(rt, "HEADLESS_PLATFORM", write_log(tmp_path / "bin" / "null.dll", ""))
    return tmp_path


def test_a_headless_run_plays_the_mods_copy_with_nothing_drawn(
    ready: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    given: list[bool] = []

    def fake_run_once(*_: object, headless_run: bool, **__: object) -> rt.RunResult:
        assert (ready / "headless" / "yr" / "mod.yaml").is_file()
        given.append(headless_run)
        return passing_result()

    monkeypatch.setattr(rt, "run_once", fake_run_once)

    assert rt.main([MAP, "--headless"]) == 0
    assert rt.main([MAP]) == 0
    assert given == [True, False]


def test_a_headless_run_leaves_the_copy_of_a_running_game_alone(
    ready: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    copy = ready / "headless" / "yr"
    copy.mkdir(parents=True)
    kept = write_log(copy / "of-the-running-game.yaml", "")
    monkeypatch.setattr(rt, "game_is_running", lambda: True)

    assert rt.main([MAP, "--headless"]) == 2
    assert "already running" in capsys.readouterr().err
    assert kept.is_file()


def test_a_manifest_that_cannot_be_played_headless_is_an_error(
    ready: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    mod = ready / "mods" / "yr"
    mod.mkdir(parents=True)
    write_log(mod / "mod.yaml", "Metadata:\n")
    monkeypatch.setattr(rt, "MOD", mod)
    monkeypatch.setattr(rt, "run_once", lambda *_, **__: passing_result())

    assert rt.main([MAP, "--headless"]) == 2
    assert "run_test_map: the mod's manifest should have one speed" in capsys.readouterr().err


def test_a_headless_run_needs_its_platform(
    ready: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The game goes on with a window when a platform is missing, which is not what was asked for."""
    monkeypatch.setattr(rt, "run_once", lambda *_, **__: passing_result())
    monkeypatch.setattr(rt, "HEADLESS_PLATFORM", ready / "no-such.dll")

    assert rt.main([MAP, "--headless"]) == 2
    assert "no headless platform" in capsys.readouterr().err
    assert rt.main([MAP]) == 0


def test_a_headless_dry_run_makes_no_copy(ready: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert rt.main([MAP, "--headless", "--dry-run"]) == 0
    assert " ".join(headless.game_args(ready / "headless" / "yr")) in capsys.readouterr().out
    assert not (ready / "headless").exists()


def test_main_while_the_game_is_running(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: True)
    monkeypatch.setattr(rt, "USER_SUPPORT", player_folder(tmp_path))
    monkeypatch.setattr(rt, "game_is_running", lambda: True)

    assert rt.main([MAP]) == 2
    assert "already running" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("results", "quorum", "expected_code", "expected_line"),
    [
        ((passing_result(), passing_result()), [], 0, "2/2 runs passed"),
        ((passing_result(), failing_result()), [], 1, "1/2 runs passed"),
        ((passing_result(), failing_result()), ["--min-passed", "1"], 0, "1/2 runs passed"),
        ((failing_result(), failing_result()), ["--min-passed", "1"], 1, "0/2 runs passed"),
    ],
)
def test_main_counts_the_runs(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    results: tuple[rt.RunResult, ...],
    quorum: list[str],
    expected_code: int,
    expected_line: str,
) -> None:
    calls: list[str] = []
    player = player_folder(tmp_path)

    def fake_prepare(support: pathlib.Path, user_support: pathlib.Path) -> None:
        assert (support, user_support) == (rt.SUPPORT, player)
        calls.append("prepare")

    def fake_run_once(_map_name: str, run: int, *, support: pathlib.Path, **_kwargs: object) -> rt.RunResult:
        assert support == rt.SUPPORT
        calls.append(f"run {run}")
        return results[run - 1]

    monkeypatch.setattr(rt, "LAUNCHER", launcher_in(tmp_path))
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: True)
    monkeypatch.setattr(rt, "USER_SUPPORT", player)
    monkeypatch.setattr(rt, "SUPPORT", tmp_path / "support")
    monkeypatch.setattr(rt, "game_is_running", lambda: False)
    monkeypatch.setattr(rt, "prepare_support_dir", fake_prepare)
    monkeypatch.setattr(rt, "run_once", fake_run_once)

    code = rt.main([MAP, "--runs", "2", *quorum])

    assert code == expected_code
    assert calls == ["prepare", "run 1", "prepare", "run 2"]
    assert expected_line in capsys.readouterr().out


# --- dotnet_on_path and game_is_running ---------------------------------------------


def test_dotnet_on_path_follows_which(monkeypatch: pytest.MonkeyPatch) -> None:
    """The launcher finds dotnet through PATH, so the runner checks the same way before starting a game."""
    monkeypatch.setattr(shutil, "which", lambda _: "/usr/local/bin/dotnet")
    assert rt.dotnet_on_path() is True

    monkeypatch.setattr(shutil, "which", lambda _: None)
    assert rt.dotnet_on_path() is False


def test_game_is_running_asks_pgrep_for_the_game(monkeypatch: pytest.MonkeyPatch) -> None:
    """A game the player already has open is theirs: the runner must neither play beside nor stop it."""
    codes: list[int] = [0]
    calls: list[list[str]] = []

    def pgrep(command: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        calls.append(command)
        return subprocess.CompletedProcess(command, codes[0])

    monkeypatch.setattr(shutil, "which", lambda _: "/usr/bin/pgrep")
    monkeypatch.setattr(subprocess, "run", pgrep)

    codes[0] = 0
    assert rt.game_is_running() is True
    codes[0] = 1
    assert rt.game_is_running() is False

    assert calls == [["/usr/bin/pgrep", "-f", rt.RUNNING_GAME_PATTERN]] * 2


def test_game_is_running_needs_pgrep(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevents the runner from guessing if a game is running when pgrep is unavailable."""
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="needs pgrep"):
        rt.game_is_running()


def test_fell_back_finds_the_engines_line() -> None:
    """The perf tools rely on this line to tell a renderer that started from one the engine replaced."""
    assert rt.fell_back("Renderer initialization failed. Check graphics.log for details.\n") is True
    assert rt.fell_back("Loading mod: yr\n") is False


# --- a packaged app -----------------------------------------------------------------


MANIFEST = "MapFolders:\n\tra2|maps: System\n\t~yr|maps/test: System\n\t~^SupportDir|maps/yr/1.0: User\n"


def app_player_folder(tmp_path: pathlib.Path) -> pathlib.Path:
    """A stand-in for the player's OpenRA folder that holds the installer's content and the HD art too."""
    folder = player_folder(tmp_path)
    write_log(folder / rt.CONTENT_NAME / "yr" / "ra2md.mix", "installed\n")
    write_log(folder / rt.CONTENT_NAME / rt.HD_ART_CONTENT / "art.png", "drawn\n")
    return folder


def app_in(
    tmp_path: pathlib.Path, *, launcher: bool | None = True, manifest: str | None = MANIFEST
) -> pathlib.Path:
    """Create a stand-in for a packaged app, with or without its mod's manifest, and with a launcher that
    runs, none (`launcher` False) or one that doesn't run (None)."""
    app = tmp_path / "YR Remaster.app"
    if launcher is not False:
        write_log(app / rt.APP_LAUNCHER, "#!/bin/sh\n")
        if launcher:
            (app / rt.APP_LAUNCHER).chmod(0o755)
    if manifest is not None:
        write_log(app / rt.APP_MANIFEST, manifest)
    app.mkdir(exist_ok=True)
    return app


def test_app_args_leave_the_mod_and_the_support_folder_to_the_app() -> None:
    """A new account's app finds both by itself: naming them would hide a mistake in how it does."""
    args = rt.app_args(MAP)

    assert args[-1] == f"Launch.Map={MAP}"
    assert "Graphics.Mode=Windowed" in args
    assert not [arg for arg in args if arg.startswith(("Game.Mod=", "Engine.SupportDir="))]


def test_app_args_is_the_exact_command_line() -> None:
    assert rt.app_args(MAP) == [
        "Graphics.Mode=Windowed",
        "Game.ViewportEdgeScroll=False",
        "Debug.PerfText=False",
        f"Launch.Map={MAP}",
    ]


def test_user_map_folder_reads_the_entry_for_the_players_maps() -> None:
    assert rt.user_map_folder(MANIFEST) == pathlib.PurePosixPath("maps/yr/1.0")


def test_user_map_folder_without_one() -> None:
    with pytest.raises(ValueError, match="no folder for the player's maps"):
        rt.user_map_folder("MapFolders:\n\tra2|maps: System\n")


def test_prepare_app_home_holds_the_content_and_the_map_alone(tmp_path: pathlib.Path) -> None:
    """A new account has no settings and only the content it was given: the player's other content and
    settings are left out, though they are there to copy."""
    player = app_player_folder(tmp_path)
    map_folder = write_log(tmp_path / "maps" / MAP / "map.yaml", "Title: mine\n").parent
    home = tmp_path / "home"

    support = rt.prepare_app_home(home, player, map_folder, pathlib.PurePosixPath("maps/yr/1.0"), ("yr",))

    assert support == home / rt.HOME_SUPPORT
    assert [path.name for path in (support / rt.CONTENT_NAME).iterdir()] == ["yr"]
    assert (support / rt.CONTENT_NAME / "yr").resolve() == (player / rt.CONTENT_NAME / "yr").resolve()
    assert (support / "maps" / "yr" / "1.0" / MAP / "map.yaml").read_text(encoding="utf-8") == "Title: mine\n"
    assert sorted(path.name for path in support.iterdir()) == [rt.CONTENT_NAME, "maps"]
    assert [path.name for path in home.iterdir()] == ["Library"]


def test_prepare_app_home_with_the_hd_art(tmp_path: pathlib.Path) -> None:
    player = app_player_folder(tmp_path)
    map_folder = write_log(tmp_path / "maps" / MAP / "map.yaml", "Title: mine\n").parent
    content = ("yr", rt.HD_ART_CONTENT)

    support = rt.prepare_app_home(
        tmp_path / "home", player, map_folder, pathlib.PurePosixPath("maps"), content
    )

    assert sorted(path.name for path in (support / rt.CONTENT_NAME).iterdir()) == sorted(content)
    assert (support / rt.CONTENT_NAME / rt.HD_ART_CONTENT / "art.png").read_text(
        encoding="utf-8"
    ) == "drawn\n"


def test_prepare_app_home_starts_fresh_and_keeps_the_players_content(tmp_path: pathlib.Path) -> None:
    player = app_player_folder(tmp_path)
    map_folder = write_log(tmp_path / "maps" / MAP / "map.yaml", "Title: mine\n").parent
    home = tmp_path / "home"
    rt.prepare_app_home(home, player, map_folder, pathlib.PurePosixPath("maps/yr/1.0"), ("yr",))
    write_log(home / "Library" / "Preferences" / "left.plist", "from the last run\n")

    rt.prepare_app_home(home, player, map_folder, pathlib.PurePosixPath("maps/yr/1.0"), ("yr",))

    assert not (home / "Library" / "Preferences").exists()
    assert (player / rt.CONTENT_NAME / "yr" / "ra2md.mix").read_text(encoding="utf-8") == "installed\n"


def test_prepare_app_home_without_content_leaves_everything_alone(tmp_path: pathlib.Path) -> None:
    """The player has content, but none of the mod that the new account is to have."""
    player = player_folder(tmp_path)
    home = write_log(tmp_path / "home" / "kept", "from the last run\n").parent

    with pytest.raises(FileNotFoundError, match="no game content"):
        rt.prepare_app_home(
            home, player, tmp_path / "maps" / MAP, pathlib.PurePosixPath("maps/yr/1.0"), ("yr",)
        )

    assert (home / "kept").is_file()


def test_start_app_runs_the_apps_launcher_as_a_new_account(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing of this account's environment reaches the app: neither its tools nor its own home."""
    started: list[tuple[list[str], dict[str, object]]] = []

    def fake_popen(argv: list[str], **kwargs: object) -> object:
        started.append((argv, kwargs))
        return object()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setenv("YR_TEST_KEPT", "not for the app")
    app = rt.AppRun(tmp_path / "YR Remaster.app", tmp_path / "home", rt.INSTALLED_CONTENT)
    with pathlib.Path(os.devnull).open("wb") as output:
        rt.start_app(app, ["Launch.Map=mymap"], output)

    [(argv, kwargs)] = started
    assert argv == [str(app.bundle / rt.APP_LAUNCHER), "Launch.Map=mymap"]
    assert kwargs["cwd"] == rt.FILESYSTEM_ROOT
    assert kwargs["start_new_session"] is True
    env = kwargs["env"]
    assert isinstance(env, dict)
    assert sorted(env) == ["HOME", "PATH", "TMPDIR"]
    assert env["HOME"] == str(app.home)
    assert env["PATH"] == rt.SYSTEM_PATH


def test_main_rejects_an_app_without_a_window(tmp_path: pathlib.Path) -> None:
    with pytest.raises(SystemExit) as raised:
        rt.main([MAP, "--app", str(app_in(tmp_path)), "--headless"])

    assert raised.value.code == 2


def test_main_rejects_hd_art_without_an_app() -> None:
    with pytest.raises(SystemExit) as raised:
        rt.main([MAP, "--hd-art"])

    assert raised.value.code == 2


def test_main_dry_run_of_an_app_launches_nothing(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("a dry run must not launch the game")

    monkeypatch.setattr(rt, "run_once", boom)
    monkeypatch.setattr(rt, "game_is_running", boom)
    monkeypatch.setattr(rt, "prepare_app_home", boom)
    app = app_in(tmp_path)

    assert rt.main([MAP, "--app", str(app), "--dry-run"]) == 0

    out = capsys.readouterr().out
    assert " ".join([str(app / rt.APP_LAUNCHER), *rt.app_args(MAP)]) in out
    assert f"home folder: {rt.APP_HOME}, with the content of yr\n" in out


@pytest.mark.parametrize(
    ("launcher", "manifest", "map_there", "error"),
    [
        (False, MANIFEST, True, "no launcher that runs in"),
        (None, MANIFEST, True, "no launcher that runs in"),
        (True, MANIFEST, False, f"no test map {MAP}"),
        (True, MANIFEST, None, "no game content"),
        (True, "MapFolders:\n\tra2|maps: System\n", True, "no folder for the player's maps"),
        (True, None, True, "mod.yaml"),
    ],
)
def test_main_with_an_app_that_cant_play_the_map(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    launcher: bool | None,
    manifest: str | None,
    map_there: bool | None,
    error: str,
) -> None:
    """The run stops before preparing a home folder or launching anything. With `map_there` None, the map is
    there and the player has no content of the mod that the app's installer installs."""

    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("nothing may be prepared or launched")

    test_maps = tmp_path / "test-maps"
    if map_there is not False:
        write_log(test_maps / MAP / "map.yaml", "Title: mine\n")
    player = player_folder(tmp_path) if map_there is None else app_player_folder(tmp_path)
    monkeypatch.setattr(rt, "TEST_MAPS", test_maps)
    monkeypatch.setattr(rt, "USER_SUPPORT", player)
    monkeypatch.setattr(rt, "game_is_running", lambda: False)
    monkeypatch.setattr(rt, "prepare_app_home", boom)
    monkeypatch.setattr(rt, "run_once", boom)

    assert rt.main([MAP, "--app", str(app_in(tmp_path, launcher=launcher, manifest=manifest))]) == 2
    assert error in capsys.readouterr().err


def test_main_plays_each_run_of_an_app_from_a_fresh_home(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    test_maps = tmp_path / "test-maps"
    map_folder = write_log(test_maps / MAP / "map.yaml", "Title: mine\n").parent
    homes: list[tuple[pathlib.Path, pathlib.PurePosixPath, Sequence[str]]] = []
    runs: list[tuple[int, rt.AppRun | None]] = []

    def fake_prepare(
        home: pathlib.Path,
        _user: pathlib.Path,
        folder: pathlib.Path,
        user_maps: pathlib.PurePosixPath,
        content: Sequence[str],
    ) -> pathlib.Path:
        assert folder == map_folder
        homes.append((home, user_maps, content))
        return home / rt.HOME_SUPPORT

    def fake_run_once(map_name: str, run: int, **kwargs: Any) -> rt.RunResult:
        assert map_name == MAP
        assert kwargs["support"] == rt.APP_HOME / rt.HOME_SUPPORT
        runs.append((run, kwargs["app"]))
        return passing_result() if run == 1 else failing_result()

    monkeypatch.setattr(rt, "TEST_MAPS", test_maps)
    monkeypatch.setattr(rt, "USER_SUPPORT", app_player_folder(tmp_path))
    monkeypatch.setattr(rt, "game_is_running", lambda: False)
    monkeypatch.setattr(rt, "prepare_app_home", fake_prepare)
    monkeypatch.setattr(rt, "run_once", fake_run_once)
    # An app holds its own runtime.
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: False)
    app = app_in(tmp_path)

    assert rt.main([MAP, "--app", str(app), "--runs", "2"]) == 1
    # The app starts from the root folder, where a relative path would lead nowhere.
    monkeypatch.chdir(tmp_path)
    assert rt.main([MAP, "--app", app.name, "--hd-art"]) == 0

    installed = rt.INSTALLED_CONTENT
    with_art = (*rt.INSTALLED_CONTENT, rt.HD_ART_CONTENT)
    user_maps = pathlib.PurePosixPath("maps/yr/1.0")
    assert homes == [(rt.APP_HOME, user_maps, installed)] * 2 + [(rt.APP_HOME, user_maps, with_art)]
    bundle = app.resolve()
    assert runs == [
        (1, rt.AppRun(bundle, rt.APP_HOME, installed)),
        (2, rt.AppRun(bundle, rt.APP_HOME, installed)),
        (1, rt.AppRun(bundle, rt.APP_HOME, with_art)),
    ]
    out = capsys.readouterr().out
    assert "1/2 runs passed" in out
    assert "1/1 runs passed" in out


def test_main_with_an_app_while_a_game_is_running(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("nothing may be prepared or launched beside a running game")

    monkeypatch.setattr(
        rt, "TEST_MAPS", write_log(tmp_path / "test-maps" / MAP / "map.yaml", "x\n").parents[1]
    )
    monkeypatch.setattr(rt, "USER_SUPPORT", app_player_folder(tmp_path))
    monkeypatch.setattr(rt, "game_is_running", lambda: True)
    monkeypatch.setattr(rt, "prepare_app_home", boom)

    assert rt.main([MAP, "--app", str(app_in(tmp_path))]) == 2
    assert "already running" in capsys.readouterr().err


# A game of the app, as its start-game.sh starts it.
APP_GAME = (
    "/Applications/YR Remaster.app/Contents/MacOS/game-host"
    " /Applications/YR Remaster.app/Contents/MacOS/arm64/libhostfxr.dylib"
    " /Applications/YR Remaster.app/Contents/MacOS/arm64/OpenRA.dll Game.Platform=Metal"
    ' Engine.LaunchPath="/Applications/YR Remaster.app/Contents/MacOS/Launcher"'
    " Engine.EngineDir=../../Resources Game.Mod=yr /Applications/YR Remaster.app/Contents/MacOS/Launcher"
    " Launch.Map=mymap"
)


@pytest.mark.parametrize("command", ["dotnet bin/OpenRA.dll Game.Mod=yr Launch.Map=mymap", APP_GAME])
def test_running_game_pattern_finds_a_game_of_the_checkout_or_of_an_app(command: str) -> None:
    """pgrep reads the pattern as an extended regular expression, which Python's agrees with for this one."""
    assert re.search(rt.RUNNING_GAME_PATTERN, command)


@pytest.mark.parametrize(
    "command",
    [
        "python3 tools/testmaps/run_test_map.py mymap --app /Applications/YR Remaster.app",
        "/Applications/YR Remaster.app/Contents/MacOS/Launcher Graphics.Mode=Windowed Launch.Map=mymap",
    ],
)
def test_running_game_pattern_passes_over_the_runner_and_the_apps_launcher(command: str) -> None:
    assert not re.search(rt.RUNNING_GAME_PATTERN, command)


# --- map_settings ---------------------------------------------------------------------


def test_a_map_without_settings_has_none(tmp_path: pathlib.Path) -> None:
    (tmp_path / MAP).mkdir()
    assert rt.map_settings(MAP, tmp_path) == []


def test_a_maps_settings_come_one_a_line_without_blank_lines(tmp_path: pathlib.Path) -> None:
    (tmp_path / MAP).mkdir()
    (tmp_path / MAP / rt.MAP_SETTINGS_NAME).write_text("Player.Language=zh\n\n  Graphics.UIScale=1.5  \n")
    assert rt.map_settings(MAP, tmp_path) == ["Player.Language=zh", "Graphics.UIScale=1.5"]


@pytest.mark.parametrize(
    "line",
    [
        "Launch.Map",
        "-Player.Language=zh",
        "Player.Language=zh rm",
        "Engine.SupportDir=/tmp/x y",
        "language=zh",
    ],
)
def test_a_maps_settings_refuse_anything_but_a_setting(tmp_path: pathlib.Path, line: str) -> None:
    (tmp_path / MAP).mkdir()
    (tmp_path / MAP / rt.MAP_SETTINGS_NAME).write_text(line + "\n")
    with pytest.raises(ValueError, match=r"no Section\.Field=value setting"):
        rt.map_settings(MAP, tmp_path)


def test_the_chinese_interface_map_runs_in_chinese() -> None:
    assert "Player.Language=zh" in rt.launch_args("chinese-interface", pathlib.Path("support"))
    assert "Player.Language=zh" in rt.app_args("chinese-interface")
