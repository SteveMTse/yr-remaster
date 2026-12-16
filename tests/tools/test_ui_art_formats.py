"""Tests the PCX and PNG reading and writing of tools/import/ui_art.py on small images of its own,
including the faults it must refuse."""

from __future__ import annotations

import pathlib
import struct
import sys
import zlib
from collections.abc import Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import ui_art

# Index i of this palette is (i, 2i mod 256, 255 - i), so every index has a colour of its own.
PALETTE = bytes(channel for i in range(256) for channel in (i, 2 * i % 256, 255 - i))

# Three pixels a row, four bytes a line: a run of three 1s, then a 2 that pads the first row; a run
# of two 3s and a 4, then a 0 that pads the second.
ENCODED = bytes([0xC3, 1, 2, 0xC2, 3, 4, 0])


def _pcx(width: int, height: int, bytes_per_line: int, encoded: bytes, palette: bytes = PALETTE) -> bytes:
    """A PCX file of 8 bits per pixel in one plane: its header, `encoded`, then the palette's marker."""
    header = bytearray(128)
    header[0:4] = bytes([10, 5, 1, 8])
    struct.pack_into("<4H", header, 4, 0, 0, width - 1, height - 1)
    header[65] = 1
    struct.pack_into("<H", header, 66, bytes_per_line)
    return bytes(header) + encoded + b"\x0c" + palette


def _chunk(kind: bytes, data: bytes) -> bytes:
    """One PNG chunk: its length, type, data and CRC."""
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def _png(
    width: int,
    height: int,
    colour_type: int,
    rows: Sequence[bytes],
    *,
    filters: Sequence[int] | None = None,
    extra: bytes = b"",
    header: bytes | None = None,
) -> bytes:
    """A PNG file of 8 bits per channel: IHDR, `extra`, one IDAT of the rows with their filter bytes, IEND."""
    ihdr = header or struct.pack(">IIBBBBB", width, height, 8, colour_type, 0, 0, 0)
    raw = b"".join(bytes([kind]) + row for kind, row in zip(filters or [0] * len(rows), rows, strict=True))
    return (
        ui_art.PNG_SIGNATURE
        + _chunk(b"IHDR", ihdr)
        + extra
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )


def _colour(index: int) -> tuple[int, ...]:
    """The opaque RGBA colour of PALETTE's index."""
    return (*PALETTE[index * 3 : index * 3 + 3], 255)


def _pixels(image: ui_art.Image) -> list[tuple[int, ...]]:
    """The image's RGBA pixels, row by row."""
    return [tuple(image.pixels[i : i + 4]) for i in range(0, len(image.pixels), 4)]


def test_a_pcx_decodes_runs_and_single_values_and_drops_the_row_padding() -> None:
    """Each line holds four values for three pixels, so the 2 and the 0 are padding and never pixels."""
    image = ui_art.read_pcx(_pcx(3, 2, 4, ENCODED))
    assert (image.width, image.height) == (3, 2)
    assert _pixels(image) == [_colour(i) for i in (1, 1, 1, 3, 3, 4)]


@pytest.mark.parametrize(
    ("data", "fault"),
    [
        (_pcx(3, 2, 4, ENCODED)[:100], "needs 128 bytes"),
        (_pcx(3, 2, 4, ENCODED).replace(b"\x0c", b"\x0b", 1)[:-768] + b"\x0b" + PALETTE, "no 0x0C"),
        (bytes([10, 5, 1, 4]) + _pcx(3, 2, 4, ENCODED)[4:], "4 bits per pixel"),
        (_pcx(3, 2, 4, ENCODED)[:65] + b"\x03" + _pcx(3, 2, 4, ENCODED)[66:], "3 planes"),
        (_pcx(3, 2, 2, ENCODED), "impossible"),
        (_pcx(3, 2, 4, ENCODED[:5]), "ends before its last row"),
        (_pcx(3, 2, 4, bytes([0xC3, 1, 2, 0xC2, 3, 4, 0xC1])), "no value to repeat"),
    ],
    ids=[
        "short header",
        "no marker",
        "4 bits",
        "3 planes",
        "line too short",
        "data ends",
        "run without value",
    ],
)
def test_a_pcx_this_cannot_read_is_refused(data: bytes, fault: str) -> None:
    """Each fault leaves the file unreadable as this format, so the error names it rather than guessing."""
    with pytest.raises(ui_art.UiArtError, match=fault):
        ui_art.read_pcx(data)


def test_a_written_png_reads_back_as_the_same_image() -> None:
    """Writing stores every channel unfiltered, so reading gives back each pixel, alpha included."""
    alphas = (0, 1, 127, 128, 254, 255)
    image = ui_art.Image(3, 2, bytes(c for i, a in enumerate(alphas) for c in (i * 40, 255 - i, i * 7, a)))
    assert ui_art.read_png(ui_art.write_png(image)) == image


