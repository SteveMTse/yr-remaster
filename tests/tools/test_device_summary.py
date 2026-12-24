"""Tests for tools/perf/device_summary.py: a device's run of the perf-skirmish benchmark."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "perf"))

import bench_summary as bs
import device_summary as ds

HEADER = "time [ms],tick,frames,footprint [MiB],available [MiB],thermal state,low power\n"
PREFIX = "Performance-iPhone17ProMax-20261224150000-"
TICKS_PER_SECOND = 25
GAME_SECONDS = 720  # 18000 ticks


def device_line(
    second: int,
    *,
    frames: int = 60,
    footprint: int = 800,
    available: int = 2000,
    thermal: int = 0,
    low: int = 0,
) -> str:
    """The log's line at the end of one second of the game, its tick at 25 a second."""
    return f"{second * 1000},{second * TICKS_PER_SECOND},{frames},{footprint},{available},{thermal},{low}\n"


def write_device_log(folder: pathlib.Path, lines: list[str], prefix: str = PREFIX) -> pathlib.Path:
    path = folder / f"{prefix}device.csv"
    path.write_text(HEADER + "".join(lines), encoding="utf-8")
    return path


def write_engine_series(folder: pathlib.Path, series: str, value: float, last_tick: int = 18000) -> None:
    rows = "".join(f"{tick},{value}\n" for tick in range(1, last_tick + 1))
    (folder / f"{PREFIX}{series}.csv").write_text("tick,time [ms]\n" + rows, encoding="utf-8")


def whole_game(lines: dict[int, str] | None = None) -> list[str]:
    """A steady game of 60 frames a second, with the given seconds' lines replaced."""
    replaced = lines or {}
    return [replaced.get(second, device_line(second)) for second in range(1, GAME_SECONDS + 1)]


# --- read_device_log -----------------------------------------------------------


def test_reads_each_field(tmp_path: pathlib.Path) -> None:
    first = device_line(1, frames=58, footprint=812, available=1990, thermal=2, low=1)
    path = write_device_log(tmp_path, [first, "\n", device_line(2)])

    seconds = ds.read_device_log(path)

    assert seconds[0] == ds.Second(1000, 25, 58, 812, 1990, 2, True)
    assert seconds[1] == ds.Second(2000, 50, 60, 800, 2000, 0, False)


def test_reads_a_thermal_state_that_the_app_does_not_know(tmp_path: pathlib.Path) -> None:
    path = write_device_log(tmp_path, [device_line(1, thermal=-1)])
    assert ds.read_device_log(path)[0].thermal_state == -1


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("1000,25,60,800,2000,0\n", r":2: expected 7 fields, got 6"),
        ("1000,25,sixty,800,2000,0,0\n", r":2: bad frames 'sixty'"),
        ("1000,25,-1,800,2000,0,0\n", r":2: frames -1 is below 0"),
        ("1000,25,60,800,2000,-2,0\n", r":2: thermal state -2 is below -1"),
        ("1000,25,60,800,2000,4,0\n", r":2: unknown thermal state 4"),
        ("1000,25,60,800,2000,0,2\n", r":2: low power is 2, not 0 or 1"),
    ],
)
def test_rejects_a_malformed_line(tmp_path: pathlib.Path, line: str, message: str) -> None:
    path = write_device_log(tmp_path, [line])
    with pytest.raises(bs.BenchmarkError, match=message):
        ds.read_device_log(path)


def test_rejects_time_that_does_not_grow(tmp_path: pathlib.Path) -> None:
    path = write_device_log(tmp_path, [device_line(2), device_line(2)])
    with pytest.raises(bs.BenchmarkError, match=r":3: time 2000 doesn't follow 2000"):
        ds.read_device_log(path)


