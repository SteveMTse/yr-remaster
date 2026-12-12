"""Tests for the PNG reading and pixel comparison of tools/testmaps/render_parity.py."""

from __future__ import annotations

import pathlib
import struct
import sys
import zlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "testmaps"))

import render_parity as rp

OK_HEADER = (8, 6, 0, 0, 0)


def chunk(kind: bytes, body: bytes) -> bytes:
    """A PNG chunk: its length, type, body and the CRC of type and body."""
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def png(
    width: int,
    height: int,
    rows: list[bytes],
    *,
    header: tuple[int, int, int, int, int] = OK_HEADER,
    filters: list[int] | None = None,
    extra: tuple[bytes, ...] = (),
    end: bool = True,
) -> bytes:
    """A PNG by hand. `rows` hold pixel bytes only; `header` holds bit depth, colour type,
    compression, filter method and interlace; `filters` gives each row's filter byte."""
    kinds = filters or [0] * len(rows)
    raw = b"".join(bytes([kind]) + row for kind, row in zip(kinds, rows, strict=True))
    parts = [
        rp.PNG_SIGNATURE,
        chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, *header)),
        *extra,
        chunk(b"IDAT", zlib.compress(raw)),
    ]
    if end:
        parts.append(chunk(b"IEND", b""))
    return b"".join(parts)


def image(width: int, height: int, *pixels: tuple[int, int, int, int]) -> rp.Image:
    """An Image from its pixels, row by row."""
    return rp.Image(width, height, b"".join(bytes(pixel) for pixel in pixels))


HEADER_1X1 = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, *OK_HEADER))
END = chunk(b"IEND", b"")


def test_read_png_decodes_unfiltered_rows() -> None:
    data = png(2, 2, [bytes(range(1, 9)), bytes(range(9, 17))])
    assert rp.read_png(data) == rp.Image(2, 2, bytes(range(1, 17)))


def test_read_png_skips_other_chunks() -> None:
    data = png(1, 1, [bytes(range(4))], extra=(chunk(b"tEXt", b"Software\x00test"),))
    assert rp.read_png(data) == image(1, 1, (0, 1, 2, 3))


def test_read_png_joins_split_image_data() -> None:
    stream = zlib.compress(b"\x00" + bytes([1, 2, 3, 4]))
    data = rp.PNG_SIGNATURE + HEADER_1X1 + chunk(b"IDAT", stream[:3]) + chunk(b"IDAT", stream[3:]) + END
    assert rp.read_png(data) == image(1, 1, (1, 2, 3, 4))


@pytest.mark.parametrize(
    "width, height, header",
    [
        (1, 1, (16, 6, 0, 0, 0)),
        (1, 1, (8, 2, 0, 0, 0)),
        (1, 1, (8, 6, 1, 0, 0)),
        (1, 1, (8, 6, 0, 1, 0)),
        (1, 1, (8, 6, 0, 0, 1)),
        (0, 1, OK_HEADER),
        (1, 0, OK_HEADER),
    ],
)
def test_read_png_rejects_an_unsupported_header(
    width: int, height: int, header: tuple[int, int, int, int, int]
) -> None:
    data = png(width, height, [bytes(4)], header=header)
    with pytest.raises(rp.ParityError):
        rp.read_png(data)


def test_read_png_rejects_a_short_header() -> None:
    data = rp.PNG_SIGNATURE + chunk(b"IHDR", bytes(12)) + chunk(b"IDAT", zlib.compress(bytes(5))) + END
    with pytest.raises(rp.ParityError):
        rp.read_png(data)


def test_read_png_rejects_a_wrong_signature() -> None:
    data = bytearray(png(1, 1, [bytes(4)]))
    data[0] = (data[0] + 1) % 256
    with pytest.raises(rp.ParityError):
        rp.read_png(bytes(data))


def test_read_png_rejects_a_wrong_crc() -> None:
    data = bytearray(png(1, 1, [bytes(4)]))
    data[32] = (data[32] + 1) % 256
    with pytest.raises(rp.ParityError):
        rp.read_png(bytes(data))


@pytest.mark.parametrize("cut", [2, 6])
def test_read_png_rejects_a_cut_chunk(cut: int) -> None:
    with pytest.raises(rp.ParityError, match="runs past the end"):
        rp.read_png(png(1, 1, [bytes(4)])[:-cut])


