#!/usr/bin/env python3
"""Make the UI images that a side needs and upstream's chrome lacks, from the player's own game files.

Upstream's chrome cuts every side's sidebar from images of its own. The Yuri side's sidebar is the
Soviet side's but for its radar insignia, and its country needs a flag beside upstream's; both come
from the player's files (docs/design/yuri-side.md). The China side's country is no country of the
original, and its flag is drawn from its geometry by ``flag_drawings`` (docs/design/china-side.md).
The engine utility extracts the files and turns a sprite into PNG frames. This tool reads the flags'
PCX files and the frames' PNG files, draws the drawn flags, fits them to the sizes of upstream's
chrome, and writes, into ``mods/yr/uibits/imported/`` (git-ignored):

- ``flags.png``: upstream's ``buttons.png`` with the listed flags in a row below it, in list order;
- ``radar-<suffix>.png``: each listed insignia, cut to the radar's shape and scaled to its size.

Each image is padded with transparency to sides that are powers of two, since both renderers, the
engine's OpenGL and our Metal, refuse a chrome image of any other size. ``run_imports.py --placeholders``
writes the same images with every flag and insignia transparent, from ``placeholder_images``: the
flags image replaces upstream's for every country, so the lobby can't draw a flag without it.

``tools/import/ui_art.toml`` lists the flags and insignias. The chrome's regions for the images
are committed in ``mods/yr/chrome.yaml``, which a test keeps in step with what this tool writes.

Examples::

    python tools/import/ui_art.py
    python tools/import/ui_art.py --dry-run

Exit codes: 0 ok; 1 a file could not be extracted, read or written; 2 usage error.
"""

from __future__ import annotations

import argparse
import pathlib
import struct
import sys
import tempfile
import tomllib
import zlib
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import extract_game_files
import flag_drawings
from content_spec import ContentSpecError, parse_miniyaml
from extract_game_files import ExtractError
from flag_drawings import FlagDrawingError
from output_paths import OutputPathError, check_output_path, write_bytes_atomically
from text_files import TextFileError, read_utf8

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
LIST = REPO_ROOT / "tools" / "import" / "ui_art.toml"
OUTPUT = REPO_ROOT / "mods" / "yr" / "uibits" / "imported"
UPSTREAM_CHROME = REPO_ROOT / "mods" / "ra2" / "chrome.yaml"
UPSTREAM_BUTTONS = REPO_ROOT / "mods" / "ra2" / "uibits" / "buttons.png"

# The game's files are staged here while the images are made, so that an import cut short leaves them
# where git ignores them rather than in the system's temporary folder.
STAGING = REPO_ROOT / "generated"

# The original's flags mark their transparent pixels with this colour.
FLAG_KEY_COLOUR = (255, 0, 255)

# The chrome collection and region whose size every flag takes, and the one whose size every insignia takes.
FLAG_SIZE_REGION = ("flags", "Random")
INSIGNIA_SIZE_REGION = ("radar-soviets", "insignia")

