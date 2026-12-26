"""Tests how tools/import/ui_art.py cuts, scales and places images and reads its list and the chrome's
regions, on small inputs of its own."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Callable

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import ui_art

Pixel = tuple[int, int, int, int]


def _image(width: int, height: int, pixels: list[Pixel]) -> ui_art.Image:
    """An image of the given RGBA pixels, row by row."""
    return ui_art.Image(width, height, bytes(channel for pixel in pixels for channel in pixel))


def _pixels(image: ui_art.Image) -> list[Pixel]:
    """The image's RGBA pixels, row by row."""
    data = image.pixels
    return [(data[i], data[i + 1], data[i + 2], data[i + 3]) for i in range(0, len(data), 4)]


def _pixel(image: ui_art.Image, x: int, y: int) -> Pixel:
    """The image's RGBA pixel at (x, y)."""
    return _pixels(image)[y * image.width + x]


def test_key_out_clears_only_the_exact_key_colour() -> None:
    """A colour one step from the key is art, not background, so only the exact key becomes transparent."""
    image = _image(3, 1, [(255, 0, 255, 255), (255, 0, 254, 255), (0, 0, 0, 255)])
    assert _pixels(ui_art.key_out(image, (255, 0, 255))) == [
        (0, 0, 0, 0),
        (255, 0, 254, 255),
        (0, 0, 0, 255),
    ]


def test_centre_crop_leaves_an_odd_margin_at_the_right_and_bottom() -> None:
    """Margins of 3 and 2 split as 1 left and 2 right, 1 top and 1 bottom, so the crop starts at (1, 1)."""
    image = _image(5, 3, [(x, y, 0, 255) for y in range(3) for x in range(5)])
    assert _pixels(ui_art.centre_crop(image, 2, 1)) == [(1, 1, 0, 255), (2, 1, 0, 255)]


def test_a_crop_outside_the_image_is_refused() -> None:
    """Two columns from x 1 would need a third column that a 2-wide image doesn't have."""
    image = _image(2, 2, [(0, 0, 0, 255)] * 4)
    with pytest.raises(ui_art.UiArtError):
        ui_art.crop(image, 1, 0, 2, 1)


def test_scale_interpolates_between_pixel_centres_and_repeats_the_edges() -> None:
    """Output centres fall at source x -0.25, 0.25, 0.75 and 1.25; the outer two clamp to the edges."""
    image = _image(2, 1, [(0, 0, 0, 255), (255, 255, 255, 255)])
    assert _pixels(ui_art.scale(image, 4, 1)) == [(grey, grey, grey, 255) for grey in (0, 64, 191, 255)]


def test_scale_keeps_a_colour_beside_transparency_undarkened() -> None:
    """Premultiplied blending gives a transparent pixel no weight in the colour, so red stays full red
    while only its alpha falls: 255, 191, 64, then nothing at the clamped transparent edge."""
    image = _image(2, 1, [(255, 0, 0, 255), (0, 0, 0, 0)])
    assert _pixels(ui_art.scale(image, 4, 1)) == [
        (255, 0, 0, 255),
        (255, 0, 0, 191),
        (255, 0, 0, 64),
        (0, 0, 0, 0),
    ]


def test_cover_cuts_the_centre_to_the_target_shape_before_scaling() -> None:
    """A 4 by 2 image is wider than a square, so its centred 2 by 2 part is kept and scaled by 1."""
    image = _image(4, 2, [(x, y, 0, 255) for y in range(2) for x in range(4)])
    assert _pixels(ui_art.cover(image, 2, 2)) == [
        (1, 0, 0, 255),
        (2, 0, 0, 255),
        (1, 1, 0, 255),
        (2, 1, 0, 255),
    ]


def test_add_row_below_places_images_left_to_right_under_the_base() -> None:
    """The row starts at the base's bottom; the 1-wide image leaves (0, 3) empty under the base, and
    the 2 by 3 image beside it reaches (2, 4)."""
    base = _image(3, 2, [(9, 9, 9, 255)] * 6)
    small = _image(1, 1, [(1, 1, 1, 255)])
    tall = _image(2, 3, [(2, 2, 2, 255)] * 6)
    result, corners = ui_art.add_row_below(base, (small, tall))
    assert (result.width, result.height) == (3, 5)
    assert corners == ((0, 2), (1, 2))
    assert _pixel(result, 0, 1) == (9, 9, 9, 255)
    assert _pixel(result, 0, 2) == (1, 1, 1, 255)
    assert _pixel(result, 0, 3) == (0, 0, 0, 0)
    assert _pixel(result, 2, 4) == (2, 2, 2, 255)


