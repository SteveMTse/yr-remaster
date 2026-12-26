"""Draws the flat chrome art of the mod's panels and writes the collections that cut it (D-298).

Every panel draws its frames from a few chrome collections, which ra2 cuts from one sheet of red art. This
tool draws flat art of the mod's own for them, main menu 2's navy with rounded corners and amber for what is
chosen (docs/design/flat-panels.md), and the touch HUD's buttons, which have collections of their own (D-301).
It draws one sheet at each density that the engine picks by the screen's scale, and writes
mods/yr/chrome-flat.yaml, which cuts the collections from the sheets at their places at 1x.
The plan below is the one place that says where each piece stands and how it looks, so the sheets and the
collections can't disagree. Nothing here comes from the game's files.

The build draws the sheets (`make`, through --sheets) into a folder that git ignores, as the repository keeps
no image of its own; the collections are text, committed, and a test keeps them as this tool writes them.
"""

from __future__ import annotations

import argparse
import math
import pathlib
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "import"))

from output_paths import write_bytes_atomically
from ui_art import Image, write_png

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

# The densities that ChromeProvider picks among by the screen's scale: Image, Image2x and Image3x.
DENSITIES = (1, 2, 3)

# The sheet's width at 1x, which keeps it within 1024 pixels square at 3x, and the clear room around each
# piece, which keeps the engine's linear filtering from sampling a neighbour.
SHEET_WIDTH = 336
GUTTER = 2

# The sizes of a panel's middle. The engine tiles a panel's middle and its edges along a widget, one quad
# for each tile and a new sprite for each that it cuts at the widget's edge, at every frame
# (WidgetUtils.FillRectWithSprite). So a middle is as large as the widgets that draw it need: a window's, a
# card's, an inset's and the HUD's frames fill much of a screen; a button, a field or a row is wide and short;
# a scroll bar's button, a check box and a slider's thumb are small.
LARGE_MIDDLE = 64
MIDDLE = 32
SMALL_MIDDLE = 16

# The width of the amber bar at a chosen piece's left edge, as main menu 2's chosen entry has it.
BAR_WIDTH = 3

OPAQUE = 255

Colour = tuple[int, int, int, int]
Point = tuple[float, float]


class FlatChromeError(ValueError):
    """A colour, a plan or a sheet that this tool can't use."""


def colour(text: str, alpha: int = OPAQUE) -> Colour:
    """The colour that `text`, six hexadecimal digits after a '#', names, with `alpha`."""
    digits = text.removeprefix("#")
    if len(digits) != len("RRGGBB") or any(c not in "0123456789abcdefABCDEF" for c in digits):
        raise FlatChromeError(f"{text!r} is not a colour of the form #RRGGBB")
    if not 0 <= alpha <= OPAQUE:
        raise FlatChromeError(f"the alpha {alpha} is not between 0 and {OPAQUE}")
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16), alpha


# Main menu 2's colours (docs/design/ios-layouts.md, "Main menu 2"), and the shades between them.
GROUND = colour("#0B1220")
CARD = colour("#111A2B")
INSET = colour("#0A0F1A")
LINE = colour("#1E293B")
LINE_STRONG = colour("#334155")
LINE_HOVER = colour("#475569")
LINE_LIGHT = colour("#64748B")
BUTTON = colour("#1F2937")
BUTTON_HOVER = colour("#273449")
BUTTON_PRESSED = colour("#111827")
BUTTON_DISABLED = colour("#161E2C")
CHOSEN = colour("#2A3A55")
CHOSEN_HOVER = colour("#31435F")
CHOSEN_PRESSED = colour("#23324A")
ROW_HOVER = colour("#172235")
BAND = colour("#162033")
AMBER = colour("#F59E0B")
AMBER_LIGHT = colour("#FBBF24")
AMBER_DARK = colour("#D97706")
AMBER_DIM = colour("#92400E")
INK = colour("#F8FAFC")
INK_SOFT = colour("#CBD5E1")
INK_GREY = colour("#94A3B8")
CLEAR = (0, 0, 0, 0)


