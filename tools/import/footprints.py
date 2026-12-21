"""Pure helpers that turn a building's art-rules size into OpenRA rules values."""

from __future__ import annotations

import re
from fractions import Fraction

_UNITS_PER_HALF_CELL = 512
# No building is this many cells across: a bigger foundation is a typo, not a size.
_MAX_DIMENSION = 16
# A cell is a diamond this many pixels wide and half as high; from corner to corner it measures as many
# world units either way.
_CELL_WIDTH_PIXELS = 60
_CELL_DIAGONAL_UNITS = 1448

_SIZE = re.compile(r"([0-9]+)[xX]([0-9]+)")
_POINT = re.compile(r"([+-]?[0-9]+)[ \t]*,[ \t]*([+-]?[0-9]+)")


class FootprintError(ValueError):
    """A foundation this module can't use."""


def parse_foundation(text: str, where: str) -> tuple[int, int]:
    """Read an art-rules ``Foundation=WxH`` value into a width and a height.

    Spaces and tabs around the value are ignored. ``Custom`` and anything that is
    not two ASCII numbers separated by a single ``x`` or ``X`` cannot be turned
    into a rectangle, so it is refused.
    """
    stripped = text.strip(" \t")
    if stripped.casefold() == "custom":
        raise FootprintError(f"{where}: a custom foundation can't be imported")
    match = _SIZE.fullmatch(stripped)
    if match is None:
        raise FootprintError(f"{where}: expected a foundation such as 3x2, got {text!r}")
    width = int(match.group(1))
    height = int(match.group(2))
    if not 1 <= width <= _MAX_DIMENSION or not 1 <= height <= _MAX_DIMENSION:
        raise FootprintError(f"{where}: a foundation of {width}x{height} is outside 1x1 to 16x16")
    return width, height


def footprint(width: int, height: int, cell: str = "x") -> str:
    """Render OpenRA's ``Building.Footprint`` for a whole rectangle of ``cell``, by default solid ones."""
    return " ".join(cell * width for _ in range(height))


def dimensions(width: int, height: int) -> str:
    """Render the ``Dimensions`` pair the ruleset expects."""
    return f"{width},{height}"


def hit_shape_corners(width: int, height: int) -> tuple[str, str]:
    """Return a rectangle's ``TopLeft`` and ``BottomRight`` in world units."""
    span_x = width * _UNITS_PER_HALF_CELL
    span_y = height * _UNITS_PER_HALF_CELL
    return (f"-{span_x}, -{span_y}", f"{span_x}, {span_y}")


def sprite_offset(width: int, height: int, depth: int | None = None) -> str:
    """Render the sequence ``Offset`` that places a building's image over a foundation of this size.

    The original draws a building from the top corner of its foundation where OpenRA draws it from the centre,
    which lies a quarter of a cell's width across for each cell of width more than depth and an eighth of it
    down for each cell of width and depth. The offset moves the image back by as much, rounded down as
    upstream's are, and gives it as much depth (``Z``) as it rises, or the ``depth`` named.
    """
    across = _CELL_WIDTH_PIXELS * (height - width) // 4
    rise = _CELL_WIDTH_PIXELS * (width + height) // 8
    return f"{across}, {-rise}, {rise if depth is None else depth}"


def parse_point(text: str, where: str) -> tuple[int, int]:
    """Read an art-rules ``X,Y`` position in pixels."""
    match = _POINT.fullmatch(text.strip(" \t"))
    if match is None:
        raise FootprintError(f"{where}: expected a position such as -12,30, got {text!r}")
    return int(match.group(1)), int(match.group(2))


def local_offset(width: int, height: int, point: tuple[int, int]) -> str:
    """Render a point on a building's image as a local offset, forward, right and up, from its centre.

    The original counts the point's pixels from the top corner of the foundation (see ``sprite_offset``). The
    point lies on the wall that faces the viewer, which stands on the foundation's two front edges, as high
    up as it is drawn, so a shot leaves from the wall itself. One drawn below the edge lies on the ground
    there. Forward leads away from the viewer, so whatever is nearer than the centre has a negative one.
    """
    half_cell = Fraction(_CELL_DIAGONAL_UNITS, 4)
    right = Fraction(point[0] * _CELL_DIAGONAL_UNITS, _CELL_WIDTH_PIXELS) - half_cell * (width - height)
    down = Fraction(point[1] * _CELL_DIAGONAL_UNITS * 2, _CELL_WIDTH_PIXELS) - half_cell * (width + height)
    # The edges fall away from the front corner to either side corner, as far back as they go sideways.
    corner = half_cell * (width + height)
    edge = corner - abs(max(-corner, min(corner, right)) - half_cell * (width - height))
    return f"{round(-max(edge, down))},{round(right)},{round(max(edge - down, Fraction(0)))}"
