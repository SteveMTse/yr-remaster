"""Tests of the HD prototype's driver, end to end on synthetic files with stand-ins for the upscalers."""

from __future__ import annotations

import base64
import functools
import pathlib
import re
import sys
from collections.abc import Iterator, Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import hd_methods
import prototype
from art_builders import ShpFrameSpec, TmpTileSpec, diamond_widths, make_pal, make_shp, make_tmp
from extract_game_files import ExtractError
from layers import scale_nearest
from ui_art import Image, read_png

Colour = tuple[int, int, int]

# What the palettes' entries look like on the sheet, and as a palette file has them: in 6-bit levels, of which
# the engine makes 0, 65, 130 and 255.
WHITE, MEN = (63, 63, 63), [(0, 32, 0), (32, 0, 0), (0, 0, 32), (32, 32, 0)]
LEVELS: dict[int, Colour] = {
    16: WHITE,
    31: WHITE,
    32: WHITE,
    **{40 + number: colour for number, colour in enumerate(MEN)},
    44: (0, 32, 32),  # The building's roof, which has another colour in each theatre, and its wall.
    45: (32, 32, 32),
    46: (16, 16, 16),  # The damaged building.
    47: (32, 0, 32),  # The men's boots, which have another colour in the snow.
    70: (63, 0, 0),
    71: (0, 0, 63),
}
# The terrain's palette, with the ground and the cliff.
TERRAIN_LEVELS: dict[int, Colour] = {50: (16, 32, 16), 60: (32, 16, 0), 70: (63, 0, 0), 71: (0, 0, 63)}
MAN = [(0, 130, 0), (130, 0, 0), (0, 0, 130), (130, 130, 0)]
ROOF, URBAN_ROOF, WALL = (0, 130, 130), (255, 0, 130), (130, 130, 130)
BOOTS, SNOWY_BOOTS = (130, 0, 130), (255, 255, 0)
GROUND, SHADED_GROUND, CLIFF = (65, 130, 65), (29, 59, 29), (130, 65, 0)
# The colour that each stand-in paints all over its pictures.
ANIME, VIDEO, METALFX = (255, 0, 0), (0, 0, 255), (9, 9, 9)
PLAYERS = {"2850e0": (0x28, 0x50, 0xE0), "e0c020": (0xE0, 0xC0, 0x20)}
METHODS = ["classic", "scale2x", "esrgan-anime", "esrgan-video"]

# Where the scenes show things, in classic pixels: the first man's top-left and the men's distance; the
# building's roof, flag and wall, its shadow and where that of its damaged self would be; the cliff and the
# ground.
MAN_AT, MEN_APART = (87, 129), 40
ROOF_AT, FLAG_AT, WALL_AT = (206, 136), (207, 136), (209, 136)
SHADOW_AT, DAMAGED_SHADOW_AT = (206, 142), (206, 140)
CLIFF_AT, GROUND_AT = (330, 105), (180, 60)
# The corner of the scene that the walk cycle shows.
WALK_FROM = (60, 85)


def synthetic_files() -> dict[str, bytes]:
    """Every file the prototype extracts by default, made up: an infantry sprite of four frames, a building
    with its damaged self and the shadows of both, a template of one tile and a cliff of two cells."""
    infantry = [
        # The player's first and last entry and the one after them, then the man's own colour around a corner,
        # and his boots.
        ShpFrameSpec(1, 3, 6, 2, rows=(bytes([16, 31, 32, man, man, 0]), bytes([0, 0, 0, man, 0, 47])))
        for man in range(40, 44)
    ]
    # Between the building's roof and its wall flies a flag in the player's colour.
    whole, damaged, shade = bytes([44, 16, 45, 45]), bytes([46] * 4), bytes([1] * 4)
    building = [
        ShpFrameSpec(0, y, 4, 1, rows=(row,)) for y, row in ((0, whole), (0, damaged), (6, shade), (4, shade))
    ]
    size = sum(diamond_widths(60, 30))
    tile, cliff = (
        TmpTileSpec(diamond=bytes([entry]) * size, diamond_depth=bytes(size)) for entry in (50, 60)
    )
    temperate, snow, urban, terrain = (
        make_pal([levels.get(entry, (0, 0, 0)) for entry in range(256)])
        for levels in (
            LEVELS,
            {**LEVELS, 44: (63, 32, 0), 47: (63, 63, 0)},
            {**LEVELS, 44: (63, 0, 32)},
            TERRAIN_LEVELS,
        )
    )
    return {
        "gi.shp": make_shp(8, 8, infantry),
        "ggpowr.shp": make_shp(8, 8, building),
        "clear01.tem": make_tmp(1, 1, 60, 30, [tile]),
        "cliff01.tem": make_tmp(2, 1, 60, 30, [cliff, None]),
        "unittem.pal": temperate,
        "unitsno.pal": snow,
        "uniturb.pal": urban,
        "isotem.pal": terrain,
    }


