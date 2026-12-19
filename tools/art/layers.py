"""What an upscaler gets to see of a frame, and the planes that are scaled without one.

An upscaler blends every pixel with those around it, so it must never see a transparent one: it would mix
an edge with black. See docs/design/hd-art.md ("The pipeline")."""

from __future__ import annotations

from collections import deque

from entries import BODY, Colours
from palette import ENTRIES, Palette

_BLACK = b"\x00\x00\x00\xff"


def colour_layer(entries: bytes, size: tuple[int, int], colours: Colours, palette: Palette) -> bytes:
    """The opaque RGBA picture that an upscaler gets of a frame of palette `entries`, `size` wide and high,
    in one of its palettes: each pixel of nothing or shadow has the colour of its nearest body pixel.
    Black, if the frame has no body."""
    width, height = size
    shown = [bytes(colours.shown(entry, palette)) + b"\xff" for entry in range(ENTRIES)]
    body = entries.translate(bytes(kind in BODY for kind in colours.kinds))
    return b"".join(
        _BLACK if nearest == -1 else shown[entries[nearest]]
        for nearest in nearest_opaque(body, width, height)
    )


def bleed(entries: bytes, width: int, height: int) -> bytes:
    """`entries` with each pixel of nothing given its nearest other pixel's, so that an outline which is
    cut again after the upscaling has something on both sides. Unchanged, if there is nothing but
    nothing."""
    return bytes(
        0 if nearest == -1 else entries[nearest] for nearest in nearest_opaque(entries, width, height)
    )


def nearest_opaque(opacity: bytes, width: int, height: int) -> list[int]:
    """For each pixel, the position of its nearest opaque pixel, one that isn't 0: its own if it is
    opaque.

    A breadth-first fill over 4-neighbours, seeded with the opaque pixels in row order, each pixel
    visiting its neighbours left, right, up, down: a pixel belongs to the fill that reaches it first.
    With no opaque pixel, every position is -1.
    """
    result = [p if alpha else -1 for p, alpha in enumerate(opacity)]
    queue = deque(p for p, alpha in enumerate(opacity) if alpha)
    while queue:
        p = queue.popleft()
        x, y = p % width, p // width
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height:
                q = ny * width + nx
                if result[q] == -1:
                    result[q] = result[p]
                    queue.append(q)

    return result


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
