"""Tests of how the prototype draws the game's frames and composes its scenes, on synthetic art."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from colour import classic_remap
from compose import Drawn, Placed, compose, draw_frame, draw_tile, entry_texels
from entries import file_colours
from palette import Palette
from shp_ts import ShpFrame
from tmp_ts import TmpTile
from ui_art import Image

PLAYER = (200, 30, 30)
# Entry i is drawn as (i, i, i), so that a scene shows which entry is where.
TEXELS = [bytes((entry, entry, entry, 255)) for entry in range(256)]


def shown(scene: Image) -> list[list[int]]:
    """The red channel of a scene, row by row."""
    return [
        [scene.pixels[(y * scene.width + x) * 4] for x in range(scene.width)] for y in range(scene.height)
    ]


def drawn(*rows: bytes, left: int = 0, top: int = 0) -> Drawn:
    """A frame of these rows of entries, its corner at (left, top) from its point."""
    return Drawn(len(rows[0]), len(rows), b"".join(TEXELS[e] for row in rows for e in row), left, top)


def test_background() -> None:
    """Compose creates a background of the given colour."""
    assert compose(3, 2, (1, 2, 3), []) == Image(3, 2, bytes([1, 2, 3, 255]) * 6)


def test_a_frame_lies_where_its_corner_says() -> None:
    """A frame's corner is its point and its own offset together."""
    frame = drawn(b"\x05\x06", b"\x07\x08", left=-1, top=1)
    assert shown(compose(4, 4, (0, 0, 0), [Placed(frame, 2, 1)])) == [
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 5, 6, 0],
        [0, 7, 8, 0],
    ]


def test_a_frame_is_clipped_at_every_edge() -> None:
    """The scene shows the part of a frame that lies in it."""
    frame = drawn(bytes([1, 2, 3, 4]), bytes([5, 6, 7, 8]), bytes([9, 10, 11, 12]), bytes([13, 14, 15, 16]))
    assert shown(compose(2, 2, (0, 0, 0), [Placed(frame, -1, -1)])) == [[6, 7], [10, 11]]


def test_alpha_blend() -> None:
    """A texel is blended over what is there by its alpha, and rounded to the nearest level."""
    frame = Drawn(1, 1, bytes([255, 0, 0, 140]), 0, 0)
    assert compose(1, 1, (0, 4, 100), [Placed(frame, 0, 0)]).pixels == bytes([140, 2, 45, 255])


def test_a_transparent_texel_leaves_the_scene() -> None:
    """Nothing is drawn where a texel's alpha is 0."""
    frame = Drawn(1, 1, bytes([50, 50, 50, 0]), 0, 0)
    assert compose(1, 1, (1, 2, 3), [Placed(frame, 0, 0)]).pixels == bytes([1, 2, 3, 255])


def test_frames_are_drawn_in_order() -> None:
    """A later frame covers an earlier one."""
    placed = [Placed(drawn(b"\x05"), 0, 0), Placed(drawn(b"\x06"), 0, 0)]
    assert shown(compose(1, 1, (0, 0, 0), placed)) == [[6]]


def test_what_the_game_draws_for_each_entry() -> None:
    """Nothing is transparent, shadow darkens as the engine's does, a player's entry takes the player's
    colour, and any other has its palette's, even if it has another in another theatre."""
    temperate = Palette(tuple((entry, 255 - entry, 7) for entry in range(256)))
    snow = Palette((*temperate.colours[:208], (1, 2, 3), *temperate.colours[209:]))
    colours = file_colours([temperate, snow], remap=frozenset({16}), shadow=frozenset({1}))
    texels = entry_texels(colours, PLAYER)
    assert len(texels) == 256
    assert [tuple(texels[entry]) for entry in (0, 1, 16, 40, 208)] == [
        (0, 0, 0, 0),
        (0, 0, 0, 140),
        (*classic_remap((16, 239, 7), PLAYER), 255),
        (40, 215, 7, 255),
        (208, 47, 7, 255),
    ]


def test_a_sprites_frame_is_centred_as_the_engine_centres_it() -> None:
    """A frame two pixels right and one down on a canvas of 8 by 6, whose middle is the sprite's point."""
    frame = draw_frame(ShpFrame(8, 6, 2, 1, 2, 1, bytes([5, 6])), TEXELS)
    assert frame == drawn(b"\x05\x06", left=-2, top=-2)


def test_a_tile_lies_from_its_cells_corner() -> None:
    """A tile whose extra image sticks out begins left of and above its cell."""
    tile = TmpTile(-1, -2, 2, 1, bytes([5, 6]), bytes(2), 0, 0, 0)
    assert draw_tile(tile, TEXELS) == drawn(b"\x05\x06", left=-1, top=-2)