def test_chrome_region_reads_a_named_region() -> None:
    """Regions are keyed by name under the collection's Regions; a name that isn't there is an error."""
    chrome = (
        "flags:\n\tImage: buttons.png\n\tRegions:\n\t\tamerica: 0, 0, 45, 21\n\t\tRandom: 45, 84, 45, 21\n"
    )
    assert ui_art.chrome_region(chrome, "flags", "Random") == (45, 84, 45, 21)
    with pytest.raises(ui_art.UiArtError):
        ui_art.chrome_region(chrome, "flags", "yuri")


def test_the_list_reads_flags_and_insignias_and_refuses_a_bool_frame() -> None:
    """TOML's true is a bool, which Python counts as an int, so the frame check must refuse it apart."""
    text = (
        '[[flag]]\nfaction = "a"\nfile = "b"\n\n'
        '[[insignia]]\nsuffix = "c"\nsprite = "d"\npalette = "e"\nframe = 2\n'
    )
    assert ui_art.load_list(text) == ui_art.ArtList(
        (ui_art.Flag("a", "b"),), (ui_art.Insignia("c", "d", "e", 2),)
    )
    with pytest.raises(ui_art.UiArtError):
        ui_art.load_list(text.replace("frame = 2", "frame = true"))


def test_the_list_reads_a_drawn_flag() -> None:
    """A flag that no game file holds names its drawing instead of a file."""
    text = '[[flag]]\nfaction = "china"\ndrawing = "china"\n'
    assert ui_art.load_list(text) == ui_art.ArtList((ui_art.Flag("china", drawing="china"),), ())


def test_a_drawn_flag_is_drawn_at_the_flag_size_and_a_filed_one_read_from_its_folder(
    tmp_path: pathlib.Path,
) -> None:
    """flag_image draws a drawn flag at the size it is given, opaque, and reads a PCX flag from the folder."""
    drawn = ui_art.flag_image(ui_art.Flag("china", drawing="china"), tmp_path, (45, 21))
    assert (drawn.width, drawn.height) == (45, 21)
    assert all(drawn.pixels[index] == 255 for index in range(3, len(drawn.pixels), 4))
    with pytest.raises(FileNotFoundError):
        ui_art.flag_image(ui_art.Flag("yuri", file="absent.pcx"), tmp_path, (45, 21))


def test_cover_of_a_tall_image_keeps_its_middle_rows() -> None:
    """A 1 by 4 image is taller than a 1 by 2 target's shape, so its middle two rows are kept."""
    image = _image(1, 4, [(0, y, 0, 255) for y in range(4)])
    assert _pixels(ui_art.cover(image, 1, 2)) == [(0, 1, 0, 255), (0, 2, 0, 255)]


def test_add_row_below_without_images_is_the_base() -> None:
    """With nothing to place, the base is the whole result and there are no corners."""
    base = _image(1, 1, [(9, 9, 9, 255)])
    assert ui_art.add_row_below(base, ()) == (base, ())


@pytest.mark.parametrize(
    ("size", "padded"),
    [((3, 5), (4, 8)), ((4, 8), (4, 8)), ((1, 1), (1, 1)), ((257, 2), (512, 2))],
    ids=["both sides grow", "powers of two already", "one pixel", "one past a power"],
)
def test_pad_to_power_of_two_grows_each_side_to_the_next_power(
    size: tuple[int, int], padded: tuple[int, int]
) -> None:
    """Each side becomes the least power of two at or above it."""
    width, height = size
    result = ui_art.pad_to_power_of_two(_image(width, height, [(7, 7, 7, 255)] * (width * height)))
    assert (result.width, result.height) == padded


