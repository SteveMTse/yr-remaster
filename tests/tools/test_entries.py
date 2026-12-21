"""Tests of what palette entries stand for, and of how an upscaled pixel finds an entry again."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from art_builders import make_pal
from entries import Colours, EntryFinder, Kind, file_colours
from palette import Palette, read_palette

Colour = tuple[int, int, int]


def palette(colours: dict[int, Colour]) -> Palette:
    """A palette of these colours, the rest white."""
    return Palette(tuple(colours.get(entry, (255, 255, 255)) for entry in range(256)))


def picture(*pixels: Colour) -> bytes:
    """The RGBA picture of these pixels."""
    return b"".join(bytes((*colour, 255)) for colour in pixels)


def kinds(colours: Colours, *entries: int) -> bytes:
    """The kinds of these entries, one for each pixel of a frame."""
    return bytes(entries).translate(colours.kinds)


def find(colours: Colours, *pixels: tuple[Colour, Kind]) -> list[int]:
    """The entry that each pixel, a colour and a kind, finds in a frame that looks the same everywhere."""
    view = picture(*(colour for colour, _ in pixels))
    return list(EntryFinder(colours).find([view], bytes(kind for _, kind in pixels)))


def test_kinds() -> None:
    """Entry 0 is nothing, the caller names the shadow's and the player's, and an entry whose colour changes
    from theatre to theatre is told from one that doesn't. The engine draws a shadow entry as shadow, whatever
    else it is."""
    snow = palette({1: (4, 4, 4), 16: (8, 8, 8), 200: (12, 12, 12)})
    colours = file_colours([palette({}), snow], remap=frozenset({1, 16, 17}), shadow=frozenset({1}))
    assert [colours.kinds[entry] for entry in (0, 1, 16, 17, 40, 200)] == [
        Kind.NOTHING,
        Kind.SHADOW,
        Kind.PLAYER,
        Kind.PLAYER,
        Kind.PLAIN,
        Kind.THEATRE,
    ]
    assert len(colours.kinds) == 256


def test_one_palette_has_no_theatres() -> None:
    """A file that one palette draws has plain entries."""
    colours = file_colours([palette({200: (4, 8, 12)})])
    assert colours.kinds == bytes([Kind.NOTHING]) + bytes([Kind.PLAIN]) * 255


def test_the_player_colours_show_grey() -> None:
    """An entry that takes the player's colour shows as the grey of its largest channel."""
    ramp = palette({16: (200, 8, 28), 40: (200, 8, 28)})
    colours = file_colours([ramp], remap=frozenset({16}))
    assert colours.shown(16, ramp) == (200, 200, 200)
    assert colours.shown(40, ramp) == (200, 8, 28)


def test_the_upscaler_sees_a_frame_in_every_theatre_that_changes_it() -> None:
    """One entry that changes with the theatre makes a frame look different there. Without one the first
    palette does for all, and a frame of nothing and shadow has no look."""
    temperate, snow = palette({200: (4, 8, 12)}), palette({1: (4, 4, 4), 200: (12, 12, 12)})
    colours = file_colours([temperate, snow], remap=frozenset({16}), shadow=frozenset({1}))
    assert colours.views(kinds(colours, 0, 40, 200)) == (temperate, snow)
    assert colours.views(kinds(colours, 0, 1, 40)) == colours.views(kinds(colours, 16)) == (temperate,)
    assert colours.views(kinds(colours, 0, 1)) == colours.views(b"") == ()


def test_a_players_entry_may_change_with_the_theatre_too() -> None:
    """Its brightness is what the engine reads, so the upscaler has to see the frame in both palettes even if
    the frame's own entries are alike there, as it may come out with the one that isn't. Another hue of the
    same brightness changes nothing."""
    ramp = {16: (200, 0, 0), 17: (100, 0, 0)}
    temperate, darker, greener = (
        palette(ramp),
        palette({**ramp, 17: (60, 0, 0)}),
        palette({16: (0, 200, 0), 17: (9, 100, 0)}),
    )
    player = frozenset({16, 17})
    changing = file_colours([temperate, darker], remap=player)
    assert changing.views(kinds(changing, 16)) == (temperate, darker)
    assert changing.views(kinds(changing, 40)) == (temperate,)
    alike = file_colours([temperate, greener], remap=player)
    assert alike.views(kinds(alike, 16, 17)) == (temperate,)


def test_the_third_theatre_counts() -> None:
    """An entry is plain only if it has one colour in all of them, and a frame with another sort is seen in
    all of them."""
    palettes = [palette({}), palette({}), palette({7: (0, 0, 0)})]
    colours = file_colours(palettes)
    assert colours.kinds[7] == Kind.THEATRE
    assert colours.views(kinds(colours, 7)) == tuple(palettes)


def test_a_pixel_finds_the_nearest_entry_of_its_kind() -> None:
    """A colour goes to the entry of its own kind, even if another kind has a nearer one."""
    greys = {16: 90, 17: 110, 40: 100, 41: 200}
    ramp = palette({entry: (level, level, level) for entry, level in greys.items()})
    colours = file_colours([ramp], remap=frozenset({16, 17}))
    assert find(colours, ((108, 108, 108), Kind.PLAIN), ((101, 101, 101), Kind.PLAYER)) == [40, 17]