def test_read_png_rejects_a_second_header() -> None:
    with pytest.raises(rp.ParityError, match="second IHDR"):
        rp.read_png(png(1, 1, [bytes(4)], extra=(HEADER_1X1,)))


def test_read_png_rejects_a_missing_iend() -> None:
    data = png(1, 1, [bytes(4)], end=False)
    with pytest.raises(rp.ParityError):
        rp.read_png(data)


def test_read_png_rejects_a_first_chunk_other_than_ihdr() -> None:
    data = rp.PNG_SIGNATURE + chunk(b"tEXt", b"test") + png(1, 1, [bytes(4)])[len(rp.PNG_SIGNATURE) :]
    with pytest.raises(rp.ParityError):
        rp.read_png(data)


def test_read_png_rejects_image_data_that_is_not_zlib() -> None:
    data = rp.PNG_SIGNATURE + HEADER_1X1 + chunk(b"IDAT", b"not zlib") + END
    with pytest.raises(rp.ParityError):
        rp.read_png(data)


def test_read_png_rejects_image_data_one_byte_short() -> None:
    data = rp.PNG_SIGNATURE + HEADER_1X1 + chunk(b"IDAT", zlib.compress(bytes(4))) + END
    with pytest.raises(rp.ParityError):
        rp.read_png(data)


def test_read_png_rejects_a_filtered_row() -> None:
    data = png(1, 2, [bytes(4), bytes(4)], filters=[0, 3])
    with pytest.raises(rp.ParityError, match="row 1 uses filter type 3, but only unfiltered rows are read"):
        rp.read_png(data)


@pytest.mark.parametrize("width, height", [(1, 1), (3, 2), (2, 3)])
def test_write_png_round_trips(width: int, height: int) -> None:
    img = rp.Image(width, height, bytes(range(width * height * 4)))
    data = rp.write_png(img)
    assert rp.read_png(data) == img


def test_write_png_declares_8_bit_rgba() -> None:
    data = rp.write_png(rp.Image(3, 2, bytes(24)))
    assert data.startswith(rp.PNG_SIGNATURE)
    assert data[12:16] == b"IHDR"
    assert struct.unpack(">IIBBBBB", data[16:29]) == (3, 2, 8, 6, 0, 0, 0)


def test_compare_of_identical_images_dims_the_reference() -> None:
    reference = image(2, 1, (100, 50, 3, 255), (255, 4, 8, 0))
    assert rp.compare(reference, reference, 0) == (
        rp.Comparison(0, 2, 0),
        image(2, 1, (25, 12, 0, 255), (63, 1, 2, 255)),
    )


def test_compare_does_not_count_a_difference_equal_to_the_tolerance() -> None:
    reference = image(1, 1, (100, 100, 100, 255))
    candidate = image(1, 1, (100, 102, 100, 255))
    assert rp.compare(reference, candidate, 2) == (rp.Comparison(0, 1, 2), image(1, 1, (25, 25, 25, 255)))


def test_compare_paints_a_difference_above_the_tolerance() -> None:
    reference = image(1, 1, (100, 100, 100, 255))
    candidate = image(1, 1, (100, 103, 100, 255))
    assert rp.compare(reference, candidate, 2) == (rp.Comparison(1, 1, 3), image(1, 1, (255, 0, 255, 255)))


def test_compare_takes_the_largest_channel_difference() -> None:
    comparison, _ = rp.compare(image(1, 1, (10, 20, 30, 255)), image(1, 1, (11, 25, 27, 255)), 0)
    assert comparison.largest == 5


def test_compare_ignores_alpha() -> None:
    comparison, _ = rp.compare(image(1, 1, (1, 2, 3, 255)), image(1, 1, (1, 2, 3, 0)), 0)
    assert comparison == rp.Comparison(0, 1, 0)


def test_compare_rejects_images_of_different_sizes() -> None:
    with pytest.raises(rp.ParityError, match="the screenshots differ in size: 3x2 and 2x3"):
        rp.compare(rp.Image(3, 2, bytes(24)), rp.Image(2, 3, bytes(24)), 0)


def test_differing_percent() -> None:
    assert rp.Comparison(1, 4, 9).differing_percent == 25.0