def test_rejects_another_header(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "x.csv"
    path.write_text("tick,time [ms]\n1,2\n", encoding="utf-8")
    with pytest.raises(bs.BenchmarkError, match=r":1: expected header time \[ms\],tick"):
        ds.read_device_log(path)


def test_rejects_a_log_without_lines(tmp_path: pathlib.Path) -> None:
    path = write_device_log(tmp_path, [])
    with pytest.raises(bs.BenchmarkError, match=r"no lines after the header"):
        ds.read_device_log(path)


def test_rejects_a_missing_log(tmp_path: pathlib.Path) -> None:
    with pytest.raises(bs.BenchmarkError, match=r"cannot read"):
        ds.read_device_log(tmp_path / "missing.csv")


# --- frame_rates ---------------------------------------------------------------


def test_frame_rates_divide_by_the_time_since_the_line_before() -> None:
    seconds = [
        ds.Second(1000, 0, 30, 1, 1, 0, False),
        ds.Second(1500, 0, 30, 1, 1, 0, False),
        ds.Second(3500, 0, 30, 1, 1, 0, False),
    ]
    assert ds.frame_rates(seconds) == [30.0, 60.0, 15.0]


def test_the_lines_on_either_side_of_a_gap_have_no_frame_rate() -> None:
    seconds = [
        ds.Second(1000, 0, 60, 1, 1, 0, False),
        ds.Second(601000, 0, 30, 1, 1, 0, False),
        ds.Second(602000, 0, 60, 1, 1, 0, False),
    ]
    assert ds.frame_rates(seconds) == [None, None, 60.0]


def test_each_line_of_a_stretch_that_ios_kept_running_has_no_frame_rate(tmp_path: pathlib.Path) -> None:
    rates = ds.frame_rates(ds.read_device_log(write_device_log(tmp_path, awake_run())))

    assert rates[118] == rates[721] == 60.0
    assert set(rates[119:721]) == {None}


# --- windows -------------------------------------------------------------------


def test_summarises_each_window(tmp_path: pathlib.Path) -> None:
    # The mid-game, ticks 7501 to 12000, is seconds 301 to 480: three slow seconds, one hot with the peak.
    slow = {
        400: device_line(400, frames=30),
        401: device_line(401, frames=40, footprint=950, available=1850, thermal=2),
        402: device_line(402, frames=50, low=1),
    }
    lines = whole_game(lines=slow)
    seconds = ds.read_device_log(write_device_log(tmp_path, lines))
    rates = ds.frame_rates(seconds)

    mid = ds.summarise_window("mid-game", ds.WINDOWS["mid-game"], seconds, rates, None)

    assert mid is not None
    assert mid.seconds == 180
    assert (mid.fps_median, mid.fps_p5, mid.fps_min) == (60.0, 60.0, 30.0)
    assert (mid.footprint_peak_mib, mid.available_at_peak_mib) == (950, 1850)
    assert (mid.hot_seconds, mid.low_power_seconds) == (1, 1)
    assert mid.engine == {}


def test_the_fifth_percentile_shows_a_slow_patch(tmp_path: pathlib.Path) -> None:
    slow = {second: device_line(second, frames=20) for second in range(1, 11)}
    seconds = ds.read_device_log(write_device_log(tmp_path, whole_game(lines=slow)))

    early = ds.summarise_window("early game", ds.WINDOWS["early game"], seconds, ds.frame_rates(seconds), {})

    assert early is not None
    assert (early.fps_p5, early.fps_median) == (20.0, 60.0)


def test_a_window_past_the_log_has_no_summary(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, whole_game()[:360]))
    late = ds.summarise_window("late game", ds.WINDOWS["late game"], seconds, ds.frame_rates(seconds), None)
    assert late is None


def test_lines_before_the_game_belong_to_no_window(tmp_path: pathlib.Path) -> None:
    loading = "1000,0,5,600,2200,0,0\n"
    seconds = ds.read_device_log(write_device_log(tmp_path, [loading]))
    early = ds.summarise_window("early game", ds.WINDOWS["early game"], seconds, ds.frame_rates(seconds), {})
    assert early is None


