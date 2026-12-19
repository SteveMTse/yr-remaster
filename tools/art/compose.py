"""Composes the comparison sheet's scenes: frames drawn over each other in a player's colour, as the game
would draw them. Offline tooling for docs/design/hd-art.md's prototype."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from colour import RGB, classic_remap
from entries import Colours, Kind
from shp_ts import ShpFrame, drawn_from
from tmp_ts import TmpTile
from ui_art import Image

# The alpha that the engine gives a palette's shadow (`ImmutablePalette`).
SHADOW_ALPHA = 140


@dataclass(frozen=True)
class Drawn:
    """A frame as the game draws it: `width * height` RGBA texels, and where their top-left corner lies
    from the point that it is drawn at."""

    width: int
    height: int
    rgba: bytes
    left: int
    top: int


@dataclass(frozen=True)
class Placed:
    """A frame drawn at the point (`x`, `y`) of a scene."""

    drawn: Drawn
    x: int
    y: int


def entry_texels(colours: Colours, player: RGB) -> list[bytes]:
    """The RGBA texel that the game draws each palette entry as, in the first of the palettes and for a
    player of colour `player`."""
    texels = []
    for colour, kind in zip(colours.palettes[0].colours, colours.kinds, strict=True):
        if kind == Kind.NOTHING:
            texels.append(bytes(4))
        elif kind == Kind.SHADOW:
            texels.append(bytes((0, 0, 0, SHADOW_ALPHA)))
        elif kind == Kind.PLAYER:
            texels.append(bytes((*classic_remap(colour, player), 255)))
        else:
            texels.append(bytes((*colour, 255)))
    return texels


def draw_frame(frame: ShpFrame, texels: Sequence[bytes]) -> Drawn:
    """A sprite's frame, drawn with `texels` for its palette entries."""
    return Drawn(
        frame.width,
        frame.height,
        b"".join(map(texels.__getitem__, frame.pixels)),
        drawn_from(frame.canvas_width, frame.x, frame.width),
        drawn_from(frame.canvas_height, frame.y, frame.height),
    )


def draw_tile(tile: TmpTile, texels: Sequence[bytes]) -> Drawn:
    """A terrain tile, drawn with `texels` for its palette entries, from its cell's top-left corner."""
    return Drawn(tile.width, tile.height, b"".join(map(texels.__getitem__, tile.pixels)), tile.left, tile.top)


def compose(width: int, height: int, background: RGB, placed: Sequence[Placed]) -> Image:
    """A `width` by `height` scene of `background`, with each frame drawn over it in order."""
    scene = bytearray((bytes(background) + b"\xff") * (width * height))
    for p in placed:
        drawn = p.drawn
        left, top = p.x + drawn.left, p.y + drawn.top
        # Only the part of the frame inside the scene is drawn.
        columns = range(max(0, -left), min(drawn.width, width - left))
        for j in range(max(0, -top), min(drawn.height, height - top)):
            row = (top + j) * width + left
            for i in columns:
                t = (j * drawn.width + i) * 4
                alpha = drawn.rgba[t + 3]
                if alpha == 0:
                    continue
                o = (row + i) * 4
                for c in range(3):
                    scene[o + c] = round((drawn.rgba[t + c] * alpha + scene[o + c] * (255 - alpha)) / 255)
    return Image(width, height, bytes(scene))
