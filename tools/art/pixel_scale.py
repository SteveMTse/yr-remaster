"""Andrea Mazzoleni's Scale2x, the pixel-art scaler of the HD prototype, written from its published rule
(docs/CREDITS.md).

It works on palette indices, so it adds no colour the palette lacks and keeps remap and
transparency exact; x4 is Scale2x applied twice. See docs/design/hd-art.md.
"""

from __future__ import annotations

# Scale2x passes for each scale it can reach.
PASSES = {1: 0, 2: 1, 4: 2}


def scale2x(indices: bytes, width: int, height: int) -> bytes:
    """`indices`, a `width * height` image, at twice the size by Scale2x's rule."""
    if len(indices) != width * height:
        raise ValueError(f"{len(indices)} indices for a {width}x{height} image")

    out = bytearray(4 * width * height)
    for y in range(height):
        for x in range(width):
            p = indices[y * width + x]
            a = indices[max(0, y - 1) * width + x]
            b = indices[y * width + min(width - 1, x + 1)]
            c = indices[y * width + max(0, x - 1)]
            d = indices[min(height - 1, y + 1) * width + x]

            if c != b and a != d:
                e0 = a if c == a else p
                e1 = b if a == b else p
                e2 = c if d == c else p
                e3 = b if b == d else p
            else:
                e0 = e1 = e2 = e3 = p

            top_left = 2 * y * 2 * width + 2 * x
            out[top_left] = e0
            out[top_left + 1] = e1
            out[top_left + 2 * width] = e2
            out[top_left + 2 * width + 1] = e3

    return bytes(out)


def scale_indices(indices: bytes, width: int, height: int, scale: int) -> bytes:
    """`indices` scaled by 1, 2 or 4 with Scale2x; any other scale raises ValueError."""
    if scale not in PASSES:
        raise ValueError(f"scale {scale} is not 1, 2 or 4")
    scaled = bytes(indices)
    for _ in range(PASSES[scale]):
        scaled = scale2x(scaled, width, height)
        width, height = width * 2, height * 2
    return scaled
