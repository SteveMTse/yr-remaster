"""Tests of the prototype's scene layout, with synthetic frames."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from compose import Drawn, Placed, draw_frame, draw_tile
from enlarge import Picture, enlarge_sprite
from layers import scale_nearest
from scenes import (
    BACKGROUND,
    BUILDING_POINT,
    CLIFF_ORIGIN,
    GROUND_CELLS,
    GROUND_ORIGIN,
    INFANTRY_ROW,
    INFANTRY_SPACING,
    WHOLE,
    Window,
    building_scene,
    ground,
    infantry_scene,
    render,
)
from shp_ts import ShpFrame
from tmp_ts import TmpTemplate, TmpTile

# Entry 0 shows nothing, and any other is the grey of its number.
TEXELS = [bytes(4), *(bytes((entry, entry, entry, 255)) for entry in range(1, 256))]
FIRST, SECOND, CLIFF = (TmpTile(0, top, 8, 4, bytes([9]) * 32, bytes(32), 0, 0, 0) for top in (0, -1, -2))


def template(*cells: TmpTile | None, columns: int = 1) -> TmpTemplate:
    """A template whose cells are 120 by 60 pixels, twice the game's."""
    return TmpTemplate(columns, len(cells) // columns, 120, 60, cells)


def corner(cell: tuple[int, int], origin: tuple[int, int]) -> tuple[int, int]:
    """Where the corner of a cell (u, v) lies in a scene at twice the game's size, whose cells are 60 by
    30."""
    u, v = cell
    return 2 * ((u - v) * 30 + origin[0]), 2 * ((u + v) * 15 + origin[1])


def test_the_ground_covers_its_square_back_to_front() -> None:
    """Every cell of the square is drawn once, in the order of u + v and then of u, and its tiles take
    turns by u + v."""
    placed = ground(template(FIRST, None, SECOND), template(None), TEXELS, 2)
    cells = sorted(
        ((u, v) for u in range(GROUND_CELLS) for v in range(GROUND_CELLS)), key=lambda c: (c[0] + c[1], c[0])
    )
    tiles = [draw_tile(FIRST, TEXELS), draw_tile(SECOND, TEXELS)]
    assert placed == [Placed(tiles[sum(cell) % 2], *corner(cell, GROUND_ORIGIN)) for cell in cells]


def test_the_cliff_stands_on_the_ground() -> None:
    """The cliff's cells come last, each in its own place of the template."""
    placed = ground(template(FIRST), template(None, None, None, CLIFF, None, FIRST, columns=3), TEXELS, 2)
    assert placed[GROUND_CELLS**2 :] == [
        Placed(draw_tile(CLIFF, TEXELS), *corner((0, 1), CLIFF_ORIGIN)),
        Placed(draw_tile(FIRST, TEXELS), *corner((2, 1), CLIFF_ORIGIN)),
    ]


def test_the_ground_needs_a_tile() -> None:
    """A template of empty cells has nothing to draw."""
    with pytest.raises(ValueError, match="the ground needs a template with a tile"):
        ground(template(None), template(CLIFF), TEXELS, 1)


def drawn(width: int, height: int) -> Drawn:
    """An empty frame whose corner lies at its point."""
    return Drawn(width, height, bytes(width * height * 4), 0, 0)


def test_infantry_stand_in_a_row() -> None:
    """Infantry frame i stands at its point, spaced along the row, scaled."""
    base = [Placed(drawn(60, 30), 1, 2)]
    frames = [drawn(8, 8), drawn(6, 8)]
    assert infantry_scene(base, frames, 4) == [
        *base,
        Placed(frames[0], INFANTRY_ROW[0] * 4, INFANTRY_ROW[1] * 4),
        Placed(frames[1], (INFANTRY_ROW[0] + INFANTRY_SPACING) * 4, INFANTRY_ROW[1] * 4),
    ]


def test_a_building_draws_its_shadow_first() -> None:
    """The shadow goes under the building, both at the building's point."""
    building, shadow = drawn(4, 4), drawn(6, 2)
    assert building_scene([], building, shadow, 2) == [
        Placed(shadow, BUILDING_POINT[0] * 2, BUILDING_POINT[1] * 2),
        Placed(building, BUILDING_POINT[0] * 2, BUILDING_POINT[1] * 2),
    ]


def test_a_scene_is_as_large_as_its_scale() -> None:
    """Without a window, the whole scene shows on its background."""
    image = render([], 2)
    assert (image.width, image.height) == (WHOLE.width * 2, WHOLE.height * 2)
    assert image.pixels == bytes((*BACKGROUND, 255)) * (image.width * image.height)


def test_a_scene_shows_its_window() -> None:
    """A window, in classic pixels, shows its part of the scene and cuts off the rest."""
    inside, outside = Drawn(1, 1, b"\x01\x02\x03\xff", 0, 0), Drawn(1, 1, b"\xff" * 4, 0, 0)
    placed = [Placed(inside, 13, 22), Placed(outside, 15, 22), Placed(outside, 9, 20)]
    image = render(placed, 2, Window(5, 10, 2, 2))
    background = bytes((*BACKGROUND, 255))
    assert (image.width, image.height) == (4, 4)
    assert image.pixels == background * 8 + background * 3 + b"\x01\x02\x03\xff" + background * 4


def test_larger_frames_cover_what_the_classic_ones_do() -> None:
    """Men whose frames only repeat their pixels look like the classic ones, each pixel four times as large,
    whatever the parity of their canvas, their place and their size."""

    def repeated(pictures: Sequence[Picture], scale: int) -> list[bytes]:
        return [scale_nearest(p.entries, p.width, p.height, 1, scale) for p in pictures]

    for canvas in (6, 7):
        men = [
            ShpFrame(canvas, canvas, x, 1, width, 3, bytes(range(1, 3 * width + 1)))
            for x, width in ((0, 3), (1, 3), (1, 4), (2, 4))
        ]
        classic = render(infantry_scene([], [draw_frame(man, TEXELS) for man in men], 1), 1)
        larger = [draw_frame(man, TEXELS) for man in enlarge_sprite(men, 4, repeated)]
        image = render(infantry_scene([], larger, 4), 4)
        assert image.pixels == scale_nearest(classic.pixels, classic.width, classic.height, 4, 4)