def test_a_colour_that_changes_is_near_in_every_theatre() -> None:
    """Two browns of the temperate palette are green and white in the snow. A pixel that is brown in the one
    and green in the other takes the green, whichever of the browns is nearer. One palette alone can't tell
    them apart."""
    temperate = palette({1: (100, 60, 20), 2: (104, 64, 24)})
    snow = palette({1: (0, 100, 0), 2: (240, 240, 240)})
    colours = file_colours([temperate, snow])
    theatre = bytes([Kind.THEATRE]) * 2
    brown, green, white = (104, 64, 24), (10, 110, 10), (230, 230, 230)
    assert list(EntryFinder(colours).find([picture(brown, brown), picture(green, white)], theatre)) == [1, 2]
    reversed_colours = file_colours([snow, temperate])
    views = [picture(green, white), picture(brown, brown)]
    assert list(EntryFinder(reversed_colours).find(views, theatre)) == [1, 2]


@pytest.mark.parametrize("odd", range(3))
def test_every_theatre_has_a_say(odd: int) -> None:
    """Two browns that only one of three theatres tells apart, whichever of them it is."""
    palettes = [palette({1: (100, 60, 20), 2: (104, 64, 24)})] * 3
    palettes[odd] = palette({1: (0, 100, 0), 2: (240, 240, 240)})
    pictures = [picture((104, 64, 24), (100, 60, 20))] * 3
    pictures[odd] = picture((10, 110, 10), (230, 230, 230))
    found = EntryFinder(file_colours(palettes)).find(pictures, bytes([Kind.THEATRE]) * 2)
    assert list(found) == [1, 2]


@pytest.mark.parametrize(("far", "nearest"), [(144, 2), (152, 1)])
def test_the_squares_of_the_distances_add_up(far: int, nearest: int) -> None:
    """One entry is a little too light in both theatres, the other is right in the first and too light in the
    second. The other is the better one until it is about one and a half times as far off as the first."""
    theatres = [palette({1: (138,) * 3, 2: (120,) * 3}), palette({1: (139,) * 3, 2: (far,) * 3})]
    seen = picture((120, 120, 120))
    assert list(EntryFinder(file_colours(theatres)).find([seen, seen], bytes([Kind.THEATRE]))) == [nearest]


def test_the_distance_is_the_eyes() -> None:
    """A dark green pixel goes to the green that is a little darker, not to the grey whose channels are
    nearer. A light grey one goes to a light grey with a touch of yellow, not to a dark one without."""
    colours = file_colours(
        [palette({1: (40, 40, 40), 2: (203, 203, 195), 40: (40, 100, 40), 41: (72, 100, 76)})]
    )
    assert find(colours, ((56, 132, 56), Kind.PLAIN), ((190, 190, 190), Kind.PLAIN)) == [40, 2]


def test_the_players_pixel_goes_by_its_largest_channel() -> None:
    """The engine reads only the brightness of the player's entries, so the hue doesn't matter."""
    colours = file_colours([palette({16: (252, 0, 0), 17: (120, 4, 0)})], remap=frozenset({16, 17}))
    assert find(colours, ((0, 124, 60), Kind.PLAYER), ((60, 60, 240), Kind.PLAYER)) == [17, 16]


def test_nothing_and_shadow_have_no_colour() -> None:
    """A pixel of nothing or of shadow stays that, whatever the upscaler put there."""
    colours = file_colours([palette({})], shadow=frozenset({1}))
    white = (255, 255, 255)
    assert find(colours, (white, Kind.NOTHING), (white, Kind.SHADOW), (white, Kind.PLAIN)) == [0, 1, 2]
    assert EntryFinder(colours).find([], bytes([Kind.SHADOW, Kind.NOTHING])) == bytes([1, 0])


def test_the_lower_of_two_equal_entries() -> None:
    """Of two entries that are as near, the pixel takes the lower."""
    colours = file_colours([palette({41: (40, 80, 120), 90: (40, 80, 120)})])
    assert find(colours, ((44, 80, 120), Kind.PLAIN)) == [41]


def test_a_palettes_own_colour_finds_itself() -> None:
    """Art that the upscaler doesn't change keeps its entries, whatever levels its palette has."""
    ramps = read_palette(make_pal([(entry % 64, entry // 64 * 21, 0) for entry in range(256)]))
    colours = file_colours([ramps])
    assert EntryFinder(colours).find([picture(*ramps.colours)], colours.kinds) == bytes(range(256))


def test_a_picture_of_another_size() -> None:
    """A picture that doesn't have a pixel for each kind is refused."""
    with pytest.raises(ValueError, match="8 bytes of picture for 1 pixels"):
        EntryFinder(file_colours([palette({})])).find([bytes(8)], bytes([Kind.PLAIN]))


@pytest.mark.parametrize("count", [0, 1, 3])
def test_a_picture_for_each_view(count: int) -> None:
    """A frame that needs two pictures can't be matched by one, or by three."""
    finder = EntryFinder(file_colours([palette({}), palette({7: (0, 0, 0)})]))
    with pytest.raises(ValueError, match=f"{count} pictures of a frame that has 2 views"):
        finder.find([bytes(4)] * count, bytes([Kind.THEATRE]))
