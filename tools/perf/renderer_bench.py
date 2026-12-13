#!/usr/bin/env python3
"""Play one replay twice, once per renderer, and compare the frame times of both.

M2b (the Metal renderer) has to show that its frame time is no worse than OpenGL's, so the tool plays
one ``.orarep`` with the reference renderer and then with the candidate, each with the engine's
benchmark mode on: every run writes ``<prefix><series>.csv`` into ``<support folder>/Logs`` and quits by
itself when the replay ends. The two runs' statistics come from ``bench_summary``, the candidate's table
carrying a delta column against the reference. Only Metal times its frames on the GPU (``render_gpu``),
so while each run plays the tool also reads how busy the GPU is, as ``ioreg`` reports it for the whole
GPU, next to the game process's own memory and CPU use.

``--editor MAP`` measures the map editor instead of a replay, opening ``MAP`` with each renderer; the engine
writes its CSV files when the editor's world is disposed, which is when the game quits. The editor never ends
by itself, so the map has to end the session: ``render-parity`` quits after a minute through our
``CaptureFrames`` trait, and any other map runs until ``--timeout``.

Everything is written under ``build/bench/<UTC stamp>/``::

    build/bench/20250101T000000Z/
      support/       the game's own support folder, and its Logs holding both runs' CSV files
      Default.log    the launcher output of each run
      Metal.log
      summary.txt    the report printed to stdout

Each run plays in a support folder of its own rather than in the player's, because the engine saves
command-line settings into the ``settings.yaml`` of the folder it runs in. The tool needs ``dotnet`` on
``PATH``, the content installed and no game already running: a second game would share the GPU with the
first and skew both runs.

Exit codes: 0 when both runs worked, and 2 otherwise: a precondition failed, a game failed, timed out
or fell back to another renderer, or a benchmark file is missing or malformed. argparse's own usage
errors report the same code.
"""

from __future__ import annotations

import argparse
import math
import pathlib
import re
import statistics
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass, replace

TOOLS = pathlib.Path(__file__).resolve().parents[1]
# run_test_map sits in tools/testmaps, next to this tool's folder rather than inside it.
sys.path.insert(0, str(TOOLS / "testmaps"))

import bench_summary as bs  # noqa: E402  (bench_summary.py is next to this file)
import run_test_map as rt  # noqa: E402  (needs the path above; render_parity imports it the same way)

OUTPUT = rt.REPO / "build" / "bench"
SUPPORT_NAME = "support"  # The support folder both runs share, prepared once.
SUMMARY_NAME = "summary.txt"
DEFAULT_REFERENCE = "Default"
DEFAULT_CANDIDATE = "Metal"
DEFAULT_SKIP = 50  # Samples dropped from the start of every series: map loading spikes.
DEFAULT_SAMPLE_SECONDS = 5.0
DEFAULT_TIMEOUT = 1800.0  # Seconds, for each run; a long replay plays well inside it.
STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
EXIT_PASSED = 0
EXIT_ERROR = 2  # argparse's own usage errors report the same code.
PS = ["/bin/ps", "-A", "-o", "pid=,ppid=,rss=,%cpu="]
PS_FIELDS = 4  # "pid ppid rss %cpu", as PS prints them.
KB_PER_MB = 1024.0  # ps reports RSS in kilobytes.
GROWTH_READINGS = 2  # The fewest readings a slope can be drawn through.
GROWTH_SETTLE_SECONDS = 60.0  # The map loads, and RSS climbs to its working size, within the first minute.
GROWTH_MIN_SPAN_SECONDS = 120.0  # Over less, the allocator's steps, not a leak, decide the slope.
SECONDS_PER_MINUTE = 60
IOREG = ["/usr/sbin/ioreg", "-r", "-d", "1", "-w", "0", "-c", "IOAccelerator"]
# The share of the last moments in which the GPU was busy, with every app's work counted.
GPU_BUSY_PATTERN = re.compile(r'"Device Utilization %"=([0-9]+)')


