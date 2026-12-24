#!/usr/bin/env python3
"""Summarise a run of the perf-skirmish benchmark on an iPhone or iPad (docs/design/ios-port.md, D-260).

While ``Launch.Benchmark=<prefix>`` runs, the iOS app writes ``<prefix>device.csv`` beside the engine's
series: one line a second with the time, the game's tick, the frames drawn since the line before, the app's
footprint and the memory left to it before iOS ends it, in MiB, the thermal state and Low Power Mode. For
each window of the 12-minute game -- the early game (its first 3 minutes), the mid-game (minutes 5 to 8) and
the late game (its last 3) -- this prints the frames a second (median, 5th percentile and lowest), the
footprint's peak with the memory left then, the seconds spent hot (thermal state serious or critical, where
the app caps its frame rate at 30) or in Low Power Mode, and the engine's render and tick times in ms (mean
and 95th percentile).

The engine writes its series only when the game ends: a run that iOS ended early has the device's log alone.

iOS suspends an app in the background, so the log stops then. It may keep the app running instead, as it
did under Xcode's tests on an iPhone, and then the log goes on without frames, as the game draws nothing in
the background. Each such stretch is reported with the game's tick as the app left, as it came back and 30
seconds after the return: the tick, which counts the orders that the game's server sends, stands still if
the connection to that server didn't survive the time away (Technical Note TN2277). Only a suspension puts
the connection at risk, so a stretch that iOS kept running, reported as not suspended, doesn't test it.
``--require-return`` makes that the run's verdict: the game went on if the log goes on for those 30 seconds
and the game played at least half its speed in them.
"""

from __future__ import annotations

import argparse
import csv
import pathlib
import sys
from dataclasses import dataclass

import bench_summary as bs

HEADER = ("time [ms]", "tick", "frames", "footprint [MiB]", "available [MiB]", "thermal state", "low power")
LOWEST = (0, 0, 0, 0, 0, -1, 0)  # of each field; a thermal state that the app doesn't know is -1
FIRST_ROW = 1
EXIT_OK = 0
EXIT_DIDNT_GO_ON = 1
EXIT_ERROR = 2
# As platform/ios/device-test.sh names a run: the test, the device's model and the run's start.
EXAMPLE_PREFIX = "Performance-iPhone17ProMax-20261224150000-"
MS_PER_SECOND = 1000.0
THERMAL_STATES = {-1: "unknown", 0: "nominal", 1: "fair", 2: "serious", 3: "critical"}
HOT = 2  # serious and critical, where the app presents at most 30 frames a second
ENGINE_SERIES = ("render", "tick_time")
AWAY_MS = 5000  # a line longer than this after the one before comes from an app that iOS suspended; and no
# frame drawn for longer than this, while the game ticks on at half its speed or more, from an app in the
# background that iOS kept running
RETURN_SECONDS = 30  # the lines after a return in which the game should go on
TICKS_PER_SECOND = 25  # the default game speed's
# A game that goes on plays at least half its speed in the lines after a return. One whose connection to its
# server was lost plays only the few ticks whose orders it already had, and an app that ends soon after leaves
# too few lines.
RETURN_TICKS = RETURN_SECONDS * TICKS_PER_SECOND // 2

# At the default speed's 25 ticks a second, perf-skirmish's rules end the game at tick 18000.
WINDOWS = {
    "early game": bs.TickWindow(1, 4500),
    "mid-game": bs.TickWindow(7501, 12000),
    "late game": bs.TickWindow(13501, 18000),
}


@dataclass(frozen=True)
class Second:
    """One line of the device's log."""

    time_ms: int
    tick: int
    frames: int
    footprint_mib: int
    available_mib: int
    thermal_state: int
    low_power: bool


@dataclass(frozen=True)
class WindowSummary:
    """What the device showed during one window of the game."""

    name: str
    ticks: bs.TickWindow
    seconds: int
    fps_median: float
    fps_p5: float
    fps_min: float
    footprint_peak_mib: int
    available_at_peak_mib: int
    hot_seconds: int
    low_power_seconds: int
    engine: dict[str, bs.Summary]


@dataclass(frozen=True)
class Away:
    """A stretch in the background, from the last line before it that drew frames to the first one back."""

    seconds: int
    tick: int  # at the last line before it
    suspended: bool  # whether the log stopped, as iOS suspended the app, or went on without frames
    tick_at_return: int  # at the first line back
    seconds_after_return: int  # the lines after the first one back, up to RETURN_SECONDS
    tick_after_return: int  # the tick that many lines after the first one back

    @property
    def game_went_on(self) -> bool:
        """Whether the log goes on RETURN_SECONDS after the return, with RETURN_TICKS played meanwhile."""
        return (
            self.seconds_after_return >= RETURN_SECONDS
            and self.tick_after_return - self.tick_at_return >= RETURN_TICKS
        )