def fake_extract(_repo_root: pathlib.Path, _mod: str, names: Sequence[str], output_dir: pathlib.Path) -> None:
    """Writes the synthetic files instead of reading the game's archives."""
    output_dir.mkdir(parents=True, exist_ok=True)
    files = synthetic_files()
    for name in names:
        (output_dir / name).write_bytes(files[name])


def painted(image: Image, scale: int, colour: Colour) -> Image:
    """A picture of the image's size times `scale`, all in one colour."""
    width, height = image.width * scale, image.height * scale
    return Image(width, height, bytes((*colour, 255)) * (width * height))


class Upscalers:
    """Stands in for both upscalers' programs, and keeps what Real-ESRGAN's models got to see."""

    def __init__(self) -> None:
        self.seen: list[Image] = []

    def realesrgan(self, images: Sequence[Image], *, model: str, scale: int, **_: object) -> list[Image]:
        colour = {"realesrgan-x4plus-anime": ANIME, "realesr-animevideov3": VIDEO}[model]
        self.seen.extend(images)
        return [painted(image, scale, colour) for image in images]

    def metalfx(self, image: Image, *, scale: int, **_: object) -> Image:
        return painted(image, scale, METALFX)


class Sheet:
    """The page that the prototype writes: each row's title, with the pictures of its columns."""

    def __init__(self, path: pathlib.Path) -> None:
        self.page = path.read_text(encoding="utf-8")
        self.rows: dict[str, dict[str, str]] = {}
        for row in self.page.split("<h2>")[1:]:
            figures = re.findall(r"base64,([\w+/=]+).*?<figcaption>(.*?)</figcaption>", row, flags=re.DOTALL)
            self.rows[row.split("</h2>")[0]] = {caption: picture for picture, caption in figures}

    def colours(self, row: str, x: int, y: int) -> dict[str, Colour]:
        """The colour that each column of a row has at a pixel of its picture."""
        shown = {}
        for column, picture in self.rows[row].items():
            image = decoded(picture)
            red, green, blue = image.pixels[(y * image.width + x) * 4 :][:3]
            shown[column] = (red, green, blue)
        return shown


@functools.cache
def decoded(picture: str) -> Image:
    """The image of a data URI's PNG."""
    return read_png(base64.b64decode(picture))


def run_prototype(out: pathlib.Path, *options: str) -> int:
    """The driver on the synthetic sprite, which has four frames."""
    frames = ["--infantry-frames", "0-3", "--walk-frames", "1-3"]
    return prototype.main(["--out", str(out), *frames, *options])


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch) -> Upscalers:
    """The prototype with synthetic files and the stand-ins."""
    upscalers = Upscalers()
    monkeypatch.setattr(prototype, "extract", fake_extract)
    monkeypatch.setattr(hd_methods, "realesrgan", upscalers.realesrgan)
    monkeypatch.setattr(prototype, "metalfx", upscalers.metalfx)
    return upscalers


@pytest.fixture(scope="module")
def sheet(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Sheet]:
    """A whole sheet: both scales, two players and every method."""
    out = tmp_path_factory.mktemp("prototype")
    with pytest.MonkeyPatch.context() as patch:
        upscalers = Upscalers()
        patch.setattr(prototype, "extract", fake_extract)
        patch.setattr(hd_methods, "realesrgan", upscalers.realesrgan)
        patch.setattr(prototype, "metalfx", upscalers.metalfx)
        assert run_prototype(out, "--players", *PLAYERS, "--metalfx", "/opt/mfx/tool") == 0
    yield Sheet(out / "sheet.html")


def same_in_all(colour: Colour, **others: Colour) -> dict[str, Colour]:
    """What a row's columns show where only some of the upscalers change the classic art's colour."""
    shown = {**dict.fromkeys(METHODS, colour), "metalfx": METALFX}
    return shown | {name.replace("_", "-"): other for name, other in others.items()}


def test_parse_args_defaults() -> None:
    """With no options the driver takes both scales, frames 0-7, one direction's walk, two players, no
    MetalFX, mod yr."""
    args = prototype.parse_args([])
    assert args.scales == [2, 4]
    assert args.infantry_frames == (0, 7)
    assert args.walk_frames == (38, 43)
    assert len(args.players) == 2
    assert args.metalfx is None
    assert args.mod == "yr"


def test_parse_args_values() -> None:
    """An explicit frame range and colour are parsed into a tuple and an RGB triple."""
    args = prototype.parse_args(["--infantry-frames", "2-5", "--players", "e0c020"])
    assert args.infantry_frames == (2, 5)
    assert args.players == [(224, 192, 32)]


