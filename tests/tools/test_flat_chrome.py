"""Checks tools/art/flat_chrome.py: the flat art of the panels and the collections that cut it (D-298)."""

from __future__ import annotations

import functools
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import flat_chrome as fc
from content_spec import YamlNode, parse_miniyaml
from ui_art import Image, read_png

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

PANELS = {piece.name: piece for piece in fc.PIECES if isinstance(piece, fc.Panel)}
ICONS = [piece for piece in fc.PIECES if isinstance(piece, fc.Icon)]
BLOCKS = [piece for piece in fc.PIECES if isinstance(piece, fc.Block)]
CUTS = dict(fc.COLLECTIONS)
HUD_CUTS = dict(fc.HUD_COLLECTIONS)

# ra2's collections that keep its art: the film player's black and the frame that main menu 2's backdrop
# covers.
KEPT = {"dialog5", "mainmenu-border"}

# The smallest size at which a widget draws a piece, in points, and what says so: the corners must fit it.
SMALLEST = {
    "thumb": 20,  # SliderWidget draws its thumb as a square of its height, 20 for every settings slider
    "bar": 16,  # the 20-point progress bar less ProgressBarWidget's BarMargin of 2 on each side
    "card": 13,  # the colour picker's bands over its presets and its custom colour
    "scroll": 10,  # ScrollPanelWidget's MinimumThumbSize
    "track": 5,  # SliderWidget's TrackHeight
}
PROGRESS_MARGIN = 2

# The largest widget that draws each family of panels, in points, and the most quads that the engine may draw
# any of them with there, as it tiles a panel's middle and edges at every frame. ra2's art draws a 900 by 600
# dialog with 26 quads; middles of 4 points drew it with 32,266.
LARGEST = {
    "window": (900, 600),  # common's largest dialogs
    "card": (900, 600),
    "inset": (900, 600),  # a scroll panel's ground
    "tooltip": (1500, 160),  # the touch HUD's production bar across an iPad
    "button": (400, 44),
    "chosen": (400, 56),  # main menu 2's chosen entry
    "field": (600, 44),
    "row": (900, 44),  # a list's row across a dialog
    "band": (900, 25),  # a list's header across a dialog
    "track": (400, 5),
    "bar": (900, 25),  # the progress bar across a dialog
    "scroll": (24, 600),  # a scroll bar's thumb, ScrollPanelWidget's ScrollbarWidth, along a dialog's list
    "box": (25, 25),
    "thumb": (25, 25),
    "amber": (400, 48),  # a chosen button of the touch HUD
    "key": (48, 48),  # a control group's key
}
MOST_QUADS = 200


def _collections(relative: str) -> dict[str, YamlNode]:
    path = REPO_ROOT / relative
    return {node.key: node for node in parse_miniyaml(path.read_text(encoding="utf-8"), str(path))}


UPSTREAM = _collections("mods/ra2/chrome.yaml")


def _child(node: YamlNode, key: str) -> YamlNode | None:
    return next((child for child in node.children if child.key == key), None)


@functools.cache
def _sheet(density: int) -> Image:
    return fc.draw(density)


def _pixel(image: Image, x: int, y: int) -> tuple[int, int, int, int]:
    offset = (y * image.width + x) * 4
    r, g, b, a = image.pixels[offset : offset + 4]
    return r, g, b, a


def _piece_pixels(density: int, name: str) -> list[list[tuple[int, int, int, int]]]:
    """The piece's pixels in the sheet at `density`, row by row."""
    place = fc.layout()[0][name]
    image = _sheet(density)
    return [
        [_pixel(image, place.x * density + x, place.y * density + y) for x in range(place.width * density)]
        for y in range(place.height * density)
    ]


def _luminance(rgb: tuple[int, int, int, int]) -> float:
    linear = [v / 255 / 12.92 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb[:3]]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    light, dark = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_the_committed_collections_are_what_the_tool_writes() -> None:
    assert (REPO_ROOT / fc.CHROME).read_text(encoding="utf-8") == fc.chrome_yaml()


def test_the_mod_loads_the_collections_last_and_the_metrics() -> None:
    manifest = _collections("mods/yr/mod.yaml")
    assert [child.key for child in manifest["Chrome"].children][-1] == "yr|chrome-flat.yaml"
    assert "yr|metrics.yaml" in [child.key for child in manifest["ChromeMetrics"].children]


