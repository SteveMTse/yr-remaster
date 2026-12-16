"""Decodes the frames of a sprite in Tiberian Sun's SHP format, which RA2's 2D art uses.

The format is specified in docs/design/classic-art-formats.md ("SHP (TS)").
"""

from __future__ import annotations

import struct
from dataclasses import dataclass


class ShpError(ValueError):
    """Data that isn't a well-formed SHP (TS) file."""


@dataclass(frozen=True)
class ShpFrame:
    """One frame: the canvas every frame shares, and the rectangle of it that this frame's data covers.

    `pixels` holds `width * height` palette indices, row by row from the top; an empty frame has a
    width and height of 0 and no pixels.
    """

    canvas_width: int
    canvas_height: int
    x: int
    y: int
    width: int
    height: int
    pixels: bytes


_HEADER = struct.Struct("<4H")
_FRAME_HEADER = struct.Struct("<4HB11xI")
_U16 = struct.Struct("<H")

RAW_FORMATS = (0, 1)
LENGTH_PREFIXED = 2
RLE_ZEROS = 3


def read_shp(data: bytes) -> list[ShpFrame]:
    """Every frame of the SHP (TS) file `data`, in file order; ShpError names what is wrong with a
    malformed file."""
    if len(data) < _HEADER.size:
        raise ShpError(f"file is {len(data)} bytes, short of the {_HEADER.size}-byte header")

    zero, canvas_width, canvas_height, count = _HEADER.unpack_from(data, 0)
    if zero != 0:
        raise ShpError(f"zero word is {zero}, not 0: not a SHP (TS) file")
    if count == 0:
        raise ShpError("frame count is 0")

    headers_end = _HEADER.size + count * _FRAME_HEADER.size
    if len(data) < headers_end:
        raise ShpError(f"{count} frame headers need {headers_end} bytes, the file has {len(data)}")

    frames: list[ShpFrame] = []
    for i in range(count):
        start = _HEADER.size + i * _FRAME_HEADER.size
        x, y, w, h, fmt, offset = _FRAME_HEADER.unpack_from(data, start)
        if offset == 0 or w == 0 or h == 0:
            # An empty frame's data is never read, so its format and offset need not make sense.
            frames.append(ShpFrame(canvas_width, canvas_height, x, y, 0, 0, b""))
        else:
            pixels = _read_frame(data, i, fmt, offset, (w, h))
            frames.append(ShpFrame(canvas_width, canvas_height, x, y, w, h, pixels))
    return frames


def _read_frame(data: bytes, index: int, fmt: int, offset: int, size: tuple[int, int]) -> bytes:
    """One frame's `w * h` palette indices, `size` being (w, h), decoded from the data at `offset`."""
    w, h = size
    if fmt in RAW_FORMATS:
        _check_end(data, index, offset, w * h)
        return data[offset : offset + w * h]
    if fmt == LENGTH_PREFIXED:
        return _read_length_prefixed(data, index, offset, size)
    if fmt == RLE_ZEROS:
        return _read_rle_zeros(data, index, offset, size)
    raise ShpError(f"frame {index}: format {fmt} is not a SHP (TS) frame format")


def _read_length_prefixed(data: bytes, index: int, offset: int, size: tuple[int, int]) -> bytes:
    """Rows of raw pixels, each after a length that counts itself and must cover exactly one row."""
    w, h = size
    pixels = bytearray()
    pos = offset
    for row in range(h):
        length, pos = _read_row_length(data, index, row, pos)
        if length != w:
            raise ShpError(f"frame {index}: row {row} holds {length} pixels, not {w}")
        _check_end(data, index, pos, length)
        pixels += data[pos : pos + length]
        pos += length
    return bytes(pixels)


def _read_rle_zeros(data: bytes, index: int, offset: int, size: tuple[int, int]) -> bytes:
    """Rows of RLE-zero data, each after a length that counts itself; a short row ends transparent and
    a zero run past the row's end is clipped."""
    w, h = size
    pixels = bytearray(w * h)
    pos = offset
    for row in range(h):
        length, pos = _read_row_length(data, index, row, pos)
        _check_end(data, index, pos, length)
        end = pos + length
        col = 0
        while pos < end:
            value = data[pos]
            pos += 1
            step = 1
            if value == 0:
                # The count byte belongs to the zero before it; a row ending on a zero is truncated.
                if pos >= end:
                    raise ShpError(f"frame {index}: row {row}'s zero run at offset {pos} has no count")
                step = data[pos]
                pos += 1
            if value != 0:
                if col >= w:
                    raise ShpError(f"frame {index}: row {row} decodes to more than {w} pixels")
                pixels[row * w + col] = value
            # A zero run may reach past the row: the engine clears those bytes in a buffer still
            # all zeros, so clipping the run draws the same frame.
            col += step
    return bytes(pixels)


def _read_row_length(data: bytes, index: int, row: int, pos: int) -> tuple[int, int]:
    """The number of bytes in the row whose length is stored at `pos`, and where they start.

    The stored length counts its own two bytes, so it is at least 2.
    """
    if pos + _U16.size > len(data):
        raise ShpError(f"frame {index}: row length at offset {pos} is past the file's {len(data)} bytes")
    stored: int = _U16.unpack_from(data, pos)[0]
    if stored < _U16.size:
        raise ShpError(f"frame {index}: row {row} at offset {pos} has length {stored}, below 2")
    return stored - _U16.size, pos + _U16.size


def _check_end(data: bytes, index: int, pos: int, size: int) -> None:
    """Raise ShpError unless `size` bytes from `pos` lie inside the file."""
    if pos + size > len(data):
        raise ShpError(f"frame {index}: {size} bytes at offset {pos} run past the file's {len(data)}")
