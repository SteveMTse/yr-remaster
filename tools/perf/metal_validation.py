#!/usr/bin/env python3
"""Play a replay with the Metal renderer under Metal's API validation, and fail on any message it logs.

M2b's acceptance asks that Metal's API validation (``MTL_DEBUG_LAYER=1``) report no errors during a
10-minute skirmish. The tool plays one ``.orarep`` with ``Game.Platform=Metal`` and the validation layer
on. An error stops the game where it happens, as the layer does by default (``man MetalValidation``: to
log errors and carry on "may cause undefined behavior"), while warnings are logged and the game plays
on. The run passes when the layer said it was enabled, the game quit by itself with code 0, no line of
its output reports a problem, and nine in ten of its frames reached the game's window, as its graphics
log says. A run in which Metal failed to start, and the engine played on with another renderer, never
passes: the failed start can print the layer's banner all the same. Nor does one whose window nobody saw
for much of it, behind a locked screen or on a sleeping display: the game draws its window's pass only
for a window that shows, so the layer would have checked the framebuffers' passes alone. A game whose
output passes 100 MB is stopped, since the layer can log millions of warnings a minute.

Everything is written under ``build/validation/<UTC stamp>/``: ``support/``, the game's support folder,
and ``Metal.log``, the game's output. Exit codes: 0 passed, 1 the layer reported problems, 2 otherwise
(a precondition failed, the game failed, timed out or flooded its output with something else, Metal did
not start, the layer was never enabled, too few frames reached the window).
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass

TOOLS = pathlib.Path(__file__).resolve().parents[1]
# run_test_map sits in tools/testmaps, next to this tool's folder rather than inside it.
sys.path.insert(0, str(TOOLS / "testmaps"))

import run_test_map as rt  # noqa: E402  (needs the path above)

OUTPUT = rt.REPO / "build" / "validation"
SUPPORT_NAME = "support"
LOG_NAME = "Metal.log"
# The game's graphics log, in its support folder, where the Metal context logs how many frames it showed.
GRAPHICS_LOG = pathlib.Path("Logs") / "graphics.log"
SHOWN_FRAMES = re.compile(r"Metal: (\d+) of (\d+) frames were shown in the window")
# While the window can be seen, every frame the engine draws ends in its pass. A run that showed fewer
# had the screen locked or the display asleep for part of it, which left those passes unchecked.
MIN_SHOWN_PERCENT = 90
STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
DEFAULT_TIMEOUT = 1800.0  # Seconds; a 12-minute replay quits well inside it, even validated.
EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_ERROR = 2  # argparse's own usage errors report the same code.
SHOWN_MESSAGES = 20
ENABLED_BANNER = "Metal API Validation Enabled"
# An error's assertion, printed without the system log's prefix, and the MTLDebug objects that raise both.
MESSAGE_MARKERS = ("failed assertion", "MTLDebug")
# A line of the system log: time, process[pid:thread], text. The layer logs each message through it, and the
# game's own output has none, so every such line but the banner counts: one that another framework logged
# fails the run too, for a person to read.
SYSTEM_LOG_LINE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d+ \S+\[\d+:[0-9a-fx]+\] ")
# A clean run logs well under a megabyte. The layer can log millions of warnings a minute, which would fill
# the disk long before the replay ends.
MAX_LOG_BYTES = 100 * 1024 * 1024
VALIDATION_ENV = {
    "MTL_DEBUG_LAYER": "1",
    # Set although it is the default, so that an environment asking to ignore errors cannot pass a run.
    "MTL_DEBUG_LAYER_ERROR_MODE": "assert",
    "MTL_DEBUG_LAYER_WARNING_MODE": "nslog",
}


class ValidationError(Exception):
    """A run that could not be checked (exit code 2)."""


def game_arguments(support: pathlib.Path, replay: pathlib.Path) -> list[str]:
    """The launcher arguments of the validated game, which plays `replay` with Metal."""
    return [*rt.game_args(support), "Game.Platform=Metal", "Sound.Mute=True", f"Launch.Replay={replay}"]


def validation_messages(output: str) -> list[str]:
    """The lines of the game's output that start a validation error or warning, in order."""
    return [
        line
        for line in output.splitlines()
        if any(marker in line for marker in MESSAGE_MARKERS)
        or (SYSTEM_LOG_LINE.match(line) is not None and not line.endswith(ENABLED_BANNER))
    ]


@dataclass(frozen=True)
class FrameCounts:
    """The frames that reached the game's window, of those it drew."""

    shown: int
    drawn: int

    def __str__(self) -> str:
        return f"{self.shown} of {self.drawn}"

    @property
    def window_was_seen(self) -> bool:
        """Whether the window showed enough of the frames for the run to have checked its passes."""
        return self.drawn > 0 and self.shown * 100 >= self.drawn * MIN_SHOWN_PERCENT


def shown_frames(graphics_log: str) -> FrameCounts | None:
    """The frames shown and drawn, summed over every context the game made; None if none logged them."""
    counts = [(int(match.group(1)), int(match.group(2))) for match in SHOWN_FRAMES.finditer(graphics_log)]
    if not counts:
        return None

    return FrameCounts(shown=sum(shown for shown, _ in counts), drawn=sum(drawn for _, drawn in counts))