# --- the engine's series -------------------------------------------------------


def test_reads_the_engines_render_and_tick_times(tmp_path: pathlib.Path) -> None:
    write_engine_series(tmp_path, "render", 8.0)
    write_engine_series(tmp_path, "tick_time", 3.0)
    write_engine_series(tmp_path, "batches", 99.0)
    seconds = ds.read_device_log(write_device_log(tmp_path, whole_game()))
    engine = ds.read_engine_series(tmp_path, PREFIX)

    late = ds.summarise_window("late game", ds.WINDOWS["late game"], seconds, ds.frame_rates(seconds), engine)

    assert late is not None
    assert sorted(late.engine) == ["render", "tick_time"]
    assert late.engine["render"].samples == 4500
    assert late.engine["tick_time"].mean == 3.0


def test_no_engine_series_when_the_game_did_not_end(tmp_path: pathlib.Path) -> None:
    assert ds.read_engine_series(tmp_path, PREFIX) is None


def test_one_engine_series_without_the_other_is_an_error(tmp_path: pathlib.Path) -> None:
    write_engine_series(tmp_path, "render", 8.0)
    with pytest.raises(bs.BenchmarkError, match=r"tick_time"):
        ds.read_engine_series(tmp_path, PREFIX)


# --- the report ----------------------------------------------------------------


def test_reports_a_whole_run(tmp_path: pathlib.Path) -> None:
    write_device_log(tmp_path, whole_game(lines={600: device_line(600, footprint=1000, available=1500)}))
    write_engine_series(tmp_path, "render", 8.0)
    write_engine_series(tmp_path, "tick_time", 3.0)

    report, _ = ds.summarise_run(tmp_path, PREFIX)

    assert report.startswith(f"{PREFIX}: 720 s of log, to tick 18000\n")
    mid_line = next(line for line in report.splitlines() if line.startswith("mid-game"))
    window, fps, memory, state = ["7501-12000", "180"], ["60.0"] * 3, ["800", "2000"], ["0", "0"]
    engine = ["8.00", "8.00", "3.00", "3.00"]
    assert mid_line.split()[1:] == [*window, *fps, *memory, *state, *engine]
    assert "Footprint peak: 1000 MiB at tick 15000, with 1500 MiB left; limit about 2500 MiB." in report
    assert "Hottest: nominal. Low Power Mode: 0 s." in report
    assert "didn't reach its end" not in report


def test_reports_a_run_that_ended_early(tmp_path: pathlib.Path) -> None:
    write_device_log(tmp_path, whole_game()[:200])

    report, _ = ds.summarise_run(tmp_path, PREFIX)

    late_line = next(line for line in report.splitlines() if line.startswith("late game"))
    assert late_line.split()[2:5] == ["13501-18000", "0", "n/a"]
    assert "The engine wrote no series: the game didn't reach its end." in report


def test_a_prefix_must_end_with_a_dash(tmp_path: pathlib.Path) -> None:
    with pytest.raises(bs.BenchmarkError, match=r"must end with '-'"):
        ds.summarise_run(tmp_path, "m13e")


# --- time away -----------------------------------------------------------------


def away_run(ticks_a_second: int = TICKS_PER_SECOND) -> list[str]:
    """Two minutes of game to tick 3000, ten away, then one after the return at so many ticks a second."""
    before = [device_line(second) for second in range(1, 121)]
    after = [
        f"{second * 1000},{3000 + (second - 720) * ticks_a_second},60,800,2000,0,0\n"
        for second in range(721, 781)
    ]
    return before + after


def awake_run(ticks_a_second: int = TICKS_PER_SECOND) -> list[str]:
    """away_run's game in an app that iOS kept running: ten minutes without a frame as the game ticks on, then
    one after the return at so many ticks a second."""
    before = [device_line(second) for second in range(1, 121)]
    away = [device_line(second, frames=0) for second in range(121, 721)]
    after = [
        f"{second * 1000},{18000 + (second - 720) * ticks_a_second},60,800,2000,0,0\n"
        for second in range(721, 781)
    ]
    return before + away + after