def test_every_collection_is_ra2s() -> None:
    assert set(CUTS) <= set(UPSTREAM)


def test_the_huds_collections_are_the_mods_own() -> None:
    assert HUD_CUTS
    assert set(HUD_CUTS).isdisjoint(UPSTREAM)


@pytest.mark.parametrize("family", ["hud-button", "hud-key"])
def test_a_hud_family_has_every_frame_that_a_button_asks_for(family: str) -> None:
    """A button asks for its background, -highlighted where it is, then -disabled, -pressed or -hover."""
    states = ("", "-hover", "-pressed", "-disabled")
    frames = {family + chosen + state for chosen in ("", "-highlighted") for state in states}
    assert {name for name in HUD_CUTS if name == family or name.startswith(family + "-")} == frames


def _hud_panel(collection: str) -> fc.Panel:
    piece = HUD_CUTS[collection]
    assert isinstance(piece, str)
    return PANELS[piece]


def test_a_hud_button_is_a_panels_button_that_turns_amber_where_chosen() -> None:
    for state in ("", "-hover", "-pressed", "-disabled"):
        assert HUD_CUTS["hud-button" + state] == CUTS["button" + state]
    chosen = [_hud_panel("hud-button-highlighted" + state) for state in ("", "-hover", "-pressed")]
    assert [(panel.fill, panel.border) for panel in chosen] == [
        (fc.AMBER, None),
        (fc.AMBER_LIGHT, None),
        (fc.AMBER_DARK, None),
    ]


def test_a_keys_edge_turns_amber_where_its_group_has_units() -> None:
    empty, used = _hud_panel("hud-key"), _hud_panel("hud-key-highlighted")
    assert (empty.border, used.border) == (fc.LINE_STRONG, fc.AMBER)
    assert _contrast(fc.AMBER, used.fill) > _contrast(fc.LINE_STRONG, empty.fill)


@pytest.mark.parametrize("name", [name for name, cut in fc.COLLECTIONS if isinstance(cut, dict)])
def test_a_collection_of_images_has_ra2s_images(name: str) -> None:
    regions = _child(UPSTREAM[name], "Regions")
    assert regions is not None
    cut = CUTS[name]
    assert isinstance(cut, dict)
    assert set(cut) == {child.key for child in regions.children}


def test_the_images_of_ra2s_panels_cut_from_images_go() -> None:
    cut_from_images = {
        name
        for name, cut in fc.COLLECTIONS
        if isinstance(cut, str) and name in UPSTREAM and _child(UPSTREAM[name], "Regions")
    }
    assert cut_from_images == fc.DROPPED_REGIONS


def test_no_collection_of_ra2s_red_sheet_is_left_out() -> None:
    red = {
        name
        for name, node in UPSTREAM.items()
        if (image := _child(node, "Image")) and image.value == "dialog.png"
    }
    assert red - set(CUTS) == KEPT


def test_the_pieces_lie_apart_and_inside_the_sheet() -> None:
    places, height = fc.layout()
    boxes = list(places.values())
    for place in boxes:
        assert place.x >= fc.GUTTER and place.y >= fc.GUTTER
        assert place.x + place.width <= fc.SHEET_WIDTH - fc.GUTTER
        assert place.y + place.height <= height - fc.GUTTER
    for i, a in enumerate(boxes):
        for b in boxes[i + 1 :]:
            apart_x = max(b.x - (a.x + a.width), a.x - (b.x + b.width))
            apart_y = max(b.y - (a.y + a.height), a.y - (b.y + b.height))
            assert max(apart_x, apart_y) >= fc.GUTTER


def test_the_layout_refuses_two_pieces_of_one_name() -> None:
    with pytest.raises(fc.FlatChromeError, match="two pieces"):
        fc.layout([fc.Block("line", 1, 1, fc.LINE), fc.Block("line", 2, 2, fc.LINE)])


def test_the_layout_refuses_a_piece_wider_than_the_sheet() -> None:
    with pytest.raises(fc.FlatChromeError, match="wider than the sheet"):
        fc.layout([fc.Block("wide", fc.SHEET_WIDTH, 1, fc.LINE)])