def read_graphics_log(support: pathlib.Path) -> str:
    """The graphics log of the game run in `support`, empty if the game wrote none."""
    path = support / GRAPHICS_LOG
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def run(arguments: Sequence[str], log: pathlib.Path, timeout: float) -> tuple[int | None, str]:
    """Play the game with validation on; its exit code and its output, which also goes to `log`.

    A game whose output passes MAX_LOG_BYTES is stopped, and has no exit code.
    """
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb") as output:
        process = rt.start_game(arguments, output, env=VALIDATION_ENV)
        try:
            deadline = time.monotonic() + timeout
            while (
                process.poll() is None and time.monotonic() < deadline and log.stat().st_size <= MAX_LOG_BYTES
            ):
                time.sleep(rt.POLL_SECONDS)

            # Asked before stop(), whose signals would otherwise set the exit code.
            exit_code = process.poll()
        finally:
            rt.stop(process)

    if exit_code is None and log.stat().st_size <= MAX_LOG_BYTES:
        raise ValidationError(f"the game did not quit within {timeout:g} seconds; see {log}")

    return exit_code, log.read_text(encoding="utf-8", errors="replace")


def _unproven(exit_code: int | None, text: str, log: pathlib.Path, shown: FrameCounts | None) -> str | None:
    """Why a run without validation messages proves nothing, the first reason found; None if it proves it."""
    reasons = (
        (
            exit_code is None,
            f"the game's output passed {MAX_LOG_BYTES // 2**20} MB, so it was stopped; see {log}",
        ),
        (exit_code not in (None, 0), f"the game quit with code {exit_code}; see {log}"),
        (rt.fell_back(text), f"Metal did not start, so another renderer played the replay; see {log}"),
        (ENABLED_BANNER not in text, f"the validation layer never said it was enabled; see {log}"),
        (shown is None, f"the game never logged how many frames reached its window; see {log}"),
        (
            shown is not None and not shown.window_was_seen,
            f"only {shown} frames reached the game's window, under {MIN_SHOWN_PERCENT}%, so its pass went"
            " unvalidated for much of the run: was the screen locked or the display asleep?",
        ),
    )
    return next((reason for failed, reason in reasons if failed), None)


def verdict(exit_code: int | None, text: str, log: pathlib.Path, *, shown: FrameCounts | None) -> int:
    """Report a run whose output is `text`, `exit_code` None if it was stopped; main's exit code.

    `shown` counts the frames drawn and those that reached the window; None if the game never logged them.
    """
    # Read before the exit code: an error stops the game, and its assertion is the reason to show.
    messages = validation_messages(text)
    if messages:
        shown_messages = min(len(messages), SHOWN_MESSAGES)
        print(f"{len(messages)} validation messages in {log}; the first {shown_messages}:")
        for line in messages[:shown_messages]:
            print(line)

        if exit_code is None:
            print(f"The game was stopped when its output passed {MAX_LOG_BYTES // 2**20} MB.")

        return EXIT_FAILED

    reason = _unproven(exit_code, text, log, shown)
    if reason is not None:
        print(f"metal_validation: {reason}", file=sys.stderr)
        return EXIT_ERROR

    print(f"no validation messages in {log}; {shown} frames reached the window")
    return EXIT_PASSED


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("replay", type=pathlib.Path, help="the .orarep to play")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        metavar="SECONDS",
        help="stop the game if it has not quit after this long (default: %(default)g)",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        metavar="DIR",
        help="where to write the run (default: a new folder in build/validation)",
    )
    parser.add_argument("--dry-run", action="store_true", help="print what would run, and run nothing")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns 0 when the run passed, 1 on validation messages, 2 on an error."""
    args = _parse_args(argv)
    # The launcher runs the game from the engine's folder, where a relative path would point elsewhere.
    replay = args.replay.resolve()
    if not replay.is_file():
        print(f"metal_validation: no replay at {replay}", file=sys.stderr)
        return EXIT_ERROR

    output = args.output if args.output is not None else OUTPUT / time.strftime(STAMP_FORMAT, time.gmtime())
    support = output / SUPPORT_NAME
    log = output / LOG_NAME
    arguments = game_arguments(support, replay)
    if args.dry_run:
        for name, value in VALIDATION_ENV.items():
            print(f"{name}={value}")

        print(" ".join([str(rt.LAUNCHER), *arguments]))
        print(f"output: {output}")
        return EXIT_PASSED

    try:
        if not rt.dotnet_on_path():
            raise ValidationError("dotnet is not on PATH, and the launcher needs it")

        if rt.game_is_running():
            raise ValidationError("a yr game is already running; close it first")

        rt.prepare_support_dir(support, rt.USER_SUPPORT)
        exit_code, text = run(arguments, log, args.timeout)
        shown = shown_frames(read_graphics_log(support))
    except (ValidationError, OSError) as err:
        print(f"metal_validation: {err}", file=sys.stderr)
        return EXIT_ERROR

    return verdict(exit_code, text, log, shown=shown)


if __name__ == "__main__":
    sys.exit(main())
