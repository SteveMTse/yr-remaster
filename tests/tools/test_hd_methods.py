"""Tests of the prototype's sources, band choice and per-method HD frames, on synthetic art."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import hd_methods
from colour import HueBand
from hd_methods import (
    REMAP,
    Source,
    choose_band,
    esrgan_frames,
    hd_frame,
    nearest_frames,
    scale2x_frames,
    sprite_sources,
    tile_sources,
)
from palette import Palette
from recombine import HdFrame
from shp_ts import ShpFrame
from tmp_ts import TmpTemplate, TmpTile
from ui_art import Image

GREY = Palette(tuple((i, i, i) for i in range(256)))
BAND = HueBand(1 / 3, 0.02)


def sprite(indices: bytes, width: int, height: int, palette: Palette = GREY) -> Source:
    """A sprite source filling a canvas of its own size."""
    return Source(indices, width, height, width, height, 0, 0, palette, REMAP, False)


def palette_with(colours: dict[int, tuple[int, int, int]]) -> Palette:
    """GREY with some indices replaced."""
    return Palette(tuple(colours.get(i, (i, i, i)) for i in range(256)))


def test_sprite_sources() -> None:
    """sprite_sources maps each ShpFrame to a Source with the frame's own fields."""
    frames = [ShpFrame(8, 6, 1, 2, 2, 1, bytes([5, 6])), ShpFrame(8, 6, 0, 0, 0, 0, b"")]
    sources = sprite_sources(frames, GREY)
    assert len(sources) == 2
    assert (sources[0].indices, sources[0].width, sources[0].height) == (bytes([5, 6]), 2, 1)
    assert (sources[0].canvas_width, sources[0].canvas_height, sources[0].x, sources[0].y) == (8, 6, 1, 2)
    assert sources[0].tile is False
    assert sources[0].remap == REMAP
    assert (sources[1].indices, sources[1].width, sources[1].height) == (b"", 0, 0)
    assert (sources[1].canvas_width, sources[1].canvas_height, sources[1].x, sources[1].y) == (8, 6, 0, 0)
    assert sources[1].tile is False
    assert sources[1].remap == REMAP


def test_tile_sources() -> None:
    """tile_sources yields one (source, u, v) per non-None cell, in row-major order."""
    t = TmpTile(-3, -4, 4, 2, bytes(8), bytes(8), 0, 0, 0)
    template = TmpTemplate(2, 2, 4, 2, (None, t, t, None))
    result = tile_sources(template, GREY)
    assert [(u, v) for _, u, v in result] == [(1, 0), (0, 1)]
    source = result[0][0]
    assert (source.x, source.y) == (-3, -4)
    assert (source.canvas_width, source.canvas_height) == (4, 2)
    assert source.tile is True
    assert source.remap == frozenset()


def test_choose_band_avoids_used_hues() -> None:
    """choose_band skips hues whose band is used and takes the earliest unused one."""
    sources = [sprite(bytes([40] * 4), 2, 2, palette_with({40: (0, 255, 0)}))]
    band = choose_band(sources)
    assert band.hue == 1 / 6
    assert band.half_width == 0.02


def test_choose_band_counts_pixels() -> None:
    """choose_band picks the least used candidate hue, and the only non-empty one when all are used."""
    used = palette_with({40: (255, 255, 0), 41: (0, 255, 0)})
    assert choose_band([sprite(bytes([40, 40, 40, 41]), 4, 1, used)]).hue == 1 / 2
    all_used = palette_with(
        {40: (255, 255, 0), 41: (0, 255, 0), 42: (0, 255, 255), 43: (0, 0, 255), 44: (255, 0, 255)}
    )
    assert choose_band([sprite(bytes([40, 40, 41, 42, 42, 43, 43, 44, 44]), 9, 1, all_used)]).hue == 1 / 3


def test_choose_band_ignores_remap_shadow_grey_and_tiles() -> None:
    """choose_band counts only opaque, non-remap, non-shadow, non-tile pixels of nonzero saturation."""
    palette = palette_with({20: (0, 255, 0), 1: (255, 255, 0)})
    sources = [
        sprite(bytes([20, 1, 0, 128]), 4, 1, palette),
        Source(bytes([1, 1]), 2, 1, 2, 1, 0, 0, palette, frozenset(), True),
    ]
    assert choose_band(sources).hue == 1 / 6


def test_hd_frame_sizes_and_offsets() -> None:
    """hd_frame scales the source by k and reports zero offsets for sprites and tiles."""
    frame = hd_frame(sprite(bytes(4), 2, 2), bytes(64), 2)
    assert (frame.width, frame.height) == (4, 4)
    assert (frame.offset_x, frame.offset_y) == (0.0, 0.0)
    empty = hd_frame(sprite(b"", 0, 0), b"", 2)
    assert empty.width == 0
    assert empty.height == 0
    assert empty.rgba == b""
    assert (empty.offset_x, empty.offset_y) == (0.0, 0.0)
    tile = Source(bytes(4), 2, 2, 2, 2, -3, -4, GREY, frozenset(), True)
    assert (hd_frame(tile, bytes(64), 2).offset_x, hd_frame(tile, bytes(64), 2).offset_y) == (0.0, 0.0)


