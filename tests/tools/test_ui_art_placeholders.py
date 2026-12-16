"""Tests how tools/import/ui_art.py writes a PNG comment and makes the placeholder images that let the
mod load without the game's files."""

from __future__ import annotations

import pathlib
import struct
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import ui_art


def _image(width: int, height: int, pixels: list[tuple[int, int, int, int]]) -> ui_art.Image:
    """An image from RGBA tuples given row by row."""
    return ui_art.Image(width, height, bytes(channel for pixel in pixels for channel in pixel))


def _pixel(image: ui_art.Image, x: int, y: int) -> tuple[int, ...]:
    """The RGBA channels of the image's pixel at x, y."""
    start = (y * image.width + x) * 4
    return tuple(image.pixels[start : start + 4])


def _chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    """The (kind, payload) pairs of a PNG file's chunks."""
    chunks: list[tuple[bytes, bytes]] = []
    offset = 8
    while offset < len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        chunks.append((data[offset + 4 : offset + 8], data[offset + 8 : offset + 8 + length]))
        offset += 12 + length
    return chunks


ART = ui_art.ArtList(
    (ui_art.Flag("a", "a.pcx"), ui_art.Flag("b", "b.pcx")),
    (ui_art.Insignia("s", "s.shp", "s.pal", 0),),
)

UPSTREAM = ui_art.Upstream(_image(3, 2, [(9, 9, 9, 255)] * 6), (2, 1), (3, 3))


def test_a_png_without_a_comment_has_no_text_chunk() -> None:
    """Without a comment write_png writes nothing between the header and the pixels."""
    kinds = [kind for kind, _ in _chunks(ui_art.write_png(_image(1, 1, [(0, 0, 0, 255)])))]
    assert kinds == [b"IHDR", b"IDAT", b"IEND"]


def test_a_comment_goes_in_a_text_chunk_after_the_header() -> None:
    """The comment becomes a tEXt chunk of keyword Comment between IHDR and IDAT."""
    chunks = _chunks(ui_art.write_png(_image(1, 1, [(0, 0, 0, 255)]), "hello"))
    assert [kind for kind, _ in chunks] == [b"IHDR", b"tEXt", b"IDAT", b"IEND"]
    assert [payload for kind, payload in chunks if kind == b"tEXt"] == [b"Comment\x00hello"]


def test_a_png_with_a_comment_reads_back_as_the_same_image() -> None:
    """The tEXt chunk carries no pixels, so read_png returns the image write_png was given."""
    image = _image(2, 1, [(1, 2, 3, 4), (5, 6, 7, 8)])
    assert ui_art.read_png(ui_art.write_png(image, "a comment")) == image


def test_a_comment_that_latin1_cannot_hold_is_refused() -> None:
    """write_png encodes the comment in Latin-1 and refuses a character outside it."""
    with pytest.raises(ui_art.UiArtError):
        ui_art.write_png(_image(1, 1, [(0, 0, 0, 255)]), "\u2603")


def test_a_comment_with_a_nul_is_refused() -> None:
    """A NUL would end the tEXt text early, so write_png refuses a comment holding one."""
    with pytest.raises(ui_art.UiArtError):
        ui_art.write_png(_image(1, 1, [(0, 0, 0, 255)]), "a\0b")


def test_blank_is_transparent() -> None:
    """blank fills every channel of every pixel with zero."""
    assert ui_art.blank(3, 2) == ui_art.Image(3, 2, bytes(24))


@pytest.mark.parametrize(("width", "height"), [(0, 2), (3, 0), (-1, 2)])
def test_blank_refuses_a_size_under_one_pixel(width: int, height: int) -> None:
    """A chrome region of no width or height gives blank a size it refuses, rather than an empty image."""
    with pytest.raises(ui_art.UiArtError):
        ui_art.blank(width, height)


def test_load_upstream_reads_the_sizes_from_the_chrome() -> None:
    """load_upstream reads the buttons image and both regions' widths and heights from the chrome."""
    chrome = (
        "flags:\n"
        "\tImage: buttons.png\n"
        "\tRegions:\n"
        "\t\tRandom: 4, 0, 2, 1\n"
        "radar-soviets:\n"
        "\tImage: radar.png\n"
        "\tRegions:\n"
        "\t\tinsignia: 0, 0, 3, 3\n"
    )
    image = _image(1, 1, [(4, 5, 6, 255)])
    assert ui_art.load_upstream(chrome, ui_art.write_png(image)) == ui_art.Upstream(image, (2, 1), (3, 3))


