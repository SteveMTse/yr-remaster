"""Tests of the engine's colour maths as tools/art reproduces it, and of the invariant M6's player colour
rests on (D-160): an encoded remap pixel, shifted by the shader, matches what the classic remap gives."""

from __future__ import annotations

import itertools
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from colour import (
    HueBand,
    classic_remap,
    encode_remap,
    from_linear,
    hsv_to_rgb,
    in_band,
    nudge_out_of_band,
    rgb_to_hsv,
    shift_for_player,
    to_linear,
)

BANDS = [HueBand(hue, 0.02) for hue in (1 / 6, 1 / 3, 1 / 2, 2 / 3, 5 / 6)]
# A red ramp like a palette's remap entries, from bright to dark, and two greys.
REMAP_COLOURS = [
    (252, 0, 0),
    (220, 20, 12),
    (180, 0, 0),
    (132, 8, 4),
    (84, 0, 0),
    (36, 4, 0),
    (128, 128, 128),
]
PLAYERS = [(40, 80, 224), (224, 192, 32), (16, 160, 48), (200, 200, 200), (0, 0, 0)]


def close(a: tuple[int, int, int], b: tuple[int, int, int], tolerance: int = 1) -> bool:
    """Whether two 8-bit colours differ by at most `tolerance` in every channel."""
    return all(abs(x - y) <= tolerance for x, y in zip(a, b, strict=True))


@pytest.mark.parametrize("level", range(256))
def test_linear_round_trip(level: int) -> None:
    """Every 8-bit level survives the trip to linear light and back."""
    assert from_linear(to_linear((level, level, level))) == (level, level, level)


@pytest.mark.parametrize(
    ("rgb", "hsv"),
    [
        ((1.0, 0.0, 0.0), (0.0, 1.0, 1.0)),
        ((0.0, 1.0, 0.0), (1 / 3, 1.0, 1.0)),
        ((0.0, 0.0, 0.5), (2 / 3, 1.0, 0.5)),
    ],
)
def test_hsv_of_primaries(rgb: tuple[float, float, float], hsv: tuple[float, float, float]) -> None:
    """The engine's RgbToHsv and HsvToRgb agree on the primaries."""
    assert rgb_to_hsv(*rgb) == pytest.approx(hsv)
    assert hsv_to_rgb(*hsv) == pytest.approx(rgb)


def test_grey_has_no_hue() -> None:
    """Greys have hue and saturation 0, as in the engine."""
    assert rgb_to_hsv(0.5, 0.5, 0.5) == (0.0, 0.0, 0.5)


@pytest.mark.parametrize(
    ("band", "original", "player"), list(itertools.product(BANDS, REMAP_COLOURS, PLAYERS))
)
def test_encoded_remap_shifts_to_the_classic_colour(
    band: HueBand, original: tuple[int, int, int], player: tuple[int, int, int]
) -> None:
    """D-160's invariant: an encoded remap pixel, shifted for a player, is the classic remap's colour."""
    encoded = encode_remap(original, band)
    assert in_band(encoded, band) or max(encoded) == 0
    assert close(shift_for_player(encoded, band, player), classic_remap(original, player))


@pytest.mark.parametrize("band", BANDS)
def test_encoded_hue_is_exact(band: HueBand) -> None:
    """A pure reference hue keeps its hue through 8-bit quantisation, dark or bright."""
    for level in (8, 40, 120, 252):
        encoded = encode_remap((level, 0, 0), band)
        assert rgb_to_hsv(*to_linear(encoded))[0] == pytest.approx(band.hue, abs=1e-6)


def test_out_of_band_colour_is_not_shifted() -> None:
    """A pixel outside the band keeps its colour whatever the player's."""
    band = HueBand(1 / 3, 0.02)
    assert shift_for_player((200, 30, 30), band, (40, 80, 224)) == (200, 30, 30)


@pytest.mark.parametrize("band", BANDS)
def test_nudged_colours_leave_the_band(band: HueBand) -> None:
    """Every colour in the band, dark or bright, leaves it just past an edge, as bright as it was.

    Just past means within 0.01 of hue for a clearly coloured pixel, and 0.04 for a dark or greyish
    one, whose 8-bit hues are coarse."""
    for value in (0.05, 0.3, 1.0):
        for saturation in (0.1, 0.5, 1.0):
            rgb = from_linear(hsv_to_rgb(band.hue + 0.01, saturation, value))
            if not in_band(rgb, band):
                continue
            nudged = nudge_out_of_band(rgb, band)
            assert not in_band(nudged, band)
            hue, _, brightness = rgb_to_hsv(*to_linear(nudged))
            assert brightness == pytest.approx(rgb_to_hsv(*to_linear(rgb))[2], abs=1e-9)
            past_edge = min(abs(hue - band.hue), 1 - abs(hue - band.hue)) - band.half_width
            assert past_edge <= (0.01 if value >= 0.3 and saturation >= 0.5 else 0.04)


def test_band_wraps_around_red() -> None:
    """A band at hue 0 takes hues just below 1 as well."""
    band = HueBand(0.0, 0.02)
    assert in_band(from_linear(hsv_to_rgb(0.99, 1.0, 1.0)), band)
    assert in_band(from_linear(hsv_to_rgb(0.01, 1.0, 1.0)), band)
    assert not in_band(from_linear(hsv_to_rgb(0.05, 1.0, 1.0)), band)