@dataclass(frozen=True)
class Panel:
    """A nine-slice piece: a rounded rectangle of `fill`, with a border one point wide of `border` where one
    is given, and an amber bar of BAR_WIDTH points at its left edge where `bar` is given. Each corner is
    `corner` points square and holds the rounding of `radius`; the middle is `middle` points square."""

    name: str
    fill: Colour
    radius: int
    corner: int
    border: Colour | None = None
    bar: Colour | None = None
    middle: int = MIDDLE

    @property
    def size(self) -> tuple[int, int]:
        side = 2 * self.corner + self.middle
        return side, side

    def colour_at(self, x: float, y: float, density: int) -> Colour:
        """The colour of the pixel whose centre is at (`x`, `y`) in the piece drawn at `density`."""
        width, height = (side * density for side in self.size)
        distance = _rounded_box_distance(x, y, width, height, self.radius * density)
        outer = _coverage(distance)
        if outer == 0:
            return CLEAR
        fill = self.fill
        if self.bar is not None:
            fill = _mix(fill, self.bar, min(max(BAR_WIDTH * density - (x - 0.5), 0.0), 1.0))
        if self.border is None:
            return _quantize(fill[:3], outer * fill[3] / OPAQUE)
        inner = _coverage(distance + density)
        rgb = [(fill[i] * inner + self.border[i] * (outer - inner)) / outer for i in range(3)]
        return _quantize(rgb, outer * fill[3] / OPAQUE)


@dataclass(frozen=True)
class Icon:
    """Lines of `thickness` points with round ends through the points of each of `lines`, in `ink`, in a
    piece of `width` by `height` points."""

    name: str
    width: int
    height: int
    ink: Colour
    lines: tuple[tuple[Point, ...], ...]
    thickness: float = 2.0

    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

    def colour_at(self, x: float, y: float, density: int) -> Colour:
        """The colour of the pixel whose centre is at (`x`, `y`) in the piece drawn at `density`."""
        distance = min(
            _segment_distance(x / density, y / density, line[i], line[i + 1])
            for line in self.lines
            for i in range(len(line) - 1)
        )
        coverage = _coverage((distance - self.thickness / 2) * density)
        if coverage == 0:
            return CLEAR
        return _quantize(self.ink[:3], coverage * self.ink[3] / OPAQUE)


@dataclass(frozen=True)
class Block:
    """A solid rectangle of `width` by `height` points in `ink`: a line or a tick."""

    name: str
    width: int
    height: int
    ink: Colour

    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

    def colour_at(self, x: float, y: float, density: int) -> Colour:  # noqa: ARG002 (the pieces' common call)
        """The colour of every pixel of the piece."""
        return self.ink


Piece = Panel | Icon | Block


def _rounded_box_distance(x: float, y: float, width: float, height: float, radius: float) -> float:
    """The signed distance from (`x`, `y`) to the edge of a box from (0, 0) to (`width`, `height`) with
    corners of `radius`: negative inside."""
    qx = abs(x - width / 2) - (width / 2 - radius)
    qy = abs(y - height / 2) - (height / 2 - radius)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    return outside + min(max(qx, qy), 0.0) - radius


def _segment_distance(x: float, y: float, start: Point, end: Point) -> float:
    """The distance from (`x`, `y`) to the segment from `start` to `end`."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else min(max(((x - start[0]) * dx + (y - start[1]) * dy) / length, 0.0), 1.0)
    return math.hypot(x - (start[0] + t * dx), y - (start[1] + t * dy))


def _coverage(distance: float) -> float:
    """How much of a pixel a shape covers whose edge lies `distance` pixels from the pixel's centre, which is
    inside where the distance is negative."""
    return min(max(0.5 - distance, 0.0), 1.0)


def _mix(base: Colour, top: Colour, amount: float) -> Colour:
    """`top` over `base` by `amount`, from 0 to 1, with `base`'s alpha."""
    r, g, b = (base[i] + (top[i] - base[i]) * amount for i in range(3))
    return int(r + 0.5), int(g + 0.5), int(b + 0.5), base[3]