@pytest.mark.parametrize(
    "argv",
    [
        ["--infantry-frames", "5-2"],
        ["--infantry-frames", "x"],
        ["--players", "12345"],
        ["--players", "zzzzzz"],
        ["--scales", "3"],
    ],
)
def test_parse_args_refuses(argv: list[str]) -> None:
    """A reversed range, a non-number, a short colour, a non-hex colour or scale 3 is a usage error."""
    with pytest.raises(SystemExit):
        prototype.parse_args(argv)


# The sheet ---------------------------------------------------------------------


def test_every_scene_has_a_row_at_every_scale(sheet: Sheet) -> None:
    """Each player has an infantry and a building row; the walk cycle and the terrain have one each. A row
    has a picture for each method."""
    scenes = [f"{what}, player {player}" for player in PLAYERS for what in ("infantry", "building")]
    scenes += ["walk cycle", "terrain"]
    assert list(sheet.rows) == [f"x{k} {scene}" for k in (2, 4) for scene in scenes]
    assert [list(columns) for columns in sheet.rows.values()] == [[*METHODS, "metalfx"]] * 12


@pytest.mark.parametrize("scale", [2, 4])
def test_a_column_shows_its_own_methods_art(sheet: Sheet, scale: int) -> None:
    """Every man has a colour of his own in the classic art and Scale2x's, and each model's colour in its own
    column; MetalFX has the whole scene. The pixel lies in the man's second row, inside the corner that
    Scale2x rounds."""
    for number, colour in enumerate(MAN):
        x, y = MAN_AT[0] + 3 + MEN_APART * number, MAN_AT[1] + 1
        shown = sheet.colours(
            f"x{scale} infantry, player 2850e0", x * scale + scale // 2, y * scale + scale // 2
        )
        assert shown == same_in_all(colour, esrgan_anime=ANIME, esrgan_video=VIDEO)


@pytest.mark.parametrize("scale", [2, 4])
def test_the_larger_art_is_rounded(sheet: Sheet, scale: int) -> None:
    """Scale2x fills the corner between two of the man's pixels, and the models' outline is its own. The
    classic art shows the ground there."""
    x, y = (MAN_AT[0] + 4) * scale, (MAN_AT[1] + 1) * scale
    shown = sheet.colours(f"x{scale} infantry, player 2850e0", x, y)
    assert (shown["classic"], shown["scale2x"]) == (GROUND, MAN[0])


def test_each_scale_has_art_of_its_own(sheet: Sheet) -> None:
    """The art at four times the size is made from the classic one, not from that at twice with its pixels
    repeated."""
    two, four = (decoded(sheet.rows[f"x{k} infantry, player 2850e0"]["scale2x"]) for k in (2, 4))
    assert (four.width, four.height) == (2 * two.width, 2 * two.height)
    assert four.pixels != scale_nearest(two.pixels, two.width, two.height, 4, 2)


@pytest.mark.parametrize("player", PLAYERS)
def test_a_row_shows_its_players_colour(sheet: Sheet, player: str) -> None:
    """The player's entries are 16 to 31: white ones show the player's very colour, in every method. The entry
    after them is white."""
    for what, entry in ((PLAYERS[player], 0), (PLAYERS[player], 1), ((255, 255, 255), 2)):
        shown = sheet.colours(f"x2 infantry, player {player}", (MAN_AT[0] + entry) * 2, MAN_AT[1] * 2)
        assert (shown["classic"], shown["scale2x"]) == (what, what)
        assert (shown["esrgan-anime"] == what) == (entry < 2)
    flag = sheet.colours(f"x2 building, player {player}", 2 * FLAG_AT[0], 2 * FLAG_AT[1])
    assert flag == same_in_all(PLAYERS[player])


def test_a_building_stands_on_its_own_shadow(sheet: Sheet) -> None:
    """The shadow is the first frame of the sprite's second half. It darkens the ground, which each model
    painted over, and the damaged building and its shadow aren't shown. The roof can only become a colour that
    changes with the theatre, and there is no other."""
    row = "x2 building, player 2850e0"
    models = {"esrgan_anime": ANIME, "esrgan_video": VIDEO}
    places = (ROOF_AT, WALL_AT, SHADOW_AT, DAMAGED_SHADOW_AT)
    assert [sheet.colours(row, 2 * x, 2 * y) for x, y in places] == [
        same_in_all(ROOF),
        same_in_all(WALL, **models),
        same_in_all(SHADED_GROUND, esrgan_anime=(115, 0, 0), esrgan_video=(0, 0, 115)),
        same_in_all(GROUND, **models),
    ]