class BenchError(Exception):
    """Something kept a run, or the report of both runs, from happening."""


@dataclass(frozen=True)
class Sample:
    """One reading of the game process, and of the GPU (None where ioreg gives no figure), while it plays.

    `seconds` is when it was read, in seconds since the game was started.
    """

    rss_mb: float
    cpu_percent: float
    gpu_percent: float | None = None
    seconds: float = 0.0


@dataclass(frozen=True)
class ProcessSummary:
    """Mean and peak of every reading of one run, and RSS's growth once the map had loaded, in MB a minute.

    The GPU's figures are None when ioreg never gave one; the growth is None unless the readings after the
    first minute span two more.
    """

    samples: int
    rss_mean_mb: float
    rss_max_mb: float
    cpu_mean: float
    cpu_max: float
    gpu_mean: float | None = None
    gpu_max: float | None = None
    rss_growth_mb_per_minute: float | None = None


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """The command-line options; an option that breaks its rule exits through `parser.error`."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split(rt.PARAGRAPH_BREAK)[0])
    parser.add_argument("replay", nargs="?", help="the .orarep file both renderers play back")
    parser.add_argument(
        "--editor",
        metavar="MAP",
        default=None,
        help=(
            "open MAP in the map editor with each renderer instead of playing a replay; the map has to end"
            " the session itself, as render-parity does after a minute"
        ),
    )
    parser.add_argument(
        "--reference",
        default=DEFAULT_REFERENCE,
        metavar="NAME",
        help="renderer measured first: the engine's platform name (default: %(default)s)",
    )
    parser.add_argument(
        "--candidate",
        default=DEFAULT_CANDIDATE,
        metavar="NAME",
        help="renderer compared against the reference (default: %(default)s)",
    )
    parser.add_argument(
        "--skip",
        type=int,
        default=DEFAULT_SKIP,
        metavar="N",
        help="drop the first N samples of every series (default: %(default)s)",
    )
    parser.add_argument("--windowed", action="store_true", help="play windowed instead of fullscreen")
    parser.add_argument(
        "--no-vsync", action="store_true", help="turn VSync off (M1's baseline was measured with it on)"
    )
    parser.add_argument(
        "--sample-seconds",
        type=float,
        default=DEFAULT_SAMPLE_SECONDS,
        metavar="SECONDS",
        help="how often the game process is sampled (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        metavar="SECONDS",
        help="seconds to wait for each run to quit by itself (default: %(default)s)",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=None,
        metavar="DIR",
        help=f"where the logs and the summary go (default: {OUTPUT}/<UTC stamp>)",
    )
    parser.add_argument("--dry-run", action="store_true", help="print the commands that would run and exit")

    args = parser.parse_args(argv)

    if (args.replay is None) == (args.editor is None):
        parser.error("give a replay to play back, or --editor MAP to open in the map editor")

    # The engine loads a platform whatever the case of its name on macOS's disks, and both runs' logs would
    # share one prefix.
    if run_prefix(args.candidate) == run_prefix(args.reference):
        parser.error(
            f"--candidate must differ from --reference: {args.reference} and {args.candidate} both log as"
            f" {run_prefix(args.candidate)!r}"
        )

    if args.skip < 0:
        parser.error(f"--skip must not be negative, got {args.skip}")

    if not math.isfinite(args.sample_seconds) or args.sample_seconds <= 0:
        parser.error(f"--sample-seconds must be greater than 0, got {args.sample_seconds}")

    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error(f"--timeout must be greater than 0, got {args.timeout}")

    return args


def run_prefix(renderer: str) -> str:
    """The Launch.Benchmark prefix of one renderer's run; bench_summary needs the trailing dash."""
    return f"{renderer.lower()}-"


def scene_argument(replay: pathlib.Path | None, editor_map: str | None) -> str:
    """The launch argument naming what runs: a replay to play back, or a map for the editor to open.

    Exactly one of the two is given: `_parse_args` refuses both and neither.
    """
    return f"Launch.Replay={replay}" if replay is not None else f"Launch.Editor={editor_map}"


