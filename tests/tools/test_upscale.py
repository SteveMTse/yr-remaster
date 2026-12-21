"""Tests of the upscaler adapters, with fake programs in place of Real-ESRGAN and MetalFX."""

from __future__ import annotations

import fcntl
import os
import pathlib
import shlex
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import upscale
from ui_art import Image, read_png, write_png
from upscale import Runner, UpscaleError, box_downscale, metalfx, realesrgan

TOOLS = pathlib.Path(__file__).resolve().parents[2] / "tools"
BINARY = pathlib.Path("/opt/esrgan/realesrgan-ncnn-vulkan")
TOOL = pathlib.Path("/opt/mfx/yr-metalfx-upscale")


@pytest.fixture(autouse=True)
def short_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """A turn that isn't given back fails its test, and doesn't hold the suite up for an hour."""
    monkeypatch.setattr(upscale, "TIME_LIMIT", 5)


def solid(width: int, height: int, rgba: tuple[int, int, int, int]) -> Image:
    """An image of one colour."""
    return Image(width, height, bytes(rgba) * (width * height))


class FakeEsrgan:
    """Stands in for the ncnn binary: records its arguments and writes each input, upscaled by
    `-s` with nearest-neighbour, to the output folder; `factor` overrides the size it writes."""

    def __init__(self, returncode: int = 0, stderr: str = "", factor: int | None = None) -> None:
        self.calls: list[list[str]] = []
        self.returncode = returncode
        self.stderr = stderr
        self.factor = factor

    def __call__(self, args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        self.calls.append(args)
        if self.returncode == 0:
            src = pathlib.Path(args[args.index("-i") + 1])
            dst = pathlib.Path(args[args.index("-o") + 1])
            k = self.factor or int(args[args.index("-s") + 1])
            for path in sorted(src.glob("*.png")):
                image = read_png(path.read_bytes())
                stride = image.width * 4
                rows = [image.pixels[y * stride : (y + 1) * stride] for y in range(image.height)]
                wide = [b"".join(row[x * 4 : x * 4 + 4] * k for x in range(image.width)) for row in rows]
                big = b"".join(row * k for row in wide)
                (dst / path.name).write_bytes(write_png(Image(image.width * k, image.height * k, big)))
        return subprocess.CompletedProcess(args, self.returncode, "", self.stderr)


def run_esrgan(
    fake: FakeEsrgan, images: list[Image], workdir: pathlib.Path, *, model: str, scale: int
) -> list[Image]:
    return realesrgan(images, model=model, scale=scale, binary=BINARY, workdir=workdir, run=fake)


def flag(args: list[str], name: str) -> str:
    return args[args.index(name) + 1]


def test_box_downscale_rounds_the_mean() -> None:
    """Each pixel is its block's mean, rounded half up."""
    image = Image(2, 2, bytes([0, 0, 0, 0]) + bytes([1, 1, 1, 1]) * 3)
    assert box_downscale(image, 2) == Image(1, 1, bytes([1, 1, 1, 1]))


def test_box_downscale_keeps_channels_apart() -> None:
    """Each channel averages only itself across the block."""
    pixels = bytes([0, 100, 0, 255, 100, 0, 0, 255, 0, 0, 100, 255, 0, 0, 0, 255])
    assert box_downscale(Image(2, 2, pixels), 2) == Image(1, 1, bytes([25, 25, 25, 255]))


def test_box_downscale_one_is_identity() -> None:
    """A factor of 1 changes nothing."""
    image = Image(3, 2, bytes(range(24)))
    assert box_downscale(image, 1) == image


@pytest.mark.parametrize(("factor", "width"), [(0, 2), (2, 3)])
def test_box_downscale_refuses(factor: int, width: int) -> None:
    """A factor below 1, or one that doesn't divide a side, is refused."""
    with pytest.raises(ValueError):
        box_downscale(solid(width, 2, (0, 0, 0, 255)), factor)


def test_realesrgan_native_scale(tmp_path: pathlib.Path) -> None:
    """A model run at its own scale returns each image upscaled, in order, in one run."""
    fake = FakeEsrgan()
    red, blue = solid(3, 2, (255, 0, 0, 255)), solid(3, 2, (0, 0, 255, 255))
    out = run_esrgan(fake, [red, blue], tmp_path, model="realesr-animevideov3", scale=2)
    assert out == [solid(6, 4, (255, 0, 0, 255)), solid(6, 4, (0, 0, 255, 255))]
    assert len(fake.calls) == 1
    assert flag(fake.calls[0], "-s") == "2"
    assert flag(fake.calls[0], "-n") == "realesr-animevideov3"


def test_one_realesrgan_runs_at_a_time(tmp_path: pathlib.Path) -> None:
    """Each takes a good part of the GPU's memory, however many workers the batch has."""
    fake = FakeEsrgan()
    at_work = []
    most = 0

    def slow(args: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        nonlocal most
        at_work.append(args)
        most = max(most, len(at_work))
        time.sleep(0.05)
        at_work.pop()
        return fake(args, **options)

    def larger(shade: int) -> list[Image]:
        image = solid(1, 1, (shade, 0, 0, 255))
        return realesrgan(
            [image], model="realesr-animevideov3", scale=2, binary=BINARY, workdir=tmp_path, run=slow
        )

    with ThreadPoolExecutor(4) as pool:
        assert [out[0] for out in pool.map(larger, range(4))] == [
            solid(2, 2, (shade, 0, 0, 255)) for shade in range(4)
        ]
    assert most == 1


def test_a_killed_workers_program_keeps_its_turn(tmp_path: pathlib.Path) -> None:
    """The program of a worker that is killed works on, and the next one waits for its end."""
    work, marks = tmp_path / "work", tmp_path / "marks"
    marks.mkdir()
    program = tmp_path / "program"
    program.write_text(f"#!/bin/sh\ncd {shlex.quote(str(marks))}\ntouch started\nsleep 1\ntouch ended\n")
    program.chmod(0o755)
    worker = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import pathlib, sys; sys.path[:0] = sys.argv[3:]\n"
            "from ui_art import Image\nfrom upscale import realesrgan\n"
            "realesrgan([Image(1, 1, bytes(4))], model='realesr-animevideov3', scale=2,"
            " binary=pathlib.Path(sys.argv[1]), workdir=pathlib.Path(sys.argv[2]))",
            str(program),
            str(work),
            str(TOOLS / "art"),
            str(TOOLS / "import"),
        ]
    )
    try:
        deadline = time.monotonic() + 20
        while not (marks / "started").exists():
            assert worker.poll() is None and time.monotonic() < deadline, "the program never started"
            time.sleep(0.01)
    finally:
        worker.send_signal(signal.SIGKILL)
        worker.wait()
    assert not (marks / "ended").exists()

    fake = FakeEsrgan()

    def next_one(args: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        assert (marks / "ended").exists(), "two at once"
        return fake(args, **options)

    realesrgan(
        [solid(1, 1, (1, 2, 3, 255))],
        model="realesr-animevideov3",
        scale=2,
        binary=BINARY,
        workdir=work,
        run=next_one,
    )
    assert len(fake.calls) == 1


def test_a_failure_ends_the_turn(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The file after one that failed doesn't wait for it."""
    monkeypatch.setattr(upscale, "TIME_LIMIT", 0.2)
    images = [solid(1, 1, (1, 2, 3, 255))]
    with pytest.raises(UpscaleError, match="failed code 1"):
        run_esrgan(FakeEsrgan(returncode=1), images, tmp_path, model="realesr-animevideov3", scale=2)
    assert run_esrgan(FakeEsrgan(), images, tmp_path, model="realesr-animevideov3", scale=2)


def test_a_turn_that_never_comes(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A program that hangs with the turn fails the files that wait for it, and says why."""
    monkeypatch.setattr(upscale, "TIME_LIMIT", 0.1)
    fake = FakeEsrgan()
    folder = os.open(tmp_path, os.O_RDONLY)
    try:
        fcntl.flock(folder, fcntl.LOCK_EX)
        with pytest.raises(UpscaleError, match=r"another upscaler had the GPU for 0\.1 seconds"):
            run_esrgan(fake, [solid(1, 1, (1, 2, 3, 255))], tmp_path, model="realesr-animevideov3", scale=2)
    finally:
        os.close(folder)
    assert not fake.calls


def test_realesrgan_arguments(tmp_path: pathlib.Path) -> None:
    """The binary gets its folders, model, scale, models folder and format."""
    fake = FakeEsrgan()
    run_esrgan(fake, [solid(1, 1, (1, 2, 3, 255))], tmp_path, model="realesr-animevideov3", scale=4)
    [call] = fake.calls
    folder = pathlib.Path(flag(call, "-i")).parent
    assert fake.calls == [
        [
            str(BINARY),
            "-i",
            str(folder / "in"),
            "-o",
            str(folder / "out"),
            "-n",
            "realesr-animevideov3",
            "-s",
            "4",
            "-m",
            str(BINARY.parent / "models"),
            "-t",
            "100",
            "-j",
            "1:1:1",
            "-f",
            "png",
        ]
    ]


def test_realesrgan_x4_model_asked_for_x2(tmp_path: pathlib.Path) -> None:
    """An x4-only model runs at x4 and is box-filtered down to x2."""
    fake = FakeEsrgan()
    out = run_esrgan(fake, [solid(3, 2, (7, 8, 9, 255))], tmp_path, model="realesrgan-x4plus-anime", scale=2)
    assert flag(fake.calls[0], "-s") == "4"
    assert out == [solid(6, 4, (7, 8, 9, 255))]


def test_realesrgan_failure(tmp_path: pathlib.Path) -> None:
    """A failed run is reported with the last thing the binary said."""
    fake = FakeEsrgan(returncode=1, stderr="first\nvkCreateInstance failed\n")
    with pytest.raises(UpscaleError, match="vkCreateInstance failed"):
        run_esrgan(fake, [solid(1, 1, (0, 0, 0, 255))], tmp_path, model="realesr-animevideov3", scale=2)


def test_realesrgan_wrong_size(tmp_path: pathlib.Path) -> None:
    """An output of the wrong size is refused."""
    with pytest.raises(UpscaleError, match="realesr-animevideov3 gave 3x3, expected 2x2"):
        run_esrgan(
            FakeEsrgan(factor=3),
            [solid(1, 1, (0, 0, 0, 255))],
            tmp_path,
            model="realesr-animevideov3",
            scale=2,
        )


def test_a_damaged_picture_is_the_upscalers_failure(tmp_path: pathlib.Path) -> None:
    """Though its program says that all went well. What it was given is no worse for it."""
    fake = FakeEsrgan()

    def cut_short(args: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        result = fake(args, **options)
        written = pathlib.Path(flag(args, "-o")) / "00000.png"
        written.write_bytes(written.read_bytes()[:-20])
        return result

    with pytest.raises(UpscaleError, match=r"realesr-animevideov3 wrote a damaged 00000\.png: the PNG"):
        realesrgan(
            [solid(1, 1, (0, 0, 0, 255))],
            model="realesr-animevideov3",
            scale=2,
            binary=BINARY,
            workdir=tmp_path,
            run=cut_short,
        )


def test_realesrgan_unknown_model(tmp_path: pathlib.Path) -> None:
    """An unknown model is refused before anything runs. That isn't the upscaler's failure."""
    fake = FakeEsrgan()
    with pytest.raises(ValueError, match="unknown model nearest"):
        run_esrgan(fake, [solid(1, 1, (0, 0, 0, 255))], tmp_path, model="nearest", scale=2)
    assert fake.calls == []


def test_realesrgan_refuses_scale_3(tmp_path: pathlib.Path) -> None:
    """Only x2 and x4 are asked for."""
    with pytest.raises(ValueError):
        run_esrgan(
            FakeEsrgan(), [solid(1, 1, (0, 0, 0, 255))], tmp_path, model="realesr-animevideov3", scale=3
        )


def test_metalfx(tmp_path: pathlib.Path) -> None:
    """The tool gets the input, output and scale, and its output is returned."""
    calls: list[list[str]] = []

    def fake(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        assert read_png(pathlib.Path(args[1]).read_bytes()) == solid(2, 1, (1, 2, 3, 255))
        pathlib.Path(args[2]).write_bytes(write_png(solid(4, 2, (9, 8, 7, 255))))
        return subprocess.CompletedProcess(args, 0, "", "")

    out = metalfx(solid(2, 1, (1, 2, 3, 255)), scale=2, tool=TOOL, workdir=tmp_path, run=fake)
    assert out == solid(4, 2, (9, 8, 7, 255))
    assert calls[0][0] == str(TOOL)
    assert calls[0][3] == "2"


def test_metalfx_failure(tmp_path: pathlib.Path) -> None:
    """A failed run is reported with what the tool said."""

    def fake(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 3, "", "no device")

    with pytest.raises(UpscaleError, match="no device"):
        metalfx(solid(1, 1, (0, 0, 0, 255)), scale=2, tool=TOOL, workdir=tmp_path, run=fake)


def test_metalfx_wrong_size(tmp_path: pathlib.Path) -> None:
    """An output of the wrong size is refused."""

    def fake(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        pathlib.Path(args[2]).write_bytes(write_png(solid(3, 2, (0, 0, 0, 255))))
        return subprocess.CompletedProcess(args, 0, "", "")

    with pytest.raises(UpscaleError, match="yr-metalfx-upscale gave 3x2, expected 4x2"):
        metalfx(solid(2, 1, (0, 0, 0, 255)), scale=2, tool=TOOL, workdir=tmp_path, run=fake)


# Both ------------------------------------------------------------------------


def upscale_one(program: str, workdir: pathlib.Path, run: Runner) -> Image:
    """An image of one pixel, made twice as large by the program that `run` stands in for."""
    image = solid(1, 1, (0, 0, 0, 255))
    if program == TOOL.name:
        return metalfx(image, scale=2, tool=TOOL, workdir=workdir, run=run)
    return realesrgan([image], model=program, scale=2, binary=BINARY, workdir=workdir, run=run)[0]


@pytest.mark.parametrize(
    ("program", "picture"), [("realesr-animevideov3", "00000.png"), (TOOL.name, "out.png")]
)
def test_a_program_that_writes_nothing_has_failed(tmp_path: pathlib.Path, program: str, picture: str) -> None:
    """Even if it says that all is well."""

    def silent(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 0, "", "")

    with pytest.raises(UpscaleError, match=f"^{program} did not write {picture}$"):
        upscale_one(program, tmp_path, silent)


@pytest.mark.parametrize("program", ["realesr-animevideov3", TOOL.name])
def test_every_run_has_a_folder_of_its_own(tmp_path: pathlib.Path, program: str) -> None:
    """The program of a run that was cut short may still be writing into the last one. No folder is left."""
    given: list[set[pathlib.Path]] = []

    def silent(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        within = [path for path in map(pathlib.Path, args) if path.is_relative_to(tmp_path)]
        assert all(path.parent.is_dir() for path in within)
        given.append({path.parent for path in within})
        return subprocess.CompletedProcess(args, 0, "", "")

    for _ in range(2):
        with pytest.raises(UpscaleError, match="did not write"):
            upscale_one(program, tmp_path, silent)
    [first], [second] = given
    assert first != second
    assert first.parent == second.parent == tmp_path
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("program", ["realesr-animevideov3", TOOL.name])
def test_a_program_that_hangs_is_stopped(tmp_path: pathlib.Path, program: str) -> None:
    """subprocess.run stops a program at its time limit."""

    def hanging(args: list[str], *, timeout: float, **_: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(args, timeout)

    with pytest.raises(UpscaleError, match=f"^{program} still ran after {upscale.TIME_LIMIT} seconds$"):
        upscale_one(program, tmp_path, hanging)
