"""Tests of the prototype's scene layout, with synthetic frames."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from recombine import HdFrame
from scenes import (
    BACKGROUND,
    BUILDING_POINT,
    CLIFF_ORIGIN,
    GROUND_CELLS,
    GROUND_ORIGIN,
    INFANTRY_ROW,
    INFANTRY_SPACING,
    SCENE_HEIGHT,
    SCENE_WIDTH,
    TileArt,
    building_scene,
    ground,
    infantry_scene,
    place_at,
    render,
)


def frame(width: int, height: int, *, offset: tuple[float, float] = (0.0, 0.0)) -> HdFrame:
    return HdFrame(width, height, bytes(width * height * 4), *offset)


def top_left(placed_x: float, placed_y: float, f: HdFrame) -> tuple[float, float]:
    """Where compose puts a frame's top-left for a Placed at this point."""
    return placed_x + f.offset_x - f.width / 2, placed_y + f.offset_y - f.height / 2


def test_place_at_puts_the_top_left_there() -> None:
    """A tile placed at a top-left lands with its top-left there once compose centres it."""
    f = frame(5, 3)
    p = place_at(f, 10.0, 20.0)
    assert top_left(p.x, p.y, f) == (10.0, 20.0)


def test_ground_covers_the_diamond_back_to_front() -> None:
    """Every cell of the square is drawn once, by u + v and then u, and the cliff after them."""
    tile = TileArt(frame(60, 30), 0, 0, 0, 0)
    cliff = [TileArt(frame(60, 40), 2, -10, 1, 2)]
    placed = ground([tile], cliff, 60, 30, 2)
    assert len(placed) == GROUND_CELLS * GROUND_CELLS + 1
    ox, oy = GROUND_ORIGIN
    cells = []
    for p in placed[:-1]:
        left, top = top_left(p.x, p.y, p.frame)
        across, down = int(left / 2 - ox) // 30, int(top / 2 - oy) // 15
        cells.append(((across + down) // 2, (down - across) // 2))
    expected = sorted(
        ((u, v) for u in range(GROUND_CELLS) for v in range(GROUND_CELLS)), key=lambda c: (c[0] + c[1], c[0])
    )
    assert cells == expected
    cx, cy = CLIFF_ORIGIN
    last = placed[-1]
    assert top_left(last.x, last.y, last.frame) == (((1 - 2) * 30 + cx + 2) * 2, ((1 + 2) * 15 + cy - 10) * 2)


def test_ground_cycles_through_the_tiles() -> None:
    """Cell (u, v) uses tile (u + v) modulo the number of tiles, at its own bounds' offset."""
    tiles = [TileArt(frame(60, 30), 0, 0, 0, 0), TileArt(frame(60, 40), 0, -10, 1, 0)]
    placed = ground(tiles, [], 60, 30, 1)
    ox, oy = GROUND_ORIGIN
    # The second drawn cell is (0, 1): u + v = 1, so the second tile, raised by its top of -10.
    second = placed[1]
    assert second.frame is tiles[1].frame
    assert top_left(second.x, second.y, second.frame) == ((0 - 1) * 30 + ox, (0 + 1) * 15 + oy - 10)


def test_ground_needs_a_tile() -> None:
    """With no tiles there is no ground."""
    with pytest.raises(ValueError):
        ground([], [], 60, 30, 1)


def test_infantry_stand_in_a_row() -> None:
    """Infantry frame i stands at its point, spaced along the row, scaled by k."""
    base = ground([TileArt(frame(60, 30), 0, 0, 0, 0)], [], 60, 30, 4)
    frames = [frame(8, 8, offset=(1.0, -2.0)), frame(8, 8)]
    placed = infantry_scene(base, frames, 4)
    assert placed[: len(base)] == base
    assert [(p.x, p.y) for p in placed[len(base) :]] == [
        (INFANTRY_ROW[0] * 4, INFANTRY_ROW[1] * 4),
        ((INFANTRY_ROW[0] + INFANTRY_SPACING) * 4, INFANTRY_ROW[1] * 4),
    ]


def test_building_draws_its_shadow_first() -> None:
    """The shadow goes under the building, both at the building's point."""
    building, shadow = frame(4, 4), frame(6, 2)
    placed = building_scene([], building, shadow, 2)
    assert [(p.frame, p.x, p.y) for p in placed] == [
        (shadow, BUILDING_POINT[0] * 2, BUILDING_POINT[1] * 2),
        (building, BUILDING_POINT[0] * 2, BUILDING_POINT[1] * 2),
    ]


def test_render_is_the_scene_at_scale() -> None:
    """A scene renders at its size times k on its background; k below 1 is refused."""
    image = render([], 2)
    assert (image.width, image.height) == (SCENE_WIDTH * 2, SCENE_HEIGHT * 2)
    assert image.pixels[:4] == bytes((*BACKGROUND, 255))
    with pytest.raises(ValueError):
        render([], 0)