def test_the_layout_places_the_tallest_first_and_starts_a_row_where_a_piece_does_not_fit() -> None:
    half = fc.SHEET_WIDTH // 2
    places, height = fc.layout([fc.Block("a", half, 10, fc.LINE), fc.Block("b", half, 20, fc.LINE)])
    assert places["b"] == fc.Place(fc.GUTTER, fc.GUTTER, half, 20)
    assert places["a"] == fc.Place(fc.GUTTER, 20 + 2 * fc.GUTTER, half, 10)
    assert height == 30 + 3 * fc.GUTTER


@pytest.mark.parametrize("density", fc.DENSITIES)
def test_a_sheet_holds_the_layout_at_its_density_in_sides_that_are_powers_of_two(density: int) -> None:
    _, height = fc.layout()
    sheet = _sheet(density)
    for side, least in ((sheet.width, fc.SHEET_WIDTH * density), (sheet.height, height * density)):
        assert side & (side - 1) == 0
        assert least <= side < 2 * least


def test_the_largest_sheet_stays_within_1024_pixels_square() -> None:
    """The 3x sheet is the one that an iPhone loads, 4 MiB at 1024 pixels square."""
    sheet = _sheet(max(fc.DENSITIES))
    assert sheet.width <= 1024 and sheet.height <= 1024


