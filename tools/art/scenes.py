"""Lays out the prototype's scenes: a patch of ground from a terrain template, and a unit or a
building standing on it, as lists of placed frames for `compose.compose`.

All positions are in classic pixels times the scale `k`. See docs/design/hd-art.md ("The prototype
and its comparison sheet").
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from compose import Placed, compose
from recombine import HdFrame
from ui_art import Image

# A scene's size in classic pixels, and its background.
SCENE_WIDTH = 420
SCENE_HEIGHT = 260
BACKGROUND = (32, 32, 32)
# The ground: a square of GROUND_CELLS by GROUND_CELLS cells, its top corner at GROUND_ORIGIN.
GROUND_CELLS = 6
GROUND_ORIGIN = (150, 20)
# Where the cliff template's top-left lies, and where the subjects stand.
CLIFF_ORIGIN = (300, 90)
INFANTRY_ROW = (90, 130)
INFANTRY_SPACING = 40
BUILDING_POINT = (210, 140)


@dataclass(frozen=True)
class TileArt:
    """A terrain tile's HD frame and where it goes: `left`, `top` is its bounds' top-left relative to
    its cell's top-left, and `u`, `v` its cell's column and row in its template, in classic pixels
    and cells."""

    frame: HdFrame
    left: int
    top: int
    u: int
    v: int


def place_at(frame: HdFrame, left: float, top: float) -> Placed:
    """`frame` placed with its top-left at (`left`, `top`); a tile's frame has offsets of 0."""
    return Placed(frame, left + frame.width / 2, top + frame.height / 2)


def ground(
    tiles: Sequence[TileArt], cliff: Sequence[TileArt], tile_width: int, tile_height: int, k: int
) -> list[Placed]:
    """The ground at scale `k`: a diamond of the template's tiles, then the cliff's cells."""
    if not tiles:
        raise ValueError("the ground needs at least one tile")
    hw, hh = tile_width // 2, tile_height // 2
    ox, oy = GROUND_ORIGIN
    # Nearer cells have a larger u + v, so they draw later and overlap the ones behind them.
    cells = [(u, v) for u in range(GROUND_CELLS) for v in range(GROUND_CELLS)]
    cells.sort(key=lambda cell: (cell[0] + cell[1], cell[0]))
    placed: list[Placed] = []
    for u, v in cells:
        t = tiles[(u + v) % len(tiles)]
        left = ((u - v) * hw + ox + t.left) * k
        top = ((u + v) * hh + oy + t.top) * k
        placed.append(place_at(t.frame, left, top))
    cx, cy = CLIFF_ORIGIN
    for c in cliff:
        left = ((c.u - c.v) * hw + cx + c.left) * k
        top = ((c.u + c.v) * hh + cy + c.top) * k
        placed.append(place_at(c.frame, left, top))
    return placed


def infantry_scene(base: Sequence[Placed], frames: Sequence[HdFrame], k: int) -> list[Placed]:
    """`base` with the infantry frames standing in a row."""
    placed = list(base)
    for i, frame in enumerate(frames):
        placed.append(Placed(frame, (INFANTRY_ROW[0] + INFANTRY_SPACING * i) * k, INFANTRY_ROW[1] * k))
    return placed


def building_scene(base: Sequence[Placed], building: HdFrame, shadow: HdFrame, k: int) -> list[Placed]:
    """`base` with the building's shadow and then the building at one point."""
    x, y = BUILDING_POINT[0] * k, BUILDING_POINT[1] * k
    placed = list(base)
    placed.append(Placed(shadow, x, y))
    placed.append(Placed(building, x, y))
    return placed


def render(placed: Sequence[Placed], k: int) -> Image:
    """The scene's image at scale `k`."""
    if k < 1:
        raise ValueError(f"scene scale must be at least 1, got {k}")
    return compose(SCENE_WIDTH * k, SCENE_HEIGHT * k, BACKGROUND, placed)