def game_arguments(
    support: pathlib.Path,
    scene: str,
    renderer: str,
    *,
    prefix: str,
    vsync: bool,
    fullscreen: bool,
) -> list[str]:
    """The launcher arguments of one benchmark run that launches `scene` with `renderer`.

    Built out rather than from rt.game_args because the frame times are measured under the settings M1's
    OpenGL baseline was measured with, not the test map's windowed ones.
    """
    return [
        "Game.Mod=yr",
        f"Engine.SupportDir={support}",
        # Python spells bools "True"/"False", which is what the engine reads back from its settings.
        f"Graphics.VSync={vsync}",
        f"Graphics.Mode={'Fullscreen' if fullscreen else 'Windowed'}",
        # Edge scrolling would drag the view as soon as the window opens under the mouse.
        "Game.ViewportEdgeScroll=False",
        f"Game.Platform={renderer}",
        # As in M1: the frame time is drawn on screen too, but the CSV files are what the report reads.
        "Debug.PerfText=True",
        "Sound.Mute=True",
        scene,
        f"Launch.Benchmark={prefix}",
    ]


def game_sample(ps_output: str, launcher_pid: int) -> Sample | None:
    """The reading of the process whose parent is `launcher_pid`; None while it has not started yet.

    The launcher script starts dotnet as its child, so the game is that child: nothing else in ps's output
    names it. A line that does not parse is skipped, as no reading of the game.
    """
    for line in ps_output.splitlines():
        fields = line.split()
        if len(fields) != PS_FIELDS:
            continue

        try:
            parent, rss_kb, cpu = int(fields[1]), int(fields[2]), float(fields[3])
        except ValueError:
            continue

        if parent == launcher_pid:
            return Sample(rss_mb=rss_kb / KB_PER_MB, cpu_percent=cpu)

    return None


def gpu_busy(ioreg_output: str) -> float | None:
    """How busy the GPU was lately, in percent, from ioreg's IOAccelerator entry; None without a figure."""
    match = GPU_BUSY_PATTERN.search(ioreg_output)
    return None if match is None else float(match.group(1))


def summarise_samples(samples: list[Sample]) -> ProcessSummary | None:
    """Mean and max of every reading, and RSS's least-squares slope once the map has loaded; None unsampled.

    The slope is drawn through the readings from GROWTH_SETTLE_SECONDS on, at the times they were taken, once
    they span GROWTH_MIN_SPAN_SECONDS.
    """
    if not samples:
        return None

    rss = [sample.rss_mb for sample in samples]
    cpu = [sample.cpu_percent for sample in samples]
    gpu = [sample.gpu_percent for sample in samples if sample.gpu_percent is not None]
    growth: float | None = None

    # Loading the map climbs by hundreds of MB, which would read as a leak.
    settled = [sample for sample in samples if sample.seconds >= GROWTH_SETTLE_SECONDS]
    times = [sample.seconds for sample in settled]
    if len(settled) >= GROWTH_READINGS and max(times) - min(times) >= GROWTH_MIN_SPAN_SECONDS:
        settled_rss = [sample.rss_mb for sample in settled]
        growth = statistics.linear_regression(times, settled_rss).slope * SECONDS_PER_MINUTE

    return ProcessSummary(
        samples=len(samples),
        rss_mean_mb=math.fsum(rss) / len(rss),
        rss_max_mb=max(rss),
        cpu_mean=math.fsum(cpu) / len(cpu),
        cpu_max=max(cpu),
        gpu_mean=math.fsum(gpu) / len(gpu) if gpu else None,
        gpu_max=max(gpu) if gpu else None,
        rss_growth_mb_per_minute=growth,
    )


def _output_of(command: list[str]) -> str:
    """What a fixed system command prints; a failure ends the benchmark."""
    result = subprocess.run(command, capture_output=True, check=False, text=True)  # noqa: S603
    if result.returncode != 0:
        raise BenchError(f"{command[0]} failed with code {result.returncode}: {result.stderr.strip()}")

    return result.stdout


