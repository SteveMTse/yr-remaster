"""Reads the frame count of an SHP sprite in Tiberian Sun's format, which RA2's buildings and animations use.

See docs/design/m3a-rules.md ("Building animations from the art rules").
"""

from __future__ import annotations

import struct

# A zero word, the width, the height and the frame count, each a little-endian unsigned 16-bit integer.
HEADER = struct.Struct("<4H")
# Each frame's header follows the file's: its offsets, size, compression, colour and data offset.
FRAME_HEADER_SIZE = 24


class ShpError(ValueError):
    """Data that isn't an SHP file in Tiberian Sun's format."""


def frame_count(data: bytes) -> int:
    """The number of frames in the SHP file `data`.

    The file must hold its header, starting with a zero word, a frame count of at least one, and a frame
    header for each frame; otherwise `ShpError` says which of these it lacks.
    """
    if len(data) < HEADER.size:
        raise ShpError("no SHP header")

    header: tuple[int, int, int, int] = HEADER.unpack_from(data)
    zero, _width, _height, frames = header
    if zero != 0:
        raise ShpError("not an SHP in Tiberian Sun's format")
    if frames == 0:
        raise ShpError("no frames")

    needed = HEADER.size + FRAME_HEADER_SIZE * frames
    if len(data) < needed:
        raise ShpError(f"{frames} frame headers, but only {len(data)} bytes")

    return frames