def test_a_palette_png_takes_its_alphas_from_trns() -> None:
    """tRNS gives alphas to the first indexes only; an index past its end is opaque."""
    extra = _chunk(b"PLTE", bytes([10, 20, 30, 40, 50, 60])) + _chunk(b"tRNS", bytes([7]))
    image = ui_art.read_png(_png(2, 1, ui_art.PNG_PALETTE, [bytes([0, 1])], extra=extra))
    assert _pixels(image) == [(10, 20, 30, 7), (40, 50, 60, 255)]


def test_a_png_row_filtered_with_sub_and_up_is_undone() -> None:
    """Sub stores each byte less the one a pixel to its left, Up less the one above; adding them back
    gives the raw rows."""
    rows = [bytes([1, 2, 3, 4, 4, 4, 4, 4]), bytes([10] * 8)]
    image = ui_art.read_png(_png(2, 2, ui_art.PNG_RGBA, rows, filters=[1, 2]))
    assert image.pixels == bytes(range(1, 9)) + bytes(range(11, 19))


def test_a_png_row_filtered_with_average_and_paeth_is_undone() -> None:
    """Average stores each byte less half the sum of its left and upper neighbours; Paeth less whichever
    neighbour is nearest their gradient, here the one above for the first pixel and the left for the
    second."""
    rows = [bytes([1, 2, 3, 4, 5, 5, 6, 6]), bytes([10, 10, 10, 10, 4, 4, 4, 4])]
    image = ui_art.read_png(_png(2, 2, ui_art.PNG_RGBA, rows, filters=[3, 4]))
    assert image.pixels == bytes(range(1, 9)) + bytes(range(11, 19))


def test_a_chunk_this_does_not_read_is_skipped_even_with_a_wrong_crc() -> None:
    """Upstream's chrome.png carries a colour profile with a wrong CRC, and a decoder may skip a chunk it
    doesn't use."""
    broken = struct.pack(">I", 3) + b"iCCP" + b"abc" + b"\x00\x00\x00\x00"
    image = ui_art.read_png(_png(1, 1, ui_art.PNG_RGBA, [bytes([1, 2, 3, 4])], extra=broken))
    assert image.pixels == bytes([1, 2, 3, 4])


def _with_bad_ihdr_crc() -> bytes:
    """test 4's file with one byte of the IHDR chunk's CRC changed."""
    data = bytearray(ui_art.write_png(ui_art.Image(1, 1, bytes(4))))
    data[8 + 8 + 13] ^= 0xFF  # signature, IHDR's length and type, its data, then its CRC's first byte
    return bytes(data)


ONE_PIXEL = [bytes([1, 2, 3, 4])]


@pytest.mark.parametrize(
    ("data", "fault"),
    [
        (_with_bad_ihdr_crc(), "fails its CRC"),
        (b"GIF89a" + bytes(20), "PNG signature"),
        (ui_art.PNG_SIGNATURE + _chunk(b"IDAT", b"") + _chunk(b"IEND", b""), "first chunk"),
        (
            _png(1, 1, 6, ONE_PIXEL, extra=_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))),
            "second",
        ),
        (_png(1, 1, 6, ONE_PIXEL, header=struct.pack(">IIBBBBB", 1, 1, 16, 6, 0, 0, 0)), "bit depth 16"),
        (_png(1, 1, 6, ONE_PIXEL, header=struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 1)), "interlace 1"),
        (_png(1, 1, 6, ONE_PIXEL, header=struct.pack(">IIBBBBB", 0, 1, 8, 6, 0, 0, 0)), "empty"),
        (_png(1, 1, 6, ONE_PIXEL, header=struct.pack(">IIBBBB", 1, 1, 8, 6, 0, 0)), "not 13"),
        (_png(1, 1, 3, [bytes([0])]), "no PLTE"),
        (_png(1, 1, 3, [bytes([2])], extra=_chunk(b"PLTE", bytes(6))), "past its 2 colours"),
        (_png(1, 1, 6, ONE_PIXEL, filters=[5]), "filter 5"),
        (_png(2, 1, 6, ONE_PIXEL), "inflates to 5 bytes"),
        (_png(1, 1, 6, ONE_PIXEL)[:-12], "ends before its IEND"),
        (_png(1, 1, 6, ONE_PIXEL)[:45], "runs past the end"),
    ],
    ids=[
        "crc",
        "signature",
        "idat first",
        "second ihdr",
        "16 bits",
        "interlaced",
        "empty",
        "short ihdr",
        "no palette",
        "index past palette",
        "filter 5",
        "short rows",
        "no iend",
        "cut chunk",
    ],
)
def test_a_png_this_cannot_read_is_refused(data: bytes, fault: str) -> None:
    """Each fault leaves the file unreadable as this tool's kind of PNG, so the error names it."""
    with pytest.raises(ui_art.UiArtError, match=fault):
        ui_art.read_png(data)


def test_image_data_that_does_not_inflate_is_refused() -> None:
    """IDAT holds a zlib stream; bytes that aren't one can't give rows."""
    data = ui_art.PNG_SIGNATURE + _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
    data += _chunk(b"IDAT", b"not zlib") + _chunk(b"IEND", b"")
    with pytest.raises(ui_art.UiArtError, match="does not inflate"):
        ui_art.read_png(data)
