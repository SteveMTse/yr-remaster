"""Tests of the HD frame's texels, offsets and PNG sheet, on synthetic layers."""

from __future__ import annotations

import pathlib
import struct
import sys
import zlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from colour import HueBand, encode_remap, nudge_out_of_band
from layers import Layers
from recombine import SHADOW_ALPHA, HdFrame, hd_offset, hd_texels, write_sheet
from ui_art import read_png

GREEN = HueBand(1 / 3, 0.02)
ON, OFF = 255, 0


def texel(rgba: bytes, t: int) -> tuple[int, ...]:
    return tuple(rgba[t * 4 : t * 4 + 4])


def text_chunks(png: bytes) -> list[tuple[str, str]]:
    """The PNG's tEXt chunks as (key, value), in file order."""
    chunks = []
    pos = 8
    while pos < len(png):
        (length,) = struct.unpack(">I", png[pos : pos + 4])
        kind = png[pos + 4 : pos + 8]
        payload = png[pos + 8 : pos + 8 + length]
        if kind == b"tEXt":
            key, value = payload.split(b"\x00", 1)
            chunks.append((key.decode("latin-1"), value.decode("latin-1")))
        pos += 12 + length
    return chunks


def one_pixel(*, opacity: int, remap: int, shadow: int) -> Layers:
    return Layers(1, 1, bytes([0, 0, 0, 255]), bytes([opacity]), bytes([remap]), bytes([shadow]))


@pytest.mark.parametrize(
    ("canvas", "start", "size", "scale", "expected"),
    [
        (8, 2, 3, 2, -1.0),
        (7, 1, 4, 2, 0.0),
        (8, 0, 8, 1, 0.0),
        (8, 0, 8, 4, 0.0),
        (9, 0, 9, 2, -1.0),
        (30, 5, 7, 4, 4 * (5 - 11 - 0.5)),
    ],
)
def test_hd_offset(canvas: int, start: int, size: int, scale: int, expected: float) -> None:
    """The engine's padded offset, moved to the unpadded data's centre, in HD texels."""
    assert hd_offset(canvas, start, size, scale) == expected


def test_hd_offset_truncates_towards_zero() -> None:
    """A negative odd half-difference truncates as C#'s integer division does, not floors."""
    # padded 4, canvas 7: (4 - 7) / 2 is -1.5, which C# makes -1 and Python's // would make -2.
    assert hd_offset(7, 0, 4, 1) == -1.0


def test_hd_offset_matches_classic_at_scale_one_for_even_sizes() -> None:
    """With nothing padded, x1 gives the engine's own offset."""
    for canvas in range(1, 12):
        for size in range(2, canvas + 1, 2):
            for start in range(canvas - size + 1):
                assert hd_offset(canvas, start, size, 1) == start + int((size - canvas) / 2)


def test_transparent_texel() -> None:
    """A pixel that is neither opaque nor shadow becomes fully transparent black."""
    rgba = hd_texels(bytes([9, 9, 9, 255]), one_pixel(opacity=OFF, remap=OFF, shadow=OFF), 1, GREEN)
    assert rgba == bytes(4)


def test_shadow_texel() -> None:
    """A shadow pixel becomes the engine's shadow colour, whatever the upscaler made of it."""
    rgba = hd_texels(bytes([9, 9, 9, 255]), one_pixel(opacity=OFF, remap=OFF, shadow=ON), 1, GREEN)
    assert texel(rgba, 0) == (0, 0, 0, SHADOW_ALPHA)


def test_remap_texel_is_encoded() -> None:
    """A remap pixel takes the band's hue, from the upscaled colour."""
    upscaled = (200, 40, 30)
    rgba = hd_texels(bytes([*upscaled, 255]), one_pixel(opacity=ON, remap=ON, shadow=OFF), 1, GREEN)
    assert texel(rgba, 0) == (*encode_remap(upscaled, GREEN), 255)


def test_other_texel_is_nudged_out_of_the_band() -> None:
    """An opaque pixel that is not remap must not take the player's colour."""
    upscaled = (40, 200, 40)
    rgba = hd_texels(bytes([*upscaled, 255]), one_pixel(opacity=ON, remap=OFF, shadow=OFF), 1, GREEN)
    assert texel(rgba, 0) == (*nudge_out_of_band(upscaled, GREEN), 255)


