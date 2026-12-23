"""Tests of the larger sprites and templates: where the engine draws them, and how their outlines meet."""

from __future__ import annotations

import math
import pathlib
import random
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

from enlarge import Picture, Upscaler, enlarge_sprite, enlarge_template
from hd_methods import scale2x
from layers import scale_nearest
from shp_ts import ShpFrame, read_shp, write_shp
from tmp_ts import TmpTemplate, TmpTile, read_tmp, write_tmp


def art(*rows: str) -> bytes:
    """Rows of palette entries, a digit each, with a dot for nothing."""
    return bytes(0 if entry == "." else int(entry) for row in rows for entry in row)


def repeated(pictures: Sequence[Picture], scale: int) -> list[bytes]:
    """Stands in for an upscaler: repeats each pixel."""
    return [scale_nearest(p.entries, p.width, p.height, 1, scale) for p in pictures]


class Painter:
    """Stands in for an upscaler that leaves no pixel empty: fills each picture with 9, and keeps what it
    got."""

    def __init__(self) -> None:
        self.got: list[Picture] = []

    def __call__(self, pictures: Sequence[Picture], scale: int) -> list[bytes]:
        self.got.extend(pictures)
        return [bytes([9]) * (p.width * p.height * scale**2) for p in pictures]


# Sprites ---------------------------------------------------------------------


def loaded(canvas: int, start: int, size: int) -> tuple[int, int]:
    """The size and the offset that the engine's loader gives a frame along one axis (ShpTSLoader.cs): an odd
    size grows by an empty pixel, and the offset is how far the frame's middle lies from the canvas's, cut to
    a whole pixel."""
    even = size + size % 2
    return even, start + math.trunc((even - canvas) / 2)


@pytest.mark.parametrize("scale", [2, 3, 4])
@pytest.mark.parametrize("canvas", [6, 7])
def test_a_larger_frame_covers_what_the_classic_one_does(canvas: int, scale: int) -> None:
    """The engine loads every larger frame with `scale` times the classic one's size and offset, so that it
    draws both over the same pixels of the world. This tries every place and size of a frame, on an even and
    an odd canvas."""
    for size in range(1, canvas + 1):
        for start in range(canvas - size + 1):
            [frame] = enlarge_sprite(
                [ShpFrame(canvas, canvas + 1, start, start, size, size, bytes([5]) * size**2)],
                scale,
                repeated,
            )
            across = loaded(frame.canvas_width, frame.x, frame.width)
            down = loaded(frame.canvas_height, frame.y, frame.height)
            assert across == tuple(scale * n for n in loaded(canvas, start, size))
            assert down == tuple(scale * n for n in loaded(canvas + 1, start, size))
            assert 0 <= frame.x <= frame.canvas_width - frame.width
            assert 0 <= frame.y <= frame.canvas_height - frame.height
            assert read_shp(write_shp([frame])) == [frame]


def test_a_sprites_frames_keep_their_order_and_one_canvas() -> None:
    """An empty frame stays an empty one, in its place, and an odd size grows by an empty classic pixel. The
    canvas of 5 by 4 grows to 8 by 6 before it is made larger, and the engine draws the first frame from a
    pixel left of the middle of both."""
    frames = [
        ShpFrame(5, 4, 1, 0, 2, 1, art("12")),
        ShpFrame(5, 4, 0, 0, 0, 0, b""),
        ShpFrame(5, 4, 0, 3, 1, 1, art("3")),
    ]
    assert enlarge_sprite(frames, 2, repeated) == [
        ShpFrame(16, 12, 6, 2, 4, 4, art("1122", "1122", "....", "....")),
        ShpFrame(16, 12, 4, 2, 0, 0, b""),
        ShpFrame(16, 12, 4, 8, 4, 4, art("33..", "33..", "....", "....")),
    ]


def test_a_sprites_outline_is_the_upscalers() -> None:
    """The upscaler sees a sprite's frame as it is, and draws its outline."""
    painter = Painter()
    [frame] = enlarge_sprite([ShpFrame(4, 2, 0, 0, 4, 2, art("5.65", "5.65"))], 2, painter)
    assert painter.got == [Picture(art("5.65", "5.65"), 4, 2)]
    assert frame.pixels == art("99999999") * 4