def _quantize(rgb: Sequence[float], alpha: float) -> Colour:
    """A colour of 8-bit channels, not premultiplied, as the engine's PNG loader expects, from channels and
    an alpha between 0 and 1."""
    r, g, b = (min(max(int(v + 0.5), 0), OPAQUE) for v in rgb)
    return r, g, b, min(max(int(alpha * OPAQUE + 0.5), 0), OPAQUE)


DOWN = ((4.5, 6.0), (8.0, 9.5), (11.5, 6.0))
UP = ((4.5, 10.0), (8.0, 6.5), (11.5, 10.0))
LEFT = ((10.0, 4.5), (6.5, 8.0), (10.0, 11.5))
RIGHT = ((6.0, 4.5), (9.5, 8.0), (6.0, 11.5))
TICK = ((3.5, 8.5), (6.5, 11.5), (12.5, 4.5))
CROSS = (((4.5, 4.5), (11.5, 11.5)), ((11.5, 4.5), (4.5, 11.5)))


def _symbol(name: str, ink: Colour, *lines: tuple[Point, ...]) -> Icon:
    """A symbol of 16 points square, the size of ra2's markers and ticks."""
    return Icon(name, 16, 16, ink, lines)


# Every piece of the sheet, which layout() places the tallest first. The names are the pieces', not the
# collections'.
PIECES: tuple[Piece, ...] = (
    Panel("window", GROUND, radius=12, corner=12, border=LINE, middle=LARGE_MIDDLE),
    Panel("card", CARD, radius=6, corner=6, border=LINE, middle=LARGE_MIDDLE),
    Panel("inset", INSET, radius=8, corner=8, border=LINE, middle=LARGE_MIDDLE),
    Panel("tooltip", BUTTON_PRESSED, radius=8, corner=8, border=LINE_STRONG, middle=LARGE_MIDDLE),
    Panel("button", BUTTON, radius=8, corner=8, border=LINE_STRONG),
    Panel("button-hover", BUTTON_HOVER, radius=8, corner=8, border=LINE_HOVER),
    Panel("button-pressed", BUTTON_PRESSED, radius=8, corner=8, border=LINE_STRONG),
    Panel("button-disabled", BUTTON_DISABLED, radius=8, corner=8, border=LINE),
    Panel("chosen", CHOSEN, radius=8, corner=8, bar=AMBER),
    Panel("chosen-hover", CHOSEN_HOVER, radius=8, corner=8, bar=AMBER),
    Panel("chosen-pressed", CHOSEN_PRESSED, radius=8, corner=8, bar=AMBER),
    Panel("chosen-disabled", LINE, radius=8, corner=8, bar=AMBER_DIM),
    Panel("field", INSET, radius=6, corner=6, border=LINE_STRONG),
    Panel("field-hover", INSET, radius=6, corner=6, border=LINE_HOVER),
    Panel("field-focused", INSET, radius=6, corner=6, border=AMBER),
    Panel("field-disabled", BUTTON_PRESSED, radius=6, corner=6, border=LINE),
    Panel("row-hover", ROW_HOVER, radius=6, corner=6),
    Panel("row-pressed", BUTTON_PRESSED, radius=6, corner=6),
    Panel("row-chosen", CHOSEN, radius=6, corner=6, bar=AMBER),
    Panel("scroll", BUTTON, radius=4, corner=4, middle=SMALL_MIDDLE),
    Panel("scroll-hover", BUTTON_HOVER, radius=4, corner=4, middle=SMALL_MIDDLE),
    Panel("scroll-pressed", BUTTON_PRESSED, radius=4, corner=4, middle=SMALL_MIDDLE),
    Panel("scroll-disabled", BUTTON_DISABLED, radius=4, corner=4, middle=SMALL_MIDDLE),
    Panel("band", BAND, radius=4, corner=4),
    Panel("box", INSET, radius=4, corner=4, border=LINE_HOVER, middle=SMALL_MIDDLE),
    Panel("box-hover", INSET, radius=4, corner=4, border=LINE_LIGHT, middle=SMALL_MIDDLE),
    Panel("box-pressed", BUTTON_PRESSED, radius=4, corner=4, border=LINE_LIGHT, middle=SMALL_MIDDLE),
    Panel("box-disabled", BUTTON_PRESSED, radius=4, corner=4, border=LINE, middle=SMALL_MIDDLE),
    Panel("box-chosen", INSET, radius=4, corner=4, border=AMBER, middle=SMALL_MIDDLE),
    Panel("track", LINE_STRONG, radius=2, corner=2),
    Panel("thumb", AMBER, radius=10, corner=10, middle=SMALL_MIDDLE),
    Panel("thumb-hover", AMBER_LIGHT, radius=10, corner=10, middle=SMALL_MIDDLE),
    Panel("thumb-pressed", AMBER_DARK, radius=10, corner=10, middle=SMALL_MIDDLE),
    Panel("thumb-disabled", LINE_HOVER, radius=10, corner=10, middle=SMALL_MIDDLE),
    Panel("bar", AMBER, radius=6, corner=6),
    Panel("amber", AMBER, radius=8, corner=8, middle=SMALL_MIDDLE),
    Panel("amber-hover", AMBER_LIGHT, radius=8, corner=8, middle=SMALL_MIDDLE),
    Panel("amber-pressed", AMBER_DARK, radius=8, corner=8, middle=SMALL_MIDDLE),
    Panel("amber-disabled", AMBER_DIM, radius=8, corner=8, middle=SMALL_MIDDLE),
    Panel("key", BUTTON_DISABLED, radius=8, corner=8, border=LINE_STRONG, middle=SMALL_MIDDLE),
    Panel("key-hover", BUTTON_HOVER, radius=8, corner=8, border=LINE_HOVER, middle=SMALL_MIDDLE),
    Panel("key-pressed", BUTTON_PRESSED, radius=8, corner=8, border=LINE_STRONG, middle=SMALL_MIDDLE),
    Panel("key-used", BUTTON, radius=8, corner=8, border=AMBER, middle=SMALL_MIDDLE),
    Panel("key-used-hover", BUTTON_HOVER, radius=8, corner=8, border=AMBER_LIGHT, middle=SMALL_MIDDLE),
    Panel("key-used-pressed", BUTTON_PRESSED, radius=8, corner=8, border=AMBER_DARK, middle=SMALL_MIDDLE),
    _symbol("down", INK_SOFT, DOWN),
    _symbol("down-disabled", LINE_HOVER, DOWN),
    _symbol("up", INK_SOFT, UP),
    _symbol("up-disabled", LINE_HOVER, UP),
    _symbol("left", INK_SOFT, LEFT),
    _symbol("left-disabled", LINE_HOVER, LEFT),
    _symbol("right", INK_SOFT, RIGHT),
    _symbol("right-disabled", LINE_HOVER, RIGHT),
    _symbol("tick", AMBER_LIGHT, TICK),
    _symbol("tick-pressed", AMBER_DIM, TICK),
    _symbol("tick-hint", LINE_HOVER, TICK),
    _symbol("cross", INK, *CROSS),
    _symbol("cross-pressed", INK_GREY, *CROSS),
    Block("separator", 1, 19, LINE_HOVER),
    Block("separator-hover", 1, 19, LINE_LIGHT),
    Block("separator-quiet", 1, 19, LINE),
    Block("slider-tick", 2, 4, LINE_HOVER),
)

