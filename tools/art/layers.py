"""Splits a palette-indexed frame into the layers the HD pipeline scales separately.

See docs/design/hd-art.md ("The pipeline", step 3). An upscaler sees only `colour`, an opaque
image whose transparent pixels carry the colour of their nearest opaque pixel, so that it never
blends an edge with black; the masks are scaled nearest-neighbour and set the HD frame's alpha,
player colour and shadow.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Set
from dataclasses import dataclass

from palette import Palette

OPAQUE = 255


@dataclass(frozen=True)
class Layers:
    """A frame's layers, each `width * height` pixels, row by row from the top.

    `colour` is RGBA with every alpha 255; `opacity`, `remap` and `shadow` are masks of one byte a
    pixel, 255 where the pixel is opaque, takes the player's colour, or is shadow, and 0 elsewhere.
    """

    width: int
    height: int
    colour: bytes
    opacity: bytes
    remap: bytes
    shadow: bytes


def split_layers(
    indices: bytes, width: int, height: int, palette: Palette, *, remap: Set[int], shadow: Set[int]
) -> Layers:
    """The layers of a frame of `width * height` palette `indices`.

    Index 0 is transparent; an index in `shadow` is shadow and transparent; any other index is
    opaque, and also remap if it is in `remap`.
    """
    if len(indices) != width * height:
        raise ValueError(f"{len(indices)} indices for a {width}x{height} frame")

    # Every alpha is opaque: an upscaler must see a plain image, and transparency is the masks' job.
    colour = bytearray(b"\x00\x00\x00\xff" * (width * height))
    opacity = bytearray(width * height)
    remapped = bytearray(width * height)
    shaded = bytearray(width * height)
    for p, i in enumerate(indices):
        if i == 0:
            continue
        if i in shadow:
            shaded[p] = OPAQUE
            continue
        r, g, b = palette.colours[i]
        colour[p * 4 : p * 4 + 3] = bytes((r, g, b))
        opacity[p] = OPAQUE
        if i in remap:
            remapped[p] = OPAQUE

    return Layers(
        width,
        height,
        bleed(bytes(colour), bytes(opacity), width, height),
        bytes(opacity),
        bytes(remapped),
        bytes(shaded),
    )


def bleed(colour: bytes, opacity: bytes, width: int, height: int) -> bytes:
    """`colour` with each transparent pixel's RGB taken from its nearest opaque pixel.

    A breadth-first fill over 4-neighbours, seeded with the opaque pixels in row order, each pixel
    visiting its neighbours left, right, up, down: a pixel takes the colour of the fill that reaches
    it first. With no opaque pixel, the colour is unchanged.
    """
    filled = bytearray(width * height)
    queue: deque[int] = deque()
    for p, alpha in enumerate(opacity):
        if alpha:
            filled[p] = 1
            queue.append(p)
    if not queue:
        return colour

    out = bytearray(colour)
    while queue:
        p = queue.popleft()
        x, y = p % width, p // width
        r, g, b = out[p * 4 : p * 4 + 3]
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height:
                q = ny * width + nx
                if not filled[q]:
                    filled[q] = 1
                    out[q * 4 : q * 4 + 3] = bytes((r, g, b))
                    queue.append(q)

    return bytes(out)


def scale_nearest(plane: bytes, width: int, height: int, channels: int, scale: int) -> bytes:
    """`plane` of `channels` bytes a pixel, each pixel repeated `scale` times across and down."""
    if scale < 1 or len(plane) != width * height * channels:
        raise ValueError(f"cannot scale a {width}x{height} {channels}-channel plane by {scale}")

    rows: list[bytes] = []
    for y in range(height):
        start = y * width * channels
        row = bytearray(width * scale * channels)
        for x in range(width):
            source = start + x * channels
            row[x * channels * scale : (x + 1) * channels * scale] = plane[source : source + channels] * scale
        rows.extend([bytes(row)] * scale)

    return b"".join(rows)
