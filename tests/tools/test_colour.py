"""Tests of the engine's colour maths as tools/art reproduces it, and of the distance between colours."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))

from colour import classic_remap, from_linear, hsv_to_rgb, oklab, rgb_to_hsv, to_linear

WHITE = (255, 255, 255)
BLUE = (40, 80, 224)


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
    ("original", "player", "shown"),
    [
        pytest.param((255, 12, 0), BLUE, BLUE, id="full-brightness-is-the-players-own-colour"),
        pytest.param((0, 0, 0), BLUE, (0, 0, 0), id="black-stays-black"),
        pytest.param((120, 0, 30), WHITE, (120, 120, 120), id="white-player-shows-the-brightness"),
        pytest.param((128, 128, 128), (0, 0, 0), (0, 0, 0), id="black-player"),
    ],
)
def test_classic_remap(
    original: tuple[int, int, int], player: tuple[int, int, int], shown: tuple[int, int, int]
) -> None:
    """A palette entry that takes the player's colour gives it only its brightness."""
    assert classic_remap(original, player) == shown


def test_classic_remap_reads_the_largest_channel() -> None:
    """The engine's value of a colour is its largest channel, whichever it is."""
    assert classic_remap((0, 120, 60), BLUE) == classic_remap((120, 120, 120), BLUE)


@pytest.mark.parametrize(
    ("rgb", "lab"),
    [
        (WHITE, (1.0, 0.0, 0.0)),
        ((0, 0, 0), (0.0, 0.0, 0.0)),
        ((255, 0, 0), (0.62796, 0.22486, 0.12585)),
        ((0, 255, 0), (0.86644, -0.23389, 0.17950)),
        ((0, 0, 255), (0.45201, -0.03246, -0.31153)),
    ],
)
def test_oklab_of_the_primaries(rgb: tuple[int, int, int], lab: tuple[float, float, float]) -> None:
    """The published OkLab values of white, black and the sRGB primaries."""
    assert oklab(rgb) == pytest.approx(lab, abs=2e-5)
