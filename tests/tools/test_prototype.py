"""Tests of the HD prototype's driver, end to end on synthetic files with a fake upscaler."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import hd_methods
import prototype
from art_builders import ShpFrameSpec, TmpTileSpec, diamond_widths, make_pal, make_shp, make_tmp
from extract_game_files import ExtractError
from ui_art import Image

GREEN_ROW = bytes([16, 40, 40, 16])


def synthetic_files() -> dict[str, bytes]:
    """Every file the prototype extracts by default, made up: a 4-frame infantry sprite, a
    2-frame building (the building and its shadow), a template of one tile and a cliff of two."""
    infantry = make_shp(8, 8, [ShpFrameSpec(2, 2, 4, 2, rows=(GREEN_ROW, GREEN_ROW))] * 4)
    building = make_shp(
        8, 8, [ShpFrameSpec(0, 0, 4, 1, rows=(GREEN_ROW,)), ShpFrameSpec(0, 0, 4, 1, rows=(bytes([1] * 4),))]
    )
    size = sum(diamond_widths(60, 30))
    tile = TmpTileSpec(diamond=bytes([50]) * size, diamond_depth=bytes(size))
    palette = make_pal([(i % 64, (i * 3) % 64, (i * 7) % 64) for i in range(256)])
    return {
        "gi.shp": infantry,
        "gapowr.shp": building,
        "clear01.tem": make_tmp(1, 1, 60, 30, [tile]),
        "cliff01.tem": make_tmp(2, 1, 60, 30, [tile, None]),
        "unittem.pal": palette,
        "isotem.pal": palette,
    }


def fake_extract(_repo_root: pathlib.Path, _mod: str, names: Sequence[str], output_dir: pathlib.Path) -> None:
    """Writes the synthetic files instead of reading the game's archives."""
    output_dir.mkdir(parents=True, exist_ok=True)
    files = synthetic_files()
    for name in names:
        (output_dir / name).write_bytes(files[name])


def fake_realesrgan(images: Sequence[Image], *, scale: int, **_: object) -> list[Image]:
    """Upscales by repeating pixels, as a stand-in for the network."""
    out = []
    for image in images:
        rows = [image.pixels[y * image.width * 4 : (y + 1) * image.width * 4] for y in range(image.height)]
        wide = [b"".join(row[x * 4 : x * 4 + 4] * scale for x in range(image.width)) for row in rows]
        out.append(Image(image.width * scale, image.height * scale, b"".join(row * scale for row in wide)))
    return out


def row_captions(sheet: str) -> list[list[str]]:
    """Each row's figure captions, in order."""
    return [
        [part.split("</figcaption>")[0] for part in row.split("<figcaption>")[1:]]
        for row in sheet.split("<h2>")[1:]
    ]


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch) -> None:
    """The prototype with synthetic files and the fake upscaler."""
    monkeypatch.setattr(prototype, "extract", fake_extract)
    monkeypatch.setattr(hd_methods, "realesrgan", fake_realesrgan)


def test_scene_names() -> None:
    """One player names the infantry and building scenes and the terrain; two players name five."""
    one = prototype.scene_names([(0x28, 0x50, 0xE0)])
    assert one == ["infantry, player 2850e0", "building, player 2850e0", "terrain"]
    two = prototype.scene_names([(0x28, 0x50, 0xE0), (0x10, 0xC0, 0x20)])
    assert len(two) == 5
    assert two[-1] == "terrain"


def test_parse_args_defaults() -> None:
    """With no options the driver takes both scales, frames 0-7, two players, no MetalFX, mod yr."""
    args = prototype.parse_args([])
    assert args.scales == [2, 4]
    assert args.infantry_frames == (0, 7)
    assert len(args.players) == 2
    assert args.metalfx is None
    assert args.mod == "yr"


def test_parse_args_values() -> None:
    """An explicit frame range and colour are parsed into a tuple and an RGB triple."""
    args = prototype.parse_args(["--infantry-frames", "2-5", "--players", "e0c020"])
    assert args.infantry_frames == (2, 5)
    assert args.players == [(224, 192, 32)]