def test_the_upscaler_sees_the_empty_canvas_beside_a_frame() -> None:
    """A row or a column of it on each side of the data where the canvas goes on. What the upscaler paints
    there is cut off again."""
    painter = Painter()
    frames = [
        ShpFrame(6, 4, 1, 0, 2, 1, art("12")),
        ShpFrame(6, 4, 4, 2, 2, 2, art("34", "56")),
        ShpFrame(6, 4, 0, 0, 0, 0, b""),
        ShpFrame(6, 4, 2, 1, 2, 2, art("78", "87")),
    ]
    larger = enlarge_sprite(frames, 2, painter)
    assert painter.got == [
        Picture(art(".12.", "...."), 4, 2),
        Picture(art("...", ".34", ".56"), 3, 3),
        Picture(b"", 0, 0),
        Picture(art("....", ".78.", ".87.", "...."), 4, 4),
    ]
    assert [(frame.width, frame.height) for frame in larger] == [(4, 4), (4, 4), (0, 0), (4, 4)]
    painted = art("9999") * 4
    assert [frame.pixels for frame in larger] == [art("9999") * 2 + bytes(8), painted, b"", painted]


# A round head on a canvas of 8 by 6, which touches no edge of it.
HEAD = ("........", "..5555..", ".555555.", ".555555.", "..5555..", "........")


def cropped(rows: Sequence[str], left: int, top: int, right: int, bottom: int) -> ShpFrame:
    """The frame of these rows of a canvas whose data leaves out so many of them on each side."""
    width, height = len(rows[0]), len(rows)
    data = [row[left : width - right] for row in rows[top : height - bottom]]
    return ShpFrame(width, height, left, top, width - left - right, height - top - bottom, art(*data))


