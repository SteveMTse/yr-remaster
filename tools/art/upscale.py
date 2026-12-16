"""The upscalers of the HD prototype: Real-ESRGAN's ncnn build and MetalFX through our Swift tool,
both run as programs on this Mac, and a box filter for an x4 model asked for x2.

See docs/design/hd-art.md. Every image goes through a work folder of the caller's, in the
git-ignored `generated/hd/`.
"""

from __future__ import annotations

import pathlib
import subprocess
from collections.abc import Callable, Sequence

from ui_art import Image, read_png, write_png

Runner = Callable[..., subprocess.CompletedProcess[str]]  # subprocess.run's shape

# Real-ESRGAN's models and the scales each was trained for.
MODEL_SCALES = {
    "realesrgan-x4plus-anime": (4,),
    "realesrgan-x4plus": (4,),
    "realesr-animevideov3": (2, 3, 4),
}


class UpscaleError(RuntimeError):
    """An upscaler that failed, or an image it didn't write."""


def _last_line(result: subprocess.CompletedProcess[str]) -> str:
    """The last thing a tool said, for the error we raise."""
    lines = (result.stderr or result.stdout).splitlines()
    return lines[-1] if lines else "<nothing it said>"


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
    """`images` upscaled by `scale` with a Real-ESRGAN model, in one run of the binary over a folder."""
    if model not in MODEL_SCALES:
        raise UpscaleError(f"unknown model {model}")
    if scale not in (2, 4):
        raise ValueError(f"scale {scale} is not one of 2 or 4")
    native = scale if scale in MODEL_SCALES[model] else 4
    in_dir = workdir / "in"
    out_dir = workdir / "out"
    for directory in (in_dir, out_dir):
        directory.mkdir(parents=True, exist_ok=True)
        for stale in directory.glob("*.png"):
            stale.unlink()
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
        "-f",
        "png",
    ]
    result = run(args, check=False, capture_output=True, text=True)
    if result.returncode:
        raise UpscaleError(f"{model} failed code {result.returncode}: {_last_line(result)}")
    results = []
    for i in range(len(images)):
        out_file = out_dir / f"{i:05d}.png"
        if not out_file.exists():
            raise UpscaleError(f"{model} did not write {out_file.name}")
        image = read_png(out_file.read_bytes())
        if (image.width, image.height) != (images[i].width * native, images[i].height * native):
            raise UpscaleError(
                f"{model} gave {image.width}x{image.height}, expected "
                f"{images[i].width * native}x{images[i].height * native}"
            )
        results.append(box_downscale(image, native // scale) if native != scale else image)
    return results


def metalfx(
    image: Image, *, scale: int, tool: pathlib.Path, workdir: pathlib.Path, run: Runner = subprocess.run
) -> Image:
    """`image` upscaled by `scale` with MetalFX spatial scaling (`yr-metalfx-upscale`)."""
    workdir.mkdir(parents=True, exist_ok=True)
    in_path = workdir / "metalfx-in.png"
    out_path = workdir / "metalfx-out.png"
    in_path.write_bytes(write_png(image))
    result = run(
        [str(tool), str(in_path), str(out_path), str(scale)], check=False, capture_output=True, text=True
    )
    if result.returncode:
        raise UpscaleError(f"{tool.name} failed code {result.returncode}: {_last_line(result)}")
    if not out_path.exists():
        raise UpscaleError(f"{tool.name} did not write {out_path.name}")
    upscaled = read_png(out_path.read_bytes())
    expected = (image.width * scale, image.height * scale)
    if (upscaled.width, upscaled.height) != expected:
        raise UpscaleError(
            f"{tool.name} gave {upscaled.width}x{upscaled.height}, expected {expected[0]}x{expected[1]}"
        )
    return upscaled