# The collections that the sheet serves, in the order that chrome-flat.yaml lists them. A collection that is
# a panel names its piece; one of named images maps each image to its piece, or to None for no picture. The
# images' names are those that ra2's collections have and its widgets ask for.
RegionCut = dict[str, str | None]
COLLECTIONS: tuple[tuple[str, str | RegionCut], ...] = (
    ("dialog", "window"),
    ("dialog2", "card"),
    ("dialog3", "inset"),
    ("dialog4", "tooltip"),
    ("button", "button"),
    ("button-hover", "button-hover"),
    ("button-pressed", "button-pressed"),
    ("button-disabled", "button-disabled"),
    ("button-highlighted", "chosen"),
    ("button-highlighted-hover", "chosen-hover"),
    ("button-highlighted-pressed", "chosen-pressed"),
    ("button-highlighted-disabled", "chosen-disabled"),
    ("newsbutton-highlighted", "chosen"),
    ("textfield", "field"),
    ("textfield-hover", "field-hover"),
    ("textfield-focused", "field-focused"),
    ("textfield-disabled", "field-disabled"),
    ("scrollpanel-bg", "inset"),
    ("scrollpanel-button", "scroll"),
    ("scrollpanel-button-hover", "scroll-hover"),
    ("scrollpanel-button-pressed", "scroll-pressed"),
    ("scrollpanel-button-disabled", "scroll-disabled"),
    ("scrollitem-hover", "row-hover"),
    ("scrollitem-pressed", "row-pressed"),
    ("scrollitem-highlighted", "row-chosen"),
    ("scrollheader", "band"),
    ("scrollheader-highlighted", "band"),
    ("separator", "band"),
    ("observer-scrollpanel-button", "scroll"),
    ("observer-scrollpanel-button-hover", "scroll-hover"),
    ("observer-scrollpanel-button-pressed", "scroll-pressed"),
    ("observer-scrollpanel-button-disabled", "scroll-disabled"),
    ("observer-scrollheader", "band"),
    ("observer-scrollheader-highlighted", "band"),
    ("observer-scrollitem-hover", "row-hover"),
    ("observer-scrollitem-pressed", "row-pressed"),
    ("observer-scrollitem-highlighted", "row-chosen"),
    ("checkbox", "box"),
    ("checkbox-hover", "box-hover"),
    ("checkbox-pressed", "box-pressed"),
    ("checkbox-disabled", "box-disabled"),
    ("checkbox-highlighted", "box-chosen"),
    ("slider-track", "track"),
    ("slider-thumb", "thumb"),
    ("slider-thumb-hover", "thumb-hover"),
    ("slider-thumb-pressed", "thumb-pressed"),
    ("slider-thumb-disabled", "thumb-disabled"),
    ("progressbar-bg", "inset"),
    ("progressbar-thumb", "bar"),
    ("slider", {"tick": "slider-tick"}),
    (
        "checkmark-tick",
        {
            "checked": "tick",
            "checked-pressed": "tick-pressed",
            "unchecked": None,
            "unchecked-pressed": "tick-hint",
        },
    ),
    (
        "checkmark-cross",
        {
            "checked": "cross",
            "checked-pressed": "cross-pressed",
            "unchecked": None,
            "unchecked-pressed": "cross-pressed",
        },
    ),
    ("dropdown-decorations", {"marker": "down", "marker-disabled": "down-disabled"}),
    (
        "scrollpanel-decorations",
        {
            "down": "down",
            "down-disabled": "down-disabled",
            "up": "up",
            "up-disabled": "up-disabled",
            "right": "right",
            "right-disabled": "right-disabled",
            "left": "left",
            "left-disabled": "left-disabled",
        },
    ),
    (
        "dropdown-separators",
        {
            "separator": "separator",
            "separator-hover": "separator-hover",
            "separator-pressed": "separator-quiet",
            "separator-disabled": "separator-quiet",
            "observer-separator": "separator",
        },
    ),
)

