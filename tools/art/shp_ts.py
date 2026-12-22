"""Reads and writes sprites in Tiberian Sun's SHP format, which RA2's 2D art uses.

The format is specified in docs/design/classic-art-formats.md ("SHP (TS)").
"""

from __future__ import annotations

import re
import struct
from collections.abc import Sequence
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


def drawn_from(canvas: int, start: int, size: int) -> int:
    """Where, along one axis, the engine draws the first pixel of a frame's data, seen from the point at
    which it draws the sprite. The data starts at `start` of a canvas `canvas` long, and is `size` long.

    The engine pads the data to an even size and measures from the canvas's middle to the padded data's,
    in whole numbers, dropping a half towards zero (`ShpTSLoader`)."""
    padded = size + size % 2
    return start + int((padded - canvas) / 2) - padded // 2


_HEADER = struct.Struct("<4H")
_FRAME_HEADER = struct.Struct("<4HB11xI")
_U16 = struct.Struct("<H")

RAW_FORMATS = (0, 1)
LENGTH_PREFIXED = 2
RLE_ZEROS = 3

_U16_MAX = 65535
_TRANSPARENT_RUN = re.compile(rb"\x00+")
# The most transparent pixels that one count byte holds.
_LONGEST_RUN = 255


def is_shp(data: bytes) -> bool:
    """Whether a file says that it is a SHP (TS) one, by its first word. The older games' sprites, which have
    the same ending, start with their number of frames."""
    return data[: _U16.size] == bytes(_U16.size)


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
    rows = []
    pos = offset
    for row in range(h):
        length, pos = _read_row_length(data, index, row, pos)
        _check_end(data, index, pos, length)
        end = pos + length
        pixels = bytearray(w)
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
                pixels[col] = value
            # A zero run may reach past the row: the engine clears those bytes in a buffer still
            # all zeros, so clipping the run draws the same frame.
            col += step
        rows.append(pixels)
    return b"".join(rows)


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


def write_shp(frames: Sequence[ShpFrame]) -> bytes:
    """The SHP (TS) file that holds `frames`, which share one canvas; ShpError names what it can't hold."""
    if not frames:
        raise ShpError("there are no frames to write")

    canvas = (frames[0].canvas_width, frames[0].canvas_height)
    _check_u16(canvas[0], "the canvas width")
    _check_u16(canvas[1], "the canvas height")
    _check_u16(len(frames), "the frame count")

    headers = bytearray(_HEADER.pack(0, *canvas, len(frames)))
    data = bytearray()
    data_start = _HEADER.size + len(frames) * _FRAME_HEADER.size
    for i, frame in enumerate(frames):
        _check_frame(frame, i, canvas)
        rows = _frame_data(frame, i)
        width, height, offset = (frame.width, frame.height, data_start + len(data)) if rows else (0, 0, 0)
        # An empty frame has this format too: the engine takes one without a size and with format 0 as the
        # sign of another kind of file.
        headers += _FRAME_HEADER.pack(frame.x, frame.y, width, height, RLE_ZEROS, offset)
        data += rows
    return bytes(headers + data)


def _check_frame(frame: ShpFrame, index: int, canvas: tuple[int, int]) -> None:
    """Raise ShpError unless the frame has the file's canvas, numbers that fit its header, and its pixels."""
    where = f"frame {index}: "
    if (frame.canvas_width, frame.canvas_height) != canvas:
        raise ShpError(
            f"{where}its canvas is {frame.canvas_width}x{frame.canvas_height}, not {canvas[0]}x{canvas[1]}"
        )
    for name in ("x", "y", "width", "height"):
        _check_u16(getattr(frame, name), where + name)
    if len(frame.pixels) != frame.width * frame.height:
        raise ShpError(f"{where}{len(frame.pixels)} pixels for {frame.width}x{frame.height}")


def _check_u16(value: int, name: str) -> None:
    """Raise ShpError unless a two-byte field holds the value."""
    if not 0 <= value <= _U16_MAX:
        raise ShpError(f"{name} is {value}, not from 0 to {_U16_MAX}")


def _frame_data(frame: ShpFrame, index: int) -> bytes:
    """The frame's rows, each after its length, which counts itself; nothing for an empty frame."""
    data = bytearray()
    for row in range(frame.height if frame.width else 0):
        start = row * frame.width
        coded = _TRANSPARENT_RUN.sub(_code_run, frame.pixels[start : start + frame.width])
        length = _U16.size + len(coded)
        if length > _U16_MAX:
            raise ShpError(f"frame {index}: row {row} takes {length} bytes, more than {_U16_MAX}")
        data += _U16.pack(length) + coded
    return bytes(data)


def _code_run(run: re.Match[bytes]) -> bytes:
    """A run of transparent pixels as a 0 and their number, repeated where one byte can't count them all."""
    whole, rest = divmod(len(run[0]), _LONGEST_RUN)
    return bytes([0, _LONGEST_RUN]) * whole + (bytes([0, rest]) if rest else b"")
