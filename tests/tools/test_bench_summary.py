"""Tests for tools/perf/bench_summary.py, written from its specification only."""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "perf"))

import bench_summary as bs

HEADER = "tick,time [ms]\n"


def write_csv(folder: pathlib.Path, name: str, values: list[float]) -> pathlib.Path:
    """Write one engine-style benchmark CSV with ticks 1..n."""
    path = folder / name
    rows = "".join(f"{tick},{value}\n" for tick, value in enumerate(values, start=1))
    path.write_text(HEADER + rows, encoding="utf-8")
    return path


# --- percentile -------------------------------------------------------------


@pytest.mark.parametrize(
    ("q", "expected"),
    [(0, 1.0), (1, 1.0), (50, 50.0), (95, 95.0), (99, 99.0), (99.5, 100.0), (100, 100.0)],
)
def test_percentile_is_nearest_rank(q: float, expected: float) -> None:
    values = [float(v) for v in range(1, 101)]
    assert bs.percentile(values, q) == expected


def test_percentile_of_one_value() -> None:
    assert bs.percentile([7.5], 99) == 7.5


@pytest.mark.parametrize(("values", "q"), [([], 50), ([1.0], -1), ([1.0], 100.1)])
def test_percentile_rejects_bad_input(values: list[float], q: float) -> None:
    with pytest.raises(ValueError, match=r".+"):
        bs.percentile(values, q)


# --- read_series --------------------------------------------------------------


def test_read_series_keeps_file_order(tmp_path: pathlib.Path) -> None:
    path = write_csv(tmp_path, "x.csv", [3.5, 1.25, 2.0])
    assert bs.read_series(path) == [3.5, 1.25, 2.0]


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("tick,value\n1,2\n", 1),
        (HEADER + "1,2\n2\n", 3),
        (HEADER + "1,2,3\n", 2),
        (HEADER + "1,abc\n", 2),
        (HEADER + "1,nan\n", 2),
        (HEADER + "1,inf\n", 2),
    ],
)
def test_read_series_names_the_bad_line(tmp_path: pathlib.Path, text: str, line: int) -> None:
    path = tmp_path / "bad.csv"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(bs.BenchmarkError, match=rf"bad\.csv.*\b{line}\b"):
        bs.read_series(path)