def sample_game(launcher_pid: int) -> Sample | None:
    """One reading of the game process from ps and of the GPU from ioreg; None before the game starts."""
    sample = game_sample(_output_of(PS), launcher_pid)
    if sample is None:
        return None

    return Sample(sample.rss_mb, sample.cpu_percent, gpu_busy(_output_of(IOREG)))


def run(arguments: list[str], log: pathlib.Path, *, sample_seconds: float, timeout: float) -> list[Sample]:
    """Start the game with `arguments`, sampling it every `sample_seconds` until it quits by itself."""
    samples: list[Sample] = []
    log.parent.mkdir(parents=True, exist_ok=True)

    with log.open("wb") as output:
        process = rt.start_game(arguments, output)
        started = time.monotonic()
        try:
            deadline = time.monotonic() + timeout
            while True:
                if process.poll() is not None:
                    break

                # The launcher needs a moment to exec dotnet, so the first readings come back empty.
                sample = sample_game(process.pid)
                if sample is not None:
                    samples.append(replace(sample, seconds=time.monotonic() - started))

                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise BenchError(f"the game did not quit within {timeout:g} seconds; see {log}")

                # The whole interval, or only what is left of it when the timeout comes first.
                time.sleep(min(sample_seconds, remaining))

            # Read before stop(), whose signals would otherwise set the exit code.
            exit_code = process.returncode
        finally:
            rt.stop(process)

    if exit_code != 0:
        raise BenchError(f"the game quit with code {exit_code}; see {log}")

    return samples


def check_renderer(log: pathlib.Path, renderer: str) -> None:
    """Raise BenchError when the game that wrote `log` fell back from `renderer` to another one."""
    if rt.fell_back(log.read_text(encoding="utf-8", errors="replace")):
        raise BenchError(f"{renderer} did not start, so the game fell back to another renderer; see {log}")


def _table_line(cells: list[str], widths: list[int]) -> str:
    """One table line: the run's name left-aligned, the numbers right-aligned."""
    parts = [cells[0].ljust(widths[0])]
    parts += [cell.rjust(width) for cell, width in zip(cells[1:], widths[1:], strict=True)]
    return "  ".join(parts).rstrip()


def _percent(value: float | None) -> str:
    """A percentage with one decimal, or a dash for a figure that was never read."""
    return "-" if value is None else f"{value:.1f}%"


def _growth(value: float | None) -> str:
    """A growth with its sign, so that memory given back reads as such, or a dash for one never measured."""
    return "-" if value is None else f"{value:+.1f} MB/min"


def process_table(rows: Sequence[tuple[str, ProcessSummary | None]]) -> str:
    """A fixed-width table of each run's readings; a run that was never sampled shows dashes."""
    headers = [
        "Process",
        "samples",
        "RSS mean",
        "RSS max",
        "RSS growth",
        "CPU mean",
        "CPU max",
        "GPU busy",
        "GPU max",
    ]
    body: list[list[str]] = []
    for name, summary in rows:
        if summary is None:
            body.append([name, *["-"] * (len(headers) - 1)])
            continue

        body.append(
            [
                name,
                str(summary.samples),
                f"{summary.rss_mean_mb:.0f} MB",
                f"{summary.rss_max_mb:.0f} MB",
                _growth(summary.rss_growth_mb_per_minute),
                _percent(summary.cpu_mean),
                _percent(summary.cpu_max),
                _percent(summary.gpu_mean),
                _percent(summary.gpu_max),
            ]
        )

    widths = [max(len(row[index]) for row in [headers, *body]) for index in range(len(headers))]
    return "\n".join(_table_line(row, widths) for row in [headers, *body]) + "\n"


def _settings_note(vsync: bool, fullscreen: bool) -> str:
    """How the runs were played, as it reads on the report's first line."""
    return f"VSync {'on' if vsync else 'off'}, {'fullscreen' if fullscreen else 'windowed'}"