def away_twice() -> list[str]:
    """away_run, then ten minutes away again, after which the game stands still at tick 4500."""
    return away_run() + [f"{second * 1000},4500,60,800,2000,0,0\n" for second in range(1381, 1441)]


def stretches(tmp_path: pathlib.Path, lines: list[str]) -> list[ds.Away]:
    return ds.time_away(ds.read_device_log(write_device_log(tmp_path, lines)))


def test_finds_the_stretch_away_and_the_game_going_on(tmp_path: pathlib.Path) -> None:
    found = stretches(tmp_path, away_run())

    assert found == [
        ds.Away(
            seconds=601,
            tick=3000,
            suspended=True,
            tick_at_return=3025,
            seconds_after_return=30,
            tick_after_return=3775,
        )
    ]
    assert found[0].game_went_on


@pytest.mark.parametrize(
    "ticks_a_second", [0, 1, 12], ids=["stood-still", "lost-connection", "under-half-speed"]
)
def test_a_game_that_played_under_half_its_speed_after_the_return_didnt_go_on(
    tmp_path: pathlib.Path, ticks_a_second: int
) -> None:
    assert not stretches(tmp_path, away_run(ticks_a_second))[0].game_went_on


def test_a_game_at_half_its_speed_after_the_return_went_on(tmp_path: pathlib.Path) -> None:
    assert stretches(tmp_path, away_run(13))[0].game_went_on


def test_a_log_that_ends_soon_after_the_return_shows_no_game_going_on(tmp_path: pathlib.Path) -> None:
    found = stretches(tmp_path, away_run()[:125])

    assert found == [
        ds.Away(
            seconds=601,
            tick=3000,
            suspended=True,
            tick_at_return=3025,
            seconds_after_return=4,
            tick_after_return=3125,
        )
    ]
    assert not found[0].game_went_on


def test_finds_each_stretch_away(tmp_path: pathlib.Path) -> None:
    found = stretches(tmp_path, away_twice())
    assert [away.game_went_on for away in found] == [True, False]


def test_a_gap_of_exactly_the_limit_is_no_stretch_away(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, [device_line(1), "6000,50,60,800,2000,0,0\n"]))

    assert ds.time_away(seconds) == []
    assert ds.frame_rates(seconds) == [60.0, 12.0]


def test_a_window_leaves_out_the_lines_on_either_side_of_a_gap(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, away_run()))

    early = ds.summarise_window(
        "early game", ds.WINDOWS["early game"], seconds, ds.frame_rates(seconds), None
    )

    assert early is not None
    assert (early.seconds, early.fps_min) == (178, 60.0)


def test_a_steady_log_has_no_stretch_away(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, whole_game()))
    assert ds.time_away(seconds) == []


def test_finds_a_stretch_that_ios_kept_running_and_the_game_going_on(tmp_path: pathlib.Path) -> None:
    found = stretches(tmp_path, awake_run())

    assert found == [
        ds.Away(
            seconds=601,
            tick=3000,
            suspended=False,
            tick_at_return=18025,
            seconds_after_return=30,
            tick_after_return=18775,
        )
    ]
    assert found[0].game_went_on


def test_a_game_that_stood_still_after_a_stretch_kept_running_didnt_go_on(tmp_path: pathlib.Path) -> None:
    assert not stretches(tmp_path, awake_run(0))[0].game_went_on


def test_a_suspension_starts_at_the_last_line_that_drew_frames(tmp_path: pathlib.Path) -> None:
    saving = [device_line(second, frames=0) for second in (121, 122)]
    after = [
        f"{second * 1000},{3050 + (second - 722) * TICKS_PER_SECOND},60,800,2000,0,0\n"
        for second in range(723, 783)
    ]

    found = stretches(tmp_path, away_run()[:120] + saving + after)

    assert [(away.seconds, away.tick, away.suspended, away.tick_at_return) for away in found] == [
        (603, 3000, True, 3075)
    ]