def test_the_cliff_lies_on_the_ground(sheet: Sheet) -> None:
    """The terrain has the template of the ground and, on it, that of the cliff."""
    models = {"esrgan_anime": ANIME, "esrgan_video": VIDEO}
    at = [sheet.colours("x2 terrain", 2 * x, 2 * y) for x, y in (CLIFF_AT, GROUND_AT)]
    assert at == [same_in_all(CLIFF, **models), same_in_all(GROUND, **models)]


def test_the_walk_cycle_plays(sheet: Sheet) -> None:
    """The walk cycle's cells play its three frames, one below the other, at the game's speed and larger than
    the stills."""
    walk = sheet.page.split("x2 walk cycle</h2>")[1].split("<h2>")[0]
    assert walk.count("width:240px;height:240px;") == 5
    assert walk.count("animation:play 300ms steps(3) infinite") == 5
    assert sheet.page.count('class="strip"') == 10
    x, y = MAN_AT[0] + 3 - WALK_FROM[0], MAN_AT[1] - WALK_FROM[1]
    steps = [sheet.colours("x2 walk cycle", 2 * x, 2 * (y + 60 * step)) for step in range(3)]
    assert steps == [same_in_all(man, esrgan_anime=ANIME, esrgan_video=VIDEO) for man in MAN[1:]]
    hats = [sheet.colours("x2 walk cycle", 2 * (x - 3), 2 * (y + 60 * step)) for step in range(3)]
    assert [hat["classic"] for hat in hats] == [PLAYERS["2850e0"]] * 3


def test_the_models_see_a_sprite_in_the_theatres_that_have_it(
    fakes: Upscalers, tmp_path: pathlib.Path
) -> None:
    """The boots have another colour in the snow, where the infantry goes too. The roof has another in the
    city, and the snow has a building of its own. Without a MetalFX tool the sheet has no such column."""
    assert run_prototype(tmp_path, "--scales", "2", "--players", "2850e0") == 0
    roofs, boots = (
        [tuple(image.pixels[place * 4 :][:3]) for image in fakes.seen if (image.width, image.height) == size]
        for size, place in (((5, 2), 0), ((8, 4), 2 * 8 + 6))
    )
    assert roofs == [ROOF, URBAN_ROOF] * 2
    # Four men and three steps of the walk, for each model.
    assert boots == [BOOTS, SNOWY_BOOTS] * 14
    assert [list(columns) for columns in Sheet(tmp_path / "sheet.html").rows.values()] == [METHODS] * 4


def test_a_missing_upscaler_is_an_error(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The program's path may be wrong, or nobody has put it there yet."""
    monkeypatch.setattr(prototype, "extract", fake_extract)
    assert run_prototype(tmp_path / "out", "--realesrgan", str(tmp_path / "nowhere")) == 1
    assert re.match(r"prototype: .*No such file or directory: .*nowhere'\n$", capsys.readouterr().err)


@pytest.mark.usefixtures("fakes")
@pytest.mark.parametrize("option", ["--infantry-frames", "--walk-frames"])
def test_frames_past_the_sprite(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], option: str
) -> None:
    """A frame range past the sprite's frames fails with one message on stderr."""
    assert run_prototype(tmp_path, option, "0-9") == 1
    assert not (tmp_path / "sheet.html").exists()
    err = capsys.readouterr().err
    assert err.startswith("prototype: ")
    assert len(err.strip().splitlines()) == 1


def test_extract_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A broken archive raises ExtractError and is reported as a failure."""

    def broken(*_: object) -> None:
        raise ExtractError("no archive")

    monkeypatch.setattr(prototype, "extract", broken)
    code = prototype.main(["--out", str(tmp_path)])
    assert code == 1
    assert "no archive" in capsys.readouterr().err


@pytest.mark.usefixtures("fakes")
@pytest.mark.parametrize("name", ["gi.shp", "ggpowr.shp", "clear01.tem", "cliff01.tem", "unitsno.pal"])
def test_a_damaged_file_is_named(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    """The decoders see only its bytes."""

    def extract_cut_short(
        repo_root: pathlib.Path, mod: str, names: Sequence[str], output_dir: pathlib.Path
    ) -> None:
        fake_extract(repo_root, mod, names, output_dir)
        path = output_dir / name
        path.write_bytes(path.read_bytes()[:7])

    monkeypatch.setattr(prototype, "extract", extract_cut_short)
    assert run_prototype(tmp_path) == 1
    assert capsys.readouterr().err.startswith(f"prototype: {name}: ")


def test_refuses_tracked_output() -> None:
    """An --out inside the repository is refused before any work is done."""
    target = prototype.REPO_ROOT / "docs" / "x"
    code = prototype.main(["--out", str(target)])
    assert code == 2
    assert not target.exists()
