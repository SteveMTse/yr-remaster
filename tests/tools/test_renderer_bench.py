"""Tests for tools/perf/renderer_bench.py's pure parts: arguments, samples and the report."""

from __future__ import annotations

import pathlib
import re
import sys
from typing import NoReturn

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "perf"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import bench_summary as bs
import renderer_bench as rb
import run_test_map as rt


def test_game_arguments_default_to_m1s_settings() -> None:
    """The runs must be played as M1's OpenGL baseline was, or the numbers don't compare."""
    support = pathlib.Path("/s")
    scene = "Launch.Replay=/r/x.orarep"
    renderer = "Metal"
    prefix = "metal-"
    args = rb.game_arguments(support, scene, renderer, prefix=prefix, vsync=True, fullscreen=True)
    expected = [
        "Game.Mod=yr",
        f"Engine.SupportDir={support}",
        "Graphics.VSync=True",
        "Graphics.Mode=Fullscreen",
        "Game.ViewportEdgeScroll=False",
        f"Game.Platform={renderer}",
        "Debug.PerfText=True",
        "Sound.Mute=True",
        scene,
        f"Launch.Benchmark={prefix}",
    ]
    assert args == expected


def test_game_arguments_follow_the_options() -> None:
    """--no-vsync and --windowed must reach the game, or they measure nothing new."""
    support = pathlib.Path("/s")
    args = rb.game_arguments(
        support, "Launch.Replay=/r/x.orarep", "Metal", prefix="p", vsync=False, fullscreen=False
    )
    assert "Graphics.VSync=False" in args
    assert "Graphics.Mode=Windowed" in args


def test_game_arguments_put_the_editor_map_where_the_replay_was() -> None:
    """The editor's map takes the place of the replay, so nothing else in the list shifts."""
    support = pathlib.Path("/s")
    scene = "Launch.Editor=render-parity"
    args = rb.game_arguments(support, scene, "Metal", prefix="metal-", vsync=True, fullscreen=True)
    assert args[args.index(scene) - 1] == "Sound.Mute=True"
    assert args[args.index(scene) + 1] == "Launch.Benchmark=metal-"
    assert not any(argument.startswith("Launch.Replay") for argument in args)


def test_scene_argument_names_a_replay() -> None:
    """A replay run has to tell the engine which file to play back."""
    assert rb.scene_argument(pathlib.Path("/r/x.orarep"), None) == "Launch.Replay=/r/x.orarep"


def test_scene_argument_names_an_editor_map() -> None:
    """An editor run opens its map instead of playing a replay, or the game would have nothing to load."""
    assert rb.scene_argument(None, "render-parity") == "Launch.Editor=render-parity"


def test_game_sample_picks_the_launchers_child() -> None:
    """The launcher's child is the game; its own parent and its children are not."""
    ps_output = (
        "  PID  PPID   RSS  %CPU\n"
        "   10     1      0   0.0\n"
        "   11    10 524288  33.5\n"
        "   12    11     0   0.0\n"
    )
    sample = rb.game_sample(ps_output, 10)
    assert sample == rb.Sample(rss_mb=512.0, cpu_percent=33.5)


def test_game_sample_is_none_before_the_game_starts() -> None:
    """The first readings come before the launcher has started the game."""
    ps_output = "  PID  PPID   RSS  %CPU\n   10     1      0   0.0\n"
    assert rb.game_sample(ps_output, 11) is None


def test_game_sample_skips_lines_it_cannot_read() -> None:
    """A line ps prints oddly must not hide the game's own line."""
    ps_output = "  PID  PPID   RSS  %CPU\ngarbage\n   10     1     x  y\n   11    10 524288  33.5\n"
    sample = rb.game_sample(ps_output, 10)
    assert sample == rb.Sample(rss_mb=512.0, cpu_percent=33.5)


def test_summarise_samples() -> None:
    """The report's means and peaks come from every reading, and the growth from the readings' times."""
    samples = [rb.Sample(500.0, 30.0, seconds=60.0), rb.Sample(600.0, 40.0, seconds=180.0)]
    summary = rb.summarise_samples(samples)
    assert summary == rb.ProcessSummary(
        samples=2,
        rss_mean_mb=550.0,
        rss_max_mb=600.0,
        cpu_mean=35.0,
        cpu_max=40.0,
        rss_growth_mb_per_minute=50.0,
    )


