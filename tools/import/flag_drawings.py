"""Flags that no game file holds, drawn from their geometry for tools/import/ui_art.py.

The China side (docs/design/china-side.md) is no side of the original, so its lobby flag comes from no
file of the player's: this draws China's national flag, a red field with one large and four small yellow
stars, from the flag's published construction on a grid of 30 by 20 units. The drawing fills the flag
size of upstream's chrome; the field is red to every edge and the stars keep the grid's proportions
against the height, so a flag wider than 3:2 has more field on the right, as upstream's flags are cut.
Each pixel's star cover is sampled on a grid within it, so the small stars stay star-shaped at a lobby
flag's size.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

RED = (238, 28, 37)
YELLOW = (255, 255, 0)

# Samples per pixel along each axis when measuring how much of a pixel a star covers.
SAMPLES = 4

# A five-pointed star's inner radius as a share of its outer one: its points' edges lie on one line.
INNER_RATIO = math.sin(math.radians(18)) / math.sin(math.radians(54))

# China's flag on its 30 by 20 grid: each star's centre and outer radius, in grid units. The small
# stars each point one tip at the large star's centre.
LARGE_STAR = ((5.0, 5.0), 3.0)
SMALL_STARS = (((10.0, 2.0), 1.0), ((12.0, 4.0), 1.0), ((12.0, 7.0), 1.0), ((10.0, 9.0), 1.0))
GRID_HEIGHT = 20.0

Point = tuple[float, float]


class FlagDrawingError(ValueError):
    """A flag that can't be drawn: an unknown name or a size below one pixel."""


def star(centre: Point, radius: float, tip_angle: float) -> list[Point]:
    """The ten corners of a five-pointed star around `centre`, its points `radius` from it, with one
    point at `tip_angle` radians (0 points along +x, and +y points down, as in an image)."""
    corners = []
    for index in range(10):
        distance = radius if index % 2 == 0 else radius * INNER_RATIO
        angle = tip_angle + index * math.pi / 5
        corners.append((centre[0] + distance * math.cos(angle), centre[1] + distance * math.sin(angle)))
    return corners


def inside(polygon: Sequence[Point], x: float, y: float) -> bool:
    """Whether (`x`, `y`) lies within `polygon`, by the even-odd rule."""
    result = False
    previous = polygon[-1]
    for current in polygon:
        if (current[1] > y) != (previous[1] > y):
            crossing = previous[0] + (y - previous[1]) * (current[0] - previous[0]) / (
                current[1] - previous[1]
            )
            if x < crossing:
                result = not result
        previous = current
    return result


def china_stars(unit: float) -> list[list[Point]]:
    """China's five stars in pixels, a grid unit being `unit` pixels: the large star points up, and each
    small star points at the large star's centre."""
    (large_centre, large_radius) = LARGE_STAR
    stars = [star(_scaled(large_centre, unit), large_radius * unit, -math.pi / 2)]
    for centre, radius in SMALL_STARS:
        aim = math.atan2(large_centre[1] - centre[1], large_centre[0] - centre[0])
        stars.append(star(_scaled(centre, unit), radius * unit, aim))
    return stars


def _scaled(point: Point, unit: float) -> Point:
    return (point[0] * unit, point[1] * unit)


def draw_china(width: int, height: int) -> bytes:
    """China's flag as `width` by `height` opaque RGBA pixels, row by row from the top."""
    unit = height / GRID_HEIGHT
    stars = china_stars(unit)
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            cover = _cover(stars, x, y)
            pixels += bytes(
                round(red + (yellow - red) * cover) for red, yellow in zip(RED, YELLOW, strict=True)
            )
            pixels.append(255)
    return bytes(pixels)


def _cover(stars: Sequence[Sequence[Point]], x: int, y: int) -> float:
    """The share of the pixel at (`x`, `y`) that any of `stars` covers, from SAMPLES² points in it."""
    hits = 0
    for row in range(SAMPLES):
        for column in range(SAMPLES):
            point = (x + (column + 0.5) / SAMPLES, y + (row + 0.5) / SAMPLES)
            if any(inside(polygon, *point) for polygon in stars):
                hits += 1
    return hits / (SAMPLES * SAMPLES)


DRAWINGS: dict[str, Callable[[int, int], bytes]] = {"china": draw_china}


def draw(name: str, width: int, height: int) -> bytes:
    """The flag `name` of DRAWINGS as `width` by `height` opaque RGBA pixels."""
    if name not in DRAWINGS:
        raise FlagDrawingError(f"no flag drawing is called '{name}'")
    if width < 1 or height < 1:
        raise FlagDrawingError(f"a flag of {width}x{height} is smaller than one pixel")
    return DRAWINGS[name](width, height)
