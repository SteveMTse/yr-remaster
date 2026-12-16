"""Tests of the prototype's scene composer and its classic and HD player colour, on synthetic art."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from colour import HueBand, classic_remap, shift_for_player
from compose import Placed, classic_rgba, compose, tint_for_player
from palette import Palette
from recombine import SHADOW_ALPHA, HdFrame

# Index i is the colour (i, 255 - i, 7).
PALETTE = Palette(tuple((i, 255 - i, 7) for i in range(256)))
GREEN = HueBand(1 / 3, 0.02)
PLAYER = (200, 30, 30)


def pixel(image_pixels: bytes, width: int, x: int, y: int) -> tuple[int, ...]:
    """The RGBA of pixel (x, y) of an image `width` pixels wide."""
    p = (y * width + x) * 4
    return tuple(image_pixels[p : p + 4])


def test_background() -> None:
    """Compose creates a background of the given colour."""
    res = compose(3, 2, (1, 2, 3), [])
    assert res.width == 3
    assert res.height == 2
    assert res.pixels == bytes([1, 2, 3, 255]) * 6


def test_frame_centred_on_its_point() -> None:
    """A frame is centred on its placed coordinates."""
    frame = HdFrame(2, 2, bytes([9, 9, 9, 255] * 4), 0, 0)
    scene = compose(4, 4, (0, 0, 0), [Placed(frame, 2, 2)])
    assert pixel(scene.pixels, 4, 1, 1) == (9, 9, 9, 255)
    assert pixel(scene.pixels, 4, 2, 1) == (9, 9, 9, 255)
    assert pixel(scene.pixels, 4, 1, 2) == (9, 9, 9, 255)
    assert pixel(scene.pixels, 4, 2, 2) == (9, 9, 9, 255)
    assert pixel(scene.pixels, 4, 0, 0) == (0, 0, 0, 255)
    assert pixel(scene.pixels, 4, 3, 3) == (0, 0, 0, 255)


def test_offset_moves_the_frame() -> None:
    """Frame offsets shift the drawing position."""
    frame = HdFrame(1, 1, bytes([9, 9, 9, 255]), 1.0, -1.0)
    scene = compose(4, 4, (0, 0, 0), [Placed(frame, 1.5, 2.5)])
    assert pixel(scene.pixels, 4, 2, 1) == (9, 9, 9, 255)


def test_alpha_blend() -> None:
    """Alpha blending works correctly."""
    frame = HdFrame(1, 1, bytes([255, 0, 0, 140]), 0, 0)
    scene = compose(1, 1, (0, 0, 100), [Placed(frame, 0.5, 0.5)])
    assert pixel(scene.pixels, 1, 0, 0) == (140, 0, 45, 255)


def test_transparent_texel_leaves_scene() -> None:
    """Transparent texels do not affect the scene."""
    frame = HdFrame(1, 1, bytes([50, 50, 50, 0]), 0, 0)
    scene = compose(1, 1, (0, 0, 0), [Placed(frame, 0.5, 0.5)])
    assert pixel(scene.pixels, 1, 0, 0) == (0, 0, 0, 255)


def test_frames_draw_in_order() -> None:
    """Multiple frames are drawn in the order they are provided."""
    f1 = HdFrame(1, 1, bytes([255, 0, 0, 255]), 0, 0)
    f2 = HdFrame(1, 1, bytes([0, 0, 255, 255]), 0, 0)
    scene = compose(1, 1, (0, 0, 0), [Placed(f1, 0.5, 0.5), Placed(f2, 0.5, 0.5)])
    assert pixel(scene.pixels, 1, 0, 0) == (0, 0, 255, 255)


def test_clipped_at_the_edge() -> None:
    """Frames are clipped at the scene boundaries."""
    frame = HdFrame(3, 3, bytes([10, 20, 30, 255] * 9), 0, 0)
    scene = compose(2, 2, (0, 0, 0), [Placed(frame, 0, 0)])
    assert pixel(scene.pixels, 2, 0, 0) == (10, 20, 30, 255)


def test_classic_rgba() -> None:
    """Classic RGBA conversion with remap and shadow."""
    indices = bytes([0, 1, 16, 40])
    remap = frozenset({16})
    shadow = frozenset({1})
    res = classic_rgba(indices, PALETTE, remap=remap, shadow=shadow, player=PLAYER)
    assert pixel(res, 4, 0, 0) == (0, 0, 0, 0)
    assert pixel(res, 4, 1, 0) == (0, 0, 0, SHADOW_ALPHA)
    assert pixel(res, 4, 2, 0) == (*classic_remap((16, 239, 7), PLAYER), 255)
    assert pixel(res, 4, 3, 0) == (40, 215, 7, 255)


def test_tint_for_player() -> None:
    """Tinting applies correctly to opaque texels."""
    rgba = bytes([0, 255, 0, 255, 0, 255, 0, 140, 1, 2, 3, 0])
    res = tint_for_player(rgba, GREEN, PLAYER)
    assert pixel(res, 4, 0, 0) == (*shift_for_player((0, 255, 0), GREEN, PLAYER), 255)
    assert pixel(res, 4, 1, 0) == (0, 255, 0, 140)
    assert pixel(res, 4, 2, 0) == (1, 2, 3, 0)


def test_tint_keeps_length() -> None:
    """Tinting preserves the input length."""
    assert tint_for_player(b"", GREEN, PLAYER) == b""