# The touch HUD's own collections (docs/design/ios-layouts.md, D-301), which ra2 has none of: its buttons,
# the panels' buttons that turn amber where chosen, and the keys of the control groups, whose edge turns
# amber where a group has units. Each family has every frame that a button asks for.
HUD_COLLECTIONS: tuple[tuple[str, str | RegionCut], ...] = (
    ("hud-button", "button"),
    ("hud-button-hover", "button-hover"),
    ("hud-button-pressed", "button-pressed"),
    ("hud-button-disabled", "button-disabled"),
    ("hud-button-highlighted", "amber"),
    ("hud-button-highlighted-hover", "amber-hover"),
    ("hud-button-highlighted-pressed", "amber-pressed"),
    ("hud-button-highlighted-disabled", "amber-disabled"),
    ("hud-key", "key"),
    ("hud-key-hover", "key-hover"),
    ("hud-key-pressed", "key-pressed"),
    ("hud-key-disabled", "button-disabled"),
    ("hud-key-highlighted", "key-used"),
    ("hud-key-highlighted-hover", "key-used-hover"),
    ("hud-key-highlighted-pressed", "key-used-pressed"),
    ("hud-key-highlighted-disabled", "button-disabled"),
)

# ra2's collections that cut named images from its sheet and that are panels here: their images go, since the
# engine would cut them from the flat sheet at ra2's places.
DROPPED_REGIONS = frozenset({"dialog"})