def _quads(panel: fc.Panel, width: int, height: int) -> int:
    """The quads that WidgetUtils.FillRectWithSprite draws `panel` with at `width` by `height` points: the
    middle's tiles, the edges' and the corners."""
    across = -(-(width - 2 * panel.corner) // panel.middle)
    down = -(-(height - 2 * panel.corner) // panel.middle)
    return across * down + 2 * (across + down) + 4


@pytest.mark.parametrize("name", sorted(PANELS))
def test_a_panel_costs_few_quads_at_the_largest_widget_that_draws_it(name: str) -> None:
    assert _quads(PANELS[name], *LARGEST[name.split("-", maxsplit=1)[0]]) <= MOST_QUADS


def test_every_family_of_panels_has_its_largest_widget() -> None:
    assert {name.split("-", maxsplit=1)[0] for name in PANELS} == set(LARGEST)


def test_draw_refuses_a_density_that_the_engine_never_asks_for() -> None:
    with pytest.raises(fc.FlatChromeError, match="density 4"):
        fc.draw(4)


@pytest.mark.parametrize("density", fc.DENSITIES)
@pytest.mark.parametrize("name", sorted(PANELS))
def test_a_panels_middle_is_its_fill(density: int, name: str) -> None:
    panel = PANELS[name]
    pixels = _piece_pixels(density, name)
    middle = range(panel.corner * density, (panel.corner + panel.middle) * density)
    assert {pixels[y][x] for y in middle for x in middle} == {panel.fill}


@pytest.mark.parametrize("density", fc.DENSITIES)
@pytest.mark.parametrize("name", sorted(name for name, panel in PANELS.items() if panel.border))
def test_a_panels_border_is_one_point_wide(density: int, name: str) -> None:
    panel = PANELS[name]
    assert panel.border is not None
    column = [row[(panel.corner + 1) * density] for row in _piece_pixels(density, name)]
    border = (*panel.border[:3], fc.OPAQUE)
    assert column[:density] == [border] * density
    assert column[density] == panel.fill
    assert column[-density:] == [border] * density


@pytest.mark.parametrize("density", fc.DENSITIES)
@pytest.mark.parametrize("name", sorted(name for name, panel in PANELS.items() if panel.bar))
def test_a_chosen_panel_has_its_amber_bar_at_its_left_edge(density: int, name: str) -> None:
    panel = PANELS[name]
    assert panel.bar is not None
    row = _piece_pixels(density, name)[(panel.corner + 1) * density]
    assert row[: fc.BAR_WIDTH * density] == [panel.bar] * (fc.BAR_WIDTH * density)
    assert row[fc.BAR_WIDTH * density] == panel.fill


@pytest.mark.parametrize("density", fc.DENSITIES)
@pytest.mark.parametrize("name", sorted(PANELS))
def test_a_panels_corners_are_rounded(density: int, name: str) -> None:
    panel = PANELS[name]
    pixels = _piece_pixels(density, name)
    corners = [pixels[0][0], pixels[0][-1], pixels[-1][0], pixels[-1][-1]]
    if panel.radius >= 4:
        assert corners == [fc.CLEAR] * 4
    else:
        assert all(corner[3] < pixels[0][len(pixels[0]) // 2][3] for corner in corners)


@pytest.mark.parametrize("density", fc.DENSITIES)
@pytest.mark.parametrize("name", sorted(PANELS))
def test_a_panels_edges_repeat_without_a_seam(density: int, name: str) -> None:
    """The engine repeats a panel's edges and middle along a widget, so each row of its middle band, and each
    column, must be the same from end to end."""
    panel = PANELS[name]
    pixels = _piece_pixels(density, name)
    band = range(panel.corner * density, (panel.corner + panel.middle) * density)
    assert len({tuple(pixels[y]) for y in band}) == 1
    assert len({tuple(row[x] for row in pixels) for x in band}) == 1


@pytest.mark.parametrize(("name", "smallest"), sorted(SMALLEST.items()))
def test_a_panels_corners_fit_the_smallest_widget_that_draws_it(name: str, smallest: int) -> None:
    assert 2 * PANELS[name].corner <= smallest


def test_a_sliders_thumb_is_round() -> None:
    thumb = PANELS[str(CUTS["slider-thumb"])]
    assert 2 * thumb.radius == 2 * thumb.corner == SMALLEST["thumb"]


def test_the_progress_bar_sits_in_its_tracks_corners() -> None:
    track, bar = PANELS[str(CUTS["progressbar-bg"])], PANELS[str(CUTS["progressbar-thumb"])]
    assert track.radius - PROGRESS_MARGIN == bar.radius


@pytest.mark.parametrize("density", fc.DENSITIES)
@pytest.mark.parametrize("icon", ICONS, ids=lambda icon: icon.name)
def test_an_icon_is_one_colour_with_soft_edges(density: int, icon: fc.Icon) -> None:
    pixels = [pixel for row in _piece_pixels(density, icon.name) for pixel in row]
    drawn = [pixel for pixel in pixels if pixel != fc.CLEAR]
    assert {pixel[:3] for pixel in drawn} == {icon.ink[:3]}
    assert max(pixel[3] for pixel in drawn) == fc.OPAQUE
    assert any(0 < pixel[3] < fc.OPAQUE for pixel in drawn)


@pytest.mark.parametrize("density", fc.DENSITIES)
@pytest.mark.parametrize("icon", ICONS, ids=lambda icon: icon.name)
def test_an_icon_leaves_its_corners_clear(density: int, icon: fc.Icon) -> None:
    pixels = _piece_pixels(density, icon.name)
    assert [pixels[0][0], pixels[0][-1], pixels[-1][0], pixels[-1][-1]] == [fc.CLEAR] * 4


@pytest.mark.parametrize("density", fc.DENSITIES)
@pytest.mark.parametrize("block", BLOCKS, ids=lambda block: block.name)
def test_a_block_is_solid(density: int, block: fc.Block) -> None:
    assert {pixel for row in _piece_pixels(density, block.name) for pixel in row} == {block.ink}


@pytest.mark.parametrize("density", fc.DENSITIES)
def test_the_space_between_pieces_is_clear(density: int) -> None:
    image = _sheet(density)
    places, _ = fc.layout()
    inside = {
        (place.x * density + x, place.y * density + y)
        for place in places.values()
        for x in range(place.width * density)
        for y in range(place.height * density)
    }
    outside = [
        _pixel(image, x, y) for y in range(image.height) for x in range(image.width) if (x, y) not in inside
    ]
    assert set(outside) == {fc.CLEAR}


def test_a_collection_cut_from_a_piece_that_is_no_panel_is_refused() -> None:
    with pytest.raises(fc.FlatChromeError, match="no panel"):
        fc.chrome_yaml(collections=[("button", "tick")])


def test_an_image_cut_from_no_piece_is_refused() -> None:
    with pytest.raises(fc.FlatChromeError, match="no piece"):
        fc.chrome_yaml(collections=[("slider", {"tick": "missing"})])


def test_the_collections_cut_each_panel_at_its_place_with_its_corners() -> None:
    text = fc.chrome_yaml(
        collections=[("dialog", "window"), ("slider", {"tick": "slider-tick", "none": None})]
    )
    places, _ = fc.layout()
    window, tick = places["window"], places["slider-tick"]
    assert "\t-Regions:\n\tImage: yr|uibits/generated/flat.png\n" in text
    assert "\tImage2x: yr|uibits/generated/flat-2x.png\n\tImage3x: yr|uibits/generated/flat-3x.png\n" in text
    assert f"\tPanelRegion: {window.x}, {window.y}, 12, 12, 64, 64, 12, 12\n" in text
    assert f"\t\ttick: {tick.x}, {tick.y}, 2, 4\n\t\tnone: 0, 0, 0, 0\n" in text


def test_a_colour_is_read_from_its_hexadecimal_digits() -> None:
    assert fc.colour("#0B1220") == (11, 18, 32, 255)
    assert fc.colour("0b1220", 153) == (11, 18, 32, 153)


@pytest.mark.parametrize(
    ("text", "alpha"), [("#12345", 255), ("#GG1220", 255), ("#0B1220", 256), ("#0B1220", -1)]
)
def test_a_colour_that_isnt_one_is_refused(text: str, alpha: int) -> None:
    with pytest.raises(fc.FlatChromeError):
        fc.colour(text, alpha)


def _metric(name: str) -> tuple[int, int, int, int]:
    metrics = _collections("mods/yr/metrics.yaml")["Metrics"]
    node = _child(metrics, name)
    assert node is not None and node.value is not None
    return fc.colour(node.value)


@pytest.mark.parametrize("metric", ["TextColor", "ButtonTextColor", "TextfieldColor", "HotkeyColor"])
@pytest.mark.parametrize(
    "ground",
    [
        "window",
        "card",
        "inset",
        "button",
        "button-hover",
        "button-pressed",
        "chosen",
        "chosen-hover",
        "chosen-pressed",
        "field",
        "row-hover",
        "row-chosen",
        "band",
        "key",
        "key-hover",
        "key-pressed",
        "key-used",
    ],
)
def test_text_stands_out_from_every_ground(metric: str, ground: str) -> None:
    assert _contrast(_metric(metric), PANELS[ground].fill) >= 4.5


@pytest.mark.parametrize("metric", ["TextDisabledColor", "ButtonTextColorDisabled", "TextfieldColorDisabled"])
@pytest.mark.parametrize("ground", ["window", "button-disabled", "chosen-disabled", "field-disabled"])
def test_disabled_text_stands_out_from_its_ground(metric: str, ground: str) -> None:
    assert _contrast(_metric(metric), PANELS[ground].fill) >= 4.5


def test_marked_text_stands_out_from_a_window_and_a_chosen_row() -> None:
    for ground in ("window", "row-chosen"):
        assert _contrast(_metric("TextHighlightColor"), PANELS[ground].fill) >= 4.5


def _colours_of(nodes: list[YamlNode], key: str) -> list[str]:
    """Every Color of a widget of that key among these nodes and their children, as a layout nests them."""
    colours = []
    for node in nodes:
        if node.key == key:
            colour = _child(node, "Color")
            assert colour is not None and colour.value is not None
            colours.append(colour.value)
        colours += _colours_of(node.children, key)
    return colours


def _yr_chrome_colours(key: str) -> list[str]:
    layouts = sorted((REPO_ROOT / "mods" / "yr" / "chrome").glob("*.yaml"))
    return [
        colour
        for path in layouts
        for colour in _colours_of(list(_collections(str(path.relative_to(REPO_ROOT))).values()), key)
    ]


def test_every_sheet_is_a_windows_ground() -> None:
    sheets = _yr_chrome_colours("ColorBackground@SHEET")
    assert sheets
    assert {fc.colour(sheet) for sheet in sheets} == {fc.GROUND}


def test_the_game_menus_veil_is_a_windows_ground_seen_through() -> None:
    (veil,) = _yr_chrome_colours("ColorBackground@BORDER")
    assert fc.colour(veil[:6]) == fc.GROUND
    assert 0 < int(veil[6:], 16) < 255


def test_a_sheets_bar_buttons_have_the_palettes_colours() -> None:
    widget = REPO_ROOT / "OpenRA.Mods.YR" / "Widgets" / "SheetBarButtonWidget.cs"
    source = widget.read_text(encoding="utf-8")
    pattern = r"^\t+public Color (\w+) = Color\.FromArgb\(0x(\w\w), 0x(\w\w), 0x(\w\w)\);$"
    found = re.findall(pattern, source, re.M)
    colours = {name: fc.colour(red + green + blue) for name, red, green, blue in found}
    assert colours == {
        "SheetColor": fc.AMBER_LIGHT,
        "SheetPressedColor": fc.AMBER_DARK,
        "SheetDisabledColor": fc.INK_GREY,
    }


def _line_icon_inks() -> dict[str, tuple[int, int, int, int]]:
    widget = REPO_ROOT / "OpenRA.Mods.YR" / "Widgets" / "LineIconWidget.cs"
    source = widget.read_text(encoding="utf-8")
    pattern = r"^\t+public readonly Color (\w+) = Color\.FromArgb\(0x(\w\w), 0x(\w\w), 0x(\w\w)\);$"
    found = re.findall(pattern, source, re.M)
    return {name: fc.colour(red + green + blue) for name, red, green, blue in found}


def test_the_huds_line_icons_have_the_palettes_inks() -> None:
    assert _line_icon_inks() == {
        "LightColor": fc.INK_SOFT,
        "DarkColor": fc.BUTTON_PRESSED,
        "GreyColor": fc.LINE_LIGHT,
        "AmberColor": fc.AMBER_LIGHT,
    }


# Each ink of the touch HUD's icons on the frames that it is drawn on: an icon is a picture, which needs a
# contrast of 3 to 1.
@pytest.mark.parametrize(
    ("ink", "frame"),
    [
        ("LightColor", "hud-button"),
        ("LightColor", "hud-button-hover"),
        ("LightColor", "hud-button-pressed"),
        ("AmberColor", "hud-button"),
        ("AmberColor", "hud-button-pressed"),
        ("DarkColor", "hud-button-highlighted"),
        ("DarkColor", "hud-button-highlighted-hover"),
        ("DarkColor", "hud-button-highlighted-pressed"),
        ("GreyColor", "hud-button-disabled"),
    ],
)
def test_a_line_icon_stands_out_from_its_frame(ink: str, frame: str) -> None:
    assert _contrast(_line_icon_inks()[ink], _hud_panel(frame).fill) >= 3


def test_check_passes_on_the_repository() -> None:
    assert fc.main(["--check"]) == 0


def test_check_fails_on_collections_that_differ(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / fc.CHROME).parent.mkdir(parents=True)
    (tmp_path / fc.CHROME).write_text("dialog:\n", encoding="utf-8")
    assert fc.main(["--check", "--out", str(tmp_path)]) == 1
    assert "differs from what tools/art/flat_chrome.py writes" in capsys.readouterr().err


def test_check_fails_where_the_collections_are_missing(tmp_path: pathlib.Path) -> None:
    assert fc.main(["--check", "--out", str(tmp_path)]) == 1


def test_a_dry_run_writes_nothing(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert fc.main(["--dry-run", "--out", str(tmp_path)]) == 0
    assert list(tmp_path.iterdir()) == []
    assert capsys.readouterr().out.count("would write") == len(fc.DENSITIES) + 1


def test_a_run_writes_the_sheets_and_the_collections(tmp_path: pathlib.Path) -> None:
    assert fc.main(["--out", str(tmp_path)]) == 0
    for density in fc.DENSITIES:
        path = tmp_path / fc.SHEET_FOLDER / fc.SHEETS[density]
        assert read_png(path.read_bytes()) == _sheet(density)
    assert (tmp_path / fc.CHROME).read_text(encoding="utf-8") == fc.chrome_yaml()


def test_the_builds_run_writes_only_the_sheets(tmp_path: pathlib.Path) -> None:
    assert fc.main(["--sheets", "--out", str(tmp_path)]) == 0
    assert sorted(path.name for path in (tmp_path / fc.SHEET_FOLDER).iterdir()) == sorted(fc.SHEETS.values())
    assert not (tmp_path / fc.CHROME).exists()


def test_a_second_run_leaves_files_that_hold_what_it_writes(tmp_path: pathlib.Path) -> None:
    assert fc.main(["--out", str(tmp_path)]) == 0
    paths = [tmp_path / fc.SHEET_FOLDER / name for name in fc.SHEETS.values()] + [tmp_path / fc.CHROME]
    times = [path.stat().st_mtime_ns for path in paths]
    assert fc.main(["--out", str(tmp_path)]) == 0
    assert [path.stat().st_mtime_ns for path in paths] == times


def test_a_run_rewrites_a_sheet_that_differs(tmp_path: pathlib.Path) -> None:
    sheet = tmp_path / fc.SHEET_FOLDER / fc.SHEETS[1]
    sheet.parent.mkdir(parents=True)
    sheet.write_bytes(b"not a sheet")
    assert fc.main(["--sheets", "--out", str(tmp_path)]) == 0
    assert read_png(sheet.read_bytes()) == _sheet(1)
