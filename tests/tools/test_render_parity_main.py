"""Tests for the command line of tools/testmaps/render_parity.py."""

from __future__ import annotations

import pathlib
import sys
from typing import Any, NoReturn

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import render_parity as rp
import run_test_map as rt

REPLAY = pathlib.Path("/replays/x.orarep")
CHECKS = ("launcher", "dotnet", "content", "running")


@pytest.fixture
def out(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
    """Make every check pass and point the output into tmp_path; returns rp.OUTPUT."""
    launcher = tmp_path / "launch-game.sh"
    launcher.touch()
    (tmp_path / "user" / "Content").mkdir(parents=True)
    monkeypatch.setattr(rt, "LAUNCHER", launcher)
    monkeypatch.setattr(rt, "USER_SUPPORT", tmp_path / "user")
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: True)
    monkeypatch.setattr(rt, "game_is_running", lambda: False)
    monkeypatch.setattr(rp, "OUTPUT", tmp_path / "out")
    monkeypatch.setattr(rp, "SUPPORT", tmp_path / "out" / "support")
    return tmp_path / "out"


class Steps:
    """Fakes for the steps main runs: `calls` records each by name; `failing` names one that raises."""

    def __init__(self, comparisons: dict[int, rp.Comparison], failing: str = "") -> None:
        self.comparisons = comparisons
        self.failing = failing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def _step(self, name: str, *arguments: Any) -> None:
        self.calls.append((name, arguments))
        if name == self.failing:
            raise rp.ParityError("no replay")

    def prepare(self, support: pathlib.Path, user_support: pathlib.Path) -> None:
        self._step("prepare", support, user_support)

    def record(self, support: pathlib.Path, renderer: str, log: pathlib.Path, timeout: float) -> pathlib.Path:
        self._step("record", support, renderer, log, timeout)
        return REPLAY

    def play(
        self,
        replay: pathlib.Path,
        support: pathlib.Path,
        renderer: str,
        *,
        keep: pathlib.Path,
        log: pathlib.Path,
        timeout: float,
    ) -> dict[int, pathlib.Path]:
        self._step("play", replay, support, renderer, keep, log, timeout)
        return {tick: keep / f"tick-{tick}.png" for tick in self.comparisons}

    def edit(
        self,
        support: pathlib.Path,
        renderer: str,
        *,
        keep: pathlib.Path,
        log: pathlib.Path,
        timeout: float,
    ) -> dict[int, pathlib.Path]:
        self._step("edit", support, renderer, keep, log, timeout)
        return {tick: keep / f"tick-{tick}.png" for tick in self.comparisons}

    def compare_all(
        self,
        reference: dict[int, pathlib.Path],
        candidate: dict[int, pathlib.Path],
        tolerance: int,
        diff_dir: pathlib.Path,
    ) -> dict[int, rp.Comparison]:
        self._step("compare_all", reference, candidate, tolerance, diff_dir)
        return self.comparisons


def use(monkeypatch: pytest.MonkeyPatch, steps: Steps) -> Steps:
    monkeypatch.setattr(rt, "prepare_support_dir", steps.prepare)
    monkeypatch.setattr(rp, "record", steps.record)
    monkeypatch.setattr(rp, "play", steps.play)
    monkeypatch.setattr(rp, "edit", steps.edit)
    monkeypatch.setattr(rp, "compare_all", steps.compare_all)
    return steps


def refuse(*_: object, **__: object) -> NoReturn:
    pytest.fail("a dry run ran a step")


def break_check(check: str, monkeypatch: pytest.MonkeyPatch) -> None:
    if check == "launcher":
        rt.LAUNCHER.unlink()
    elif check == "dotnet":
        monkeypatch.setattr(rt, "dotnet_on_path", lambda: False)
    elif check == "content":
        (rt.USER_SUPPORT / rt.CONTENT_NAME).rmdir()
    else:
        monkeypatch.setattr(rt, "game_is_running", lambda: True)


