#!/usr/bin/env python3
"""Compare how two of the game's renderers draw the same frames of the yr mod.

The test map ``render-parity`` (``mods/yr/maps/test/render-parity/``) stages a fixed scene and quits by
itself shortly after its last capture tick, so playing it as a game records a replay that holds every
tick. Playing that replay back makes the map save a screenshot of each capture tick to
``<support folder>/Captures/<renderer>/tick-<tick>.png``, where ``<renderer>`` is the engine's platform
name (``Default`` for OpenGL, ``Metal`` for Metal), and quits by itself after the last one.

With ``--editor`` the tool opens the map in the map editor instead (``Launch.Editor``), once per renderer,
and the map saves the editor's screenshots to ``<support folder>/Captures/<renderer>/Editor/``; no
replay is recorded, and the results go to ``build/render-parity/editor/`` in the same layout.

With ``Debug.ReproducibleCosmetics=True`` every playback of a replay draws exactly the same frames, so
the two renderers' screenshots can be compared pixel by pixel: a pixel differs when its largest red,
green or blue difference exceeds ``--tolerance``, and the run passes while no more than
``--max-differing`` percent of the pixels differ.

Everything is written under ``build/render-parity/``::

    build/render-parity/
      support/                        the game's own support folder
      record.log                      the launcher output of the game that records the replay
      <renderer>.log                  the launcher output of each playback
      captures/<renderer>/tick-N.png  each renderer's screenshots, copied out of the support folder
      diff/tick-N.png                 the diff image of each tick

The games run in a support folder of their own, as ``run_test_map`` does, so the player's settings, logs
and replays are never touched. The tool needs ``dotnet`` on ``PATH`` and the content installed.

Exit codes: 0 when the candidate draws every tick within the tolerance, 1 when it doesn't, and 2 when
the comparison could not run: a precondition failed, a game failed or timed out, a screenshot is
missing or cannot be read, or a file could not be written. argparse's own usage errors report the
same code.
"""

from __future__ import annotations

import argparse
import functools
import pathlib
import re
import shutil
import struct
import sys
import time
import zlib
from collections.abc import Iterator
from dataclasses import dataclass

import run_test_map as rt

PARITY_MAP = "render-parity"
OUTPUT = rt.REPO / "build" / "render-parity"
SUPPORT = OUTPUT / "support"
CAPTURES_NAME = "Captures"  # The folder in the support folder that the map saves to.
EDITOR_CAPTURES_NAME = "Editor"  # The folder in a renderer's capture folder that the map editor saves to.
EDITOR_RESULTS_NAME = "editor"  # The folder of the output that --editor writes to.
REPLAYS_NAME = "Replays"  # The folder in the support folder that games record replays to.
WINDOW_SIZE = "1600,1000"
DEFAULT_REFERENCE = "Default"
DEFAULT_CANDIDATE = "Metal"
DEFAULT_TOLERANCE = 2
DEFAULT_MAX_DIFFERING = 0.01  # Percent of the pixels.
DEFAULT_TIMEOUT = 300.0  # Seconds, for each game.
EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_ERROR = 2  # argparse's own usage errors report the same code.

# The file names CaptureFrames saves to a renderer's capture folder; group 1 is the tick.
CAPTURE_PATTERN = re.compile(r"tick-([0-9]+)\.png")
RENDERER_PATTERN = re.compile(r"[A-Za-z0-9]+")

