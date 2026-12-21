"""Tests for the writer of RA2's SHP (TS) sprites."""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from shp_ts import ShpError, ShpFrame, read_shp, write_shp

# The bytes before the first frame's data in a file of one frame: the file's header and the frame's.
ONE_FRAMES_HEADERS = 32


def one_row(pixels: bytes) -> ShpFrame:
    """A frame of a single row that fills its canvas."""
    return ShpFrame(len(pixels), 1, 0, 0, len(pixels), 1, pixels)


def test_a_file_of_one_frame_to_the_byte() -> None:
    """The headers hold the canvas, the count and the frame's place, and each row follows its own length."""
    written = write_shp([ShpFrame(8, 6, 2, 1, 3, 2, bytes([5, 0, 7, 0, 0, 9]))])

    file_header = bytes([0, 0, 8, 0, 6, 0, 1, 0])
    frame_header = bytes([2, 0, 1, 0, 3, 0, 2, 0, 3]) + bytes(11) + bytes([32, 0, 0, 0])
    assert written == file_header + frame_header + bytes([6, 0, 5, 0, 1, 7]) + bytes([5, 0, 0, 2, 9])


def test_the_reader_gives_back_the_frames() -> None:
    """Frames of different sizes and places come back as they were, an empty one between them too."""
    frames = [
        ShpFrame(10, 9, 1, 2, 4, 2, bytes([1, 0, 0, 2, 0, 3, 4, 0])),
        ShpFrame(10, 9, 3, 4, 0, 0, b""),
        ShpFrame(10, 9, 9, 8, 1, 1, bytes([6])),
    ]
    assert read_shp(write_shp(frames)) == frames


def test_an_empty_frame_has_a_format_and_nothing_else() -> None:
    """The engine takes a first frame without a size and with format 0 for another kind of file, so an empty
    frame has format 3; its size and its data's place are 0."""
    written = write_shp([ShpFrame(10, 9, 3, 4, 0, 0, b"")])
    assert written[8:] == bytes([3, 0, 4, 0, 0, 0, 0, 0, 3]) + bytes(15)


@pytest.mark.parametrize(("width", "height"), [(0, 3), (3, 0)])
def test_a_frame_without_an_area_is_empty(width: int, height: int) -> None:
    """A frame that has no pixels for want of a width or of a height is written without either."""
    written = write_shp([ShpFrame(10, 9, 3, 4, width, height, b"")])
    assert written[8:] == bytes([3, 0, 4, 0, 0, 0, 0, 0, 3]) + bytes(15)


def test_the_frames_data_lie_back_to_back_after_the_headers() -> None:
    """A second frame's data begin where the first's end, behind both headers."""
    written = write_shp([ShpFrame(4, 4, 0, 0, 2, 1, bytes([1, 2])), ShpFrame(4, 4, 0, 0, 1, 1, bytes([3]))])
    assert written[52:56] == bytes([60, 0, 0, 0])
    assert written[56:] == bytes([4, 0, 1, 2, 3, 0, 3])


@pytest.mark.parametrize(
    ("pixels", "data"),
    [
        (bytes([4, 0, 0]), bytes([5, 0, 4, 0, 2])),
        (bytes(255), bytes([4, 0, 0, 255])),
        (bytes(256), bytes([6, 0, 0, 255, 0, 1])),
        (bytes([1]) + bytes(300) + bytes([2]), bytes([8, 0, 1, 0, 255, 0, 45, 2])),
    ],
    ids=["at the row's end", "as long as a byte counts", "one longer", "in the middle"],
)
def test_a_transparent_run_is_a_zero_and_its_length(pixels: bytes, data: bytes) -> None:
    """A run longer than its one byte can count is written as several."""
    assert write_shp([one_row(pixels)])[ONE_FRAMES_HEADERS:] == data


@pytest.mark.parametrize(
    ("frames", "message"),
    [
        ([], "there are no frames to write"),
        ([ShpFrame(70000, 4, 0, 0, 0, 0, b"")], "the canvas width is 70000, not from 0 to 65535"),
        ([ShpFrame(4, 70000, 0, 0, 0, 0, b"")], "the canvas height is 70000, not from 0 to 65535"),
        (
            [ShpFrame(64, 48, 0, 0, 0, 0, b""), ShpFrame(60, 48, 0, 0, 0, 0, b"")],
            "frame 1: its canvas is 60x48, not 64x48",
        ),
        ([ShpFrame(10, 10, 70000, 0, 0, 0, b"")], "frame 0: x is 70000, not from 0 to 65535"),
        ([ShpFrame(10, 10, 0, -1, 0, 0, b"")], "frame 0: y is -1, not from 0 to 65535"),
        ([ShpFrame(10, 10, 0, 0, 70000, 0, b"")], "frame 0: width is 70000, not from 0 to 65535"),
        ([ShpFrame(10, 10, 0, 0, 0, 70000, b"")], "frame 0: height is 70000, not from 0 to 65535"),
        ([ShpFrame(4, 3, 0, 0, 4, 3, bytes(11))], "frame 0: 11 pixels for 4x3"),
        ([ShpFrame(4, 3, 0, 0, 0, 3, bytes(11))], "frame 0: 11 pixels for 0x3"),
    ],
)
def test_what_the_format_cant_hold_is_refused(frames: list[ShpFrame], message: str) -> None:
    """The error names the number, and the frame it belongs to."""
    with pytest.raises(ShpError, match=f"^{re.escape(message)}$"):
        write_shp(frames)


def test_too_many_frames_are_refused() -> None:
    """The file's header counts its frames in two bytes."""
    with pytest.raises(ShpError, match=r"^the frame count is 65536, not from 0 to 65535$"):
        write_shp([ShpFrame(1, 1, 0, 0, 0, 0, b"")] * 65536)


def test_a_row_too_long_for_its_length_is_refused() -> None:
    """A row's length counts its own two bytes, so 65,533 solid pixels are the most a row can hold."""
    assert len(write_shp([one_row(bytes([1]) * 65533)])) == ONE_FRAMES_HEADERS + 65535
    with pytest.raises(ShpError, match=r"^frame 0: row 0 takes 65536 bytes, more than 65535$"):
        write_shp([one_row(bytes([1]) * 65534)])