def _whole_number(path: pathlib.Path, number: int, name: str, text: str, lowest: int) -> int:
    """One field of the log as a whole number no lower than lowest; BenchmarkError naming its place if not."""
    try:
        value = int(text)
    except ValueError as err:
        raise bs.BenchmarkError(f"{path}:{number}: bad {name} {text!r}") from err

    if value < lowest:
        raise bs.BenchmarkError(f"{path}:{number}: {name} {value} is below {lowest}")

    return value


def read_device_log(path: pathlib.Path) -> list[Second]:
    """The lines of the device's log, in file order.

    BenchmarkError names the path and line if the file is missing, empty or malformed, or if its time doesn't
    grow from line to line.
    """
    seconds: list[Second] = []
    try:
        handle = path.open(newline="", encoding="utf-8")
    except OSError as err:
        raise bs.BenchmarkError(f"cannot read {path}: {err.strerror}") from err
    with handle:
        for number, row in enumerate(csv.reader(handle), start=FIRST_ROW):
            if not row:
                continue

            if number == FIRST_ROW:
                if tuple(cell.strip() for cell in row) != HEADER:
                    raise bs.BenchmarkError(f"{path}:{number}: expected header {','.join(HEADER)}")
                continue

            if len(row) != len(HEADER):
                raise bs.BenchmarkError(f"{path}:{number}: expected {len(HEADER)} fields, got {len(row)}")

            fields = [
                _whole_number(path, number, name, text, lowest)
                for name, text, lowest in zip(HEADER, row, LOWEST, strict=True)
            ]
            time_ms, tick, frames, footprint, available, thermal_state, low_power = fields
            if thermal_state not in THERMAL_STATES:
                raise bs.BenchmarkError(f"{path}:{number}: unknown thermal state {thermal_state}")
            if low_power > 1:
                raise bs.BenchmarkError(f"{path}:{number}: low power is {low_power}, not 0 or 1")
            if seconds and time_ms <= seconds[-1].time_ms:
                previous = seconds[-1].time_ms
                raise bs.BenchmarkError(f"{path}:{number}: time {time_ms} doesn't follow {previous}")

            seconds.append(Second(time_ms, tick, frames, footprint, available, thermal_state, low_power == 1))

    if not seconds:
        raise bs.BenchmarkError(f"{path}: no lines after the header")

    return seconds


def _suspended_in(seconds: list[Second], before: int, end: int) -> bool | None:
    """Whether the lines after ``before`` up to ``end`` were time away: True if iOS suspended the app in
    them, False if it kept the app running, and None if they weren't. The lines drew no frame, but for
    ``end`` where the app came back.

    The log stopped for over AWAY_MS if iOS suspended the app. Otherwise the app was away if the lines
    lasted over AWAY_MS while the game ticked on at half its speed or more: the tick, which counts the
    orders of the game's server, runs on while the game is paused in the background, but stands still
    while the game hangs or loads.
    """
    if any(
        seconds[line].time_ms - seconds[line - 1].time_ms > AWAY_MS for line in range(before + 1, end + 1)
    ):
        return True

    duration_ms = seconds[end].time_ms - seconds[before].time_ms
    ticks = seconds[end].tick - seconds[before].tick
    return False if duration_ms > AWAY_MS and 2 * ticks * 1000 >= duration_ms * TICKS_PER_SECOND else None


def _stretches_away(seconds: list[Second]) -> list[tuple[int, int | None, bool]]:
    """Each stretch away as the line before it, the first line back and whether iOS suspended the app.

    A stretch runs from a line that drew frames to the next one that did, past lines that drew none; lines
    before the first that drew frames belong to none, as the game hadn't started. The first line back is None
    for a stretch that the log ends in, as the app's end in the background ends it.
    """
    found: list[tuple[int, int | None, bool]] = []
    drawn: int | None = None  # the last line so far that drew frames
    for index, second in enumerate(seconds):
        if second.frames == 0:
            continue
        if drawn is not None and (suspended := _suspended_in(seconds, drawn, index)) is not None:
            found.append((drawn, index, suspended))
        drawn = index

    last = len(seconds) - 1
    if drawn is not None and drawn < last and (suspended := _suspended_in(seconds, drawn, last)) is not None:
        found.append((drawn, None, suspended))

    return found