DIFF_COLOR = (255, 0, 255)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
IHDR_FORMAT = ">IIBBBBB"
CHUNK_HEADER = struct.Struct(">I4s")  # A chunk's data length and type.
CHUNK_CRC = struct.Struct(">I")
BYTES_PER_PIXEL = 4
ALPHA = 3  # The alpha byte's offset in a pixel.
BIT_DEPTH = 8
COLOR_TYPE_RGBA = 6
DIM_TABLE = bytes(value // 4 for value in range(256))
DIFF_PIXEL = bytes((*DIFF_COLOR, 255))

MAX_TOLERANCE = 255
MAX_PERCENT = 100


class ParityError(Exception):
    """Something kept the comparison from running."""


@dataclass(frozen=True)
class Image:
    """An 8-bit RGBA image: `pixels` holds 4 bytes per pixel, row by row from the top."""

    width: int
    height: int
    pixels: bytes


@dataclass(frozen=True)
class Comparison:
    """How a candidate's screenshot of one tick differs from the reference's."""

    differing: int  # Pixels whose largest channel difference exceeds the tolerance.
    total: int  # Pixels compared.
    largest: int  # The largest channel difference of any pixel, 0 to 255.

    @property
    def differing_percent(self) -> float:
        """The share of the pixels that differ, in percent."""
        return 100 * self.differing / self.total


def _chunks(data: bytes) -> Iterator[tuple[bytes, bytes]]:
    """A PNG's chunks in order, its signature and every chunk's bounds and CRC checked.

    It stops at IEND, so whatever trails it is never read, and raises when IEND never comes.
    """
    if not data.startswith(PNG_SIGNATURE):
        raise ParityError("the file does not start with a PNG signature")

    offset = len(PNG_SIGNATURE)
    while offset < len(data):
        if offset + CHUNK_HEADER.size > len(data):
            raise ParityError("a chunk header runs past the end of the PNG data")

        length, kind = CHUNK_HEADER.unpack_from(data, offset)
        name = kind.decode(errors="replace")
        start = offset + CHUNK_HEADER.size
        stop = start + length
        if stop + CHUNK_CRC.size > len(data):
            raise ParityError(f"the {name} chunk runs past the end of the PNG data")

        payload = data[start:stop]
        if CHUNK_CRC.unpack_from(data, stop)[0] != zlib.crc32(kind + payload):
            raise ParityError(f"the {name} chunk has a bad CRC")

        offset = stop + CHUNK_CRC.size
        yield kind, payload
        if kind == b"IEND":
            return

    raise ParityError("the PNG has no IEND chunk")


def _read_header(data: bytes) -> tuple[int, int]:
    """The width and height of an IHDR chunk's data."""
    size = struct.calcsize(IHDR_FORMAT)
    if len(data) != size:
        raise ParityError(f"the IHDR chunk holds {len(data)} bytes, but a header needs {size}")

    (width, height, bit_depth, color_type, compression_method, filter_method, interlace) = struct.unpack(
        IHDR_FORMAT, data
    )
    if width == 0 or height == 0:
        raise ParityError(f"the PNG is {width}x{height} pixels, so it holds no image")

    if bit_depth != BIT_DEPTH:
        raise ParityError(f"bit depth {bit_depth}, but only {BIT_DEPTH}-bit images are read")

    if color_type != COLOR_TYPE_RGBA:
        raise ParityError(f"colour type {color_type}, but only RGBA is read")

    # The engine writes zlib compression, standard filters and no interlacing.
    if compression_method != 0 or filter_method != 0 or interlace != 0:
        raise ParityError(
            f"compression method {compression_method}, filter method {filter_method} "
            f"and interlace method {interlace} are not the ones a screenshot uses"
        )

    return width, height


def _unfilter(raw: bytes, width: int, height: int) -> bytes:
    """The pixels of `raw` with every row's filter byte dropped; only unfiltered rows are read."""
    stride = 1 + BYTES_PER_PIXEL * width
    if len(raw) != height * stride:
        raise ParityError(f"the image data holds {len(raw)} bytes, but the PNG needs {height * stride}")

    pixels = bytearray()
    for row in range(height):
        start = row * stride
        filter_type = raw[start]
        if filter_type != 0:
            raise ParityError(f"row {row} uses filter type {filter_type}, but only unfiltered rows are read")

        pixels.extend(raw[start + 1 : start + stride])

    return bytes(pixels)


def read_png(data: bytes) -> Image:
    """Decode a PNG exactly as the engine saves screenshots, and nothing else."""
    # _chunks yields a chunk or raises, so next() never runs out.
    chunks = _chunks(data)
    kind, payload = next(chunks)
    if kind != b"IHDR":
        raise ParityError(f"the PNG starts with a {kind.decode(errors='replace')} chunk, not IHDR")

    width, height = _read_header(payload)
    image_data = bytearray()
    for kind, payload in chunks:
        if kind == b"IHDR":
            raise ParityError("the PNG has a second IHDR chunk")

        if kind == b"IDAT":
            image_data.extend(payload)

    try:
        raw = zlib.decompress(bytes(image_data))
    except zlib.error as error:
        raise ParityError(f"the image data does not decompress: {error}") from error

    return Image(width=width, height=height, pixels=_unfilter(raw, width, height))


def _chunk(kind: bytes, payload: bytes) -> bytes:
    """One PNG chunk: its length, type, data and CRC."""
    body = kind + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body))