def test_summarise_no_samples() -> None:
    """A run too short to sample has no readings, rather than readings of zero."""
    assert rb.summarise_samples([]) is None


def test_process_table() -> None:
    """The report's readings line up in columns, and a run never sampled shows dashes, not zeros."""
    rows = [
        (
            "Default",
            rb.ProcessSummary(36, 546.2, 563.0, 34.0, 42.0, 18.5, 31.0, rss_growth_mb_per_minute=2.5),
        ),
        ("Metal", None),
    ]
    header, default, metal = rb.process_table(rows).splitlines()
    assert header.split() == [
        "Process",
        "samples",
        "RSS",
        "mean",
        "RSS",
        "max",
        "RSS",
        "growth",
        "CPU",
        "mean",
        "CPU",
        "max",
        "GPU",
        "busy",
        "GPU",
        "max",
    ]
    assert default.split() == [
        "Default",
        "36",
        "546",
        "MB",
        "563",
        "MB",
        "+2.5",
        "MB/min",
        "34.0%",
        "42.0%",
        "18.5%",
        "31.0%",
    ]
    assert metal.split() == ["Metal", *["-"] * 8]
    assert len({len(header), len(default)}) == 1


def test_process_table_without_gpu_readings() -> None:
    """ioreg may give no figure; the run's other readings must still show."""
    rows = [("Default", rb.ProcessSummary(2, 500.0, 600.0, 35.0, 40.0))]
    assert rb.process_table(rows).splitlines()[1].split()[-2:] == ["-", "-"]


@pytest.mark.parametrize(
    "arg_list",
    [
        ["--reference", "Metal"],
        ["--sample-seconds", "0"],
        ["--timeout", "0"],
        ["--skip", "-1"],
        ["--reference", "metal"],
        *[["--timeout", value] for value in ("nan", "inf", "-inf")],
        *[["--sample-seconds", value] for value in ("nan", "inf", "-inf")],
    ],
)
def test_bad_options_are_usage_errors(tmp_path: pathlib.Path, arg_list: list[str]) -> None:
    """A run with a broken option would waste minutes of benchmarking before failing."""
    replay = tmp_path / "x.orarep"
    replay.touch()
    with pytest.raises(SystemExit) as excinfo:
        rb.main([str(replay), *arg_list])
    assert excinfo.value.code == 2


@pytest.mark.parametrize("argv", [[], ["/r/x.orarep", "--editor", "render-parity"]])
def test_exactly_one_scene_is_required(argv: list[str]) -> None:
    """A run given both scenes, or neither, would not know what to launch."""
    with pytest.raises(SystemExit) as excinfo:
        rb.main(argv)
    assert excinfo.value.code == 2