# The two image formats' constants: both formats store 8 bits per palette index or colour channel.
BIT_DEPTH = 8
PCX_HEADER_SIZE = 128
PCX_MANUFACTURER = 10
PCX_RUN_LENGTH_ENCODING = 1
PCX_PALETTE_MARKER = 0x0C
PCX_PALETTE_SIZE = 768
PCX_RUN = 0xC0  # a byte with both top bits set repeats the next byte by the count in its low six bits
PCX_RUN_COUNT = 0x3F
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_HEADER_SIZE = 13
PNG_PALETTE = 3
PNG_RGBA = 6
# The chunks this reads; it skips the others unchecked, as a decoder may, since files in the wild carry
# broken metadata, such as upstream's chrome.png with a colour profile that fails its CRC.
PNG_READ_CHUNKS = frozenset((b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"))
# The PNG row filters, by the number at the start of each row.
FILTER_NONE, FILTER_SUB, FILTER_UP, FILTER_AVERAGE, FILTER_PAETH = range(5)


class UiArtError(ValueError):
    """A file, list or chrome entry that this tool can't use."""


@dataclass(frozen=True)
class Image:
    """An image as 8-bit RGBA, row by row from the top, each row from the left."""

    width: int
    height: int
    pixels: bytes

    def __post_init__(self) -> None:
        if self.width < 1 or self.height < 1 or len(self.pixels) != self.width * self.height * 4:
            raise UiArtError(
                f"an image of {self.width}x{self.height} needs {self.width * self.height * 4} bytes"
            )


@dataclass(frozen=True)
class Flag:
    """A faction's flag: the faction's internal name and either the PCX file that holds the flag or
    the name of its drawing in flag_drawings."""

    faction: str
    file: str | None = None
    drawing: str | None = None


@dataclass(frozen=True)
class Insignia:
    """A side's radar insignia: the chrome suffix it is for, its sprite, its palette and its frame."""

    suffix: str
    sprite: str
    palette: str
    frame: int


@dataclass(frozen=True)
class ArtList:
    """What ui_art.toml lists."""

    flags: tuple[Flag, ...]
    insignias: tuple[Insignia, ...]


@dataclass(frozen=True)
class Upstream:
    """What the images are fitted to: upstream's flags image, and the sizes of a flag and of a radar
    insignia, as width and height, in upstream's chrome."""

    buttons: Image
    flag_size: tuple[int, int]
    insignia_size: tuple[int, int]


def load_list(text: str) -> ArtList:
    """Read ui_art.toml's text: its `[[flag]]` and `[[insignia]]` tables, each with exactly its fields."""
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise UiArtError(f"ui_art.toml is not valid TOML: {error}") from error

    for key in document:
        if key not in ("flag", "insignia"):
            raise UiArtError(f"ui_art.toml has an unexpected '{key}'")

    flags: list[Flag] = []
    for index, table in enumerate(_tables(document, "flag"), start=1):
        _only_keys("flag", index, table, ("faction", "file", "drawing"))
        faction = _string_field(table, "flag", index, "faction")
        if ("file" in table) == ("drawing" in table):
            raise UiArtError(f"flag {index} needs either a 'file' or a 'drawing'")
        if "file" in table:
            flags.append(Flag(faction, file=_string_field(table, "flag", index, "file")))
        else:
            drawing = _string_field(table, "flag", index, "drawing")
            if drawing not in flag_drawings.DRAWINGS:
                raise UiArtError(f"flag {index}'s drawing '{drawing}' is not one of flag_drawings'")
            flags.append(Flag(faction, drawing=drawing))

    insignias: list[Insignia] = []
    for index, table in enumerate(_tables(document, "insignia"), start=1):
        _only_keys("insignia", index, table, ("suffix", "sprite", "palette", "frame"))
        insignias.append(
            Insignia(
                _string_field(table, "insignia", index, "suffix"),
                _string_field(table, "insignia", index, "sprite"),
                _string_field(table, "insignia", index, "palette"),
                _int_field(table, "insignia", index, "frame"),
            )
        )

    return ArtList(tuple(flags), tuple(insignias))


def _tables(document: dict[str, object], name: str) -> list[dict[str, object]]:
    """The array of tables `name` in ui_art.toml's document."""
    value = document.get(name, [])
    if not isinstance(value, list):
        raise UiArtError(f"ui_art.toml's '{name}' is not an array of tables")
    tables: list[dict[str, object]] = []
    for index, table in enumerate(value, start=1):
        if not isinstance(table, dict):
            raise UiArtError(f"{name} {index} is not a table")
        tables.append(table)
    return tables


def _only_keys(name: str, index: int, table: dict[str, object], fields: Sequence[str]) -> None:
    """`table` holds no field but `fields`, or an error naming the one it shouldn't have."""
    for key in table:
        if key not in fields:
            raise UiArtError(f"{name} {index} has an unexpected field '{key}'")


def _string_field(table: dict[str, object], name: str, index: int, field: str) -> str:
    """`table`'s non-empty string `field`, or an error naming it."""
    if field not in table:
        raise UiArtError(f"{name} {index} has no '{field}'")
    value = table[field]
    if not isinstance(value, str) or not value:
        raise UiArtError(f"{name} {index}'s '{field}' is not a non-empty string")
    return value


def _int_field(table: dict[str, object], name: str, index: int, field: str) -> int:
    """`table`'s integer `field` of at least 0, or an error naming it."""
    if field not in table:
        raise UiArtError(f"{name} {index} has no '{field}'")
    value = table[field]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise UiArtError(f"{name} {index}'s '{field}' is not an integer of at least 0")
    return value


def read_pcx(data: bytes) -> Image:
    """Decode a PCX file of 8 bits per pixel in one plane, run-length encoded, with its 256-colour
    palette after a 0x0C byte at the end of the file. Every pixel is opaque."""
    width, height, bytes_per_line = _pcx_header(data)
    marker = len(data) - PCX_PALETTE_SIZE - 1
    if marker < PCX_HEADER_SIZE or data[marker] != PCX_PALETTE_MARKER:
        raise UiArtError("the PCX has no 0x0C byte before its palette")
    palette = data[marker + 1 :]
    values = _pcx_values(data[PCX_HEADER_SIZE:marker], bytes_per_line * height)
    pixels = bytearray()
    for y in range(height):
        for index in values[y * bytes_per_line : y * bytes_per_line + width]:
            pixels += palette[index * 3 : index * 3 + 3] + b"\xff"
    return Image(width, height, bytes(pixels))


def _pcx_header(data: bytes) -> tuple[int, int, int]:
    """A PCX file's width, height and bytes per line, from a header of the one kind this reads."""
    if len(data) < PCX_HEADER_SIZE:
        raise UiArtError(f"a PCX header needs {PCX_HEADER_SIZE} bytes")
    manufacturer, _, encoding, bits = data[:4]
    xmin, ymin, xmax, ymax = struct.unpack_from("<4H", data, 4)
    planes = data[65]
    (bytes_per_line,) = struct.unpack_from("<H", data, 66)
    if (manufacturer, encoding, bits, planes) != (PCX_MANUFACTURER, PCX_RUN_LENGTH_ENCODING, BIT_DEPTH, 1):
        raise UiArtError(
            f"the PCX has the manufacturer byte {manufacturer}, encoding {encoding}, {bits} bits per pixel "
            f"and {planes} planes, not {PCX_MANUFACTURER}, {PCX_RUN_LENGTH_ENCODING}, {BIT_DEPTH} and 1"
        )
    width, height = xmax - xmin + 1, ymax - ymin + 1
    if width < 1 or height < 1 or bytes_per_line < width:
        raise UiArtError(
            f"the PCX's size, {width}x{height} with {bytes_per_line} bytes per line, is impossible"
        )
    return width, height, bytes_per_line


def _pcx_values(encoded: bytes, count: int) -> bytes:
    """The first `count` palette indexes of a PCX file's run-length encoded pixel data."""
    values = bytearray()
    position = 0
    while len(values) < count:
        if position >= len(encoded):
            raise UiArtError("the PCX's pixel data ends before its last row")
        byte = encoded[position]
        if byte & PCX_RUN != PCX_RUN:
            values.append(byte)
            position += 1
            continue
        if position + 1 >= len(encoded):
            raise UiArtError("the PCX's last run has no value to repeat")
        values += bytes([encoded[position + 1]]) * (byte & PCX_RUN_COUNT)
        position += 2
    return bytes(values)


def read_png(data: bytes) -> Image:
    """Decode a PNG file of 8 bits per channel without interlacing, either RGBA (colour type 6) or a palette
    (colour type 3) with an optional tRNS chunk, whose rows use any of the five filters."""
    chunks = _png_chunks(data)
    width, height, colour_type = _png_header(*next(chunks))
    palette = transparency = b""
    compressed = bytearray()
    for kind, payload in chunks:
        if kind == b"IHDR":
            raise UiArtError("the PNG has a second IHDR chunk")
        if kind == b"PLTE":
            palette = payload
        elif kind == b"tRNS":
            transparency = payload
        elif kind == b"IDAT":
            compressed += payload
    rows = _png_rows(compressed, width, height, 4 if colour_type == PNG_RGBA else 1)
    if colour_type == PNG_RGBA:
        return Image(width, height, b"".join(rows))
    return Image(width, height, _palette_pixels(rows, palette, transparency))


def _png_chunks(data: bytes) -> Iterator[tuple[bytes, bytes]]:
    """Each chunk of a PNG file that this reads, as its type and data, in order up to and including
    IEND, each checked against its CRC."""
    if not data.startswith(PNG_SIGNATURE):
        raise UiArtError("the file does not start with the PNG signature")
    position = len(PNG_SIGNATURE)
    while True:
        if position + 8 > len(data):
            raise UiArtError("the PNG ends before its IEND chunk")
        (length,) = struct.unpack_from(">I", data, position)
        kind = data[position + 4 : position + 8]
        end = position + 8 + length
        if end + 4 > len(data):
            raise UiArtError(f"the PNG's {kind!r} chunk runs past the end of the file")
        payload = data[position + 8 : end]
        position = end + 4
        if kind not in PNG_READ_CHUNKS:
            continue
        (stored,) = struct.unpack_from(">I", data, end)
        if zlib.crc32(kind + payload) != stored:
            raise UiArtError(f"the PNG's {kind!r} chunk fails its CRC")
        yield kind, payload
        if kind == b"IEND":
            return


def _png_header(kind: bytes, payload: bytes) -> tuple[int, int, int]:
    """A PNG file's width, height and colour type, from its first chunk, an IHDR of the kind this reads."""
    if kind != b"IHDR":
        raise UiArtError(f"the PNG's first chunk is {kind!r}, not IHDR")
    if len(payload) != PNG_HEADER_SIZE:
        raise UiArtError(f"the PNG's IHDR chunk has {len(payload)} bytes, not {PNG_HEADER_SIZE}")
    width, height, depth, colour_type, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
    if width < 1 or height < 1:
        raise UiArtError(f"the PNG's size, {width}x{height}, is empty")
    supported = depth == BIT_DEPTH and colour_type in (PNG_PALETTE, PNG_RGBA)
    if not supported or (compression, filtering, interlace) != (0, 0, 0):
        raise UiArtError(
            f"the PNG has bit depth {depth}, colour type {colour_type}, compression {compression}, "
            f"filter method {filtering} and interlace {interlace}; this reads bit depth {BIT_DEPTH}, "
            f"colour type {PNG_PALETTE} or {PNG_RGBA} and 0 for the rest"
        )
    return width, height, colour_type


def _png_rows(compressed: bytes | bytearray, width: int, height: int, per_pixel: int) -> list[bytes]:
    """The rows of a PNG file's image data, inflated and unfiltered."""
    stride = width * per_pixel
    try:
        raw = zlib.decompress(compressed)
    except zlib.error as error:
        raise UiArtError(f"the PNG's image data does not inflate: {error}") from error
    if len(raw) != height * (stride + 1):
        raise UiArtError(f"the PNG's image data inflates to {len(raw)} bytes, not {height * (stride + 1)}")
    rows: list[bytes] = []
    previous = bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        current = bytearray(raw[start + 1 : start + 1 + stride])
        _unfilter_row(raw[start], current, previous, per_pixel)
        rows.append(bytes(current))
        previous = current
    return rows


def _paeth(left: int, above: int, upper_left: int) -> int:
    """The PNG Paeth predictor: whichever neighbour is nearest their gradient's estimate."""
    estimate = left + above - upper_left
    distances = (abs(estimate - left), abs(estimate - above), abs(estimate - upper_left))
    if distances[0] <= distances[1] and distances[0] <= distances[2]:
        return left
    return above if distances[1] <= distances[2] else upper_left


def _predict(kind: int, left: int, above: int, upper_left: int) -> int:
    """What PNG row filter `kind`, one of Sub to Paeth, predicts for a byte with these neighbours."""
    if kind == FILTER_SUB:
        return left
    if kind == FILTER_UP:
        return above
    if kind == FILTER_AVERAGE:
        return (left + above) // 2
    return _paeth(left, above, upper_left)


def _unfilter_row(kind: int, current: bytearray, previous: bytearray, per_pixel: int) -> None:
    """Undo one row's PNG filter in place, given the row above it, already unfiltered."""
    if kind == FILTER_NONE:
        return
    if kind > FILTER_PAETH:
        raise UiArtError(f"a PNG row has the filter {kind}, not one of the five")
    for x in range(len(current)):
        left = current[x - per_pixel] if x >= per_pixel else 0
        upper_left = previous[x - per_pixel] if x >= per_pixel else 0
        current[x] = (current[x] + _predict(kind, left, previous[x], upper_left)) & 0xFF


def _palette_pixels(rows: list[bytes], palette: bytes, transparency: bytes) -> bytes:
    """RGBA pixels for rows of palette indexes: each index's colour from PLTE, and its alpha from tRNS
    or else opaque."""
    if not palette:
        raise UiArtError("the palette PNG has no PLTE chunk")
    colours = len(palette) // 3
    alphas = transparency[:colours] + b"\xff" * (colours - len(transparency))
    table = [palette[index * 3 : index * 3 + 3] + alphas[index : index + 1] for index in range(colours)]
    pixels = bytearray()
    for y, row in enumerate(rows):
        for index in row:
            if index >= colours:
                raise UiArtError(f"the PNG's row {y} has the index {index}, past its {colours} colours")
            pixels += table[index]
    return bytes(pixels)


def write_png(image: Image, comment: str | None = None) -> bytes:
    """Encode `image` as an RGBA PNG file of 8 bits per channel, each row without a filter; with
    `comment`, a tEXt chunk of keyword Comment and that text, in Latin-1, between the header and the
    pixels. A comment that Latin-1 can't hold, or that holds a NUL, raises UiArtError."""
    out = bytearray(PNG_SIGNATURE)
    _append_chunk(
        out, b"IHDR", struct.pack(">IIBBBBB", image.width, image.height, BIT_DEPTH, PNG_RGBA, 0, 0, 0)
    )
    if comment is not None:
        try:
            text = comment.encode("latin-1")
        except UnicodeEncodeError as error:
            raise UiArtError(f"the comment {comment!r} is not Latin-1 text: {error}") from error
        if b"\x00" in text:
            raise UiArtError(f"the comment {comment!r} holds a NUL, which a tEXt chunk's text may not")
        _append_chunk(out, b"tEXt", b"Comment\x00" + text)
    raw = bytearray()
    for y in range(image.height):
        start = y * image.width * 4
        raw.append(0)
        raw += image.pixels[start : start + image.width * 4]
    _append_chunk(out, b"IDAT", zlib.compress(bytes(raw), 9))
    _append_chunk(out, b"IEND", b"")
    return bytes(out)


def _append_chunk(out: bytearray, kind: bytes, payload: bytes) -> None:
    """`kind` and `payload` as one PNG chunk with its CRC over both."""
    out += struct.pack(">I", len(payload)) + kind + payload
    out += struct.pack(">I", zlib.crc32(kind + payload))


def key_out(image: Image, colour: tuple[int, int, int]) -> Image:
    """`image` with every pixel of exactly `colour` made fully transparent, (0, 0, 0, 0)."""
    red, green, blue = colour
    pixels = bytearray(image.pixels)
    for base in range(0, len(pixels), 4):
        if pixels[base] == red and pixels[base + 1] == green and pixels[base + 2] == blue:
            pixels[base : base + 4] = b"\x00\x00\x00\x00"
    return Image(image.width, image.height, bytes(pixels))


def crop(image: Image, left: int, top: int, width: int, height: int) -> Image:
    """The part of `image` with its top-left corner at (`left`, `top`) and the given size, which
    must lie inside it."""
    if width < 1 or height < 1:
        raise UiArtError(f"a crop of {width}x{height} is smaller than one pixel")
    if left < 0 or top < 0 or left + width > image.width or top + height > image.height:
        raise UiArtError(
            f"the {width}x{height} part at ({left}, {top}) does not lie inside the "
            f"{image.width}x{image.height} image"
        )
    pixels = bytearray()
    for y in range(top, top + height):
        start = (y * image.width + left) * 4
        pixels += image.pixels[start : start + width * 4]
    return Image(width, height, bytes(pixels))


def centre_crop(image: Image, width: int, height: int) -> Image:
    """The centred part of `image` of the given size, which must fit inside it; an odd margin leaves
    the extra pixel at the right or the bottom."""
    if width < 1 or height < 1:
        raise UiArtError(f"a crop of {width}x{height} is smaller than one pixel")
    if width > image.width or height > image.height:
        raise UiArtError(
            f"the centred part of {width}x{height} does not fit inside the {image.width}x{image.height} image"
        )
    return crop(image, (image.width - width) // 2, (image.height - height) // 2, width, height)


def scale(image: Image, width: int, height: int) -> Image:
    """`image` resized to the given size by bilinear interpolation of premultiplied colours, each output pixel
    sampling the source at its centre, with the edges' pixels repeated outwards."""
    if width < 1 or height < 1:
        raise UiArtError(f"a scale to {width}x{height} is smaller than one pixel")

    last_x = image.width - 1
    last_y = image.height - 1
    out = bytearray(width * height * 4)
    for y in range(height):
        sy = min(max((y + 0.5) * image.height / height - 0.5, 0.0), float(last_y))
        top = int(sy)
        bottom = min(top + 1, last_y)
        fy = sy - top
        for x in range(width):
            sx = min(max((x + 0.5) * image.width / width - 0.5, 0.0), float(last_x))
            left = int(sx)
            right = min(left + 1, last_x)
            fx = sx - left

            corners = (
                (left, top, (1.0 - fx) * (1.0 - fy)),
                (right, top, fx * (1.0 - fy)),
                (left, bottom, (1.0 - fx) * fy),
                (right, bottom, fx * fy),
            )
            totals = [0.0, 0.0, 0.0, 0.0]
            for px, py, weight in corners:
                base = (py * image.width + px) * 4
                alpha = image.pixels[base + 3] / 255.0
                for channel in range(3):
                    totals[channel] += image.pixels[base + channel] * alpha * weight
                totals[3] += image.pixels[base + 3] * weight

            base = (y * width + x) * 4
            if totals[3] <= 0.0:
                out[base : base + 4] = b"\x00\x00\x00\x00"
            else:
                for channel in range(3):
                    out[base + channel] = _clamp_channel(totals[channel] * 255.0 / totals[3])
                out[base + 3] = _clamp_channel(totals[3])

    return Image(width, height, bytes(out))


def _clamp_channel(value: float) -> int:
    """`value` rounded half up and clamped to 0 to 255."""
    return min(255, max(0, int(value + 0.5)))


def cover(image: Image, width: int, height: int) -> Image:
    """`image` cut to its largest centred part with the shape of `width` by `height`, then scaled
    to that size."""
    if width < 1 or height < 1:
        raise UiArtError(f"a cover of {width}x{height} is smaller than one pixel")
    if image.width * height > width * image.height:
        part_width = round(image.height * width / height)
        part_height = image.height
    else:
        part_width = image.width
        part_height = round(image.width * height / width)
    return scale(centre_crop(image, part_width, part_height), width, height)


def add_row_below(base: Image, images: Sequence[Image]) -> tuple[Image, tuple[tuple[int, int], ...]]:
    """`base` with `images` placed left to right in a row below it, on a canvas as wide as the
    wider of `base` and the row, and as high as `base` and the row's highest image together; pixels
    that nothing covers are transparent. Returns the image and each placed image's top-left corner."""
    if not images:
        return base, ()

    canvas_width = max(base.width, sum(image.width for image in images))
    canvas_height = base.height + max(image.height for image in images)
    pixels = bytearray(canvas_width * canvas_height * 4)

    for y in range(base.height):
        start = y * base.width * 4
        target = y * canvas_width * 4
        pixels[target : target + base.width * 4] = base.pixels[start : start + base.width * 4]

    corners: list[tuple[int, int]] = []
    x = 0
    for image in images:
        for y in range(image.height):
            start = y * image.width * 4
            target = ((base.height + y) * canvas_width + x) * 4
            pixels[target : target + image.width * 4] = image.pixels[start : start + image.width * 4]
        corners.append((x, base.height))
        x += image.width

    return Image(canvas_width, canvas_height, bytes(pixels)), tuple(corners)


def pad_to_power_of_two(image: Image) -> Image:
    """`image` at the top-left of a transparent canvas whose sides are the least powers of two at or
    above its own: both renderers, the engine's OpenGL and our Metal, refuse a chrome image of any
    other size."""
    width = 1 << (image.width - 1).bit_length()
    height = 1 << (image.height - 1).bit_length()
    if (width, height) == (image.width, image.height):
        return image
    pixels = bytearray(width * height * 4)
    row = image.width * 4
    for y in range(image.height):
        pixels[y * width * 4 : y * width * 4 + row] = image.pixels[y * row : (y + 1) * row]
    return Image(width, height, bytes(pixels))


def blank(width: int, height: int) -> Image:
    """A fully transparent image of `width` by `height`."""
    if width < 1 or height < 1:
        raise UiArtError(f"a blank image of {width}x{height} is smaller than one pixel")
    return Image(width, height, b"\x00\x00\x00\x00" * (width * height))


def chrome_region(chrome_text: str, collection: str, region: str) -> tuple[int, int, int, int]:
    """The left, top, width and height of `region` in `collection` of a chrome file's MiniYaml text."""
    try:
        nodes = parse_miniyaml(chrome_text)
    except ContentSpecError as error:
        raise UiArtError(f"the chrome is not valid MiniYaml: {error}") from error

    node = next((node for node in nodes if node.key == collection), None)
    if node is None:
        raise UiArtError(f"the chrome has no '{collection}' collection")

    regions = next((child for child in node.children if child.key == "Regions"), None)
    if regions is None:
        raise UiArtError(f"the chrome's '{collection}' collection has no Regions")

    entry = next((child for child in regions.children if child.key == region), None)
    if entry is None or entry.value is None:
        raise UiArtError(f"the chrome's '{collection}' collection has no '{region}' region")

    try:
        left, top, width, height = (int(part) for part in entry.value.split(","))
    except ValueError as error:
        raise UiArtError(
            f"the chrome's '{region}' region of '{collection}' is not four integers: {entry.value}"
        ) from error
    return left, top, width, height


def make_flags(
    buttons: Image, flags: Sequence[Image], width: int, height: int
) -> tuple[Image, tuple[tuple[int, int], ...]]:
    """Upstream's flags image with each flag in a row below it, its key colour keyed out and the
    flag centre-cropped to `width` by `height`; and each flag's top-left corner in the result."""
    return add_row_below(
        buttons, [centre_crop(key_out(flag, FLAG_KEY_COLOUR), width, height) for flag in flags]
    )


def make_insignia(frame: Image, width: int, height: int) -> Image:
    """A radar insignia of `width` by `height` from the sprite frame that holds it."""
    return cover(frame, width, height)


def load_upstream(chrome_text: str, buttons_png: bytes) -> Upstream:
    """Upstream's flags image read from `buttons_png`, and the flag's and the insignia's sizes from the
    regions FLAG_SIZE_REGION and INSIGNIA_SIZE_REGION of `chrome_text`."""
    _, _, flag_width, flag_height = chrome_region(chrome_text, *FLAG_SIZE_REGION)
    _, _, insignia_width, insignia_height = chrome_region(chrome_text, *INSIGNIA_SIZE_REGION)
    return Upstream(read_png(buttons_png), (flag_width, flag_height), (insignia_width, insignia_height))


def compose(
    art: ArtList, upstream: Upstream, output: pathlib.Path, flags: Sequence[Image], frames: Sequence[Image]
) -> tuple[dict[pathlib.Path, Image], tuple[tuple[int, int], ...]]:
    """The images to write into `output`, each padded to powers of two: flags.png, upstream's flags
    image with `flags`, one for each flag of `art` in its order, in a row below it; and
    radar-<suffix>.png for each insignia of `art`, made from its frame among `frames`, in the same order.
    Also each flag's top-left corner in flags.png. Flags or frames of another count than the list's
    raise UiArtError."""
    if len(flags) != len(art.flags):
        raise UiArtError(f"the list has {len(art.flags)} flags but there are {len(flags)} to place")
    if len(frames) != len(art.insignias):
        raise UiArtError(
            f"the list has {len(art.insignias)} insignias but there are {len(frames)} frames for them"
        )

    flag_width, flag_height = upstream.flag_size
    insignia_width, insignia_height = upstream.insignia_size
    flags_image, corners = make_flags(upstream.buttons, flags, flag_width, flag_height)

    images: dict[pathlib.Path, Image] = {output / "flags.png": pad_to_power_of_two(flags_image)}
    for insignia, frame in zip(art.insignias, frames, strict=True):
        images[output / f"radar-{insignia.suffix}.png"] = pad_to_power_of_two(
            make_insignia(frame, insignia_width, insignia_height)
        )
    return images, corners


def placeholder_images(art: ArtList, output: pathlib.Path, upstream: Upstream) -> dict[pathlib.Path, Image]:
    """The images that `compose` makes from blank flags of the flag size and blank frames of the
    insignia size: the files an import writes, of the same sizes and layout, with every listed flag and
    insignia transparent, so that the mod loads on a machine without the game's files."""
    flag_width, flag_height = upstream.flag_size
    insignia_width, insignia_height = upstream.insignia_size
    images, _ = compose(
        art,
        upstream,
        output,
        [blank(flag_width, flag_height) for _ in art.flags],
        [blank(insignia_width, insignia_height) for _ in art.insignias],
    )
    return images


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--list", type=pathlib.Path, default=LIST, help="the list of flags and insignias")
    parser.add_argument("--output", type=pathlib.Path, default=OUTPUT, help="where to write the images")
    parser.add_argument("--mod", default="yr", help="the mod whose files are extracted")
    parser.add_argument("--dotnet", default="dotnet", help="the dotnet that runs the engine utility")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="make the images but write nothing and say what would be written",
    )
    return parser


def flag_image(flag: Flag, folder: pathlib.Path, size: tuple[int, int]) -> Image:
    """The flag's image: its PCX file read from `folder`, where it was extracted, or its drawing at
    `size`, the flag size of upstream's chrome."""
    if flag.drawing is not None:
        width, height = size
        return Image(width, height, flag_drawings.draw(flag.drawing, width, height))
    if flag.file is None:
        raise UiArtError(f"the flag of {flag.faction} has neither a file nor a drawing")
    return read_pcx((folder / flag.file).read_bytes())


def _frame(folder: pathlib.Path, insignia: Insignia, mod: str, dotnet: str) -> Image:
    """The insignia's frame of its sprite, extracted into `folder`, as the engine utility converts it."""
    try:
        extract_game_files.run_utility(
            REPO_ROOT, mod, ["--png", insignia.sprite, insignia.palette], folder, dotnet=dotnet
        )
    except ExtractError as error:
        raise UiArtError(f"{insignia.sprite}: {error}") from error
    # The utility names each frame after its sprite, with the frame's number in four digits.
    path = folder / f"{pathlib.PurePath(insignia.sprite).stem}-{insignia.frame:04d}.png"
    if not path.is_file():
        raise UiArtError(f"{insignia.sprite} has no frame {insignia.frame}")
    return read_png(path.read_bytes())


def main(argv: list[str] | None = None) -> int:
    """Extract the listed files through the engine utility, make the images and write them."""
    args = _build_parser().parse_args(argv)
    try:
        art = load_list(read_utf8(args.list))
        upstream = load_upstream(read_utf8(UPSTREAM_CHROME), UPSTREAM_BUTTONS.read_bytes())
        names = [flag.file for flag in art.flags if flag.file is not None]
        names += [name for insignia in art.insignias for name in (insignia.sprite, insignia.palette)]

        STAGING.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=STAGING, prefix=".ui-art-") as directory:
            folder = pathlib.Path(directory)
            extract_game_files.extract(
                REPO_ROOT, args.mod, list(dict.fromkeys(names)), folder, dotnet=args.dotnet
            )
            flags = [flag_image(flag, folder, upstream.flag_size) for flag in art.flags]
            frames = [_frame(folder, insignia, args.mod, args.dotnet) for insignia in art.insignias]
            images, corners = compose(art, upstream, args.output, flags, frames)

        verb = "would write" if args.dry_run else "wrote"
        for path, image in images.items():
            check_output_path(path, REPO_ROOT)
            if not args.dry_run:
                write_bytes_atomically(path, write_png(image))
            print(f"ui_art: {verb} {path} ({image.width}x{image.height})")
        for flag, (x, y) in zip(art.flags, corners, strict=True):
            print(f"ui_art: flag {flag.faction} at {x},{y}")
        return 0
    except (UiArtError, FlagDrawingError, OSError, ExtractError, OutputPathError, TextFileError) as error:
        print(f"ui_art: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