def write_png(image: Image) -> bytes:
    """Encode `image` as an 8-bit RGBA PNG the reader above can decode again."""
    row_bytes = BYTES_PER_PIXEL * image.width
    rows = bytearray()
    for row in range(image.height):
        start = row * row_bytes
        # Filter byte 0 is "none", so every row of a diff image reads back unfiltered.
        rows.append(0)
        rows.extend(image.pixels[start : start + row_bytes])

    header = struct.pack(IHDR_FORMAT, image.width, image.height, BIT_DEPTH, COLOR_TYPE_RGBA, 0, 0, 0)
    return b"".join(
        [
            PNG_SIGNATURE,
            _chunk(b"IHDR", header),
            _chunk(b"IDAT", zlib.compress(bytes(rows))),
            _chunk(b"IEND", b""),
        ]
    )


def compare(reference: Image, candidate: Image, tolerance: int) -> tuple[Comparison, Image]:
    """How `candidate` differs from `reference`, and the diff image of that difference."""
    width = reference.width
    height = reference.height
    if (width, height) != (candidate.width, candidate.height):
        raise ParityError(
            f"the screenshots differ in size: {width}x{height} and {candidate.width}x{candidate.height}"
        )

    row_bytes = BYTES_PER_PIXEL * width
    # The whole reference dimmed at once is the diff image; only differing pixels are painted over.
    diff = bytearray(reference.pixels.translate(DIM_TABLE))
    diff[ALPHA::BYTES_PER_PIXEL] = bytes([255]) * (width * height)
    differing = 0
    largest = 0
    reference_rows = memoryview(reference.pixels)
    candidate_rows = memoryview(candidate.pixels)

    for start in range(0, len(diff), row_bytes):
        stop = start + row_bytes
        if reference_rows[start:stop] == candidate_rows[start:stop]:
            # Screenshots are large and usually identical, so an equal row costs no comparison at all.
            continue

        for offset in range(start, stop, BYTES_PER_PIXEL):
            difference = max(
                abs(reference.pixels[offset] - candidate.pixels[offset]),
                abs(reference.pixels[offset + 1] - candidate.pixels[offset + 1]),
                abs(reference.pixels[offset + 2] - candidate.pixels[offset + 2]),
            )
            largest = max(largest, difference)
            if difference > tolerance:
                differing += 1
                diff[offset : offset + BYTES_PER_PIXEL] = DIFF_PIXEL

    return (
        Comparison(differing=differing, total=width * height, largest=largest),
        Image(width=width, height=height, pixels=bytes(diff)),
    )


def captures(folder: pathlib.Path) -> dict[int, pathlib.Path]:
    """The screenshots directly in `folder`, by the tick they hold."""
    if not folder.is_dir():
        return {}

    found: dict[int, pathlib.Path] = {}
    for path in folder.iterdir():
        match = CAPTURE_PATTERN.fullmatch(path.name)
        if match is None or not path.is_file():
            continue

        found[int(match.group(1))] = path

    return found


def newest_replay(support: pathlib.Path) -> pathlib.Path:
    """The replay the recording game wrote, wherever under `support` it nested it."""
    replays = support / REPLAYS_NAME
    written = [path for path in replays.rglob("*.orarep") if path.is_file()]
    if not written:
        raise ParityError(f"the recording game left no replay under {replays}")

    return max(written, key=lambda path: path.stat().st_mtime)


def game_args(support: pathlib.Path, renderer: str) -> list[str]:
    """The launcher arguments of one game that draws the parity map with `renderer`."""
    return [
        *rt.game_args(support),
        f"Game.Platform={renderer}",
        # A fixed window size, so that every run's screenshots have the same size.
        f"Graphics.WindowedSize={WINDOW_SIZE}",
        "Debug.PerfText=False",
        "Debug.ReproducibleCosmetics=True",
        "Sound.Mute=True",
    ]


def run_game(arguments: list[str], log: pathlib.Path, timeout: float) -> None:
    """Start the game with `arguments` and wait for it to quit by itself."""
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb") as output:
        process = rt.start_game(arguments, output)
        try:
            deadline = time.monotonic() + timeout
            while process.poll() is None and time.monotonic() < deadline:
                time.sleep(rt.POLL_SECONDS)

            # Asked before stop(), whose signals would otherwise set the exit code.
            exit_code = process.poll()
        finally:
            rt.stop(process)

    if exit_code is None:
        raise ParityError(f"the game did not quit within {timeout:g} seconds; see {log}")

    if exit_code != 0:
        raise ParityError(f"the game quit with code {exit_code}; see {log}")


def record(support: pathlib.Path, renderer: str, log: pathlib.Path, timeout: float) -> pathlib.Path:
    """Play the map as a game once and return the replay it recorded."""
    run_game([*game_args(support, renderer), f"Launch.Map={PARITY_MAP}"], log, timeout)
    return newest_replay(support)


