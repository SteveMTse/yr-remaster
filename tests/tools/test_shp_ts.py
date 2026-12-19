"""Tests of the SHP (TS) decoder on synthetic sprites."""

from __future__ import annotations

import pathlib
import struct
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from art_builders import ShpFrameSpec, make_shp
from shp_ts import ShpError, ShpFrame, read_shp

ROWS = (bytes([5, 0, 7]), bytes([0, 0, 9]))


def test_format_3_frame() -> None:
    """Test decoding a standard format 3 frame."""
    data = make_shp(8, 6, [ShpFrameSpec(2, 1, 3, 2, ROWS)])
    expected = [ShpFrame(8, 6, 2, 1, 3, 2, bytes([5, 0, 7, 0, 0, 9]))]
    assert read_shp(data) == expected


@pytest.mark.parametrize("fmt", (0, 1, 2))
def test_formats_store_the_same_pixels(fmt: int) -> None:
    """Test that different formats store the same pixel data."""
    data = make_shp(8, 6, [ShpFrameSpec(2, 1, 3, 2, ROWS, format=fmt)])
    frames = read_shp(data)
    assert frames[0].pixels == bytes([5, 0, 7, 0, 0, 9])


def test_empty_frame() -> None:
    """Test decoding an empty frame."""
    data = make_shp(8, 6, [ShpFrameSpec(4, 3, 5, 5, empty=True)])
    assert read_shp(data) == [ShpFrame(8, 6, 4, 3, 0, 0, b"")]


def test_zero_width_frame_is_empty() -> None:
    """Test that a frame with zero width is treated as empty."""
    data = make_shp(8, 6, [ShpFrameSpec(1, 1, 0, 2, raw=b"")])
    assert read_shp(data) == [ShpFrame(8, 6, 1, 1, 0, 0, b"")]


def test_frames_keep_file_order() -> None:
    """Test that frames are returned in the order they appear in the file."""
    data = make_shp(8, 6, [ShpFrameSpec(0, 0, 1, 1, (bytes([3]),)), ShpFrameSpec(1, 1, 1, 1, (bytes([4]),))])
    frames = read_shp(data)
    assert frames[0].pixels == bytes([3])
    assert frames[1].pixels == bytes([4])


def test_short_rle_row_is_padded() -> None:
    """Test that short RLE rows are padded with zeros."""
    data = make_shp(8, 6, [ShpFrameSpec(0, 0, 3, 1, raw=struct.pack("<H", 3) + b"\x04")])
    assert read_shp(data)[0].pixels == bytes([4, 0, 0])


def test_long_rle_row_is_refused() -> None:
    """Test that RLE rows longer than the specified width are rejected."""
    data = make_shp(8, 6, [ShpFrameSpec(0, 0, 2, 1, raw=struct.pack("<H", 5) + b"\x01\x02\x03")])
    with pytest.raises(ShpError, match="frame 0"):
        read_shp(data)


def test_zero_run_past_the_row_is_clipped() -> None:
    """A zero run reaching past the row ends the row transparent, as the engine draws it."""
    rows = struct.pack("<H", 5) + b"\x05\x00\x09" + struct.pack("<H", 3) + b"\x07"
    data = make_shp(8, 6, [ShpFrameSpec(0, 0, 3, 2, raw=rows)])
    assert read_shp(data)[0].pixels == bytes([5, 0, 0, 7, 0, 0])


@pytest.mark.parametrize("fmt", (2, 3))
def test_a_row_length_short_of_itself_is_refused(fmt: int) -> None:
    """A row's length counts its own two bytes, so nothing below 2 can be one."""
    data = make_shp(8, 6, [ShpFrameSpec(0, 0, 1, 1, raw=struct.pack("<H", 1) + b"\x04", format=fmt)])
    with pytest.raises(ShpError, match=r"frame 0: row 0 at offset 32 has length 1, below 2"):
        read_shp(data)


def test_bad_zero_word() -> None:
    """Test that a bad zero word in the header raises an error."""
    data = bytearray(make_shp(8, 6, [ShpFrameSpec(2, 1, 3, 2, ROWS)]))
    data[0:2] = struct.pack("<H", 1)
    with pytest.raises(ShpError):
        read_shp(bytes(data))


def test_no_frames() -> None:
    """Test that a file with no frames raises an error."""
    with pytest.raises(ShpError):
        read_shp(make_shp(8, 6, []))


@pytest.mark.parametrize("fmt", (0, 1, 2, 3))
def test_a_file_that_is_cut_short_anywhere_is_refused(fmt: int) -> None:
    """The last frame's data ends with the file, so no byte of it can be missing."""
    data = make_shp(8, 6, [ShpFrameSpec(2, 1, 3, 2, ROWS, format=fmt)] * 2)
    assert len(read_shp(data)) == 2
    for length in range(len(data)):
        with pytest.raises(ShpError):
            read_shp(data[:length])


def test_a_zero_without_its_count_is_refused() -> None:
    """The byte after the row is the next row's, not the count of a zero that ends this one."""
    rows = struct.pack("<H", 4) + b"\x05\x00" + struct.pack("<H", 3) + b"\x07"
    data = make_shp(8, 6, [ShpFrameSpec(0, 0, 3, 2, raw=rows)])
    with pytest.raises(ShpError, match="frame 0: row 0's zero run at offset 36 has no count"):
        read_shp(data)


def test_unknown_format() -> None:
    """Test that an unknown format raises an error."""
    data = make_shp(8, 6, [ShpFrameSpec(0, 0, 1, 1, raw=bytes([1]), format=4)])
    with pytest.raises(ShpError, match="frame 0"):
        read_shp(data)


def test_format_2_wrong_row_length() -> None:
    """Test that incorrect row lengths in format 2 raise an error."""
    data = make_shp(8, 6, [ShpFrameSpec(0, 0, 3, 1, raw=struct.pack("<H", 4) + b"\x01\x02", format=2)])
    with pytest.raises(ShpError):
        read_shp(data)
