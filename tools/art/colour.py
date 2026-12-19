"""The engine's colour maths for player colour, and the distance between two colours as the eye sees it.

The engine recolours the palette entries that take a player's colour (`PlayerColorRemap`), in linear
light. The prototype's scenes do the same, so that its comparison sheet shows units as the game would.
Offline tooling: the floats here never reach the simulation. See docs/design/hd-art.md."""

from __future__ import annotations

import math

RGB = tuple[int, int, int]
Linear = tuple[float, float, float]
OkLab = tuple[float, float, float]

# Where the sRGB curve turns from its linear toe to its power segment, on each side.
_SRGB_TOE = 0.04045
_LINEAR_TOE = 0.0031308


def srgb_to_linear(c: float) -> float:
    """One sRGB channel in 0..1 as linear light, by the standard formula the engine uses."""
    return c / 12.92 if c <= _SRGB_TOE else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c: float) -> float:
    """One linear channel in 0..1 as sRGB, by the standard formula the engine uses."""
    return c * 12.92 if c <= _LINEAR_TOE else 1.055 * c ** (1 / 2.4) - 0.055


def rgb_to_hsv(r: float, g: float, b: float) -> Linear:
    """Hue, saturation and value of a colour, each 0..1, as the engine's `Color.RgbToHsv`."""
    mx = max(r, g, b)
    mn = min(r, g, b)
    d = mx - mn
    if d == 0:
        return (0.0, 0.0, mx)
    if r == mx:
        hue = (g - b) / (6 * d)
    elif g == mx:
        hue = (b - r) / (6 * d) + 1 / 3
    else:
        hue = (r - g) / (6 * d) + 2 / 3
    h = hue - int(hue)
    if h < 0:
        h += 1
    return (h, d / mx, mx)


def hsv_to_rgb(h: float, s: float, v: float) -> Linear:
    """The colour of a hue, saturation and value, as the engine's `Color.HsvToRgb`."""
    px = abs(h * 6 - 3)
    py = abs((h + 2 / 3) % 1 * 6 - 3)
    pz = abs((h + 1 / 3) % 1 * 6 - 3)
    return (
        v * (1 + (min(max(px - 1, 0.0), 1.0) - 1) * s),
        v * (1 + (min(max(py - 1, 0.0), 1.0) - 1) * s),
        v * (1 + (min(max(pz - 1, 0.0), 1.0) - 1) * s),
    )


def to_linear(rgb: RGB) -> Linear:
    """An opaque 8-bit sRGB colour as linear light."""
    r, g, b = rgb
    return (srgb_to_linear(r / 255), srgb_to_linear(g / 255), srgb_to_linear(b / 255))


def from_linear(colour: Linear) -> RGB:
    """A linear colour as opaque 8-bit sRGB, each channel clamped to 0..1 and rounded."""
    r, g, b = colour
    return (
        round(linear_to_srgb(min(max(r, 0.0), 1.0)) * 255),
        round(linear_to_srgb(min(max(g, 0.0), 1.0)) * 255),
        round(linear_to_srgb(min(max(b, 0.0), 1.0)) * 255),
    )


def classic_remap(original: RGB, player: RGB) -> RGB:
    """What `PlayerColorRemap` makes of a remap index's colour for a player of colour `player`."""
    ph, ps, pv = rgb_to_hsv(*to_linear(player))
    value = max(to_linear(original))
    return from_linear(hsv_to_rgb(ph, ps, value * pv))


def oklab(rgb: RGB) -> OkLab:
    """The colour in Björn Ottosson's OkLab space, where a step of one length looks like a step of one
    size whatever the colour: its lightness, and how far it lies from grey towards red and towards
    yellow."""
    r, g, b = to_linear(rgb)
    # How strongly the colour excites each of the eye's three kinds of cone, and the cube root that makes
    # their response even.
    long = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    medium = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    short = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (
        0.2104542553 * long + 0.7936177850 * medium - 0.0040720468 * short,
        1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short,
        0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short,
    )