def frame_rates(seconds: list[Second]) -> list[float | None]:
    """Each line's frames a second: its frames over the time since the line before, or since the log began.

    None for a line whose second was spent in the background in part: one after a gap in the log, whose
    frames span the time that iOS suspended the app, and each line of a stretch away, the line before it,
    during which the app left, and the first one back, during which it returned.
    """
    rates: list[float | None] = []
    previous = 0
    for second in seconds:
        interval = second.time_ms - previous
        rates.append(None if interval > AWAY_MS else second.frames * MS_PER_SECOND / interval)
        previous = second.time_ms

    for before, back, _ in _stretches_away(seconds):
        end = len(seconds) - 1 if back is None else back
        rates[before : end + 1] = [None] * (end + 1 - before)

    return rates


def time_away(seconds: list[Second]) -> list[Away]:
    """Each stretch away that the app came back from, with up to RETURN_SECONDS of log after the return."""
    stretches: list[Away] = []
    for before, back, suspended in _stretches_away(seconds):
        if back is None:
            continue
        after = min(RETURN_SECONDS, len(seconds) - 1 - back)
        stretches.append(
            Away(
                seconds=(seconds[back].time_ms - seconds[before].time_ms) // 1000,
                tick=seconds[before].tick,
                suspended=suspended,
                tick_at_return=seconds[back].tick,
                seconds_after_return=after,
                tick_after_return=seconds[back + after].tick,
            )
        )

    return stretches


def read_engine_series(logs: pathlib.Path, prefix: str) -> dict[str, list[tuple[int, float]]] | None:
    """The engine's render and tick times by tick; None when the engine wrote none, as the game didn't end.

    BenchmarkError if one is there and another missing or malformed.
    """
    paths = {series: logs / f"{prefix}{series}.csv" for series in ENGINE_SERIES}
    if not any(path.exists() for path in paths.values()):
        return None

    return {series: bs.read_samples(path) for series, path in paths.items()}


def summarise_window(
    name: str,
    ticks: bs.TickWindow,
    seconds: list[Second],
    rates: list[float | None],
    engine: dict[str, list[tuple[int, float]]] | None,
) -> WindowSummary | None:
    """The window's summary, or None when the log has no line in it that has a frame rate."""
    kept = [
        (second, rate)
        for second, rate in zip(seconds, rates, strict=True)
        if rate is not None and second.tick in ticks
    ]
    if not kept:
        return None

    sorted_rates = sorted(rate for _, rate in kept)
    peak = max((second for second, _ in kept), key=lambda second: second.footprint_mib)
    engine_summaries: dict[str, bs.Summary] = {}
    for series, samples in (engine or {}).items():
        values = [value for tick, value in samples if tick in ticks]
        if values:
            engine_summaries[series] = bs.summarise(series, values)

    return WindowSummary(
        name=name,
        ticks=ticks,
        seconds=len(kept),
        fps_median=bs.percentile(sorted_rates, 50.0),
        fps_p5=bs.percentile(sorted_rates, 5.0),
        fps_min=sorted_rates[0],
        footprint_peak_mib=peak.footprint_mib,
        available_at_peak_mib=peak.available_mib,
        hot_seconds=sum(1 for second, _ in kept if second.thermal_state >= HOT),
        low_power_seconds=sum(1 for second, _ in kept if second.low_power),
        engine=engine_summaries,
    )


def _engine_cells(summary: WindowSummary) -> list[str]:
    """The mean and 95th percentile of each of the engine's series, or n/a where it has no samples."""
    cells: list[str] = []
    for series in ENGINE_SERIES:
        found = summary.engine.get(series)
        cells += ["n/a", "n/a"] if found is None else [f"{found.mean:.2f}", f"{found.p95:.2f}"]

    return cells


def _footprint_line(seconds: list[Second], peak: Second) -> str:
    """The footprint's peak and the limit that the memory left then implies, where the system reports one."""
    line = f"Footprint peak: {peak.footprint_mib} MiB at tick {peak.tick}"
    if all(second.available_mib == 0 for second in seconds):
        return f"{line}; the system reported no limit."

    limit = peak.footprint_mib + peak.available_mib
    return f"{line}, with {peak.available_mib} MiB left; limit about {limit} MiB."


def _away_line(away: Away) -> str:
    """A stretch away, and what the log shows of the game after it."""
    kind = "" if away.suspended else ", not suspended"
    stretch = f"Away {away.seconds} s from tick {away.tick} to tick {away.tick_at_return}{kind}"
    if away.seconds_after_return < RETURN_SECONDS:
        return f"{stretch}: the log ends {away.seconds_after_return} s after the return."

    reached = "went on to" if away.game_went_on else "reached only"
    after = f"the game {reached} tick {away.tick_after_return} in the {RETURN_SECONDS} s after the return"
    return f"{stretch}: {after}."