def test_pad_to_power_of_two_keeps_the_image_at_the_top_left_of_transparency() -> None:
    """The 3 by 3 image keeps each pixel where it was; the column and row the padding adds are clear."""
    pixels = [(i, i, i, 255) for i in range(1, 10)]
    result = ui_art.pad_to_power_of_two(_image(3, 3, pixels))
    assert (result.width, result.height) == (4, 4)
    assert [_pixel(result, x, y) for y in range(3) for x in range(3)] == pixels
    added = [_pixel(result, 3, y) for y in range(4)] + [_pixel(result, x, 3) for x in range(3)]
    assert added == [(0, 0, 0, 0)] * 7


ONE = _image(2, 2, [(0, 0, 0, 255)] * 4)


@pytest.mark.parametrize(
    ("make", "fault"),
    [
        (lambda: ui_art.Image(2, 2, bytes(15)), "needs 16 bytes"),
        (lambda: ui_art.crop(ONE, 0, 0, 0, 1), "smaller than one pixel"),
        (lambda: ui_art.centre_crop(ONE, 1, 0), "smaller than one pixel"),
        (lambda: ui_art.centre_crop(ONE, 3, 1), "does not fit"),
        (lambda: ui_art.scale(ONE, 0, 2), "smaller than one pixel"),
        (lambda: ui_art.cover(ONE, 2, 0), "smaller than one pixel"),
    ],
    ids=["byte count", "crop", "centre crop", "centre crop too big", "scale", "cover"],
)
def test_an_impossible_size_is_refused(make: Callable[[], object], fault: str) -> None:
    """An image needs four bytes a pixel and at least one pixel, and a part must fit inside its image."""
    with pytest.raises(ui_art.UiArtError, match=fault):
        make()


FLAG = '[[flag]]\nfaction = "a"\nfile = "b"\n'


@pytest.mark.parametrize(
    ("text", "fault"),
    [
        ("[[flag]\n", "not valid TOML"),
        ('colour = "red"\n', "unexpected 'colour'"),
        ("flag = 1\n", "not an array of tables"),
        ("flag = [1]\n", "flag 1 is not a table"),
        (FLAG + 'size = "big"\n', "unexpected field 'size'"),
        ('[[flag]]\nfaction = "a"\n', "flag 1 needs either a 'file' or a 'drawing'"),
        (FLAG + 'drawing = "china"\n', "flag 1 needs either a 'file' or a 'drawing'"),
        ('[[flag]]\nfaction = "a"\ndrawing = "mars"\n', "drawing 'mars' is not one of flag_drawings'"),
        ('[[flag]]\nfaction = ""\nfile = "b"\n', "not a non-empty string"),
        ('[[insignia]]\nsuffix = "c"\nsprite = "d"\npalette = "e"\n', "has no 'frame'"),
        ('[[insignia]]\nsuffix = "c"\nsprite = "d"\npalette = "e"\nframe = -1\n', "at least 0"),
    ],
    ids=[
        "syntax",
        "top-level key",
        "not an array",
        "not a table",
        "extra",
        "missing",
        "both",
        "unknown drawing",
        "empty",
        "no frame",
        "below 0",
    ],
)
def test_a_list_this_cannot_use_is_refused(text: str, fault: str) -> None:
    """The list holds only flags and insignias, each with exactly its fields, so anything else is an error."""
    with pytest.raises(ui_art.UiArtError, match=fault):
        ui_art.load_list(text)


@pytest.mark.parametrize(
    ("chrome", "fault"),
    [
        ("flags:\n\t\t\tImage: a.png\n", "not valid MiniYaml"),
        ("radar:\n\tImage: a.png\n", "no 'flags' collection"),
        ("flags:\n\tImage: a.png\n", "has no Regions"),
        ("flags:\n\tRegions:\n\t\tRandom: 1, 2, 3\n", "not four integers"),
        ("flags:\n\tRegions:\n\t\tRandom: a, b, c, d\n", "not four integers"),
    ],
    ids=["indent", "no collection", "no regions", "three numbers", "not numbers"],
)
def test_a_chrome_region_this_cannot_read_is_refused(chrome: str, fault: str) -> None:
    """The size comes from one named region of four integers, so every way of missing it is an error."""
    with pytest.raises(ui_art.UiArtError, match=fault):
        ui_art.chrome_region(chrome, "flags", "Random")