def _collect(
    arguments: list[str],
    saved: pathlib.Path,
    support: pathlib.Path,
    renderer: str,
    *,
    what: str,
    keep: pathlib.Path,
    log: pathlib.Path,
    timeout: float,
) -> dict[int, pathlib.Path]:
    """Run the game with `arguments` and return the screenshots it saved in `saved`, copied into `keep`."""
    saved_dir = support / CAPTURES_NAME
    if saved_dir.exists():
        # Removed first, so that only this run's screenshots are found.
        shutil.rmtree(saved_dir)

    run_game(arguments, log, timeout)

    found = captures(saved)
    if not found:
        folders = sorted(p.name for p in saved_dir.iterdir() if p.is_dir()) if saved_dir.is_dir() else []
        if folders and renderer not in folders:
            # The engine names the folder after the renderer it actually used, so a fallback is visible.
            raise ParityError(
                f"the game did not save its screenshots under {renderer}, but under "
                f"{', '.join(folders)}; see {support / rt.LOGS_NAME / 'graphics.log'}"
            )

        raise ParityError(f"no screenshot was saved by {what}; see {log}")

    if keep.exists():
        shutil.rmtree(keep)

    keep.mkdir(parents=True)
    copies: dict[int, pathlib.Path] = {}
    for tick, source in sorted(found.items()):
        target = keep / source.name
        shutil.copyfile(source, target)
        copies[tick] = target

    return copies


def play(
    replay: pathlib.Path,
    support: pathlib.Path,
    renderer: str,
    *,
    keep: pathlib.Path,
    log: pathlib.Path,
    timeout: float,
) -> dict[int, pathlib.Path]:
    """Play `replay` back with `renderer` and return its screenshots copied into `keep`, by tick."""
    return _collect(
        [*game_args(support, renderer), f"Launch.Replay={replay}"],
        support / CAPTURES_NAME / renderer,
        support,
        renderer,
        what=f"the playback of {replay}",
        keep=keep,
        log=log,
        timeout=timeout,
    )


def edit(
    support: pathlib.Path,
    renderer: str,
    *,
    keep: pathlib.Path,
    log: pathlib.Path,
    timeout: float,
) -> dict[int, pathlib.Path]:
    """Open the parity map in the map editor with `renderer` and return its screenshots copied into `keep`."""
    return _collect(
        [*game_args(support, renderer), f"Launch.Editor={PARITY_MAP}"],
        support / CAPTURES_NAME / renderer / EDITOR_CAPTURES_NAME,
        support,
        renderer,
        what="the map editor",
        keep=keep,
        log=log,
        timeout=timeout,
    )


def _read_screenshot(path: pathlib.Path) -> Image:
    """The image of one screenshot file, naming it in the error when it cannot be read."""
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ParityError(f"cannot read {path}: {error}") from error

    try:
        return read_png(data)
    except ParityError as error:
        raise ParityError(f"{path} is not a readable screenshot: {error}") from error