def drawn(frame: ShpFrame) -> set[tuple[int, int]]:
    """The pixels of its canvas that a frame draws."""
    width = frame.width
    return {(frame.x + p % width, frame.y + p // width) for p, entry in enumerate(frame.pixels) if entry}


@pytest.mark.parametrize("scale", [2, 4])
def test_a_sprites_outline_is_the_same_however_it_is_cropped(scale: int) -> None:
    """Two frames of one animation may have the same head and yet other data around it, so Scale2x has to
    round it as it would on the whole canvas."""
    [whole] = enlarge_sprite([cropped(HEAD, 0, 0, 0, 0)], scale, scale2x)
    crops = [
        cropped(HEAD, left, top, right, bottom)
        for left in (0, 1)
        for top in (0, 1)
        for right in (0, 1)
        for bottom in (0, 1)
    ]
    assert len(drawn(whole)) < 20 * scale**2, "Scale2x takes the head's corners off"
    assert [drawn(frame) for frame in enlarge_sprite(crops, scale, scale2x)] == [drawn(whole)] * 16


def test_a_picture_that_fills_its_canvas_keeps_its_corners() -> None:
    """Nothing lies beside a cameo, so there is nothing to round it with."""
    [cameo] = enlarge_sprite([ShpFrame(6, 4, 0, 0, 6, 4, bytes([7]) * 24)], 4, scale2x)
    assert 0 not in cameo.pixels


def test_a_wall_keeps_its_outline() -> None:
    """With hard edges the outline is the classic one, pixel for pixel, and the upscaler sees no hole in
    what it gets: a pixel of nothing has its nearest pixel's entry."""
    painter = Painter()
    wall = ShpFrame(4, 2, 0, 0, 4, 2, art("5.65", "5.65"))
    [frame] = enlarge_sprite([wall], 2, painter, hard_edges=True)
    assert painter.got == [Picture(art("5565", "5565"), 4, 2)]
    assert frame.pixels == art("99..9999") * 4


def test_a_wall_keeps_its_corners_inside_its_canvas() -> None:
    """The empty canvas beside it is filled as its holes are. Otherwise an upscaler would round the corners
    off, and leave a gap to the next wall."""
    wall = ShpFrame(6, 6, 2, 2, 2, 2, art("55", "55"))
    [frame] = enlarge_sprite([wall], 2, scale2x, hard_edges=True)
    assert frame.pixels == art("5555") * 4


def _neighbour_or_own(p: Picture, x: int, y: int, own: int) -> int:
    """The entry at `x`, `y` of the picture, or `own` where there is none or it is nothing."""
    return (p.entries[y * p.width + x] if x < p.width and y < p.height else 0) or own


def towards_the_right_and_down(pictures: Sequence[Picture], scale: int) -> list[bytes]:
    """Stands in for an upscaler that mixes each pixel with what lies beside it and below it. Of a
    classic pixel's larger ones, the lower half take the entry of its neighbour below, the upper right
    quarter that of its neighbour on the right, and the rest its own, as do those that have no such
    neighbour."""
    half = scale // 2
    larger = []
    for p in pictures:
        made = bytearray()
        for y in range(p.height):
            for row in range(scale):
                for x in range(p.width):
                    own = p.entries[y * p.width + x]
                    if row >= half:
                        made += bytes([_neighbour_or_own(p, x, y + 1, own)]) * scale
                    else:
                        made += bytes([own]) * half + bytes([_neighbour_or_own(p, x + 1, y, own)]) * (
                            scale - half
                        )
        larger.append(bytes(made))
    return larger


@pytest.mark.parametrize(("step", "upper"), [((2, 0), "12213444"), ((-2, 0), "12233443")])
def test_a_piece_of_a_deck_meets_its_neighbours_as_the_deck_shows_them(
    step: tuple[int, int], upper: str
) -> None:
    """Where the piece shows in its deck, its edges take what lies beyond them there, its neighbour's
    pixels; what a later piece draws over, and a deck's last piece shows, is the piece's own."""
    piece = ShpFrame(10, 2, 3, 0, 4, 2, art("1234", "1234"))

    [alone] = enlarge_sprite([piece], 2, towards_the_right_and_down, hard_edges=True)
    [in_deck] = enlarge_sprite([piece], 2, towards_the_right_and_down, hard_edges=True, steps={0: step})

    assert alone.pixels == art("12233444", "11223344") * 2
    assert in_deck.pixels == art(upper, "11223344") * 2


@pytest.mark.parametrize("scale", [2, 4])
@pytest.mark.parametrize(
    ("step", "pixels"),
    [
        ((2, 1), ("12233444", "55661122", "56617888", "55667788")),
        ((-2, 1), ("12233447", "33447788", "56677888", "55667788")),
    ],
)
def test_a_piece_takes_from_its_deck_the_rows_where_it_lies_there(
    step: tuple[int, int], pixels: tuple[str, ...], scale: int
) -> None:
    """A step that leads down as well as across, as every step on an isometric grid does: each row of
    the piece takes the deck's rows where that row of it lies, and the part of its second row that the
    next piece covers stays its own."""
    piece = ShpFrame(4, 2, 0, 0, 4, 2, art("1234", "5678"))

    [alone] = enlarge_sprite([piece], scale, towards_the_right_and_down)
    [in_deck] = enlarge_sprite([piece], scale, towards_the_right_and_down, steps={0: step})

    assert alone.pixels == scale_nearest(
        art("12233444", "55667788", "56677888", "55667788"), 8, 4, 1, scale // 2
    )
    assert in_deck.pixels == scale_nearest(art(*pixels), 8, 4, 1, scale // 2)


@pytest.mark.parametrize(
    ("piece", "step", "deck"),
    [
        (
            ShpFrame(3, 1, 0, 0, 2, 1, art("12")),
            (1, 0),
            Picture(art("........", ".111112.", "........"), 8, 3),
        ),
        (
            ShpFrame(1, 3, 0, 0, 1, 2, art("1", "2")),
            (0, 1),
            Picture(art("...", ".1.", ".1.", ".1.", ".1.", ".1.", ".2.", "..."), 3, 8),
        ),
        (
            ShpFrame(3, 1, 0, 0, 3, 1, art(".12")),
            (1, 0),
            Picture(art(".........", "..111112.", "........."), 9, 3),
        ),
        (
            ShpFrame(7, 1, 0, 0, 7, 1, art("1.....2")),
            (2, 0),
            Picture(art("." * 21, ".1.1.1.1.1.1.1.2.2.2.", "." * 21), 21, 3),
        ),
        (
            ShpFrame(1, 1, 0, 0, 1, 1, art("1")),
            (1, 0),
            Picture(art(".......", ".11111.", "......."), 7, 3),
        ),
        (
            ShpFrame(6, 1, 0, 0, 6, 1, art("1....2")),
            (2, 0),
            Picture(art("." * 20, ".1.1.1212121212.2.2.", "." * 20), 20, 3),
        ),
        (
            ShpFrame(9, 1, 0, 0, 9, 1, art("1.1.....2")),
            (2, 0),
            Picture(art("." * 27, ".1.1.1.1.1.1.1.1.1.1.2.2.2.", "." * 27), 27, 3),
        ),
        (
            ShpFrame(7, 4, 0, 0, 7, 4, art("1......", ".......", ".....2.", ".......")),
            (2, 1),
            Picture(
                art(
                    ".....................",
                    ".1...................",
                    "...1.................",
                    ".....12..............",
                    ".......12............",
                    ".........12..........",
                    "...........12........",
                    ".............12......",
                    "................2....",
                    "..................2..",
                    ".....................",
                    ".....................",
                ),
                21,
                12,
            ),
        ),
        (
            ShpFrame(9, 1, 0, 0, 9, 1, art("1.......2")),
            (2, 0),
            Picture(art("." * 27, ".1.1.1.1.1.1.1.1.1.2.2.2.2.", "." * 27), 27, 3),
        ),
        (
            ShpFrame(7, 4, 0, 0, 7, 4, art(".......", "1......", ".......", "......2")),
            (2, 1),
            Picture(
                art(
                    ".....................",
                    ".....................",
                    ".1...................",
                    "...1.................",
                    ".....1.2.............",
                    ".......1.2...........",
                    ".........1.2.........",
                    "...........1.2.......",
                    ".............1.2.....",
                    ".................2...",
                    "...................2.",
                    ".....................",
                ),
                21,
                12,
            ),
        ),
        (
            ShpFrame(6, 5, 0, 0, 6, 5, art(".....1", "......", "......", "......", "2.....")),
            (-2, 1),
            Picture(
                art(
                    "....................",
                    "..................1.",
                    "................1...",
                    "..............1.....",
                    "............1.......",
                    "..........1..2......",
                    "........1..2........",
                    "......1..2..........",
                    ".......2............",
                    ".....2..............",
                    "...2................",
                    ".2..................",
                    "....................",
                ),
                20,
                13,
            ),
        ),
    ],
)
def test_the_upscaler_sees_a_pieces_deck_after_the_frames(
    piece: ShpFrame, step: tuple[int, int], deck: Picture
) -> None:
    """Copies on either side of the piece, each a step on from the one before it and drawn over it where
    it draws, as the engine lays a deck, with a pixel of nothing around them all: at least two, also where
    the second doesn't reach the piece, and out to the farthest copy that still draws on the piece or
    beside it, across or diagonally, past one that doesn't, from below or, as in the last case, from above."""
    painter = Painter()
    other = ShpFrame(3, 1, 0, 0, 1, 1, art("5"))

    enlarge_sprite([other, piece], 2, painter, steps={1: step})

    assert painter.got[2:] == [deck]
    assert len(painter.got) == 3


def test_a_piece_takes_from_its_deck_only_what_it_draws_and_no_later_copy_draws_over() -> None:
    """Holes cover nothing: where the next copy has one, the piece shows, and meets its neighbours as the
    deck shows them; where that copy draws, the piece keeps its own pixels, and its own holes stay
    holes."""
    piece = ShpFrame(3, 1, 0, 0, 3, 1, art(".12"))

    [alone] = enlarge_sprite([piece], 2, towards_the_right_and_down, hard_edges=True)
    [in_deck] = enlarge_sprite([piece], 2, towards_the_right_and_down, hard_edges=True, steps={0: (1, 0)})

    assert alone.pixels == art("..1222..", "..1122..", "........", "........")
    assert in_deck.pixels == art("..1122..", "..1122..", "........", "........")


@pytest.mark.parametrize("piece", [ShpFrame(3, 1, 0, 0, 2, 1, art("12")), ShpFrame(3, 1, 0, 0, 0, 0, b"")])
def test_a_deck_whose_pieces_lie_on_one_another_is_refused(piece: ShpFrame) -> None:
    """Its step leads nowhere, so no copy of the piece would lie beside it, whether the piece draws or
    not."""
    with pytest.raises(ValueError, match="on one another"):
        enlarge_sprite([piece], 2, repeated, steps={0: (0, 0)})


def test_the_decks_come_in_frame_order() -> None:
    """Whatever order the steps are in, as the caller tells the upscaler's pictures apart by it."""
    painter = Painter()
    pieces = [ShpFrame(3, 1, 0, 0, 1, 1, art("5")), ShpFrame(3, 1, 0, 0, 1, 1, art("6"))]

    enlarge_sprite(pieces, 2, painter, steps={1: (1, 0), 0: (1, 0)})

    assert [set(p.entries) - {0} for p in painter.got[2:]] == [{5}, {6}]


def test_with_hard_edges_a_pieces_deck_has_no_holes() -> None:
    """As the frame's own picture: no edge of the deck mixes with nothing."""
    painter = Painter()
    piece = ShpFrame(3, 1, 0, 0, 2, 1, art("12"))

    enlarge_sprite([piece], 2, painter, hard_edges=True, steps={0: (1, 0)})

    assert 0 not in painter.got[1].entries


def test_an_empty_piece_has_an_empty_deck() -> None:
    empty = ShpFrame(4, 4, 0, 0, 0, 0, b"")
    painter = Painter()

    assert enlarge_sprite([empty], 2, painter, steps={0: (1, 0)}) == enlarge_sprite([empty], 2, repeated)
    assert painter.got == [Picture(b"", 0, 0)] * 2


SHADOW = {1}
CORNERS = [
    ("5555....", "555.....", "55......", "5.......", "........"),
    ("........", "5.......", "55......", "555.....", "5555...."),
    ("..5.....", ".555....", "55555...", ".555....", "..5....."),
]


def trimmed(frame: ShpFrame) -> ShpFrame:
    """The frame with only the part of its data that something is drawn in, as the game's files have it."""
    places = drawn(frame)
    left, right = min(x for x, _ in places), max(x for x, _ in places) + 1
    top, bottom = min(y for _, y in places), max(y for _, y in places) + 1
    rows = [
        frame.pixels[(y - frame.y) * frame.width + left - frame.x :][: right - left]
        for y in range(top, bottom)
    ]
    return replace(frame, x=left, y=top, width=right - left, height=bottom - top, pixels=b"".join(rows))


def with_shadow(*rows: str) -> list[ShpFrame]:
    """A drawing and a shadow that takes the rest of its rectangle."""
    body = art(*rows)
    return [
        ShpFrame(12, 9, 1, 1, len(rows[0]), len(rows), pixels)
        for pixels in (body, bytes(int(not entry) for entry in body))
    ]


@pytest.mark.parametrize("rows", CORNERS)
@pytest.mark.parametrize("scale", [2, 4])
@pytest.mark.parametrize("crop", [False, True])
def test_no_hole_opens_between_a_drawing_and_its_shadow(
    rows: Sequence[str], scale: int, *, crop: bool
) -> None:
    """The two meet along a slope, and together they fill a rectangle, whose corners alone are rounded."""
    frames = with_shadow(*rows)
    whole = enlarge_sprite([replace(frames[0], pixels=bytes([5]) * 40)], scale, scale2x)

    larger = enlarge_sprite([trimmed(f) for f in frames] if crop else frames, scale, scale2x, shadow=SHADOW)

    assert drawn(larger[0]) | drawn(larger[1]) >= drawn(whole[0])
    assert set(larger[0].pixels) == {0, 5}
    assert set(larger[1].pixels) == {0, 1}


@pytest.mark.parametrize("scale", [2, 4])
def test_a_drawing_and_its_shadow_keep_the_round_corners_of_both_together(scale: int) -> None:
    frames = with_shadow(*CORNERS[2])

    together = [replace(frames[0], pixels=bytes([5]) * 40)]
    larger = enlarge_sprite(frames, scale, scale2x, shadow=SHADOW)

    assert drawn(larger[0]) | drawn(larger[1]) == drawn(enlarge_sprite(together, scale, scale2x)[0])


@pytest.mark.parametrize("scale", [2, 4])
def test_a_drawing_and_its_shadow_meet_alike_however_the_file_crops_them(scale: int) -> None:
    chance = random.Random(7)  # noqa: S311 - only reproducible
    for _ in range(40):
        rows = ["".join(chance.choice("5...55") for _ in range(6)) for _ in range(5)]
        frames = with_shadow(*rows)
        if not drawn(frames[0]) or not drawn(frames[1]):
            continue

        larger = [
            enlarge_sprite(its, scale, scale2x, shadow=SHADOW) for its in (frames, [*map(trimmed, frames)])
        ]

        assert [drawn(f) for f in larger[0]] == [drawn(f) for f in larger[1]]


def test_a_hole_takes_the_entry_beside_it_that_the_upscaler_chose() -> None:
    """The nearest one in its row, or else in its column, or across, or the classic one, if there is none."""
    frames = with_shadow("55..", "5...")
    chosen = {(0, 0): 6, (0, 1): 7, (1, 0): 8}

    def corner(*kept: tuple[int, int]) -> Upscaler:
        """Draws only these pixels of the classic one at the right end of the upper row."""

        def upscale(pictures: Sequence[Picture], scale: int) -> list[bytes]:
            body, shadow = (bytearray(e) for e in repeated(pictures, scale))
            across = pictures[0].width * scale
            left, top = 2 * scale, scale  # Behind the rim and the first classic pixel.
            for y in range(scale):
                for x in range(scale):
                    entry = chosen[y, x] if (y, x) in kept else 0
                    body[(top + y) * across + left + x] = entry
            return [bytes(body), bytes(shadow)]

        return upscale

    def at_corner(*kept: tuple[int, int]) -> int:
        frame = enlarge_sprite(frames, 2, corner(*kept), shadow=SHADOW)[0]
        return frame.pixels[1 * frame.width + 3]

    assert at_corner((0, 0), (0, 1), (1, 0)) == 8
    assert at_corner((0, 0), (0, 1)) == 7
    assert at_corner((0, 0)) == 6
    assert at_corner() == 5


def test_a_drawing_away_from_its_shadow_keeps_its_rounded_outline() -> None:
    body = ShpFrame(20, 7, 1, 1, 8, 5, art(*CORNERS[2]))
    shadow = replace(body, x=11, pixels=body.pixels.replace(b"\5", b"\1"))

    assert (
        enlarge_sprite([body, shadow], 2, scale2x, shadow=SHADOW)[0] == enlarge_sprite([body], 2, scale2x)[0]
    )


@pytest.mark.parametrize("shadow", [set(), {2}])
def test_only_frames_in_the_shadows_entries_are_shadows(shadow: set[int]) -> None:
    """Any other frame keeps the outline that it has alone."""
    frames = with_shadow(*CORNERS[0])

    alone = [enlarge_sprite([frame], 2, scale2x)[0] for frame in frames]

    assert enlarge_sprite(frames, 2, scale2x, shadow=shadow) == alone


def test_a_sprite_of_an_odd_number_of_frames_has_no_shadows() -> None:
    body, shadow = with_shadow(*CORNERS[0])
    frames = [body, shadow, shadow]

    alone = [enlarge_sprite([frame], 2, scale2x)[0] for frame in frames]

    assert enlarge_sprite(frames, 2, scale2x, shadow=SHADOW) == alone


def test_an_empty_frame_beside_a_shadow_stays_empty() -> None:
    body, shadow = with_shadow(*CORNERS[0])
    empty = ShpFrame(12, 9, 0, 0, 0, 0, b"")

    larger = enlarge_sprite([empty, body, shadow, empty], 2, scale2x, shadow=SHADOW)

    assert [bool(drawn(f)) for f in larger] == [False, True, True, False]


# Templates -------------------------------------------------------------------

# A cell of 8 by 4 pixels, whose diamond has rows of 4, 8, 4 and 0.
FLAT = ("..1111..", "22222222", "..3333..", "........")
DEPTHS = ("..4444..", "55555555", "..6666..", "........")


def tile(rows: Sequence[str], depths: Sequence[str], top: int = 0, ramp: int = 0) -> TmpTile:
    """A tile that begins `top` rows from its cell's corner, with a height and a kind of ground; a slope if
    it has a `ramp`."""
    return TmpTile(0, top, len(rows[0]), len(rows), art(*rows), art(*depths), 1, 2, ramp)


def enlarged(classic: TmpTile) -> TmpTile:
    """The tile at twice its size, painted with 9s, once it has been through a file."""
    larger = enlarge_template(TmpTemplate(1, 1, 8, 4, (classic,)), 2, Painter())
    assert (larger.columns, larger.rows, larger.tile_width, larger.tile_height) == (1, 1, 16, 8)
    assert read_tmp(write_tmp(larger)) == larger
    [cell] = larger.cells
    assert cell is not None
    assert (cell.height_level, cell.terrain_type, cell.ramp_type) == (1, 2, classic.ramp_type)
    return cell


def test_a_larger_tile_has_a_finer_edge() -> None:
    """The edge of the larger diamond runs in steps of a pixel down, where the classic one's would take two. A
    pixel past the classic edge has the depth of its nearest one of the classic diamond."""
    larger = enlarged(tile(FLAT, DEPTHS))
    assert (larger.left, larger.top, larger.width, larger.height) == (0, 0, 16, 8)
    assert larger.pixels == art(
        "......9999......",
        "....99999999....",
        "..999999999999..",
        "9999999999999999",
        "..999999999999..",
        "....99999999....",
        "......9999......",
        "................",
    )
    assert larger.depth == art(
        "......4444......",
        "....44444444....",
        "..555555555555..",
        "5555555555555555",
        "..556666666655..",
        "....66666666....",
        "......6666......",
        "................",
    )


def test_a_hole_in_a_tile_stays_one() -> None:
    """A hole is as large as the tile, and goes on past the classic edge as the pixels around it do. It
    keeps its depths."""
    larger = enlarged(tile(("..1111..", "2.222222", "..3..3..", "........"), DEPTHS))
    assert larger.pixels == art(
        "......9999......",
        "....99999999....",
        "....9999999999..",
        "99..999999999999",
        "....99....9999..",
        "....99....99....",
        "................",
        "................",
    )
    assert larger.depth == enlarged(tile(FLAT, DEPTHS)).depth


def test_what_sticks_out_of_a_tile_stays_joined_to_it() -> None:
    """An extra image keeps its classic outline outside the larger diamond. A depth where nothing is drawn
    there is dropped, as it would hide what another tile draws."""
    rows = ("...77...", "..1771..", "22222222", "..3333..", "........")
    depths = ("8..33...", "..4334..", "55555555", "..6666..", "........")
    larger = enlarged(tile(rows, depths, top=-1))
    assert (larger.left, larger.top, larger.width, larger.height) == (0, -2, 16, 10)
    assert larger.pixels == art(
        "......9999......",
        "......9999......",
        "......9999......",
        "....99999999....",
        "..999999999999..",
        "9999999999999999",
        "..999999999999..",
        "....99999999....",
        "......9999......",
        "................",
    )
    assert larger.depth == art(
        "......3333......",
        "......3333......",
        "......3333......",
        "....44333344....",
        "..555555555555..",
        "5555555555555555",
        "..556666666655..",
        "....66666666....",
        "......6666......",
        "................",
    )


def test_a_tile_keeps_the_ground_that_an_extra_image_stands_on() -> None:
    """A cliff's face begins under the steps of the diamond's edge, so the step above it stays, and no gap
    opens between the two. The same step on the other side goes, where the next tile fills it."""
    rows = ("..1111..", "22222222", "773333..", "..77....")
    depths = ("..4444..", "55555555", "886666..", "..99....")
    larger = enlarged(tile(rows, depths))
    assert larger.pixels == art(
        "......9999......",
        "....99999999....",
        "99999999999999..",
        "9999999999999999",
        "99999999999999..",
        "999999999999....",
        "....999999......",
        "....9999........",
    )
    assert larger.depth == art(
        "......4444......",
        "....44444444....",
        "55555555555555..",
        "5555555555555555",
        "88886666666655..",
        "888866666666....",
        "....999966......",
        "....9999........",
    )


# Where the larger diamond leaves out half of a pixel at the classic diamond's edge.
STEPS = ((4, 0), (11, 0), (0, 2), (15, 2))


@pytest.mark.parametrize(
    ("x", "y", "step"),
    [(1, 0, (4, 0)), (6, 0, (11, 0)), (0, 0, (0, 2)), (7, 0, (15, 2)), (0, 2, (0, 2)), (7, 2, (15, 2))],
)
def test_only_the_ground_beside_an_extra_image_stays(x: int, y: int, step: tuple[int, int]) -> None:
    """One pixel of an extra image keeps the ground that it touches, on whatever side of it that lies, but not
    the first of the next row."""
    rows = [list(row) for row in FLAT]
    rows[y][x] = "7"
    larger = enlarged(tile(["".join(row) for row in rows], DEPTHS))
    assert [(x, y) for x, y in STEPS if larger.pixels[y * larger.width + x]] == [step]


def test_an_extra_image_at_the_edge_is_its_own_beside_a_hole() -> None:
    """The larger diamond covers half of a pixel past the classic edge. One of an extra image is drawn there,
    at its own depth, even if the ground beside it is a hole."""
    rows = ("..1111..", "2.222222", ".73333..", "........")
    depths = ("..4444..", "55555555", ".86666..", "........")
    larger = enlarged(tile(rows, depths))
    assert larger.pixels == art(
        "......9999......",
        "....99999999....",
        "....9999999999..",
        "99..999999999999",
        "..999999999999..",
        "..9999999999....",
        "......9999......",
        "................",
    )
    assert larger.depth == art(
        "......4444......",
        "....44444444....",
        "..555555555555..",
        "5555555555555555",
        "..886666666655..",
        "..8866666666....",
        "......6666......",
        "................",
    )


# What a slope draws that rises towards one side: the rows of its picture, and how far above its cell's corner
# they begin. A raised tile stands two pixels higher here, half a diamond.
RISES_SOUTH_EAST = (("..1111..", "2222....", "........", "........"), 0)
RISES_SOUTH_WEST = (("..1111..", "....2222", "........", "........"), 0)
RISES_NORTH_WEST = (("..777...", "777777..", ".111111.", "..222222", "...333..", "........"), -2)
RISES_NORTH_EAST = (("...777..", "..777777", ".111111.", "222222..", "..333...", "........"), -2)


def test_a_slope_fills_the_steps_below_its_raised_edge() -> None:
    """Its lower right edge is a raised tile's upper left one. The larger raised tile has finer steps there,
    so the slope goes on below its own classic pixels, at the depth of the pixel above each."""
    rows, _ = RISES_SOUTH_EAST
    larger = enlarged(tile(rows, ("..4444..", "5555....", "........", "........"), ramp=1))
    assert larger.pixels == art(
        "......9999......",
        "....99999999....",
        "..99999999......",
        "99999999........",
        "..9999..........",
        "................",
        "................",
        "................",
    )
    assert larger.depth == art(
        "......4444......",
        "....44444444....",
        "..55555544......",
        "55555555........",
        "..5555..........",
        "................",
        "................",
        "................",
    )


@pytest.mark.parametrize("scale", [2, 4])
@pytest.mark.parametrize(
    ("slope", "towards"),
    [
        (RISES_SOUTH_EAST, (1, 0)),
        (RISES_SOUTH_WEST, (0, 1)),
        (RISES_NORTH_WEST, (-1, 0)),
        (RISES_NORTH_EAST, (0, -1)),
    ],
)
def test_no_gap_opens_beside_a_slope(
    slope: tuple[tuple[str, ...], int], towards: tuple[int, int], scale: int
) -> None:
    """A row of slopes leads from flat ground up to flat ground. Together they cover every pixel, the classic
    tiles and the larger ones."""
    rows, top = slope
    cells = [(side, along) for side in range(-3, 4) for along in range(-3, 4)]

    def covered(times: int) -> set[tuple[int, int]]:
        """The pixels around the middle slope's cell that the tiles draw, at so many times their size."""
        pixels = set()
        for side, along in cells:
            classic = tile(FLAT, FLAT) if side else tile(rows, rows, top, ramp=1)
            template = TmpTemplate(1, 1, 8, 4, (classic,))
            [cell] = (template if times == 1 else enlarge_template(template, times, Painter())).cells
            assert cell is not None
            u, v = side * towards[0] + along * towards[1], side * towards[1] + along * towards[0]
            left = 4 * (u - v) * times + cell.left
            above = (2 * (u + v) - 2 * (side > 0)) * times + cell.top
            pixels |= {
                (left + p % cell.width, above + p // cell.width)
                for p, entry in enumerate(cell.pixels)
                if entry
            }
        return pixels & {(x, y) for x in range(-2 * times, 10 * times) for y in range(-4 * times, 6 * times)}

    assert len(covered(1)) == 12 * 10
    assert len(covered(scale)) == 12 * 10 * scale * scale


@pytest.mark.parametrize(("left", "above"), [(2, 0), (0, 2)])
def test_a_slopes_steps_lie_where_its_pixels_do(left: int, above: int) -> None:
    """Not where those stand in its picture, which is larger on one side if a rock stands beside the slope."""
    rows, _ = RISES_SOUTH_EAST
    alone = enlarged(tile(rows, rows, ramp=1))
    beside = ["." * (left + 8)] * above + ["." * left + row for row in rows]
    larger = enlarged(replace(tile(beside, beside, top=-above, ramp=1), left=-left))
    assert (larger.left, larger.top) == (-2 * left, -2 * above)
    for of_alone, of_larger in ((alone.pixels, larger.pixels), (alone.depth, larger.depth)):
        drawn = [of_alone[start : start + alone.width] for start in range(0, len(of_alone), alone.width)]
        around = bytes(larger.width * 2 * above)
        assert of_larger == around + b"".join(bytes(2 * left) + row for row in drawn)


def test_the_upscaler_sees_no_hole_in_a_tile() -> None:
    """A pixel of nothing has its nearest pixel's entry, so that no edge is mixed with it."""
    painter = Painter()
    template = TmpTemplate(1, 1, 8, 4, (tile(("..1111..", "2222.222", "..3333..", "........"), DEPTHS),))
    enlarge_template(template, 2, painter)
    [picture] = painter.got
    assert (picture.width, picture.height) == (8, 4)
    assert 0 not in picture.entries


def test_an_empty_cell_keeps_its_place() -> None:
    """The tiles go to the upscaler in order, and come back to their own cells."""
    other = ("..4444..", "44444444", "..4444..", "........")
    cells = (None, tile(FLAT, DEPTHS), None, tile(other, DEPTHS))
    larger = enlarge_template(TmpTemplate(2, 2, 8, 4, cells), 2, repeated)
    assert [None if cell is None else cell.pixels[8] for cell in larger.cells] == [None, 1, None, 4]


@pytest.mark.parametrize("scale", [2, 4])
def test_larger_tiles_meet_without_gaps_or_overlaps(scale: int) -> None:
    """The cells of a square of four by four draw every pixel around the middle of it once, and none twice."""
    larger = enlarge_template(TmpTemplate(1, 1, 8, 4, (tile(FLAT, DEPTHS),)), scale, Painter())
    [cell] = larger.cells
    assert cell is not None
    width, height = larger.tile_width, larger.tile_height
    drawn = Counter(
        ((u - v) * width // 2 + p % width, (u + v) * height // 2 + p // width)
        for u in range(4)
        for v in range(4)
        for p, entry in enumerate(cell.pixels)
        if entry
    )
    assert set(drawn.values()) == {1}
    middle = [(x, y) for x in range(width) for y in range(3 * height // 2, 5 * height // 2)]
    assert all(pixel in drawn for pixel in middle)