SHEETS = {1: "flat.png", 2: "flat-2x.png", 3: "flat-3x.png"}
SHEET_FOLDER = pathlib.Path("mods/yr/uibits/generated")
SHEET_MOUNT = "yr|uibits/generated"
CHROME = pathlib.Path("mods/yr/chrome-flat.yaml")

HEADER = (
    "# The flat chrome of the panels (docs/design/flat-panels.md, D-298), written by",
    "# tools/art/flat_chrome.py: change the tool and run it, rather than this file. It gives ra2's",
    "# collections, and the touch HUD's own, flat art of the mod's own drawing, which the sheets",
    "# beside it hold at each density.",
)


@dataclass(frozen=True)
class Place:
    """Where a piece stands in the sheet at 1x."""

    x: int
    y: int
    width: int
    height: int


def layout(pieces: Sequence[Piece] = PIECES) -> tuple[dict[str, Place], int]:
    """Each piece's place, the tallest first, row after row from the top left, GUTTER apart and from the
    sheet's edges, and the sheet's height at 1x. Rows of pieces of like heights leave the least room clear."""
    places: dict[str, Place] = {}
    x = y = GUTTER
    row_height = 0
    for piece in sorted(pieces, key=lambda piece: -piece.size[1]):
        if piece.name in places:
            raise FlatChromeError(f"two pieces are named {piece.name!r}")
        width, height = piece.size
        if width + 2 * GUTTER > SHEET_WIDTH:
            raise FlatChromeError(f"the piece {piece.name!r} is wider than the sheet")
        if x + width + GUTTER > SHEET_WIDTH:
            x, y, row_height = GUTTER, y + row_height + GUTTER, 0
        places[piece.name] = Place(x, y, width, height)
        x += width + GUTTER
        row_height = max(row_height, height)
    return places, y + row_height + GUTTER


def _power_of_two_at_least(size: int) -> int:
    return 1 << (size - 1).bit_length()


def draw(density: int, pieces: Sequence[Piece] = PIECES) -> Image:
    """The sheet at `density`: every piece at its place, the rest clear. Its sides are powers of two, as both
    renderers, the engine's OpenGL and our Metal, require of a texture."""
    if density not in DENSITIES:
        raise FlatChromeError(f"the density {density} is none of {DENSITIES}")
    places, layout_height = layout(pieces)
    width = _power_of_two_at_least(SHEET_WIDTH * density)
    height = _power_of_two_at_least(layout_height * density)
    pixels = bytearray(width * height * 4)
    for piece in pieces:
        place = places[piece.name]
        for row in range(place.height * density):
            start = ((place.y * density + row) * width + place.x * density) * 4
            for column in range(place.width * density):
                offset = start + column * 4
                pixels[offset : offset + 4] = bytes(piece.colour_at(column + 0.5, row + 0.5, density))
    return Image(width, height, bytes(pixels))


