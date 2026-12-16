"""The engine's colour maths, for player colour in HD art and for previews of it.

Classic art takes the player's colour through `PlayerColorRemap` (remap indices, in the engine's
C#); RGBA art through `PlayerColorShift` and the combined shader's `ColorShift`, which shift every
pixel whose hue lies in a band. HD art stores its remap pixels as a pure, fully saturated
reference hue with their original brightness, so the shader's shift gives exactly what the classic
remap gives. See docs/design/hd-art.md ("Player colour in HD"). All of it is offline tooling: the
floats here never reach the simulation.
"""

from __future__ import annotations

from dataclasses import dataclass

RGB = tuple[int, int, int]
Linear = tuple[float, float, float]

# Where the sRGB curve turns from its linear toe to its power segment, on each side.
_SRGB_TOE = 0.04045
_LINEAR_TOE = 0.0031308


@dataclass(frozen=True)
class HueBand:
    """The hue band `PlayerColorShift` shifts: hues in `(hue - half_width, hue + half_width]`.

    `hue` is the reference hue, one of the six a pure colour can have exactly (0, 1/6, ..., 5/6),
    so that 8-bit quantisation never moves a remap pixel's hue; the reference saturation is 1.
    """

    hue: float
    half_width: float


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


def shift_for_player(rgb: RGB, band: HueBand, player: RGB) -> RGB:
    """What the shader's `ColorShift` makes of an HD pixel, with `PlayerColorShift`'s references at
    the band's hue, saturation 1 and value 1.
    """
    if not in_band(rgb, band):
        return rgb
    h, s, v = rgb_to_hsv(*to_linear(rgb))
    ph, ps, pv = rgb_to_hsv(*to_linear(player))
    return from_linear(
        hsv_to_rgb((h + (ph - band.hue)) % 1, min(max(s + (ps - 1), 0), 1), v * min(max(pv, 0), 1))
    )


def in_band(rgb: RGB, band: HueBand) -> bool:
    """Whether the shader would shift this colour: its linear hue lies in the band."""
    h = rgb_to_hsv(*to_linear(rgb))[0]
    low = band.hue - band.half_width
    high = band.hue + band.half_width
    # A band may cross 0 or 1, so `h`, `h + 1` and `h - 1` all count.
    return low < h <= high or low < h + 1 <= high or low < h - 1 <= high


def encode_remap(rgb: RGB, band: HueBand) -> RGB:
    """A remap pixel's HD colour: the band's hue, saturation 1, and the brightness of `rgb`."""
    return from_linear(hsv_to_rgb(band.hue, 1, max(to_linear(rgb))))


def nudge_out_of_band(rgb: RGB, band: HueBand) -> RGB:
    """`rgb` changed as little as needed for its 8-bit colour to lie outside the band."""
    if not in_band(rgb, band):
        return rgb
    _, s, v = rgb_to_hsv(*to_linear(rgb))
    for k in range(1, 201):
        for hue in (
            (band.hue + band.half_width + 0.002 * k) % 1,
            (band.hue - band.half_width - 0.002 * k) % 1,
        ):
            c = from_linear(hsv_to_rgb(hue, s, v))
            if not in_band(c, band):
                return c
    return from_linear((v, v, v))