def test_dry_run_prints_the_commands_and_runs_nothing(
    monkeypatch: pytest.MonkeyPatch, out: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for module, name in (
        (rt, "prepare_support_dir"),
        (rp, "record"),
        (rp, "play"),
        (rt, "dotnet_on_path"),
        (rt, "game_is_running"),
    ):
        monkeypatch.setattr(module, name, refuse)
    assert rp.main(["--dry-run"]) == 0

    def command(renderer: str, launch: str) -> str:
        return " ".join([str(rt.LAUNCHER), *rp.game_args(rp.SUPPORT, renderer), launch])

    assert capsys.readouterr().out.splitlines() == [
        command("Default", "Launch.Map=render-parity"),
        command("Default", "Launch.Replay=<replay>"),
        command("Metal", "Launch.Replay=<replay>"),
        f"output: {out}",
    ]
    assert not out.exists()


@pytest.mark.parametrize(
    "args",
    [
        ["--reference", "Open GL"],
        ["--candidate", "Me tal"],
        ["--candidate", "Default"],
        ["--tolerance", "-1"],
        ["--tolerance", "256"],
        ["--max-differing", "-0.5"],
        ["--max-differing", "100.5"],
        ["--timeout", "0"],
    ],
)
def test_an_option_that_breaks_a_rule_is_a_usage_error(args: list[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        rp.main(args)
    assert caught.value.code == 2


@pytest.mark.usefixtures("out")
@pytest.mark.parametrize("check", CHECKS)
def test_a_failing_check_stops_before_any_step(
    check: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    steps = use(monkeypatch, Steps({}))
    break_check(check, monkeypatch)
    assert rp.main([]) == 2
    assert steps.calls == []
    assert capsys.readouterr().err.startswith("render_parity: ")


def test_a_passing_run(
    monkeypatch: pytest.MonkeyPatch, out: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    steps = use(monkeypatch, Steps({50: rp.Comparison(0, 100, 1)}))
    assert rp.main([]) == 0
    support = out / "support"
    assert steps.calls == [
        ("prepare", (support, rt.USER_SUPPORT)),
        ("record", (support, "Default", out / "record.log", 300.0)),
        ("play", (REPLAY, support, "Default", out / "captures" / "Default", out / "Default.log", 300.0)),
        ("play", (REPLAY, support, "Metal", out / "captures" / "Metal", out / "Metal.log", 300.0)),
        (
            "compare_all",
            (
                {50: out / "captures" / "Default" / "tick-50.png"},
                {50: out / "captures" / "Metal" / "tick-50.png"},
                2,
                out / "diff",
            ),
        ),
    ]
    assert capsys.readouterr().out.splitlines() == [
        "tick 50: 0.0000% of pixels differ by more than 2, largest difference 1",
        f"diff images: {out / 'diff'}",
        "PASS: Metal draws every tick like Default",
    ]


def test_the_options_reach_the_steps(monkeypatch: pytest.MonkeyPatch, out: pathlib.Path) -> None:
    steps = use(monkeypatch, Steps({}))
    rp.main(["--reference", "Metal", "--candidate", "Default", "--tolerance", "5", "--timeout", "12.5"])
    record, play_reference, play_candidate, compare_all = (arguments for _, arguments in steps.calls[1:])
    assert record[1:] == ("Metal", out / "record.log", 12.5)
    assert (play_reference[2], play_candidate[2]) == ("Metal", "Default")
    assert play_candidate[5] == 12.5
    assert compare_all[2] == 5


@pytest.mark.usefixtures("out")
def test_a_percent_equal_to_the_limit_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, Steps({50: rp.Comparison(1, 100, 9)}))
    assert rp.main(["--max-differing", "1"]) == 0


@pytest.mark.usefixtures("out")
def test_a_failing_run(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    failing = rp.Comparison(5, 100, 9)
    use(monkeypatch, Steps({50: failing, 100: rp.Comparison(0, 100, 0), 200: failing}))
    assert rp.main([]) == 1
    assert capsys.readouterr().out.splitlines()[-1] == "FAIL: Metal differs from Default at tick(s) 50, 200"


@pytest.mark.usefixtures("out")
@pytest.mark.parametrize("failing", ["record", "play", "compare_all"])
def test_a_parity_error_stops_the_run(
    failing: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    steps = use(monkeypatch, Steps({50: rp.Comparison(0, 1, 0)}, failing=failing))
    assert rp.main([]) == 2
    assert capsys.readouterr().err == "render_parity: no replay\n"
    assert steps.calls[-1][0] == failing


def test_editor_dry_run_prints_the_editor_commands(
    monkeypatch: pytest.MonkeyPatch, out: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The editor's dry run shows the editor's commands, and nothing that records or plays a replay."""
    for step in ("record", "play", "edit", "compare_all"):
        monkeypatch.setattr(rp, step, refuse)
    monkeypatch.setattr(rt, "prepare_support_dir", refuse)
    assert rp.main(["--dry-run", "--editor"]) == 0

    def command(renderer: str) -> str:
        return " ".join(
            [str(rt.LAUNCHER), *rp.game_args(rp.SUPPORT, renderer), "Launch.Editor=render-parity"]
        )

    assert capsys.readouterr().out.splitlines() == [
        command("Default"),
        command("Metal"),
        f"output: {out / 'editor'}",
    ]


def test_an_editor_run_compares_the_editors_screenshots(
    monkeypatch: pytest.MonkeyPatch, out: pathlib.Path
) -> None:
    """The editor needs no replay, and its results must not overwrite a replay comparison's."""
    steps = use(monkeypatch, Steps({50: rp.Comparison(0, 100, 1)}))
    assert rp.main(["--editor"]) == 0
    support, editor = out / "support", out / "editor"
    assert steps.calls == [
        ("prepare", (support, rt.USER_SUPPORT)),
        ("edit", (support, "Default", editor / "captures" / "Default", editor / "Default.log", 300.0)),
        ("edit", (support, "Metal", editor / "captures" / "Metal", editor / "Metal.log", 300.0)),
        (
            "compare_all",
            (
                {50: editor / "captures" / "Default" / "tick-50.png"},
                {50: editor / "captures" / "Metal" / "tick-50.png"},
                2,
                editor / "diff",
            ),
        ),
    ]


def test_an_editor_run_prints_its_diff_folder(
    monkeypatch: pytest.MonkeyPatch, out: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The printed folder must be the one that holds this run's diff images."""
    use(monkeypatch, Steps({50: rp.Comparison(0, 100, 1)}))
    rp.main(["--editor"])
    assert f"diff images: {out / 'editor' / 'diff'}" in capsys.readouterr().out.splitlines()


def test_an_os_error_stops_the_run_as_an_error(
    monkeypatch: pytest.MonkeyPatch, out: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file the tool can't write is a comparison that could not run (2), not a difference (1)."""
    del out

    def full(*_: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(rt, "prepare_support_dir", full)
    assert rp.main([]) == 2
    assert capsys.readouterr().err == "render_parity: disk full\n"
