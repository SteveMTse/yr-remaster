"""Lays out the prototype's scenes: a patch of ground from a terrain template, and a unit or a building
standing on it, as lists of placed frames for `compose.compose`.

The layout is in classic pixels; a scene of art that is `scale` times as large is as many times as large
itself. See docs/design/hd-art.md ("The prototype and its comparison sheet")."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from compose import Drawn, Placed, compose, draw_tile
from tmp_ts import TmpTemplate
from ui_art import Image


@dataclass(frozen=True)
class Window:
    """The part of the scenes' ground that a scene shows, in classic pixels."""

    left: int
    top: int
    width: int
    height: int


# What a still shows, and the colour where there is no ground.
WHOLE = Window(0, 0, 420, 260)
BACKGROUND = (32, 32, 32)
# The ground: a square of GROUND_CELLS by GROUND_CELLS cells, its top corner at GROUND_ORIGIN.
GROUND_CELLS = 6
GROUND_ORIGIN = (150, 20)
# Where the cliff template's top-left lies, and where the subjects stand.
CLIFF_ORIGIN = (300, 90)
INFANTRY_ROW = (90, 130)
INFANTRY_SPACING = 40
BUILDING_POINT = (210, 140)
# What a walk cycle shows: the first man of the row and the ground around him.
WALK = Window(60, 85, 60, 60)


def ground(tiles: TmpTemplate, cliff: TmpTemplate, texels: Sequence[bytes], scale: int) -> list[Placed]:
    """The ground of two templates `scale` times as large as the game's: a diamond of the cells of
    `tiles`, then the cells of `cliff`. Both are drawn with `texels` for their palette entries."""
    drawn = [draw_tile(cell, texels) for cell in tiles.cells if cell is not None]
    if not drawn:
        raise ValueError("the ground needs a template with a tile")

    def placed(tile: Drawn, u: int, v: int, origin: tuple[int, int]) -> Placed:
        x = (u - v) * tiles.tile_width // 2 + origin[0] * scale
        return Placed(tile, x, (u + v) * tiles.tile_height // 2 + origin[1] * scale)

    # Nearer cells have a larger u + v, so they draw later and overlap the ones behind them.
    cells = sorted(
        ((u, v) for u in range(GROUND_CELLS) for v in range(GROUND_CELLS)), key=lambda cell: (sum(cell), cell)
    )
    floor = [placed(drawn[(u + v) % len(drawn)], u, v, GROUND_ORIGIN) for u, v in cells]
    wall = [
        placed(draw_tile(cell, texels), i % cliff.columns, i // cliff.columns, CLIFF_ORIGIN)
        for i, cell in enumerate(cliff.cells)
        if cell is not None
    ]
    return floor + wall


def infantry_scene(base: Sequence[Placed], frames: Sequence[Drawn], scale: int) -> list[Placed]:
    """`base` with the infantry frames standing in a row."""
    x, y = INFANTRY_ROW
    return [*base, *(Placed(f, (x + INFANTRY_SPACING * i) * scale, y * scale) for i, f in enumerate(frames))]


def building_scene(base: Sequence[Placed], building: Drawn, shadow: Drawn, scale: int) -> list[Placed]:
    """`base` with the building's shadow and then the building at one point."""
    x, y = BUILDING_POINT[0] * scale, BUILDING_POINT[1] * scale
    return [*base, Placed(shadow, x, y), Placed(building, x, y)]


def render(placed: Sequence[Placed], scale: int, window: Window = WHOLE) -> Image:
    """The image of the part of the scene in `window`."""
    moved = [Placed(p.drawn, p.x - window.left * scale, p.y - window.top * scale) for p in placed]
    return compose(window.width * scale, window.height * scale, BACKGROUND, moved)
