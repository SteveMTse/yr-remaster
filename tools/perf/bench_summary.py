#!/usr/bin/env python3
"""Summarise the CSV files that OpenRA's ``Launch.Benchmark=<prefix>`` writes to its log directory.

Every series becomes one row of a fixed-width table (samples, mean and the p50/p95/p99/max
percentiles), optionally with the relative change of the mean against another run -- for example
the OpenGL baseline next to the Metal renderer. ``--skip`` drops the first samples of every series
so that map loading spikes do not skew the numbers, and ``--ticks FROM-TO`` keeps one window of
game ticks, such as the last minutes of a long game.
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import pathlib
import sys
from dataclasses import dataclass

COLUMNS = 2  # Benchmark.cs writes "tick,value" per line, whatever the series measures
FIRST_ROW = 1
EXIT_OK = 0
EXIT_ERROR = 2  # argparse's own usage errors report the same code
PERCENT_MIN = 0.0
PERCENT_MAX = 100.0
TO_PERCENT = 100.0
DEFAULT_LOGS = pathlib.Path.home() / "Library" / "Application Support" / "OpenRA" / "Logs"
HEADER = ("tick", "time [ms]")
RUN_SEPARATOR = "-"
# The iOS app's own log beside the engine's series, in a form of its own (tools/perf/device_summary.py).
DEVICE_LOG = "device"


@dataclass(frozen=True)
class Summary:
    """Statistics of one series."""

    series: str
    samples: int
    mean: float
    p50: float
    p95: float
    p99: float
    maximum: float


class BenchmarkError(ValueError):
    """A benchmark file is missing or malformed (exit code 2)."""


@dataclass(frozen=True)
class TickWindow:
    """The game ticks first to last, both included, whose samples are summarised."""

    first: int
    last: int

    def __contains__(self, tick: object) -> bool:
        return isinstance(tick, int) and self.first <= tick <= self.last

    def __str__(self) -> str:
        return f"{self.first}-{self.last}"


def parse_ticks(text: str) -> TickWindow:
    """The --ticks value: FROM-TO, two whole numbers, FROM no greater than TO."""
    first, separator, last = text.partition("-")
    if not separator or not (first.isdigit() and last.isdigit()):
        raise argparse.ArgumentTypeError(f"expected FROM-TO, as in 13500-18000; got {text!r}")

    window = TickWindow(int(first), int(last))
    if window.first > window.last:
        raise argparse.ArgumentTypeError(f"FROM {window.first} is after TO {window.last}")

    return window


def read_samples(path: pathlib.Path) -> list[tuple[int, float]]:
    """The (tick, value) pairs of one CSV, in file order.

    BenchmarkError names the path and line if the file is malformed.
    """
    samples: list[tuple[int, float]] = []
    try:
        handle = path.open(newline="", encoding="utf-8-sig")
    except OSError as err:
        raise BenchmarkError(f"cannot read {path}: {err.strerror}") from err
    with handle:
        for number, row in enumerate(csv.reader(handle), start=FIRST_ROW):
            if not row:
                continue

            if number == FIRST_ROW:
                if tuple(cell.strip().lower() for cell in row) != HEADER:
                    raise BenchmarkError(
                        f"{path}:{number}: expected header {','.join(HEADER)}, got {','.join(row)}"
                    )
                continue

            if len(row) != COLUMNS:
                raise BenchmarkError(f"{path}:{number}: expected {COLUMNS} fields, got {len(row)}")

            try:
                tick = int(row[0])
            except ValueError as err:
                raise BenchmarkError(f"{path}:{number}: bad tick {row[0]!r}") from err

            try:
                value = float(row[1])
            except ValueError as err:
                raise BenchmarkError(f"{path}:{number}: bad value {row[1]!r}") from err

            if not math.isfinite(value):
                raise BenchmarkError(f"{path}:{number}: value is not finite")

            samples.append((tick, value))

    return samples


def read_series(path: pathlib.Path) -> list[float]:
    """The values of one CSV, in file order; BenchmarkError naming path and line if it is malformed."""
    return [value for _, value in read_samples(path)]


def percentile(sorted_values: list[float], q: float) -> float:
    """Nearest-rank percentile of an already sorted series."""
    if not sorted_values:
        raise ValueError("no values to take a percentile of")

    if q < PERCENT_MIN or q > PERCENT_MAX:
        raise ValueError(f"percentile {q} is outside [{PERCENT_MIN}, {PERCENT_MAX}]")

    if q <= PERCENT_MIN:
        return sorted_values[0]

    rank = math.ceil(q / PERCENT_MAX * len(sorted_values))
    return sorted_values[rank - 1]


def summarise(series: str, values: list[float], skip: int = 0) -> Summary:
    """Statistics over values[skip:]; BenchmarkError if nothing is left."""
    kept = sorted(values[skip:])
    if not kept:
        raise BenchmarkError(f"{series}: no samples left after skipping {skip}")

    return Summary(
        series=series,
        samples=len(kept),
        mean=math.fsum(kept) / len(kept),
        p50=percentile(kept, 50.0),
        p95=percentile(kept, 95.0),
        p99=percentile(kept, 99.0),
        maximum=kept[-1],
    )


def load_run(
    logs: pathlib.Path, prefix: str, skip: int = 0, ticks: TickWindow | None = None
) -> dict[str, Summary]:
    """Every `<prefix><series>.csv` in logs, keyed by series name in name order.

    Run prefixes end with "-" and engine series names never contain one, so the files of
    a run with a longer prefix (m1-opengl-old- next to m1-opengl-) are not mistaken for
    series of this run. The iOS app's own log, DEVICE_LOG, is no series of the engine's.

    With ticks, only the samples of those ticks are kept, after the first skip are dropped.
    """
    if not prefix.endswith(RUN_SEPARATOR):
        raise BenchmarkError(
            f"a run prefix must end with {RUN_SEPARATOR!r}, as in m1-opengl-; got {prefix!r}"
        )
    run: dict[str, Summary] = {}
    for path in sorted(logs.glob(f"{glob.escape(prefix)}*.csv")):
        series = path.name.removeprefix(prefix).removesuffix(".csv")
        if RUN_SEPARATOR in series or series == DEVICE_LOG:
            continue

        if ticks is None:
            run[series] = summarise(series, read_series(path), skip)
            continue

        kept = [value for tick, value in read_samples(path)[skip:] if tick in ticks]
        if not kept:
            raise BenchmarkError(f"{series}: no samples in ticks {ticks}")
        run[series] = summarise(series, kept)

    if not run:
        raise BenchmarkError(f"no {prefix}*.csv files in {logs}")

    return run


def format_table(run: dict[str, Summary], baseline: dict[str, Summary] | None = None) -> str:
    """A fixed-width table, one line per series; with a baseline, a "Δ mean" column too."""
    headers = ["series", "samples", "mean", "p50", "p95", "p99", "max"]
    if baseline is not None:
        headers.append("Δ mean")

    rows: list[list[str]] = []
    for name, summary in run.items():
        values = (summary.mean, summary.p50, summary.p95, summary.p99, summary.maximum)
        row = [name, str(summary.samples), *(f"{value:.2f}" for value in values)]
        if baseline is not None:
            row.append(_delta(summary, baseline.get(name)))

        rows.append(row)

    widths = [max([len(header), *(len(row[i]) for row in rows)]) for i, header in enumerate(headers)]
    lines = [_line(headers, widths), *(_line(row, widths) for row in rows)]
    return "\n".join(lines) + "\n"


def _delta(summary: Summary, base: Summary | None) -> str:
    """The signed relative change of the mean against base, or "n/a"."""
    # A missing series or a zero baseline mean has no relative change to report.
    if base is None or not base.mean:
        return "n/a"

    change = (summary.mean - base.mean) / base.mean * TO_PERCENT
    return f"{change:+.1f}%"


def _line(cells: list[str], widths: list[int]) -> str:
    """One table line: the series name left-aligned, the numbers right-aligned."""
    parts = [cells[0].ljust(widths[0])]
    parts += [cell.rjust(width) for cell, width in zip(cells[1:], widths[1:], strict=True)]
    return "  ".join(parts).rstrip()


def _skip_count(text: str) -> int:
    """argparse type for --skip: a whole number of samples, zero or more."""
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f"must not be negative, got {text!r}")

    return value


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the exit code: 0 ok, 2 on a bad benchmark."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "prefix", help="the Launch.Benchmark prefix of the run to summarise; ends with '-', e.g. m1-opengl-"
    )
    parser.add_argument(
        "--logs",
        type=pathlib.Path,
        default=DEFAULT_LOGS,
        metavar="DIR",
        help="log directory holding the CSV files (default: %(default)s)",
    )
    parser.add_argument(
        "--skip", type=_skip_count, default=0, metavar="N", help="drop the first N samples of every series"
    )
    parser.add_argument(
        "--ticks",
        type=parse_ticks,
        metavar="FROM-TO",
        help="keep only the samples of game ticks FROM to TO, both included; at 25 ticks a "
        "second, 13501-18000 is the last 3 minutes of a 12-minute game",
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--compare", metavar="BASELINE_PREFIX", help="add a delta column against another run with this prefix"
    )
    group.add_argument("--json", action="store_true", help="print JSON instead of the table (no comparison)")

    args = parser.parse_args(argv)

    try:
        run = load_run(args.logs, args.prefix, args.skip, args.ticks)
        baseline = None if args.compare is None else load_run(args.logs, args.compare, args.skip, args.ticks)
    except BenchmarkError as err:
        print(f"bench_summary: {err}", file=sys.stderr)
        return EXIT_ERROR

    if args.json:
        series = {
            name: {
                "samples": s.samples,
                "mean": s.mean,
                "p50": s.p50,
                "p95": s.p95,
                "p99": s.p99,
                "max": s.maximum,
            }
            for name, s in run.items()
        }
        report: dict[str, object] = {"prefix": args.prefix, "series": series}
        if args.ticks is not None:
            report["ticks"] = str(args.ticks)
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        sys.stdout.write(format_table(run, baseline))

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