def compare_all(
    reference: dict[int, pathlib.Path],
    candidate: dict[int, pathlib.Path],
    tolerance: int,
    diff_dir: pathlib.Path,
) -> dict[int, Comparison]:
    """Compare every tick of both renderers and write the diff images into `diff_dir`."""
    if set(reference) != set(candidate):
        raise ParityError(
            f"the two renderers saved different ticks: {sorted(reference)} and {sorted(candidate)}"
        )

    if diff_dir.exists():
        shutil.rmtree(diff_dir)

    diff_dir.mkdir(parents=True)
    comparisons: dict[int, Comparison] = {}
    for tick in sorted(reference):
        reference_image = _read_screenshot(reference[tick])
        comparison, image = compare(reference_image, _read_screenshot(candidate[tick]), tolerance)
        (diff_dir / f"tick-{tick}.png").write_bytes(write_png(image))
        comparisons[tick] = comparison

    return comparisons


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """The command-line options; an option that breaks its rule exits through `parser.error`."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split(rt.PARAGRAPH_BREAK)[0])
    parser.add_argument(
        "--reference",
        default=DEFAULT_REFERENCE,
        metavar="NAME",
        help="renderer whose frames are the reference: the engine's platform name (default: %(default)s)",
    )
    parser.add_argument(
        "--candidate",
        default=DEFAULT_CANDIDATE,
        metavar="NAME",
        help="renderer compared against the reference (default: %(default)s)",
    )
    parser.add_argument(
        "--tolerance",
        type=int,
        default=DEFAULT_TOLERANCE,
        metavar="N",
        help="largest channel difference that still counts as the same (default: %(default)s)",
    )
    parser.add_argument(
        "--max-differing",
        type=float,
        default=DEFAULT_MAX_DIFFERING,
        metavar="PERCENT",
        help="percent of differing pixels a tick may have before it fails (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        metavar="SECONDS",
        help="seconds to wait for each game to quit by itself (default: %(default)s)",
    )
    parser.add_argument(
        "--editor", action="store_true", help="compare the map editor's screenshots rather than a replay's"
    )
    parser.add_argument("--dry-run", action="store_true", help="print the commands that would run and exit")

    args = parser.parse_args(argv)

    if RENDERER_PATTERN.fullmatch(args.reference) is None:
        parser.error(f"--reference must be a platform name, got {args.reference}")

    if RENDERER_PATTERN.fullmatch(args.candidate) is None:
        parser.error(f"--candidate must be a platform name, got {args.candidate}")

    if args.candidate == args.reference:
        parser.error(f"--candidate must differ from --reference, both are {args.candidate}")

    if not 0 <= args.tolerance <= MAX_TOLERANCE:
        parser.error(f"--tolerance must be between 0 and {MAX_TOLERANCE}, got {args.tolerance}")

    if not 0 <= args.max_differing <= MAX_PERCENT:
        parser.error(f"--max-differing must be between 0 and {MAX_PERCENT}, got {args.max_differing}")

    if args.timeout <= 0:
        parser.error(f"--timeout must be greater than 0, got {args.timeout}")

    return args


def _precondition_error() -> str | None:
    """Why the comparison cannot run yet, or None when it can."""
    if not rt.LAUNCHER.exists():
        return f"no launcher at {rt.LAUNCHER}"

    if not rt.dotnet_on_path():
        return "dotnet is not on PATH, and the launcher needs it"

    content = rt.USER_SUPPORT / rt.CONTENT_NAME
    if not content.is_dir():
        return f"no game content at {content}"

    if rt.game_is_running():
        return "a yr game is already running; close it first"

    return None


def _report(comparisons: dict[int, Comparison], args: argparse.Namespace, diff_dir: pathlib.Path) -> int:
    """Print one line per tick and the verdict of the run."""
    for tick, comparison in comparisons.items():
        print(
            f"tick {tick}: {comparison.differing_percent:.4f}% of pixels differ by more than "
            f"{args.tolerance}, largest difference {comparison.largest}"
        )

    print(f"diff images: {diff_dir}")

    failed = [
        tick for tick, comparison in comparisons.items() if comparison.differing_percent > args.max_differing
    ]
    if not failed:
        print(f"PASS: {args.candidate} draws every tick like {args.reference}")
        return EXIT_PASSED

    ticks = ", ".join(str(tick) for tick in failed)
    print(f"FAIL: {args.candidate} differs from {args.reference} at tick(s) {ticks}")
    return EXIT_FAILED


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns 0 when the candidate matches, 1 otherwise, 2 on an error."""
    args = _parse_args(argv)
    output = OUTPUT / EDITOR_RESULTS_NAME if args.editor else OUTPUT
    renderers = (args.reference, args.candidate)

    if args.dry_run:
        if args.editor:
            launches = [(renderer, f"Launch.Editor={PARITY_MAP}") for renderer in renderers]
        else:
            launches = [(args.reference, f"Launch.Map={PARITY_MAP}")]
            launches += [(renderer, "Launch.Replay=<replay>") for renderer in renderers]

        for renderer, launch in launches:
            print(" ".join([str(rt.LAUNCHER), *game_args(SUPPORT, renderer), launch]))

        print(f"output: {output}")
        return EXIT_PASSED

    problem = _precondition_error()
    if problem is not None:
        print(f"render_parity: {problem}", file=sys.stderr)
        return EXIT_ERROR

    try:
        rt.prepare_support_dir(SUPPORT, rt.USER_SUPPORT)
        if args.editor:
            capture = functools.partial(edit, SUPPORT)
        else:
            replay = record(SUPPORT, args.reference, output / "record.log", args.timeout)
            capture = functools.partial(play, replay, SUPPORT)

        ref, cand = (
            capture(
                renderer,
                keep=output / "captures" / renderer,
                log=output / f"{renderer}.log",
                timeout=args.timeout,
            )
            for renderer in renderers
        )
        comparisons = compare_all(ref, cand, args.tolerance, output / "diff")
    except (ParityError, OSError) as error:
        print(f"render_parity: {error}", file=sys.stderr)
        return EXIT_ERROR

    return _report(comparisons, args, output / "diff")


if __name__ == "__main__":
    sys.exit(main())