def chrome_yaml(
    pieces: Sequence[Piece] = PIECES,
    collections: Sequence[tuple[str, str | RegionCut]] = COLLECTIONS + HUD_COLLECTIONS,
) -> str:
    """mods/yr/chrome-flat.yaml: each of `collections` cut from the sheets at its pieces' places."""
    places, _ = layout(pieces)
    panels = {piece.name: piece for piece in pieces if isinstance(piece, Panel)}
    lines = list(HEADER)
    for name, cut in collections:
        lines += ["", f"{name}:"]
        if name in DROPPED_REGIONS:
            lines.append("\t-Regions:")
        lines.append(f"\tImage: {SHEET_MOUNT}/{SHEETS[1]}")
        lines += [f"\tImage{density}x: {SHEET_MOUNT}/{SHEETS[density]}" for density in DENSITIES[1:]]
        if isinstance(cut, str):
            if cut not in panels:
                raise FlatChromeError(f"the collection {name!r} is cut from {cut!r}, which is no panel")
            place, corner, middle = places[cut], panels[cut].corner, panels[cut].middle
            nine_slice = (place.x, place.y, corner, corner, middle, middle, corner, corner)
            lines.append(f"\tPanelRegion: {', '.join(map(str, nine_slice))}")
            continue
        lines.append("\tRegions:")
        for image, piece in cut.items():
            if piece is None:
                lines.append(f"\t\t{image}: 0, 0, 0, 0")
            elif piece not in places:
                raise FlatChromeError(f"the image {name}/{image} is cut from {piece!r}, which is no piece")
            else:
                place = places[piece]
                lines.append(f"\t\t{image}: {place.x}, {place.y}, {place.width}, {place.height}")
    return "\n".join(lines) + "\n"


def sheet_files(root: pathlib.Path) -> Iterator[tuple[pathlib.Path, bytes]]:
    """Each sheet under `root`, with the PNG file that holds it."""
    for density in DENSITIES:
        yield root / SHEET_FOLDER / SHEETS[density], write_png(draw(density))


def chrome_stale(root: pathlib.Path) -> bool:
    """Whether the collections under `root` differ from what the tool writes."""
    path = root / CHROME
    return not path.is_file() or path.read_text(encoding="utf-8") != chrome_yaml()


def _write_if_changed(path: pathlib.Path, content: bytes, dry_run: bool) -> None:
    """Write `content` to `path` unless it holds it already, so that a build leaves the file's time alone."""
    if path.is_file() and path.read_bytes() == content:
        return
    if dry_run:
        print(f"would write {path}")
    else:
        write_bytes_atomically(path, content)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Draw the flat chrome art of the mod's panels into mods/yr/uibits/generated/flat.png, "
        "flat-2x.png and flat-3x.png, which git ignores, and write mods/yr/chrome-flat.yaml, which cuts "
        "ra2's chrome collections from them (docs/design/flat-panels.md). A file that holds what the tool "
        "would write is left alone."
    )
    parser.add_argument(
        "--out", type=pathlib.Path, default=REPO_ROOT, help="the repository to write into (default: this one)"
    )
    parser.add_argument(
        "--sheets",
        action="store_true",
        help="write only the sheets, as the build does, and not the collections",
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--check",
        action="store_true",
        help="write nothing, and exit with 1 if the collections differ from what the tool writes",
    )
    action.add_argument("--dry-run", action="store_true", help="write nothing; list what would be written")
    args = parser.parse_args(argv)

    if args.check:
        if chrome_stale(args.out):
            print(
                f"{args.out / CHROME}: differs from what tools/art/flat_chrome.py writes; run it",
                file=sys.stderr,
            )
            return 1
        return 0
    for path, content in sheet_files(args.out):
        _write_if_changed(path, content, args.dry_run)
    if not args.sheets:
        _write_if_changed(args.out / CHROME, chrome_yaml().encode("utf-8"), args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