def format_report(
    prefix: str, seconds: list[Second], windows: dict[str, WindowSummary | None], engine_written: bool
) -> str:
    """A fixed-width table, one line per window, and what the whole log says of memory and the device."""
    headers = ["window", "ticks", "seconds", "fps p50", "fps p5", "fps min", "peak MiB", "left MiB", "hot s"]
    headers += ["low power s", "render mean", "render p95", "tick mean", "tick p95"]
    rows: list[list[str]] = []
    for name, summary in windows.items():
        if summary is None:
            rows.append([name, str(WINDOWS[name]), "0", *(["n/a"] * (len(headers) - 3))])
            continue

        rows.append(
            [
                name,
                str(summary.ticks),
                str(summary.seconds),
                *(f"{value:.1f}" for value in (summary.fps_median, summary.fps_p5, summary.fps_min)),
                str(summary.footprint_peak_mib),
                str(summary.available_at_peak_mib),
                str(summary.hot_seconds),
                str(summary.low_power_seconds),
                *_engine_cells(summary),
            ]
        )

    widths = [max([len(header), *(len(row[i]) for row in rows)]) for i, header in enumerate(headers)]
    peak = max(seconds, key=lambda second: second.footprint_mib)
    worst = max(seconds, key=lambda second: second.thermal_state)
    lines = [
        f"{prefix}: {len(seconds)} s of log, to tick {seconds[-1].tick}",
        "",
        _line(headers, widths),
        *(_line(row, widths) for row in rows),
        "",
        _footprint_line(seconds, peak),
        f"Hottest: {THERMAL_STATES[worst.thermal_state]}. "
        f"Low Power Mode: {sum(1 for second in seconds if second.low_power)} s.",
    ]
    lines += [_away_line(away) for away in time_away(seconds)]
    if not engine_written:
        lines.append("The engine wrote no series: the game didn't reach its end.")

    return "\n".join(lines) + "\n"


def _line(cells: list[str], widths: list[int]) -> str:
    """One table line: the window's name and ticks left-aligned, the numbers right-aligned."""
    parts = [cell.ljust(width) for cell, width in zip(cells[:2], widths[:2], strict=True)]
    parts += [cell.rjust(width) for cell, width in zip(cells[2:], widths[2:], strict=True)]
    return "  ".join(parts).rstrip()


def summarise_run(logs: pathlib.Path, prefix: str) -> tuple[str, list[Away]]:
    """The report of one run and its stretches away; BenchmarkError if its files are missing or malformed."""
    if not prefix.endswith(bs.RUN_SEPARATOR):
        raise bs.BenchmarkError(f"a run prefix must end with {bs.RUN_SEPARATOR!r}, as in {EXAMPLE_PREFIX}")

    seconds = read_device_log(logs / f"{prefix}{bs.DEVICE_LOG}.csv")
    rates = frame_rates(seconds)
    engine = read_engine_series(logs, prefix)
    windows = {name: summarise_window(name, ticks, seconds, rates, engine) for name, ticks in WINDOWS.items()}
    return format_report(prefix, seconds, windows, engine is not None), time_away(seconds)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point.

    Returns the exit code: 0 ok; 1 with --require-return when the log has no stretch away, or the game didn't
    go on after one; 2 on a missing or malformed run.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "prefix",
        help=f"the run's Launch.Benchmark prefix; ends with '-', e.g. {EXAMPLE_PREFIX}",
    )
    parser.add_argument(
        "--logs",
        type=pathlib.Path,
        required=True,
        metavar="DIR",
        help="the folder that the run's CSV files were copied into, e.g. build/perf/ios",
    )
    parser.add_argument(
        "--require-return",
        action="store_true",
        help="fail unless the app was away and the game went on after each return; a stretch that iOS kept"
        " running counts, though only a suspension tests the game's connection",
    )
    args = parser.parse_args(argv)

    try:
        report, stretches = summarise_run(args.logs, args.prefix)
    except bs.BenchmarkError as err:
        print(f"device_summary: {err}", file=sys.stderr)
        return EXIT_ERROR

    sys.stdout.write(report)
    if args.require_return and not (stretches and all(away.game_went_on for away in stretches)):
        print(
            "device_summary: the app was never away, or the game didn't go on after a return", file=sys.stderr
        )
        return EXIT_DIDNT_GO_ON

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