@pytest.mark.parametrize(
    "argv",
    [
        ["--infantry-frames", "5-2"],
        ["--infantry-frames", "x"],
        ["--players", "12345"],
        ["--players", "zzzzzz"],
        ["--scales", "3"],
    ],
)
def test_parse_args_refuses(argv: list[str]) -> None:
    """A reversed range, a non-number, a short colour, a non-hex colour or scale 3 is a usage error."""
    with pytest.raises(SystemExit):
        prototype.parse_args(argv)


@pytest.mark.usefixtures("fakes")
def test_sheet_rows_and_columns(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """One scale and two players give five rows of four figures each, and the path goes to stdout."""
    code = prototype.main(["--out", str(tmp_path), "--scales", "2", "--infantry-frames", "0-3"])
    assert code == 0
    sheet = (tmp_path / "sheet.html").read_text(encoding="utf-8")
    assert sheet.count("<h2>") == 5
    assert sheet.count("<figure>") == 20
    assert row_captions(sheet) == [["classic", "scale2x", "esrgan-anime", "esrgan-video"]] * 5
    out = capsys.readouterr().out
    assert out.endswith(str(tmp_path / "sheet.html") + "\n")


@pytest.mark.usefixtures("fakes")
def test_two_scales(tmp_path: pathlib.Path) -> None:
    """Two scales give a set of rows each, the x2 rows first."""
    code = prototype.main(
        ["--out", str(tmp_path), "--scales", "2", "4", "--players", "2850e0", "--infantry-frames", "0-3"]
    )
    assert code == 0
    sheet = (tmp_path / "sheet.html").read_text(encoding="utf-8")
    assert sheet.count("<h2>") == 6
    titles = [row.split("</h2>")[0] for row in sheet.split("<h2>")[1:]]
    assert [title.split()[0] for title in titles] == ["x2"] * 3 + ["x4"] * 3


@pytest.mark.usefixtures("fakes")
def test_frames_past_the_sprite(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A frame range past the sprite's frames fails with one message on stderr."""
    code = prototype.main(["--out", str(tmp_path), "--infantry-frames", "0-9"])
    assert code == 1
    assert not (tmp_path / "sheet.html").exists()
    err = capsys.readouterr().err
    assert err.startswith("prototype: ")
    assert len(err.strip().splitlines()) == 1


def test_extract_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A broken archive raises ExtractError and is reported as a failure."""

    def broken(*_: object) -> None:
        raise ExtractError("no archive")

    monkeypatch.setattr(prototype, "extract", broken)
    code = prototype.main(["--out", str(tmp_path)])
    assert code == 1
    assert "no archive" in capsys.readouterr().err


def test_refuses_tracked_output() -> None:
    """An --out inside the repository is refused before any work is done."""
    target = prototype.REPO_ROOT / "docs" / "x"
    code = prototype.main(["--out", str(target)])
    assert code == 2
    assert not target.exists()


@pytest.mark.usefixtures("fakes")
def test_metalfx_column(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    """A --metalfx path adds a column named for the tool next to the esrgan columns."""

    def fake_metal(image: Image, *, scale: int, **_: object) -> Image:
        return fake_realesrgan([image], scale=scale)[0]

    monkeypatch.setattr(prototype, "metalfx", fake_metal)
    code = prototype.main(
        [
            "--out",
            str(tmp_path),
            "--metalfx",
            "/opt/mfx/tool",
            "--scales",
            "2",
            "--players",
            "2850e0",
            "--infantry-frames",
            "0-3",
        ]
    )
    assert code == 0
    sheet = (tmp_path / "sheet.html").read_text(encoding="utf-8")
    assert sheet.count("<h2>") == 3
    assert sheet.count("<figure>") == 15
    assert row_captions(sheet) == [["classic", "scale2x", "esrgan-anime", "esrgan-video", "metalfx"]] * 3