def test_nearest_frames_repeat_pixels() -> None:
    """nearest_frames repeats each source pixel into a k by k texel block, index 0 becoming transparent."""
    frames = nearest_frames([sprite(bytes([0, 128]), 2, 1)], 2, BAND)
    assert len(frames) == 1
    assert (frames[0].width, frames[0].height) == (4, 2)
    texels = frames[0].rgba
    assert texels[0:4] == bytes(4)
    assert texels[4:8] == bytes(4)
    assert texels[16:20] == bytes(4)
    assert texels[20:24] == bytes(4)
    assert texels[8:12] == bytes([128, 128, 128, 255])
    assert texels[12:16] == bytes([128, 128, 128, 255])
    assert texels[24:28] == bytes([128, 128, 128, 255])
    assert texels[28:32] == bytes([128, 128, 128, 255])


def test_scale2x_frames() -> None:
    """scale2x_frames scales each source by k, keeping index 0 transparent."""
    frames = scale2x_frames([sprite(bytes([0, 128]), 2, 1)], 4, BAND)
    assert len(frames) == 1
    assert (frames[0].width, frames[0].height) == (8, 4)
    assert frames[0].rgba[0:4] == bytes(4)
    assert frames[0].rgba[28:32] == bytes([128, 128, 128, 255])


def tile(indices: bytes, width: int, height: int) -> Source:
    """A terrain tile source filling a cell of its own size."""
    return Source(indices, width, height, width, height, 0, 0, GREY, frozenset(), True)


@pytest.mark.parametrize(
    ("indices", "width"),
    [
        # Scale2x would cut the inner corner of a stair step, leaving a hole at the tile's edge.
        (bytes([0, 0, 0, 0, 200, 200, 0, 200, 200]), 3),
        # Scale2x would grow into the empty corner, past the tile's edge.
        (bytes([200, 200, 200, 0]), 2),
    ],
)
def test_scale2x_keeps_a_tiles_outline(indices: bytes, width: int) -> None:
    """A tile keeps its outline exactly as nearest scaling draws it, so neighbouring tiles meet
    without gaps or overlaps; a sprite's outline is Scale2x's own."""
    height = len(indices) // width
    tiled = scale2x_frames([tile(indices, width, height)], 2, BAND)[0]
    nearest = nearest_frames([tile(indices, width, height)], 2, BAND)[0]
    assert tiled.rgba[3::4] == nearest.rgba[3::4]
    sprited = scale2x_frames([sprite(indices, width, height)], 2, BAND)[0]
    assert sprited.rgba[3::4] != nearest.rgba[3::4]


class FakeEsrgan:
    """Stands in for upscale.realesrgan: records each call's images and model, and returns each
    image upscaled as solid grey."""

    def __init__(self) -> None:
        self.calls: list[tuple[list[Image], str]] = []

    def __call__(
        self, images: Sequence[Image], *, model: str, scale: int, binary: pathlib.Path, workdir: pathlib.Path
    ) -> list[Image]:
        assert binary.name == "realesrgan-ncnn-vulkan"
        assert workdir.name == "work"
        self.calls.append((list(images), model))
        return [
            Image(
                i.width * scale,
                i.height * scale,
                bytes([128, 128, 128, 255]) * (i.width * i.height * scale * scale),
            )
            for i in images
        ]


def run_esrgan(sources: list[Source], tmp_path: pathlib.Path, method: str = "esrgan-video") -> list[HdFrame]:
    binary = tmp_path / "realesrgan-ncnn-vulkan"
    return esrgan_frames(sources, 2, BAND, method=method, binary=binary, workdir=tmp_path / "work")


def test_esrgan_frames_one_run(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    """One run upscales the non-empty sources with the method's model; empty frames keep their place."""
    fake = FakeEsrgan()
    monkeypatch.setattr(hd_methods, "realesrgan", fake)
    frames = run_esrgan(
        [sprite(bytes([128]), 1, 1), sprite(b"", 0, 0), sprite(bytes([128, 128]), 2, 1)], tmp_path
    )
    assert [([(i.width, i.height) for i in images], model) for images, model in fake.calls] == [
        ([(1, 1), (2, 1)], "realesr-animevideov3")
    ]
    assert [(frame.width, frame.height) for frame in frames] == [(2, 2), (0, 0), (4, 2)]
    assert frames[2].rgba == bytes([128, 128, 128, 255]) * 8


def test_esrgan_frames_all_empty(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    """With nothing to draw, Real-ESRGAN never runs."""
    fake = FakeEsrgan()
    monkeypatch.setattr(hd_methods, "realesrgan", fake)
    frames = run_esrgan([sprite(b"", 0, 0)], tmp_path)
    assert fake.calls == []
    assert [(frame.width, frame.height) for frame in frames] == [(0, 0)]


def test_esrgan_frames_unknown_method(tmp_path: pathlib.Path) -> None:
    """A method that isn't Real-ESRGAN's is refused."""
    with pytest.raises(ValueError):
        run_esrgan([sprite(bytes([128]), 1, 1)], tmp_path, method="nearest")
