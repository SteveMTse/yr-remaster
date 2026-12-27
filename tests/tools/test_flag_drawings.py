"""Checks the flags that tools/import/flag_drawings.py draws from their geometry
(docs/design/china-side.md)."""

from __future__ import annotations

import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import flag_drawings
from flag_drawings import RED, YELLOW, FlagDrawingError

Pixel = tuple[int, int, int, int]


def _pixel(pixels: bytes, width: int, x: int, y: int) -> Pixel:
    start = (y * width + x) * 4
    red, green, blue, alpha = pixels[start : start + 4]
    return red, green, blue, alpha


def test_a_star_has_ten_corners_alternating_between_its_two_radii() -> None:
    """The points lie on the outer radius, the notches between them on the inner one."""
    corners = flag_drawings.star((0.0, 0.0), 10.0, 0.0)
    assert len(corners) == 10
    distances = [math.hypot(x, y) for x, y in corners]
    assert all(distance == pytest.approx(10.0) for distance in distances[0::2])
    assert all(distance == pytest.approx(10.0 * flag_drawings.INNER_RATIO) for distance in distances[1::2])
    assert corners[0] == pytest.approx((10.0, 0.0))


def test_a_points_edges_lie_on_one_line_with_the_next_points() -> None:
    """The inner radius is where two points' edges cross: point, notch and the point after next line up."""
    corners = flag_drawings.star((0.0, 0.0), 1.0, 0.0)
    (ax, ay), (bx, by), (cx, cy) = corners[0], corners[1], corners[4]
    assert (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) == pytest.approx(0.0, abs=1e-9)


def test_inside_follows_the_even_odd_rule() -> None:
    """A square's middle is inside it and a point beyond it is not."""
    square = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
    assert flag_drawings.inside(square, 1.0, 1.0)
    assert not flag_drawings.inside(square, 3.0, 1.0)
    star = flag_drawings.star((0.0, 0.0), 1.0, -math.pi / 2)
    assert flag_drawings.inside(star, 0.0, 0.0)
    assert not flag_drawings.inside(star, 0.0, 0.9)


def test_each_small_star_points_at_the_large_stars_centre() -> None:
    """The first corner of each small star, its aimed point, lies on the line from its centre to the
    large one."""
    stars = flag_drawings.china_stars(1.0)
    (large_x, large_y), _ = flag_drawings.LARGE_STAR
    for corners, ((x, y), _) in zip(stars[1:], flag_drawings.SMALL_STARS, strict=True):
        tip_x, tip_y = corners[0]
        assert math.atan2(tip_y - y, tip_x - x) == pytest.approx(math.atan2(large_y - y, large_x - x))
    assert stars[0][0] == pytest.approx((5.0, 2.0))


def test_chinas_flag_is_red_with_yellow_stars_where_the_grid_puts_them() -> None:
    """At 180 by 120, a grid unit is 6 pixels: the pixels at the large and the first small star's centres are
    yellow, the corners and the right half are red, and every pixel is opaque."""
    width, height = 180, 120
    pixels = flag_drawings.draw("china", width, height)
    assert len(pixels) == width * height * 4
    assert _pixel(pixels, width, 30, 30) == (*YELLOW, 255)
    assert _pixel(pixels, width, 60, 12) == (*YELLOW, 255)
    for x, y in ((0, 0), (179, 0), (0, 119), (179, 119), (120, 60)):
        assert _pixel(pixels, width, x, y) == (*RED, 255)
    assert all(pixels[index] == 255 for index in range(3, len(pixels), 4))


def test_a_pixel_on_a_stars_edge_blends_the_two_colours() -> None:
    """Some pixel of the lobby-sized flag is neither pure red nor pure yellow: the stars' edges are smooth."""
    width, height = 45, 21
    pixels = flag_drawings.draw("china", width, height)
    colours = {_pixel(pixels, width, x, y)[:3] for y in range(height) for x in range(width)}
    assert RED in colours
    assert YELLOW in colours
    assert colours - {RED, YELLOW}


def test_a_flag_wider_than_three_by_two_keeps_its_stars_and_widens_its_field() -> None:
    """The stars scale with the height alone, so a wider flag of the same height has the same left part."""
    narrow = flag_drawings.draw("china", 30, 20)
    wide = flag_drawings.draw("china", 45, 20)
    for y in range(20):
        for x in range(30):
            assert _pixel(narrow, 30, x, y) == _pixel(wide, 45, x, y)


@pytest.mark.parametrize(
    ("name", "width", "height", "fault"),
    [
        ("mars", 45, 21, "no flag drawing is called 'mars'"),
        ("china", 0, 21, "smaller than one pixel"),
        ("china", 45, 0, "smaller than one pixel"),
    ],
    ids=["unknown", "no width", "no height"],
)
def test_a_flag_that_cant_be_drawn_is_refused(name: str, width: int, height: int, fault: str) -> None:
    """Only listed drawings are drawn, at a size of at least one pixel."""
    with pytest.raises(FlagDrawingError, match=fault):
        flag_drawings.draw(name, width, height)