def test_a_game_that_hangs_is_not_away_and_keeps_its_frame_rates(tmp_path: pathlib.Path) -> None:
    before = [device_line(second) for second in range(1, 61)]
    hung = [f"{second * 1000},1500,0,800,2000,0,0\n" for second in range(61, 73)]
    after = [
        f"{second * 1000},{1500 + (second - 72) * TICKS_PER_SECOND},60,800,2000,0,0\n"
        for second in range(73, 133)
    ]
    seconds = ds.read_device_log(write_device_log(tmp_path, before + hung + after))

    assert ds.time_away(seconds) == []
    assert set(ds.frame_rates(seconds)[60:72]) == {0.0}


def test_a_game_that_is_loading_is_not_away(tmp_path: pathlib.Path) -> None:
    menu = [f"{second * 1000},0,60,800,2000,0,0\n" for second in (1, 2)]
    loading = [f"{second * 1000},0,0,800,2000,0,0\n" for second in range(3, 13)]
    game = [
        f"{second * 1000},{(second - 12) * TICKS_PER_SECOND},60,800,2000,0,0\n" for second in range(13, 73)
    ]

    assert stretches(tmp_path, menu + loading + game) == []


@pytest.mark.parametrize(
    "lines",
    [awake_run()[:400], [*away_run()[:120], "721000,3000,0,800,2000,0,0\n"]],
    ids=["kept-running", "suspended"],
)
def test_a_log_that_ends_in_the_background_has_no_return(tmp_path: pathlib.Path, lines: list[str]) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, lines))

    assert ds.time_away(seconds) == []
    assert set(ds.frame_rates(seconds)[119:]) == {None}


def frameless(time_ms: int, tick: int) -> str:
    return f"{time_ms},{tick},0,800,2000,0,0\n"


@pytest.mark.parametrize(
    "tail",
    [
        [frameless(second * 1000, 1500) for second in range(61, 161)],
        [frameless(second * 1000, second * TICKS_PER_SECOND) for second in range(61, 64)],
    ],
    ids=["hang-to-the-end", "three-seconds"],
)
def test_a_log_that_ends_without_frames_but_not_in_the_background_keeps_their_frame_rates(
    tmp_path: pathlib.Path, tail: list[str]
) -> None:
    seconds = ds.read_device_log(
        write_device_log(tmp_path, [device_line(second) for second in range(1, 61)] + tail)
    )

    assert ds.time_away(seconds) == []
    assert set(ds.frame_rates(seconds)[60:]) == {0.0}


