"""Tests for tools/perf/device_summary.py: a device's run of the perf-skirmish benchmark."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "perf"))

import bench_summary as bs
import device_summary as ds

HEADER = "time [ms],tick,frames,footprint [MiB],available [MiB],thermal state,low power\n"
PREFIX = "m13e-iphone-"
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


def whole_game(**overrides: dict[int, str]) -> list[str]:
    """A steady game of 60 frames a second, with the given seconds' lines replaced."""
    replaced = overrides.get("lines", {})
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


def test_a_line_that_ends_a_stretch_away_has_no_frame_rate() -> None:
    seconds = [
        ds.Second(1000, 0, 60, 1, 1, 0, False),
        ds.Second(601000, 0, 30, 1, 1, 0, False),
        ds.Second(602000, 0, 60, 1, 1, 0, False),
    ]
    assert ds.frame_rates(seconds) == [60.0, None, 60.0]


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

    assert report.startswith("m13e-iphone-: 720 s of log, to tick 18000\n")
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


def away_run(went_on: bool) -> list[str]:
    """Two minutes of game, ten away, then one after the return, in which the game goes on or stands still."""
    before = [device_line(second) for second in range(1, 121)]
    after = []
    for second in range(721, 781):
        tick = (second - 600) * TICKS_PER_SECOND if went_on else 120 * TICKS_PER_SECOND
        after.append(f"{second * 1000},{tick},60,800,2000,0,0\n")
    return before + after


def test_finds_the_stretch_away_and_the_game_going_on(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, away_run(went_on=True)))

    assert ds.time_away(seconds) == [ds.Away(601, 3000, 3775)]
    assert ds.time_away(seconds)[0].game_went_on


def test_finds_a_game_that_stood_still_after_the_return(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, away_run(went_on=False)))
    assert not ds.time_away(seconds)[0].game_went_on


def test_a_return_near_the_logs_end_reads_its_last_line(tmp_path: pathlib.Path) -> None:
    lines = away_run(went_on=True)[:125]
    seconds = ds.read_device_log(write_device_log(tmp_path, lines))
    assert ds.time_away(seconds) == [ds.Away(601, 3000, 3125)]


def test_a_window_leaves_out_the_line_that_ends_a_stretch_away(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, away_run(went_on=True)))

    early = ds.summarise_window(
        "early game", ds.WINDOWS["early game"], seconds, ds.frame_rates(seconds), None
    )

    assert early is not None
    assert (early.seconds, early.fps_min) == (179, 60.0)


def test_a_steady_log_has_no_stretch_away(tmp_path: pathlib.Path) -> None:
    seconds = ds.read_device_log(write_device_log(tmp_path, whole_game()))
    assert ds.time_away(seconds) == []


def test_reports_each_stretch_away(tmp_path: pathlib.Path) -> None:
    write_device_log(tmp_path, away_run(went_on=True))
    report, _ = ds.summarise_run(tmp_path, PREFIX)
    assert "Away 601 s at tick 3000: the game went on to tick 3775 in the 30 s after the return." in report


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
    [(away_run(went_on=True), 0), (away_run(went_on=False), 1), (whole_game(), 1)],
    ids=["went-on", "stood-still", "never-away"],
)
def test_main_requires_the_game_to_go_on_after_each_return(
    tmp_path: pathlib.Path, lines: list[str], code: int, capsys: pytest.CaptureFixture[str]
) -> None:
    write_device_log(tmp_path, lines)

    assert ds.main([PREFIX, "--logs", str(tmp_path), "--require-return"]) == code
    assert ("stood still after a return" in capsys.readouterr().err) == (code == 1)


def test_main_needs_the_logs_folder() -> None:
    with pytest.raises(SystemExit) as raised:
        ds.main([PREFIX])
    assert raised.value.code == 2