def test_a_missing_replay_is_an_error(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A mistyped replay path must stop the tool before it starts any game."""
    assert rb.main([str(tmp_path / "missing.orarep")]) == rb.EXIT_ERROR
    assert capsys.readouterr().err.startswith("renderer_bench: no replay at ")


def refuse(*_: object, **__: object) -> NoReturn:
    pytest.fail("a dry run started a step")


def test_dry_run_starts_nothing(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A dry run shows the exact commands without touching the GPU or the output folder."""
    replay = tmp_path / "exists.orarep"
    replay.touch()
    output_dir = tmp_path / "out"
    monkeypatch.setattr(rt, "start_game", refuse)
    monkeypatch.setattr(rt, "prepare_support_dir", refuse)

    assert rb.main([str(replay), "--dry-run", "--output", str(output_dir)]) == rb.EXIT_PASSED
    default, metal, output = capsys.readouterr().out.splitlines()
    assert default.endswith("Launch.Benchmark=default-") and "Game.Platform=Default" in default
    assert metal.endswith("Launch.Benchmark=metal-") and "Game.Platform=Metal" in metal
    assert output == f"output: {output_dir}"
    assert not output_dir.exists()


def test_dry_run_of_the_editor_starts_nothing(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An editor run needs no replay file, and its commands must open the map rather than play one back."""
    output_dir = tmp_path / "out"
    monkeypatch.setattr(rt, "start_game", refuse)
    monkeypatch.setattr(rt, "prepare_support_dir", refuse)

    assert rb.main(["--editor", "render-parity", "--dry-run", "--output", str(output_dir)]) == rb.EXIT_PASSED
    default, metal, output = capsys.readouterr().out.splitlines()
    assert default.endswith("Launch.Benchmark=default-") and "Game.Platform=Default" in default
    assert metal.endswith("Launch.Benchmark=metal-") and "Game.Platform=Metal" in metal
    assert all("Launch.Editor=render-parity" in line for line in (default, metal))
    assert not any("Launch.Replay" in line for line in (default, metal))
    assert output == f"output: {output_dir}"


def test_a_relative_output_is_made_absolute(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The launcher runs the game from the engine's folder, so a relative support folder would land there."""
    monkeypatch.chdir(tmp_path)
    assert rb.main(["--editor", "render-parity", "--dry-run", "--output", "out"]) == rb.EXIT_PASSED
    default, metal, output = capsys.readouterr().out.splitlines()
    assert all(f"Engine.SupportDir={tmp_path / 'out' / 'support'} " in line for line in (default, metal))
    assert output == f"output: {tmp_path / 'out'}"


def test_gpu_busy_reads_ioregs_figure() -> None:
    """The GPU's reading is the only measure of OpenGL's GPU work the report has."""
    assert (
        rb.gpu_busy('"PerformanceStatistics" = {"Device Utilization %"=37,"Tiler Utilization %"=6}') == 37.0
    )


def test_gpu_busy_without_a_figure() -> None:
    """A Mac whose GPU gives no figure must show no reading rather than a made-up one."""
    assert rb.gpu_busy('"Tiler Utilization %"=6') is None


def test_summarise_leaves_out_missing_gpu_readings() -> None:
    """A missing reading must not pull the GPU's mean towards zero."""
    samples = [rb.Sample(500.0, 30.0, 10.0), rb.Sample(600.0, 40.0, None), rb.Sample(700.0, 50.0, 30.0)]
    summary = rb.summarise_samples(samples)
    assert summary is not None
    assert (summary.gpu_mean, summary.gpu_max) == (20.0, 30.0)


def test_summarise_without_gpu_readings() -> None:
    """Without one GPU reading there is no GPU figure at all."""
    summary = rb.summarise_samples([rb.Sample(500.0, 30.0)])
    assert summary is not None
    assert (summary.gpu_mean, summary.gpu_max) == (None, None)


def test_summarise_a_steady_climb() -> None:
    """A run whose memory creeps up must report that climb as a rate, not hide it in the mean."""
    samples = [
        rb.Sample(500.0, 30.0, seconds=60.0),
        rb.Sample(510.0, 30.0, seconds=100.0),
        rb.Sample(520.0, 30.0, seconds=140.0),
        rb.Sample(530.0, 30.0, seconds=180.0),
    ]
    summary = rb.summarise_samples(samples)
    assert summary is not None
    assert summary.rss_growth_mb_per_minute == pytest.approx(15.0)


def test_summarise_flat_memory() -> None:
    """A run that does not leak must report a growth of zero rather than a spurious rate."""
    samples = [
        rb.Sample(500.0, 30.0, seconds=60.0),
        rb.Sample(500.0, 30.0, seconds=120.0),
        rb.Sample(500.0, 30.0, seconds=180.0),
    ]
    summary = rb.summarise_samples(samples)
    assert summary is not None
    assert summary.rss_growth_mb_per_minute == pytest.approx(0.0)


def test_summarise_one_reading_has_no_growth() -> None:
    """A single reading cannot say anything about growth, so the report must leave it blank."""
    summary = rb.summarise_samples([rb.Sample(500.0, 30.0, seconds=60.0)])
    assert summary is not None
    assert summary.rss_growth_mb_per_minute is None


def test_summarise_leaves_the_first_minute_out_of_the_growth() -> None:
    """Loading the map counts in the mean and the peak, but its climb is no leak, so not in the growth."""
    samples = [
        rb.Sample(100.0, 0.0, seconds=0.0),
        rb.Sample(400.0, 0.0, seconds=10.0),
        rb.Sample(500.0, 0.0, seconds=60.0),
        rb.Sample(510.0, 0.0, seconds=180.0),
    ]
    summary = rb.summarise_samples(samples)
    assert summary is not None
    assert summary.rss_mean_mb == pytest.approx(377.5)
    assert summary.rss_max_mb == 510.0
    assert summary.rss_growth_mb_per_minute == pytest.approx(5.0)


def test_summarise_without_settled_readings_has_no_growth() -> None:
    """A run over within its first minute must report no growth rather than the climb of loading the map."""
    samples = [rb.Sample(500.0, 0.0, seconds=0.0), rb.Sample(510.0, 0.0, seconds=10.0)]
    summary = rb.summarise_samples(samples)
    assert summary is not None
    assert summary.rss_growth_mb_per_minute is None


@pytest.mark.parametrize(("last", "growth"), [(179.9, None), (180.0, 10.0)])
def test_summarise_needs_two_minutes_of_settled_readings(last: float, growth: float | None) -> None:
    """A minute of readings gave slopes of hundreds of MB a minute: the allocator's steps, not a leak."""
    samples = [
        rb.Sample(500.0, 30.0, seconds=60.0),
        rb.Sample(510.0, 30.0, seconds=120.0),
        rb.Sample(520.0, 30.0, seconds=last),
    ]
    summary = rb.summarise_samples(samples)
    assert summary is not None
    assert summary.rss_growth_mb_per_minute == (None if growth is None else pytest.approx(growth))


def test_process_table_shows_growth_or_a_dash() -> None:
    """The growth column must print a signed rate, and a dash when a run has no growth to report."""
    rows = [
        ("Falling", rb.ProcessSummary(9, 500.0, 520.0, 30.0, 35.0, rss_growth_mb_per_minute=-3.0)),
        ("Blind", rb.ProcessSummary(1, 500.0, 500.0, 30.0, 35.0)),
    ]
    falling, blind = rb.process_table(rows).splitlines()[1:]
    assert falling.split() == [
        "Falling",
        "9",
        "500",
        "MB",
        "520",
        "MB",
        "-3.0",
        "MB/min",
        "30.0%",
        "35.0%",
        "-",
        "-",
    ]
    assert blind.split() == [
        "Blind",
        "1",
        "500",
        "MB",
        "500",
        "MB",
        "-",
        "30.0%",
        "35.0%",
        "-",
        "-",
    ]


def test_output_of_returns_what_the_command_prints() -> None:
    """ps and ioreg are read from their standard output."""
    assert rb._output_of(["/bin/echo", "hi"]) == "hi\n"


def test_output_of_a_failing_command_is_an_error() -> None:
    """A reading that failed must stop the benchmark rather than count as no reading."""
    with pytest.raises(rb.BenchError, match="failed with code 1"):
        rb._output_of(["/usr/bin/false"])


def outputs(monkeypatch: pytest.MonkeyPatch, ps: str, ioreg: str) -> list[list[str]]:
    """Make rb._output_of answer for ps and ioreg; returns the commands it was asked to run."""
    asked: list[list[str]] = []

    def output_of(command: list[str]) -> str:
        asked.append(command)
        return ps if command == rb.PS else ioreg

    monkeypatch.setattr(rb, "_output_of", output_of)
    return asked


def test_sample_game_adds_the_gpu_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each reading of the game is paired with the GPU's reading of the same moment."""
    outputs(monkeypatch, "  11    10 524288  33.5\n", '"Device Utilization %"=12')
    assert rb.sample_game(10) == rb.Sample(512.0, 33.5, 12.0)


def test_sample_game_before_the_game_starts_skips_ioreg(monkeypatch: pytest.MonkeyPatch) -> None:
    """Before the game runs, the GPU's reading would measure something else."""
    asked = outputs(monkeypatch, "  11     1 524288  33.5\n", '"Device Utilization %"=12')
    assert rb.sample_game(10) is None
    assert asked == [rb.PS]


class FakeGame:
    """Stands in for the launcher process: running for `running` polls, then exited with `exit_code`."""

    pid = 4242

    def __init__(self, running: int, exit_code: int) -> None:
        self.running = running
        self.exit_code = exit_code
        self.returncode: int | None = None

    def poll(self) -> int | None:
        if self.running > 0:
            self.running -= 1
            return None

        self.returncode = self.exit_code
        return self.returncode


@pytest.fixture
def stopped(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """Make rt.stop record the processes it is given."""
    processes: list[object] = []
    monkeypatch.setattr(rt, "stop", processes.append)
    return processes


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Make time.sleep record its delays instead of sleeping."""
    delays: list[float] = []
    monkeypatch.setattr("time.sleep", delays.append)
    return delays


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Make time.sleep record its delays and move a fake time.monotonic on by them."""
    delays: list[float] = []
    now = 1000.0

    def fake_sleep(delay: float) -> None:
        nonlocal now
        delays.append(delay)
        now += delay

    monkeypatch.setattr("time.sleep", fake_sleep)
    monkeypatch.setattr("time.monotonic", lambda: now)
    return delays


def start(monkeypatch: pytest.MonkeyPatch, game: FakeGame) -> None:
    """Make rt.start_game start `game`, and every reading of it the same."""
    monkeypatch.setattr(rt, "start_game", lambda *_: game)
    monkeypatch.setattr(rb, "sample_game", lambda _: rb.Sample(1.0, 2.0))


def test_run_samples_until_the_game_quits(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, stopped: list[object], clock: list[float]
) -> None:
    """The game is read once per interval while it plays, each reading timed, and always stopped."""
    game = FakeGame(running=2, exit_code=0)
    start(monkeypatch, game)
    log = tmp_path / "logs" / "Metal.log"
    assert rb.run(["arg"], log, sample_seconds=5.0, timeout=100.0) == [
        rb.Sample(1.0, 2.0, seconds=0.0),
        rb.Sample(1.0, 2.0, seconds=5.0),
    ]
    assert clock == [5.0, 5.0]
    assert stopped == [game]
    assert log.is_file()


def test_run_fails_on_an_exit_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, stopped: list[object], sleeps: list[float]
) -> None:
    """A game that crashed has no trustworthy benchmark files."""
    game = FakeGame(running=0, exit_code=3)
    start(monkeypatch, game)
    with pytest.raises(rb.BenchError, match="quit with code 3"):
        rb.run(["arg"], tmp_path / "Metal.log", sample_seconds=5.0, timeout=100.0)
    assert stopped == [game]
    assert sleeps == []


def test_run_times_out(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, stopped: list[object], clock: list[float]
) -> None:
    """A replay that never ends must not hold the benchmark forever, nor sleep past its timeout."""
    game = FakeGame(running=10**6, exit_code=0)
    start(monkeypatch, game)
    with pytest.raises(rb.BenchError, match="did not quit within 60 seconds"):
        rb.run(["arg"], tmp_path / "Metal.log", sample_seconds=25.0, timeout=60.0)
    assert clock == [25.0, 25.0, 10.0]
    assert stopped == [game]


class Bench:
    """Fakes for the steps of a benchmark: `runs` and `loads` record the calls; `fail` makes runs fail,
    and every other run writes `output` into its log."""

    def __init__(self, *, fail: bool = False, output: str = "") -> None:
        self.fail = fail
        self.output = output
        self.runs: list[tuple[list[str], pathlib.Path]] = []
        self.loads: list[tuple[pathlib.Path, str, int]] = []

    def run(self, arguments: list[str], log: pathlib.Path, **_: float) -> list[rb.Sample]:
        self.runs.append((arguments, log))
        if self.fail:
            raise rb.BenchError("x")

        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(self.output, encoding="utf-8")
        return [rb.Sample(500.0, 30.0, 20.0)]

    def load_run(self, logs: pathlib.Path, prefix: str, skip: int) -> dict[str, bs.Summary]:
        self.loads.append((logs, prefix, skip))
        return {"render": bs.summarise("render", [10.0, 12.0])}


@pytest.fixture
def replay(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "x.orarep"
    path.touch()
    return path


def use(
    monkeypatch: pytest.MonkeyPatch, bench: Bench, *, dotnet: bool = True, running: bool = False
) -> Bench:
    monkeypatch.setattr(rt, "dotnet_on_path", lambda: dotnet)
    monkeypatch.setattr(rt, "game_is_running", lambda: running)
    monkeypatch.setattr(rt, "prepare_support_dir", lambda *_: None)
    monkeypatch.setattr(rb, "run", bench.run)
    monkeypatch.setattr(bs, "load_run", bench.load_run)
    return bench


def test_main_benchmarks_both_renderers(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    replay: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """OpenGL is measured first, then Metal, and the report on screen is the one kept on disk."""
    bench = use(monkeypatch, Bench())
    out = tmp_path / "out"
    assert rb.main([str(replay), "--output", str(out)]) == rb.EXIT_PASSED
    assert [log for _, log in bench.runs] == [out / "Default.log", out / "Metal.log"]
    assert "Game.Platform=Default" in bench.runs[0][0]
    assert "Game.Platform=Metal" in bench.runs[1][0]
    logs = out / "support" / "Logs"
    assert bench.loads == [(logs, "default-", 50), (logs, "metal-", 50)]
    printed = capsys.readouterr().out
    assert printed == (out / "summary.txt").read_text(encoding="utf-8")
    assert "Reference: Default (VSync on, fullscreen), replay x.orarep" in printed
    assert "Candidate: Metal" in printed
    assert "\n\n\n" not in printed


def test_main_benchmarks_the_editor(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The editor is measured as a replay is, without a replay file."""
    bench = use(monkeypatch, Bench())
    out = tmp_path / "out"
    assert rb.main(["--editor", "render-parity", "--output", str(out)]) == rb.EXIT_PASSED
    assert [log for _, log in bench.runs] == [out / "Default.log", out / "Metal.log"]
    assert all("Launch.Editor=render-parity" in arguments for arguments, _ in bench.runs)
    printed = capsys.readouterr().out
    assert printed == (out / "summary.txt").read_text(encoding="utf-8")
    assert "Reference: Default (VSync on, fullscreen), map editor, render-parity\n" in printed


@pytest.mark.parametrize(
    ("dotnet", "running", "message"), [(False, False, "dotnet"), (True, True, "already")]
)
def test_main_checks_before_it_starts(
    monkeypatch: pytest.MonkeyPatch,
    replay: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    *,
    dotnet: bool,
    running: bool,
    message: str,
) -> None:
    """Without dotnet, or with a game sharing the GPU, there would be nothing worth measuring."""
    bench = use(monkeypatch, Bench(), dotnet=dotnet, running=running)
    monkeypatch.setattr(rt, "prepare_support_dir", refuse)
    assert rb.main([str(replay)]) == rb.EXIT_ERROR
    assert bench.runs == []
    error = capsys.readouterr().err
    assert error.startswith("renderer_bench: ")
    assert message in error


def test_main_reports_a_failed_run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    replay: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A failed run ends the benchmark with its reason and no report."""
    use(monkeypatch, Bench(fail=True))
    assert rb.main([str(replay), "--output", str(tmp_path / "out")]) == rb.EXIT_ERROR
    assert capsys.readouterr().err == "renderer_bench: x\n"
    assert not (tmp_path / "out" / "summary.txt").exists()


def test_main_stops_when_a_renderer_falls_back(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    replay: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The numbers of a renderer the game fell back to must never be reported under another's name."""
    bench = use(
        monkeypatch, Bench(output="Renderer initialization failed. Check graphics.log for details.\n")
    )
    out = tmp_path / "out"
    assert rb.main([str(replay), "--output", str(out)]) == rb.EXIT_ERROR
    assert len(bench.runs) == 1
    assert bench.loads == []
    assert capsys.readouterr().err.startswith("renderer_bench: Default did not start")
    assert not (out / "summary.txt").exists()


def test_a_log_without_the_fallback_line_passes(tmp_path: pathlib.Path) -> None:
    """A run that started the renderer it was asked for is measured as usual."""
    log = tmp_path / "Metal.log"
    log.write_text("Metal API Validation Enabled\nLoading mod: yr\n", encoding="utf-8")
    rb.check_renderer(log, "Metal")


def test_a_fallback_names_the_renderer_and_the_log(tmp_path: pathlib.Path) -> None:
    """Whoever reads the error must learn which renderer failed and where its log is."""
    log = tmp_path / "Metal.log"
    log.write_text(
        "Loading mod: yr\nRenderer initialization failed. Check graphics.log for details.\nLoaded.\n",
        encoding="utf-8",
    )
    expected = f"Metal did not start, so the game fell back to another renderer; see {log}"
    with pytest.raises(rb.BenchError, match=re.escape(expected)):
        rb.check_renderer(log, "Metal")


def test_a_log_that_is_not_utf8_is_still_read(tmp_path: pathlib.Path) -> None:
    """A stray byte from the game's output must not stop a benchmark."""
    log = tmp_path / "Metal.log"
    log.write_bytes(b"\xff\n")
    rb.check_renderer(log, "Metal")