@pytest.mark.parametrize(("return_ms", "away"), [(6000, False), (6001, True)], ids=["5000-ms", "5001-ms"])
def test_a_stretch_without_frames_is_away_only_over_the_limit(
    tmp_path: pathlib.Path, return_ms: int, away: bool
) -> None:
    lines = ["1000,25,60,800,2000,0,0\n", *(frameless(ms, ms // 40) for ms in range(2000, 6000, 1000))]
    lines.append(f"{return_ms},150,60,800,2000,0,0\n")

    assert [found.suspended for found in stretches(tmp_path, lines)] == ([False] if away else [])


@pytest.mark.parametrize(("ticks", "away"), [(125, True), (124, False)], ids=["half-speed", "under-half"])
def test_a_stretch_without_frames_is_away_only_while_the_game_ticks_on_at_half_its_speed(
    tmp_path: pathlib.Path, ticks: int, away: bool
) -> None:
    lines = [
        "1000,1000,60,800,2000,0,0\n",
        *(frameless(ms, 1000 + ms // 1000) for ms in range(2000, 11000, 1000)),
    ]
    lines.append(f"11000,{1000 + ticks},60,800,2000,0,0\n")

    assert [found.suspended for found in stretches(tmp_path, lines)] == ([False] if away else [])


def test_a_suspension_whose_log_woke_before_the_game_drew(tmp_path: pathlib.Path) -> None:
    woke = [frameless(721000, 3000), frameless(722000, 3000)]
    after = [
        f"{second * 1000},{3000 + (second - 722) * TICKS_PER_SECOND},60,800,2000,0,0\n"
        for second in range(723, 783)
    ]

    found = stretches(tmp_path, away_run()[:120] + woke + after)

    assert [(away.seconds, away.tick, away.suspended, away.tick_at_return) for away in found] == [
        (603, 3000, True, 3025)
    ]


def test_a_window_leaves_out_a_stretch_that_ios_kept_running(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, awake_run()))
    rates = ds.frame_rates(seconds)

    early = ds.summarise_window("early game", ds.WINDOWS["early game"], seconds, rates, None)

    assert early is not None
    assert (early.seconds, early.fps_min) == (119, 60.0)
    assert ds.summarise_window("mid-game", ds.WINDOWS["mid-game"], seconds, rates, None) is None


@pytest.mark.parametrize(
    ("lines", "line"),
    [
        (
            away_run(),
            "Away 601 s from tick 3000 to tick 3025: "
            "the game went on to tick 3775 in the 30 s after the return.",
        ),
        (
            away_run(1),
            "Away 601 s from tick 3000 to tick 3001: "
            "the game reached only tick 3031 in the 30 s after the return.",
        ),
        (away_run()[:125], "Away 601 s from tick 3000 to tick 3025: the log ends 4 s after the return."),
        (
            awake_run(),
            "Away 601 s from tick 3000 to tick 18025, not suspended: "
            "the game went on to tick 18775 in the 30 s after the return.",
        ),
    ],
    ids=["went-on", "reached-only", "log-ends", "kept-running"],
)
def test_reports_each_stretch_away(tmp_path: pathlib.Path, lines: list[str], line: str) -> None:
    write_device_log(tmp_path, lines)
    report, _ = ds.summarise_run(tmp_path, PREFIX)
    assert line in report


def test_reports_no_limit_where_the_system_sets_none(tmp_path: pathlib.Path) -> None:
    write_device_log(tmp_path, [device_line(second, available=0) for second in range(1, 61)])
    report, _ = ds.summarise_run(tmp_path, PREFIX)
    assert "Footprint peak: 800 MiB at tick 25; the system reported no limit." in report


# --- main ----------------------------------------------------------------------


def test_main_prints_the_report(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_device_log(tmp_path, whole_game())

    assert ds.main([PREFIX, "--logs", str(tmp_path)]) == 0
    assert capsys.readouterr().out.startswith(PREFIX)


def test_main_reports_a_missing_run(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert ds.main([PREFIX, "--logs", str(tmp_path)]) == 2
    assert capsys.readouterr().err.startswith("device_summary: cannot read")


@pytest.mark.parametrize(
    ("lines", "code"),
    [
        (away_run(), 0),
        (away_run(0), 1),
        (whole_game(), 1),
        (away_twice(), 1),
        (awake_run(), 0),
        (awake_run(0), 1),
    ],
    ids=["went-on", "stood-still", "never-away", "one-of-two", "kept-running", "kept-running-stood-still"],
)
def test_main_requires_the_game_to_go_on_after_each_return(
    tmp_path: pathlib.Path, lines: list[str], code: int, capsys: pytest.CaptureFixture[str]
) -> None:
    write_device_log(tmp_path, lines)

    assert ds.main([PREFIX, "--logs", str(tmp_path), "--require-return"]) == code
    assert ("didn't go on after a return" in capsys.readouterr().err) == (code == 1)


def test_main_needs_the_logs_folder() -> None:
    with pytest.raises(SystemExit) as raised:
        ds.main([PREFIX])
    assert raised.value.code == 2