def test_compose_puts_the_flags_in_a_row_below_upstreams_image() -> None:
    """The flags of the flag size go in a row right below upstream's image on a canvas padded to two."""
    out = pathlib.Path("out")

    images, corners = ui_art.compose(
        ART,
        UPSTREAM,
        out,
        [_image(2, 1, [(1, 1, 1, 255)] * 2), _image(2, 1, [(2, 2, 2, 255)] * 2)],
        [_image(3, 3, [(7, 7, 7, 255)] * 9)],
    )

    flags = images[out / "flags.png"]
    assert corners == ((0, 2), (2, 2))
    assert (flags.width, flags.height) == (4, 4)
    assert _pixel(flags, 0, 0) == (9, 9, 9, 255)
    assert _pixel(flags, 3, 0) == (0, 0, 0, 0)
    assert _pixel(flags, 1, 2) == (1, 1, 1, 255)
    assert _pixel(flags, 3, 2) == (2, 2, 2, 255)
    assert _pixel(flags, 0, 3) == (0, 0, 0, 0)


def test_compose_names_each_insignia_by_its_suffix() -> None:
    """Each insignia gets a radar-<suffix>.png of its frame padded to powers of two."""
    out = pathlib.Path("out")

    images, _ = ui_art.compose(
        ART,
        UPSTREAM,
        out,
        [_image(2, 1, [(1, 1, 1, 255)] * 2), _image(2, 1, [(2, 2, 2, 255)] * 2)],
        [_image(3, 3, [(7, 7, 7, 255)] * 9)],
    )

    radar = images[out / "radar-s.png"]
    assert list(images) == [out / "flags.png", out / "radar-s.png"]
    assert (radar.width, radar.height) == (4, 4)
    assert _pixel(radar, 2, 2) == (7, 7, 7, 255)
    assert _pixel(radar, 3, 3) == (0, 0, 0, 0)


def test_compose_refuses_another_count_of_flags_or_frames() -> None:
    """compose needs one flag per listed faction and one frame per insignia."""
    out = pathlib.Path("out")
    flags = [_image(2, 1, [(1, 1, 1, 255)] * 2), _image(2, 1, [(2, 2, 2, 255)] * 2)]
    frame = _image(3, 3, [(7, 7, 7, 255)] * 9)

    with pytest.raises(ui_art.UiArtError):
        ui_art.compose(ART, UPSTREAM, out, flags[:1], [frame])

    with pytest.raises(ui_art.UiArtError):
        ui_art.compose(ART, UPSTREAM, out, flags, [frame, frame])


def test_placeholders_are_compose_with_blank_flags_and_frames() -> None:
    """placeholder_images is compose over blank flags and frames of the sizes upstream gives."""
    out = pathlib.Path("out")
    flags = [ui_art.blank(*UPSTREAM.flag_size) for _ in ART.flags]
    frames = [ui_art.blank(*UPSTREAM.insignia_size) for _ in ART.insignias]

    expected = ui_art.compose(ART, UPSTREAM, out, flags, frames)[0]
    assert ui_art.placeholder_images(ART, out, UPSTREAM) == expected


def test_the_real_placeholders_keep_upstreams_image_at_the_top_left() -> None:
    """The real list and chrome give sizes whose padded canvas starts with upstream's image."""
    art = ui_art.load_list(ui_art.LIST.read_text(encoding="utf-8"))
    upstream = ui_art.load_upstream(
        ui_art.UPSTREAM_CHROME.read_text(encoding="utf-8"), ui_art.UPSTREAM_BUTTONS.read_bytes()
    )

    images = ui_art.placeholder_images(art, pathlib.Path("out"), upstream)

    buttons = upstream.buttons
    flags = images[pathlib.Path("out") / "flags.png"]
    row = buttons.width * 4
    for image in images.values():
        assert image.width & (image.width - 1) == 0
        assert image.height & (image.height - 1) == 0
    for y in range(buttons.height):
        start = y * flags.width * 4
        assert flags.pixels[start : start + row] == buttons.pixels[y * row : (y + 1) * row]
