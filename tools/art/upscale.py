"""The upscalers of the HD prototype: Real-ESRGAN's ncnn build and MetalFX through our Swift tool,
both run as programs on this Mac, and a box filter for an x4 model asked for x2.

See docs/design/hd-art.md. Every image goes through a work folder of the caller's, in the
git-ignored `generated/hd/`.
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import pathlib
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator, Sequence

from ui_art import Image, UiArtError, read_png, write_png

Runner = Callable[..., subprocess.CompletedProcess[str]]  # subprocess.run's shape

# Real-ESRGAN's models and the scales each was trained for.
MODEL_SCALES = {
    "realesrgan-x4plus-anime": (4,),
    "realesr-animevideov3": (2, 3, 4),
}

# Real-ESRGAN takes a picture apart into tiles of this many pixels, one at a time. Its own choice goes by the
# Mac's memory, so another Mac would make other files, and it leaves little of that to anything else.
# Another number makes other files too: make_hd_art.py's VERSION goes up with it.
TILE = 100

# A program that works on one file's frames for longer than this many seconds hangs, and so does one that
# lets nobody else have its turn for that long.
TIME_LIMIT = 3600

# How often one that waits for its turn asks for it, in seconds.
TURN_INTERVAL = 0.02


class UpscaleError(RuntimeError):
    """An upscaler that failed or hung, or an image it didn't write."""


def _run_tool(run: Runner, name: str, args: list[str], *, keeps: Sequence[int] = ()) -> None:
    """Run the program `name` to its end; UpscaleError if it fails or hangs. It `keeps` these open files."""
    try:
        result = run(
            args, check=False, capture_output=True, text=True, timeout=TIME_LIMIT, pass_fds=tuple(keeps)
        )
    except subprocess.TimeoutExpired as error:
        raise UpscaleError(f"{name} still ran after {TIME_LIMIT} seconds") from error
    if result.returncode:
        lines = (result.stderr or result.stdout).splitlines()
        said = lines[-1] if lines else "<nothing it said>"
        raise UpscaleError(f"{name} failed code {result.returncode}: {said}")


@contextlib.contextmanager
def _new_folder(workdir: pathlib.Path) -> Iterator[pathlib.Path]:
    """A folder in `workdir` for one run of a program, gone once that ends. Where a run of ours was cut short,
    its program may still be at work in the one before."""
    workdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=workdir) as folder:
        yield pathlib.Path(folder)


@contextlib.contextmanager
def _turn(workdir: pathlib.Path) -> Iterator[int]:
    """Wait until nobody else has the turn in `workdir`, and take it; UpscaleError if that never comes. The
    turn ends once all have closed the file that this gives, so a program that keeps it open has the turn for
    as long as it runs, even if the process that started it is killed."""
    folder = os.open(workdir, os.O_RDONLY)
    try:
        deadline = time.monotonic() + TIME_LIMIT
        while True:
            try:
                fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError as error:
                if time.monotonic() > deadline:
                    raise UpscaleError(f"another upscaler had the GPU for {TIME_LIMIT} seconds") from error
                time.sleep(TURN_INTERVAL)
        yield folder
    finally:
        os.close(folder)


def _read_upscaled(name: str, path: pathlib.Path, image: Image, scale: int) -> Image:
    """The picture that the program `name` wrote to `path`, which is to be `scale` times `image`'s size."""
    if not path.exists():
        raise UpscaleError(f"{name} did not write {path.name}")
    try:
        upscaled = read_png(path.read_bytes())
    except UiArtError as error:
        raise UpscaleError(f"{name} wrote a damaged {path.name}: {error}") from error
    expected = (image.width * scale, image.height * scale)
    if (upscaled.width, upscaled.height) != expected:
        raise UpscaleError(
            f"{name} gave {upscaled.width}x{upscaled.height}, expected {expected[0]}x{expected[1]}"
        )
    return upscaled


def box_downscale(image: Image, factor: int) -> Image:
    """`image` shrunk by `factor` in each direction, each pixel the rounded mean of its block."""
    if factor < 1:
        raise ValueError(f"factor must be at least 1, got {factor}")
    if image.width % factor or image.height % factor:
        raise ValueError(f"{image.width}x{image.height} does not divide by {factor}")
    width, height = image.width // factor, image.height // factor
    src, out = image.pixels, bytearray(width * height * 4)
    divisor, half = factor * factor, factor * factor // 2
    for y in range(height):
        for x in range(width):
            base = y * factor * image.width * 4 + x * factor * 4
            target = (y * width + x) * 4
            for c in range(4):
                total = 0
                for dy in range(factor):
                    row = base + dy * image.width * 4 + c
                    for dx in range(factor):
                        total += src[row + dx * 4]
                out[target + c] = (total + half) // divisor
    return Image(width, height, bytes(out))


def realesrgan(
    images: Sequence[Image],
    *,
    model: str,
    scale: int,
    binary: pathlib.Path,
    workdir: pathlib.Path,
    run: Runner = subprocess.run,
) -> list[Image]:
    """`images` upscaled by `scale` with a Real-ESRGAN model, in one run of the binary over a folder. Of all
    that share a `workdir`, one binary runs at a time, as each takes a good part of the GPU's memory."""
    if model not in MODEL_SCALES:
        raise ValueError(f"unknown model {model}")
    if scale not in (2, 4):
        raise ValueError(f"scale {scale} is not one of 2 or 4")
    native = scale if scale in MODEL_SCALES[model] else 4
    with _new_folder(workdir) as folder:
        in_dir, out_dir = folder / "in", folder / "out"
        in_dir.mkdir()
        out_dir.mkdir()
        for i, image in enumerate(images):
            (in_dir / f"{i:05d}.png").write_bytes(write_png(image))
        args = [
            str(binary),
            "-i",
            str(in_dir),
            "-o",
            str(out_dir),
            "-n",
            model,
            "-s",
            str(native),
            "-m",
            str(binary.parent / "models"),
            "-t",
            str(TILE),
            "-j",
            "1:1:1",
            "-f",
            "png",
        ]
        with _turn(workdir) as turn:
            _run_tool(run, model, args, keeps=[turn])
        upscaled = [
            _read_upscaled(model, out_dir / f"{i:05d}.png", image, native) for i, image in enumerate(images)
        ]
    return upscaled if native == scale else [box_downscale(image, native // scale) for image in upscaled]


def metalfx(
    image: Image, *, scale: int, tool: pathlib.Path, workdir: pathlib.Path, run: Runner = subprocess.run
) -> Image:
    """`image` upscaled by `scale` with MetalFX spatial scaling (`yr-metalfx-upscale`)."""
    with _new_folder(workdir) as folder:
        in_path, out_path = folder / "in.png", folder / "out.png"
        in_path.write_bytes(write_png(image))
        _run_tool(run, tool.name, [str(tool), str(in_path), str(out_path), str(scale)])
        return _read_upscaled(tool.name, out_path, image, scale)