def test_opacity_wins_over_shadow() -> None:
    """An opaque pixel is drawn as its colour even if the shadow mask is also set."""
    upscaled = (10, 20, 200)
    rgba = hd_texels(bytes([*upscaled, 255]), one_pixel(opacity=ON, remap=OFF, shadow=ON), 1, GREEN)
    assert texel(rgba, 0)[3] == 255


def test_masks_are_scaled_nearest() -> None:
    """At x2, each mask pixel covers a 2x2 block of texels; the colour comes texel by texel."""
    layers = Layers(2, 1, bytes(8), bytes([ON, OFF]), bytes([OFF, OFF]), bytes([OFF, ON]))
    upscaled = bytes([10, 20, 200, 255, 11, 21, 201, 255, 0, 0, 0, 255, 0, 0, 0, 255]) * 2
    rgba = hd_texels(upscaled, layers, 2, GREEN)
    assert len(rgba) == 4 * 2 * 4
    assert texel(rgba, 0) == (*nudge_out_of_band((10, 20, 200), GREEN), 255)
    assert texel(rgba, 1) == (*nudge_out_of_band((11, 21, 201), GREEN), 255)
    for t in (2, 3, 6, 7):
        assert texel(rgba, t) == (0, 0, 0, SHADOW_ALPHA)
    assert texel(rgba, 4) == texel(rgba, 0)


def test_hd_texels_refuses_wrong_size() -> None:
    """An upscaled image of the wrong size is refused."""
    with pytest.raises(ValueError, match="16"):
        hd_texels(bytes(16), one_pixel(opacity=ON, remap=OFF, shadow=OFF), 3, GREEN)


def test_sheet_lays_frames_out_in_a_row() -> None:
    """Frames sit left to right; the sheet is as tall as the tallest, transparent elsewhere."""
    red = HdFrame(1, 2, bytes([255, 0, 0, 255]) * 2, 0.0, 0.0)
    blue = HdFrame(2, 1, bytes([0, 0, 255, 255]) * 2, 0.0, 0.0)
    image = read_png(write_sheet([red, blue], 2))
    assert (image.width, image.height) == (3, 2)
    assert image.pixels == bytes([255, 0, 0, 255, 0, 0, 255, 255, 0, 0, 255, 255, 255, 0, 0, 255]) + bytes(8)


def test_sheet_text() -> None:
    """Each frame's region and offset, then the sequence scale, as PngSheetLoader reads them."""
    frames = [
        HdFrame(2, 3, bytes(24), -1.0, 2.5),
        HdFrame(0, 0, b"", 0.0, 0.0),
        HdFrame(1, 1, bytes(4), 0.0, -3.0),
    ]
    assert text_chunks(write_sheet(frames, 4)) == [
        ("Frame[0]", "0,0,2,3;-1,2.5"),
        ("Frame[1]", "2,0,0,0;0,0"),
        ("Frame[2]", "2,0,1,1;0,-3"),
        ("Scale", "0.25"),
    ]


def test_sheet_of_empty_frames_is_one_pixel() -> None:
    """A sheet needs at least one pixel, even when every frame is empty."""
    image = read_png(write_sheet([HdFrame(0, 0, b"", 0.0, 0.0)], 1))
    assert (image.width, image.height) == (1, 1)
    assert text_chunks(write_sheet([], 1)) == [("Scale", "1")]


def test_sheet_is_a_valid_png() -> None:
    """Every chunk's CRC is right: the engine's PNG reader checks them."""
    png = write_sheet([HdFrame(1, 1, bytes([1, 2, 3, 4]), 0.0, 0.0)], 2)
    pos = 8
    while pos < len(png):
        (length,) = struct.unpack(">I", png[pos : pos + 4])
        (crc,) = struct.unpack(">I", png[pos + 8 + length : pos + 12 + length])
        assert crc == zlib.crc32(png[pos + 4 : pos + 8 + length])
        pos += 12 + length


def test_sheet_refuses_scale_below_one() -> None:
    """A scale of 0 has no sequence scale."""
    with pytest.raises(ValueError):
        write_sheet([], 0)