def _scene_words(replay: pathlib.Path | None, editor_map: str | None) -> str:
    """What was run, as it reads at the end of the report's first line."""
    return f"replay {replay.name}" if replay is not None else f"map editor, {editor_map}"


def report(
    reference: str,
    candidate: str,
    scene: str,
    *,
    vsync: bool,
    fullscreen: bool,
    reference_run: dict[str, bs.Summary],
    candidate_run: dict[str, bs.Summary],
    processes: Sequence[tuple[str, ProcessSummary | None]],
) -> str:
    """The whole report: both runs' statistics, the candidate's against the reference's, and the readings."""
    sections = [
        f"Reference: {reference} ({_settings_note(vsync, fullscreen)}), {scene}\n"
        + bs.format_table(reference_run),
        f"Candidate: {candidate}\n" + bs.format_table(candidate_run, baseline=reference_run),
        process_table(processes)
        + "RSS growth is the least-squares slope of RSS after the first minute, which loading the map\n"
        + "takes; a leak shows as one that stays high.\n"
        + "GPU busy is the whole GPU's, every app's work included, as ioreg reports it.\n",
    ]
    return "\n".join(sections)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns 0 when both runs worked, 2 on an error."""
    args = _parse_args(argv)
    replay = pathlib.Path(args.replay).resolve() if args.replay is not None else None
    scene = scene_argument(replay, args.editor)
    stamp = time.strftime(STAMP_FORMAT, time.gmtime())
    # The launcher runs the game from the engine's folder, where a relative support folder would land.
    output = pathlib.Path(args.output).resolve() if args.output is not None else OUTPUT / stamp
    support = output / SUPPORT_NAME
    vsync = not args.no_vsync
    fullscreen = not args.windowed
    renderers = (args.reference, args.candidate)
    launches = {
        renderer: game_arguments(
            support, scene, renderer, prefix=run_prefix(renderer), vsync=vsync, fullscreen=fullscreen
        )
        for renderer in renderers
    }

    # An editor run names a map, which the engine finds by itself.
    if replay is not None and not replay.is_file():
        print(f"renderer_bench: no replay at {replay}", file=sys.stderr)
        return EXIT_ERROR

    if args.dry_run:
        for arguments in launches.values():
            print(" ".join([str(rt.LAUNCHER), *arguments]))

        print(f"output: {output}")
        return EXIT_PASSED

    try:
        if not rt.dotnet_on_path():
            raise BenchError("dotnet is not on PATH, and the launcher needs it")

        # A game already running would share the GPU with this one.
        if rt.game_is_running():
            raise BenchError("a yr game is already running; close it first")

        # Once for both runs: each renderer writes its own prefixed CSV files into the same Logs folder.
        rt.prepare_support_dir(support, rt.USER_SUPPORT)
        runs: list[dict[str, bs.Summary]] = []
        processes: list[tuple[str, ProcessSummary | None]] = []
        for renderer, arguments in launches.items():
            log = output / f"{renderer}.log"
            samples = run(arguments, log, sample_seconds=args.sample_seconds, timeout=args.timeout)
            check_renderer(log, renderer)
            runs.append(bs.load_run(support / rt.LOGS_NAME, run_prefix(renderer), args.skip))
            processes.append((renderer, summarise_samples(samples)))

        text = report(
            args.reference,
            args.candidate,
            _scene_words(replay, args.editor),
            vsync=vsync,
            fullscreen=fullscreen,
            reference_run=runs[0],
            candidate_run=runs[1],
            processes=processes,
        )
        sys.stdout.write(text)
        output.mkdir(parents=True, exist_ok=True)
        (output / SUMMARY_NAME).write_text(text, encoding="utf-8")
    except (BenchError, bs.BenchmarkError, OSError) as error:
        print(f"renderer_bench: {error}", file=sys.stderr)
        return EXIT_ERROR

    return EXIT_PASSED


if __name__ == "__main__":
    sys.exit(main())