def test_read_series_ignores_blank_rows(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "x.csv"
    path.write_text(HEADER + "1,2.5\n\n2,3.5\n\n", encoding="utf-8")
    assert bs.read_series(path) == [2.5, 3.5]


def test_read_series_of_a_missing_file(tmp_path: pathlib.Path) -> None:
    with pytest.raises(bs.BenchmarkError, match=r"nope\.csv"):
        bs.read_series(tmp_path / "nope.csv")


# --- summarise ----------------------------------------------------------------


def test_summarise_statistics() -> None:
    values = [float(v) for v in range(1, 101)]
    summary = bs.summarise("render", values)
    assert summary == bs.Summary("render", 100, 50.5, 50.0, 95.0, 99.0, 100.0)


def test_summarise_skips_leading_samples() -> None:
    summary = bs.summarise("render", [1000.0, 1000.0, 2.0, 4.0], skip=2)
    assert summary.samples == 2
    assert summary.mean == 3.0
    assert summary.maximum == 4.0


def test_summarise_mean_is_exact_for_many_small_values() -> None:
    summary = bs.summarise("render", [0.1] * 10)
    assert summary.mean == pytest.approx(0.1, abs=1e-15)
    assert math.isclose(summary.mean * 10, 1.0)


@pytest.mark.parametrize(("values", "skip"), [([], 0), ([1.0, 2.0], 2), ([1.0], 5)])
def test_summarise_with_nothing_left_is_an_error(values: list[float], skip: int) -> None:
    with pytest.raises(bs.BenchmarkError, match=r"render"):
        bs.summarise("render", values, skip=skip)


# --- load_run -----------------------------------------------------------------


def test_load_run_reads_only_its_prefix(tmp_path: pathlib.Path) -> None:
    write_csv(tmp_path, "m1-opengl-tick_time.csv", [1.0, 3.0])
    write_csv(tmp_path, "m1-opengl-render.csv", [8.0])
    write_csv(tmp_path, "m2-metal-render.csv", [4.0])
    (tmp_path / "m1-opengl-notes.txt").write_text("x", encoding="utf-8")

    run = bs.load_run(tmp_path, "m1-opengl-")

    assert list(run) == ["render", "tick_time"]
    assert run["tick_time"].mean == 2.0
    assert run["render"].series == "render"


def test_load_run_without_files_is_an_error(tmp_path: pathlib.Path) -> None:
    write_csv(tmp_path, "other-render.csv", [1.0])
    with pytest.raises(bs.BenchmarkError, match=r"m1-opengl-"):
        bs.load_run(tmp_path, "m1-opengl-")


# --- format_table ---------------------------------------------------------------


def run_of(**means: float) -> dict[str, bs.Summary]:
    return {name: bs.Summary(name, 4, mean, mean, mean, mean, mean) for name, mean in means.items()}


def test_table_has_one_line_per_series_with_two_decimals() -> None:
    table = bs.format_table(run_of(render=8.126, tick_time=1.5))
    lines = table.splitlines()
    render = next(line for line in lines if line.split()[0] == "render")
    assert render.split()[1:] == ["4", "8.13", "8.13", "8.13", "8.13", "8.13"]
    assert any(line.split()[0] == "tick_time" for line in lines)
    assert "Δ mean" not in table


def test_table_compares_with_a_baseline() -> None:
    run = run_of(render=4.0, tick_time=1.5, batches=10.0, new_series=1.0)
    baseline = run_of(render=8.0, tick_time=1.0, batches=0.0)

    table = bs.format_table(run, baseline)

    assert "Δ mean" in table
    last = {line.split()[0]: line.split()[-1] for line in table.splitlines()[1:] if line.strip()}
    assert last["render"] == "-50.0%"
    assert last["tick_time"] == "+50.0%"
    assert last["batches"] == "n/a"
    assert last["new_series"] == "n/a"


# --- main -----------------------------------------------------------------------


def test_main_prints_a_table(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_csv(tmp_path, "run-render.csv", [100.0, 8.0, 8.0])

    assert bs.main(["run-", "--logs", str(tmp_path), "--skip", "1"]) == 0
    out = capsys.readouterr().out
    assert any(line.split()[:3] == ["render", "2", "8.00"] for line in out.splitlines())


def test_main_compares_two_runs(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_csv(tmp_path, "metal-render.csv", [6.0])
    write_csv(tmp_path, "opengl-render.csv", [8.0])

    assert bs.main(["metal-", "--logs", str(tmp_path), "--compare", "opengl-"]) == 0
    assert "-25.0%" in capsys.readouterr().out


def test_main_json(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_csv(tmp_path, "run-render.csv", [2.0, 4.0])

    assert bs.main(["run-", "--logs", str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data == {
        "prefix": "run-",
        "series": {"render": {"samples": 2, "mean": 3.0, "p50": 2.0, "p95": 4.0, "p99": 4.0, "max": 4.0}},
    }


def test_main_reports_errors_with_exit_2(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert bs.main(["missing-", "--logs", str(tmp_path)]) == 2
    assert capsys.readouterr().err.startswith("bench_summary: ")


@pytest.mark.parametrize("argv", [["run-", "--skip", "-1"], ["run-", "--json", "--compare", "base-"]])
def test_main_usage_errors(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        bs.main(argv)
    assert raised.value.code == 2


def test_load_run_ignores_runs_with_a_longer_prefix(tmp_path: pathlib.Path) -> None:
    write_csv(tmp_path, "gl-render.csv", [1.0])
    write_csv(tmp_path, "gl-old-render.csv", [9.0])
    assert list(bs.load_run(tmp_path, "gl-")) == ["render"]


def test_load_run_skips_the_ios_apps_own_log(tmp_path: pathlib.Path) -> None:
    write_csv(tmp_path, "m13e-render.csv", [1.0])
    (tmp_path / "m13e-device.csv").write_text("time [ms],tick\n1000,25\n", encoding="utf-8")
    assert list(bs.load_run(tmp_path, "m13e-")) == ["render"]


def test_load_run_treats_the_prefix_literally(tmp_path: pathlib.Path) -> None:
    write_csv(tmp_path, "a[1]-render.csv", [1.0])
    write_csv(tmp_path, "a1-render.csv", [9.0])
    assert bs.load_run(tmp_path, "a[1]-")["render"].mean == 1.0


def test_prefix_must_end_with_a_dash(tmp_path: pathlib.Path) -> None:
    write_csv(tmp_path, "glrender.csv", [1.0])
    with pytest.raises(bs.BenchmarkError, match=r"end with '-'"):
        bs.load_run(tmp_path, "gl")


# --- tick windows ------------------------------------------------------------


def test_tick_window_holds_its_ends() -> None:
    """Both ends belong to the window, so a window of one tick holds that tick."""
    window = bs.TickWindow(5, 9)
    assert all(tick in window for tick in (5, 7, 9))
    assert not any(tick in window for tick in (4, 10))


def test_tick_window_prints_as_a_range() -> None:
    """The printed form is what users type back into --ticks."""
    assert str(bs.TickWindow(5, 9)) == "5-9"


@pytest.mark.parametrize(("text", "first", "last"), [("13500-18000", 13500, 18000), ("5-5", 5, 5)])
def test_parse_ticks_reads_a_range(text: str, first: int, last: int) -> None:
    """--ticks reads both ends, a window of one tick included."""
    window = bs.parse_ticks(text)
    assert window == bs.TickWindow(first, last)


@pytest.mark.parametrize("text", ["", "13500", "-5", "5-", "a-b", "1-2-3", " 1-2", "+1-2"])
def test_parse_ticks_rejects_malformed_text(text: str) -> None:
    """A sign, a space or a missing end is refused, rather than read as some other window."""
    with pytest.raises(argparse.ArgumentTypeError, match="expected FROM-TO"):
        bs.parse_ticks(text)


def test_parse_ticks_rejects_a_reversed_range() -> None:
    """A reversed range would quietly read nothing, so it is refused."""
    with pytest.raises(argparse.ArgumentTypeError, match="is after TO"):
        bs.parse_ticks("9-5")


def test_read_samples_pairs_ticks_and_values(tmp_path: pathlib.Path) -> None:
    """The window is chosen by the tick column, so each value must keep its tick."""
    path = write_csv(tmp_path, "r-render.csv", [3.0, 4.5])
    assert bs.read_samples(path) == [(1, 3.0), (2, 4.5)]


def test_read_samples_rejects_a_bad_tick(tmp_path: pathlib.Path) -> None:
    """A tick that is not a whole number names the file and line rather than being dropped."""
    path = tmp_path / "r.csv"
    path.write_text(HEADER + "x,1.0\n", encoding="utf-8")
    with pytest.raises(bs.BenchmarkError, match="bad tick"):
        bs.read_samples(path)


def test_load_run_keeps_the_window(tmp_path: pathlib.Path) -> None:
    """A tick window must keep exactly the samples inside it and nothing else."""
    write_csv(tmp_path, "r-render.csv", [1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    summary = bs.load_run(tmp_path, "r-", ticks=bs.TickWindow(2, 4))["render"]
    assert summary.samples == 3
    assert summary.mean == 3.0
    assert summary.maximum == 4.0


def test_load_run_skips_before_the_window(tmp_path: pathlib.Path) -> None:
    """Skipping samples has to happen before the window is applied, not after."""
    write_csv(tmp_path, "r-render.csv", [10.0, 1.0, 2.0, 3.0])
    summary = bs.load_run(tmp_path, "r-", 2, bs.TickWindow(1, 3))["render"]
    assert summary.samples == 1
    assert summary.mean == 2.0


def test_load_run_window_without_samples(tmp_path: pathlib.Path) -> None:
    """A window the run never reached must fail rather than report an empty or partial figure."""
    write_csv(tmp_path, "r-render.csv", [1.0, 2.0, 3.0])
    with pytest.raises(bs.BenchmarkError, match="render: no samples in ticks 10-20"):
        bs.load_run(tmp_path, "r-", ticks=bs.TickWindow(10, 20))


def test_load_run_without_a_window_keeps_every_tick(tmp_path: pathlib.Path) -> None:
    """Without a window, --skip alone decides which samples count, as before."""
    write_csv(tmp_path, "r-render.csv", [1.0, 2.0, 3.0])
    summary = bs.load_run(tmp_path, "r-", 1)["render"]
    assert summary.samples == 2
    assert summary.mean == 2.5


def test_main_json_names_the_window(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The JSON says which ticks its figures cover, so they are not mistaken for the whole run."""
    write_csv(tmp_path, "a-render.csv", [1.0, 2.0, 3.0, 4.0])
    assert bs.main(["a-", "--logs", str(tmp_path), "--ticks", "3-4", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ticks"] == "3-4"
    assert data["series"]["render"]["samples"] == 2
    assert data["series"]["render"]["mean"] == 3.5


def test_main_json_without_a_window_has_no_ticks(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without --ticks the JSON stays exactly as before, for the scripts that read it."""
    write_csv(tmp_path, "a-render.csv", [1.0, 2.0, 3.0, 4.0])
    assert bs.main(["a-", "--logs", str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert "ticks" not in data


def test_main_rejects_a_reversed_window(tmp_path: pathlib.Path) -> None:
    """A reversed window is refused before any file is read, with the usage error's exit code."""
    write_csv(tmp_path, "a-render.csv", [1.0, 2.0, 3.0, 4.0])
    with pytest.raises(SystemExit) as exc:
        bs.main(["a-", "--logs", str(tmp_path), "--ticks", "9-5"])
    assert exc.value.code == 2
