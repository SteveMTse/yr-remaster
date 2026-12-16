"""Composes the comparison sheet's scenes: frames placed on terrain, with a player's colour, as
the game would draw them. Offline tooling for docs/design/hd-art.md's prototype.
"""

from __future__ import annotations

import math
from collections.abc import Sequence, Set
from dataclasses import dataclass

from colour import HueBand, classic_remap, shift_for_player
from layers import OPAQUE
from palette import Palette
from recombine import SHADOW_ALPHA, HdFrame
from ui_art import Image


@dataclass(frozen=True)
class Placed:
    """A frame drawn with its engine offset relative to the point (`x`, `y`) of the scene."""

    frame: HdFrame
    x: float
    y: float


def compose(width: int, height: int, background: tuple[int, int, int], placed: Sequence[Placed]) -> Image:
    """A `width` by `height` scene of `background`, with each frame drawn over it in order."""
    scene = bytearray((bytes(background) + b"\xff") * (width * height))
    for p in placed:
        frame = p.frame
        left = math.floor(p.x + frame.offset_x - frame.width / 2)
        top = math.floor(p.y + frame.offset_y - frame.height / 2)
        # Only the part of the frame inside the scene is drawn.
        columns = range(max(0, -left), min(frame.width, width - left))
        for j in range(max(0, -top), min(frame.height, height - top)):
            row = (top + j) * width + left
            for i in columns:
                t = (j * frame.width + i) * 4
                a = frame.rgba[t + 3]
                if a == 0:
                    continue
                o = (row + i) * 4
                for c in range(3):
                    scene[o + c] = round((frame.rgba[t + c] * a + scene[o + c] * (255 - a)) / 255)
    return Image(width, height, bytes(scene))


def classic_rgba(
    indices: bytes, palette: Palette, *, remap: Set[int], shadow: Set[int], player: tuple[int, int, int]
) -> bytes:
    """A classic frame's RGBA as the game draws it for a player of colour `player`."""
    cache: dict[int, bytes] = {}
    out = bytearray()
    for i in indices:
        texel = cache.get(i)
        if texel is None:
            if i == 0:
                texel = b"\x00\x00\x00\x00"
            elif i in shadow:
                texel = b"\x00\x00\x00" + bytes((SHADOW_ALPHA,))
            elif i in remap:
                texel = bytes(classic_remap(palette.colours[i], player)) + b"\xff"
            else:
                texel = bytes(palette.colours[i]) + b"\xff"
            cache[i] = texel
        out += texel
    return bytes(out)


def tint_for_player(rgba: bytes, band: HueBand, player: tuple[int, int, int]) -> bytes:
    """HD RGBA texels as the shader draws them for a player of colour `player`."""
    cache: dict[tuple[int, int, int], bytes] = {}
    out = bytearray()
    for k in range(0, len(rgba) - 3, 4):
        # The shader shifts only opaque texels; shadow and edges keep their colour.
        if rgba[k + 3] != OPAQUE:
            out += rgba[k : k + 4]
            continue
        rgb = (rgba[k], rgba[k + 1], rgba[k + 2])
        tinted = cache.get(rgb)
        if tinted is None:
            tinted = bytes(shift_for_player(rgb, band, player))
            cache[rgb] = tinted
        out += tinted + b"\xff"
    return bytes(out)
