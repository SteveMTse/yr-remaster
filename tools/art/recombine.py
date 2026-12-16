"""Turns an upscaled colour layer and its frame's masks into an HD frame, and HD frames into the
PNG sheet the engine's `PngSheetLoader` reads.

See docs/design/hd-art.md ("The pipeline", step 5, and "Player colour in HD").
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from colour import HueBand, encode_remap, nudge_out_of_band
from layers import OPAQUE, Layers, scale_nearest
from ui_art import Image, write_png

# The alpha the engine gives the shadow index (`ImmutablePalette`).
SHADOW_ALPHA = 140


@dataclass(frozen=True)
class HdFrame:
    """An HD frame: `width * height` RGBA texels (straight alpha) and its offset in HD texels, the
    engine's `Offset` for the frame; an empty frame has no texels."""

    width: int
    height: int
    rgba: bytes
    offset_x: float
    offset_y: float


def hd_offset(canvas: int, start: int, size: int, scale: int) -> float:
    """The HD offset, along one axis, of a classic frame's data that starts at `start` and spans
    `size` pixels of a canvas `canvas` pixels long.

    The engine pads a classic frame to an even size `padded` and offsets it by
    `start + trunc((padded - canvas) / 2)` (C#'s integer division, which truncates towards zero),
    measured to the padded data's centre. The HD frame is not padded, so its centre lies
    `(padded - size) / 2` pixels before the padded one; in HD texels, all of it times `scale`.
    """
    padded = size + size % 2
    half = padded - canvas
    trunc = int(half / 2)
    return scale * (start + trunc - (padded - size) / 2)


def hd_texels(upscaled: bytes, layers: Layers, scale: int, band: HueBand) -> bytes:
    """The HD frame's RGBA texels from the upscaled colour layer (RGBA, `layers.width * scale` by
    `layers.height * scale`) and the frame's x1 masks, scaled nearest-neighbour."""
    w, h = layers.width * scale, layers.height * scale
    if len(upscaled) != w * h * 4:
        raise ValueError(f"upscaled layer is {len(upscaled)} bytes, expected {w * h * 4}")

    opacity = scale_nearest(layers.opacity, layers.width, layers.height, 1, scale)
    remap = scale_nearest(layers.remap, layers.width, layers.height, 1, scale)
    shadow = scale_nearest(layers.shadow, layers.width, layers.height, 1, scale)

    # Both colour functions are slow, and texels repeat: convert each distinct colour once.
    encoded: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    nudged: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    texels = bytearray(w * h * 4)
    for t in range(w * h):
        if opacity[t] == OPAQUE:
            rgb = (upscaled[t * 4], upscaled[t * 4 + 1], upscaled[t * 4 + 2])
            if remap[t] == OPAQUE:
                if rgb not in encoded:
                    encoded[rgb] = encode_remap(rgb, band)
                rgb = encoded[rgb]
            else:
                if rgb not in nudged:
                    nudged[rgb] = nudge_out_of_band(rgb, band)
                rgb = nudged[rgb]
            texels[t * 4 : t * 4 + 4] = bytes((*rgb, OPAQUE))
        elif shadow[t] == OPAQUE:
            texels[t * 4 + 3] = SHADOW_ALPHA
    return bytes(texels)


def _number(v: float) -> str:
    """An int-valued float without a fraction, any other with `repr`."""
    if v == int(v):
        return str(int(v))
    return repr(v)


def write_sheet(frames: Sequence[HdFrame], scale: int) -> bytes:
    """A PNG sheet of `frames`, as `PngSheetLoader` reads it, with a `Scale` key of `1 / scale`."""
    if scale < 1:
        raise ValueError(f"scale {scale} is below 1")

    # One row, left to right: the loader takes each frame's region from its text, not a grid.
    width = max(1, sum(f.width for f in frames))
    height = max(1, max((f.height for f in frames), default=0))
    pixels = bytearray(width * height * 4)
    text: dict[str, str] = {}
    left = 0
    for i, frame in enumerate(frames):
        text[f"Frame[{i}]"] = (
            f"{left},0,{frame.width},{frame.height};{_number(frame.offset_x)},{_number(frame.offset_y)}"
        )
        stride = frame.width * 4
        for row in range(frame.height):
            at = (row * width + left) * 4
            pixels[at : at + stride] = frame.rgba[row * stride : (row + 1) * stride]
        left += frame.width
    text["Scale"] = _number(1 / scale)
    return write_png(Image(width, height, bytes(pixels)), text=text)
