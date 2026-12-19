"""Pure helpers that turn a building's art-rules size into OpenRA rules values."""

from __future__ import annotations

import re

_UNITS_PER_HALF_CELL = 512
# No building is this many cells across: a bigger foundation is a typo, not a size.
_MAX_DIMENSION = 16
# A cell is a diamond this many pixels wide and half as high.
_CELL_WIDTH_PIXELS = 60

_SIZE = re.compile(r"([0-9]+)[xX]([0-9]+)")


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


def footprint(width: int, height: int) -> str:
    """Render OpenRA's ``Building.Footprint`` for a whole rectangle."""
    return " ".join("x" * width for _ in range(height))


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
