"""The prototype's subjects as sources, the hue band for their player colour, and the HD frames
each candidate method makes of them.

See docs/design/hd-art.md ("The pipeline" and "The prototype and its comparison sheet").
"""

from __future__ import annotations

import pathlib
from collections import Counter
from collections.abc import Sequence, Set
from dataclasses import dataclass

from colour import HueBand, rgb_to_hsv, to_linear
from layers import Layers, scale_nearest, split_layers
from palette import Palette
from pixel_scale import scale_indices
from recombine import HdFrame, hd_offset, hd_texels
from shp_ts import ShpFrame
from tmp_ts import TmpTemplate
from ui_art import Image
from upscale import realesrgan

# The palette indices the engine remaps to the player's colour, and its shadow index.
REMAP = frozenset(range(16, 32))
SHADOW = frozenset({1})
# The hues a band may sit on (8-bit sRGB holds each exactly), in order of preference on a tie.
BAND_HUES = (1 / 6, 1 / 3, 1 / 2, 2 / 3, 5 / 6)
BAND_HALF_WIDTH = 0.02
# Real-ESRGAN's model for each method that uses it.
ESRGAN_MODELS = {"esrgan-anime": "realesrgan-x4plus-anime", "esrgan-video": "realesr-animevideov3"}
# Matches no hue: terrain never takes a player's colour, so its pixels need no nudging.
_NO_BAND = HueBand(0.0, 0.0)


@dataclass(frozen=True)
class Source:
    """A frame to upscale: `width * height` palette indices, drawn with `palette`, whose `remap`
    indices take the player's colour. A sprite's frame lies at `x`, `y` on a canvas of
    `canvas_width` by `canvas_height`; a tile (`tile`) has `x`, `y` = its bounds' top-left relative
    to its cell, and its canvas is its own size."""

    indices: bytes
    width: int
    height: int
    canvas_width: int
    canvas_height: int
    x: int
    y: int
    palette: Palette
    remap: Set[int]
    tile: bool


def sprite_sources(frames: Sequence[ShpFrame], palette: Palette) -> list[Source]:
    """A sprite's frames as sources, with the engine's remap indices."""
    return [
        Source(f.pixels, f.width, f.height, f.canvas_width, f.canvas_height, f.x, f.y, palette, REMAP, False)
        for f in frames
    ]


def tile_sources(template: TmpTemplate, palette: Palette) -> list[tuple[Source, int, int]]:
    """A template's non-empty cells as sources, each with its cell's column and row; tiles have no
    player colour."""
    return [
        (
            Source(
                cell.pixels,
                cell.width,
                cell.height,
                cell.width,
                cell.height,
                cell.left,
                cell.top,
                palette,
                frozenset(),
                True,
            ),
            i % template.columns,
            i // template.columns,
        )
        for i, cell in enumerate(template.cells)
        if cell is not None
    ]


def choose_band(sources: Sequence[Source]) -> HueBand:
    """The band hue the sources' own opaque colours use least, so that few of their pixels must be
    nudged out of it."""
    counts = dict.fromkeys(BAND_HUES, 0)
    for source in sources:
        if source.tile:
            continue
        for index, pixels in Counter(source.indices).items():
            if index == 0 or index in SHADOW or index in source.remap:
                continue
            h, s, _ = rgb_to_hsv(*to_linear(source.palette.colours[index]))
            if s == 0:
                continue
            for hue in BAND_HUES:
                if min(abs(h - hue), 1 - abs(h - hue)) <= BAND_HALF_WIDTH:
                    counts[hue] += pixels
    # min() keeps the first of equal counts, so ties go to BAND_HUES' order.
    return HueBand(min(BAND_HUES, key=counts.__getitem__), BAND_HALF_WIDTH)


def hd_frame(source: Source, texels: bytes, k: int) -> HdFrame:
    """The HD frame of `source` at scale `k` from its HD texels, with the engine's offsets in HD
    texels (a tile's are 0)."""
    if source.width == 0 or source.height == 0:
        return HdFrame(0, 0, b"", 0.0, 0.0)
    if source.tile:
        return HdFrame(source.width * k, source.height * k, texels, 0.0, 0.0)
    return HdFrame(
        source.width * k,
        source.height * k,
        texels,
        hd_offset(source.canvas_width, source.x, source.width, k),
        hd_offset(source.canvas_height, source.y, source.height, k),
    )


def nearest_frames(sources: Sequence[Source], k: int, band: HueBand) -> list[HdFrame]:
    """Each source scaled by repeating its pixels: the classic look at scale `k`."""
    frames = []
    for source in sources:
        if _is_empty(source):
            frames.append(hd_frame(source, b"", k))
            continue
        split = _layers(source)
        upscaled = scale_nearest(split.colour, source.width, source.height, 4, k)
        frames.append(hd_frame(source, hd_texels(upscaled, split, k, _band_of(source, band)), k))
    return frames


def scale2x_frames(sources: Sequence[Source], k: int, band: HueBand) -> list[HdFrame]:
    """Each source scaled by Scale2x on its palette indices."""
    frames = []
    for source in sources:
        if _is_empty(source):
            frames.append(hd_frame(source, b"", k))
            continue
        big = scale_indices(source.indices, source.width, source.height, k)
        if source.tile:
            big = _with_tile_outline(big, scale_nearest(source.indices, source.width, source.height, 1, k))
        split = split_layers(
            big, source.width * k, source.height * k, source.palette, remap=source.remap, shadow=SHADOW
        )
        frames.append(hd_frame(source, hd_texels(split.colour, split, 1, _band_of(source, band)), k))
    return frames


def _with_tile_outline(scaled: bytes, nearest: bytes) -> bytes:
    """`scaled` cut to the outline of `nearest`, with holes filled from it. Scale2x rounds the
    stair steps of a tile's diamond edge inward and outward, and a neighbouring tile's own
    rounding doesn't fill the hole it leaves, so tiles keep their classic outline."""
    return bytes(0 if near == 0 else (big or near) for big, near in zip(scaled, nearest, strict=True))


def esrgan_frames(
    sources: Sequence[Source],
    k: int,
    band: HueBand,
    *,
    method: str,
    binary: pathlib.Path,
    workdir: pathlib.Path,
) -> list[HdFrame]:
    """Each source's colour layer upscaled by the method's Real-ESRGAN model, in one run."""
    if method not in ESRGAN_MODELS:
        raise ValueError(f"unknown method {method}; the Real-ESRGAN ones are {', '.join(ESRGAN_MODELS)}")
    drawn = [source for source in sources if not _is_empty(source)]
    splits = [_layers(source) for source in drawn]
    images = [Image(split.width, split.height, split.colour) for split in splits]
    upscaled = (
        realesrgan(images, model=ESRGAN_MODELS[method], scale=k, binary=binary, workdir=workdir)
        if images
        else []
    )
    texels = {
        id(source): hd_texels(image.pixels, split, k, _band_of(source, band))
        for source, split, image in zip(drawn, splits, upscaled, strict=True)
    }
    return [hd_frame(source, texels.get(id(source), b""), k) for source in sources]


def _is_empty(source: Source) -> bool:
    return source.width == 0 or source.height == 0


def _layers(source: Source) -> Layers:
    return split_layers(
        source.indices, source.width, source.height, source.palette, remap=source.remap, shadow=SHADOW
    )


def _band_of(source: Source, band: HueBand) -> HueBand:
    return _NO_BAND if source.tile else band
