#!/usr/bin/env python3
"""Make M6's HD prototype: a comparison sheet of the candidate upscalers on a few of the game's
sprites and terrain templates, for Wenbo to pick the HD art style from.

It extracts an infantry sprite, a building, a terrain template and a cliff from the yr mod's archives,
makes them larger with each method, in the palettes that they have, composes the same scenes of each (with
each player colour) and a walk cycle, and writes one HTML page. Everything it writes is game data and goes
under generated/hd/prototype/ (git-ignored) unless --out says otherwise; it refuses any path git could
track. See docs/design/hd-art.md ("The prototype and its comparison sheet").

Example:

    python tools/art/prototype.py --metalfx <path to yr-metalfx-upscale>

Exit codes: 0 ok; 1 a file or an upscaler failed; 2 usage error.
"""

from __future__ import annotations

import argparse
import dataclasses
import pathlib
import sys
from collections.abc import Callable, Sequence, Set
from dataclasses import dataclass
from typing import TypeVar

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "import"))

from colour import RGB
from compose import draw_frame, entry_texels
from enlarge import Upscaler, enlarge_sprite, enlarge_template
from entries import Colours, file_colours
from extract_game_files import ExtractError, extract
from hd_methods import RealEsrgan, scale2x
from layers import scale_nearest
from output_paths import OutputPathError, check_output_path
from palette import read_palette
from scenes import WALK, building_scene, ground, infantry_scene, render
from sheet import Cell, Row, render_sheet
from shp_ts import ShpFrame, read_shp
from tmp_ts import TmpTemplate, read_tmp
from ui_art import Image, write_png
from upscale import UpscaleError, metalfx

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
# Real-ESRGAN's model for each method that uses it.
ESRGAN_MODELS = {"esrgan-anime": "realesrgan-x4plus-anime", "esrgan-video": "realesr-animevideov3"}
# The methods that make larger art; classic and MetalFX work on whole scenes.
ART_METHODS = ("scale2x", *ESRGAN_MODELS)
METHODS = ("classic", *ART_METHODS, "metalfx")
# The palette entries that the engine gives the player's colour on units and buildings, and its shadow
# entry (mods/ra2/rules/palettes.yaml).
REMAP = frozenset(range(16, 32))
SHADOW = frozenset({1})
# Every still is shown at the same size on the sheet, and every walk cycle: this many screen points
# per classic pixel.
STILL_POINTS = 2
WALK_POINTS = 4
# How long a frame of the walk cycle is shown, in milliseconds: the `Tick` of the infantry's `run`
# in mods/ra2/sequences/defaults.yaml.
WALK_FRAME_MS = 100
WALK_TITLE = "walk cycle"


@dataclass(frozen=True)
class Subjects:
    """What the prototype shows, at one size: the infantry's frames, those of its walk cycle, the building
    and its shadow, the templates of the ground and of the cliff, and the colours of each: every file is
    drawn in the palettes of the theatres that have it."""

    infantry: list[ShpFrame]
    walk: list[ShpFrame]
    building: list[ShpFrame]
    tiles: TmpTemplate
    cliff: TmpTemplate
    infantry_colours: Colours
    building_colours: Colours
    terrain_colours: Colours


@dataclass(frozen=True)
class Scene:
    """One row of the sheet: its title, its scale, how many points a classic pixel takes, and each
    method's frames: one for a still, a cycle's for an animation."""

    title: str
    scale: int
    points: int
    frames: dict[str, list[Image]]


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """The command line."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out", type=pathlib.Path, default=REPO_ROOT / "generated" / "hd" / "prototype")
    parser.add_argument("--scales", type=int, nargs="+", choices=(2, 4), default=[2, 4], help="HD scales")
    parser.add_argument("--infantry", default="gi.shp", help="the infantry sprite")
    parser.add_argument(
        "--infantry-frames", type=_frame_range, default=(0, 7), help="its frames to show, A-B inclusive"
    )
    parser.add_argument(
        "--walk-frames", type=_frame_range, default=(38, 43), help="its walk cycle's frames, A-B inclusive"
    )
    parser.add_argument(
        "--building", default="ggpowr.shp", help="the building sprite (its shadow is its second half)"
    )
    parser.add_argument("--tiles", default="clear01.tem", help="the terrain template for the ground")
    parser.add_argument("--cliff", default="cliff01.tem", help="a template drawn on the ground")
    parser.add_argument(
        "--infantry-palettes",
        nargs="+",
        default=["unittem.pal", "unitsno.pal", "uniturb.pal"],
        help="the infantry's palette in each theatre; the scenes show the first",
    )
    parser.add_argument(
        "--building-palettes",
        nargs="+",
        default=["unittem.pal", "uniturb.pal"],
        help="the building's palette in each theatre that has it, as the snow has a sprite of its own",
    )
    parser.add_argument("--terrain-palette", default="isotem.pal", help="the palette of the terrain")
    parser.add_argument(
        "--players", type=_player, nargs="+", default=[(0x28, 0x50, 0xE0), (0xE0, 0xC0, 0x20)], help="RRGGBB"
    )
    parser.add_argument(
        "--realesrgan",
        type=pathlib.Path,
        default=REPO_ROOT / "build" / "upscalers" / "realesrgan" / "realesrgan-ncnn-vulkan",
        help="Real-ESRGAN's ncnn binary, its models folder beside it",
    )
    parser.add_argument(
        "--metalfx", type=pathlib.Path, help="the built yr-metalfx-upscale; without it, no MetalFX column"
    )
    parser.add_argument("--mod", default="yr", help="the mod whose archives hold the files")
    return parser.parse_args(argv)


def _frame_range(text: str) -> tuple[int, int]:
    first, dash, last = text.partition("-")
    if not (dash and first.isdigit() and last.isdigit() and int(first) <= int(last)):
        raise argparse.ArgumentTypeError(f"{text} is not a frame range A-B")
    return int(first), int(last)


def _player(text: str) -> RGB:
    if len(text) != len("RRGGBB") or any(c not in "0123456789abcdefABCDEF" for c in text):
        raise argparse.ArgumentTypeError(f"{text} is not a colour RRGGBB")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


Art = TypeVar("Art")


def _read(path: pathlib.Path, decode: Callable[[bytes], Art]) -> Art:
    """The file's art, or a ValueError that names the file."""
    try:
        return decode(path.read_bytes())
    except ValueError as error:
        raise ValueError(f"{path.name}: {error}") from error


def load_subjects(args: argparse.Namespace) -> Subjects:
    """Extract the files named on the command line into `out / "source"` and decode the subjects."""
    source = args.out / "source"
    palettes = dict.fromkeys([*args.infantry_palettes, *args.building_palettes, args.terrain_palette])
    extract(REPO_ROOT, args.mod, [args.infantry, args.building, args.tiles, args.cliff, *palettes], source)

    def drawn_in(names: Sequence[str], *, remap: Set[int] = frozenset()) -> Colours:
        theatres = [_read(source / name, read_palette) for name in names]
        return file_colours(theatres, remap=remap, shadow=SHADOW)

    infantry = _read(source / args.infantry, read_shp)
    for _, last in (args.infantry_frames, args.walk_frames):
        if last >= len(infantry):
            raise ValueError(f"{args.infantry} has {len(infantry)} frames; frame {last} was asked for")
    building = _read(source / args.building, read_shp)
    return Subjects(
        infantry[args.infantry_frames[0] : args.infantry_frames[1] + 1],
        infantry[args.walk_frames[0] : args.walk_frames[1] + 1],
        [building[0], building[len(building) // 2]],
        _read(source / args.tiles, read_tmp),
        _read(source / args.cliff, read_tmp),
        drawn_in(args.infantry_palettes, remap=REMAP),
        drawn_in(args.building_palettes, remap=REMAP),
        drawn_in([args.terrain_palette]),
    )


def enlarged(subjects: Subjects, method: str, scale: int, args: argparse.Namespace) -> Subjects:
    """The subjects made `scale` times as large by one of the art methods."""

    def upscaler(subject: str, colours: Colours) -> Upscaler:
        if method not in ESRGAN_MODELS:
            return scale2x
        workdir = args.out / "work" / f"{method}-{subject}-x{scale}"
        return RealEsrgan(ESRGAN_MODELS[method], colours, args.realesrgan, workdir)

    men, building, terrain = subjects.infantry_colours, subjects.building_colours, subjects.terrain_colours
    return dataclasses.replace(
        subjects,
        infantry=enlarge_sprite(subjects.infantry, scale, upscaler("infantry", men)),
        walk=enlarge_sprite(subjects.walk, scale, upscaler("walk", men)),
        building=enlarge_sprite(subjects.building, scale, upscaler("building", building)),
        tiles=enlarge_template(subjects.tiles, scale, upscaler("tiles", terrain)),
        cliff=enlarge_template(subjects.cliff, scale, upscaler("cliff", terrain)),
    )


def scenes(subjects: Subjects, scale: int, players: Sequence[RGB]) -> dict[str, list[Image]]:
    """Every scene of subjects `scale` times as large as the game's, by its title and in the sheet's
    order: the infantry and the building for each player, the walk cycle for the first, and the
    terrain."""
    base = ground(subjects.tiles, subjects.cliff, entry_texels(subjects.terrain_colours, players[0]), scale)
    shown = {}
    for player in players:
        texels = entry_texels(subjects.infantry_colours, player)
        infantry = [draw_frame(frame, texels) for frame in subjects.infantry]
        texels = entry_texels(subjects.building_colours, player)
        building, shadow = (draw_frame(frame, texels) for frame in subjects.building)
        name = "".join(f"{c:02x}" for c in player)
        shown[f"infantry, player {name}"] = [render(infantry_scene(base, infantry, scale), scale)]
        shown[f"building, player {name}"] = [render(building_scene(base, building, shadow, scale), scale)]
    texels = entry_texels(subjects.infantry_colours, players[0])
    shown[WALK_TITLE] = [
        render(infantry_scene(base, [draw_frame(step, texels)], scale), scale, WALK) for step in subjects.walk
    ]
    shown["terrain"] = [render(base, scale)]
    return shown


def build_rows(subjects: Subjects, args: argparse.Namespace) -> list[Scene]:
    """Every scene at every scale, by every method."""
    classic = scenes(subjects, 1, args.players)
    rows = []
    for k in args.scales:
        by_method = {
            method: scenes(enlarged(subjects, method, k, args), k, args.players) for method in ART_METHODS
        }
        for title, images in classic.items():
            frames = {"classic": [_repeated(image, k) for image in images]}
            frames |= {method: by_method[method][title] for method in ART_METHODS}
            if args.metalfx is not None:
                workdir = args.out / "work" / "metalfx"
                frames["metalfx"] = [
                    metalfx(image, scale=k, tool=args.metalfx, workdir=workdir) for image in images
                ]
            points = WALK_POINTS if title == WALK_TITLE else STILL_POINTS
            rows.append(Scene(f"x{k} {title}", k, points, frames))
    return rows


def _repeated(image: Image, k: int) -> Image:
    """`image` with each pixel repeated `k` times each way."""
    pixels = scale_nearest(image.pixels, image.width, image.height, 4, k)
    return Image(image.width * k, image.height * k, pixels)


def _cell(method: str, frames: Sequence[Image], scene: Scene) -> Cell:
    """One method's frames of a scene as a cell of the sheet."""
    width, height = frames[0].width, frames[0].height
    strip = Image(width, height * len(frames), b"".join(frame.pixels for frame in frames))
    return Cell(
        method,
        write_png(strip),
        width * scene.points // scene.scale,
        height * scene.points // scene.scale,
        len(frames),
        WALK_FRAME_MS,
    )


def write_sheet(rows: Sequence[Scene], args: argparse.Namespace) -> pathlib.Path:
    """The comparison sheet, written to `out / "sheet.html"`."""
    notes = [
        f"scales {', '.join(f'x{k}' for k in args.scales)}; "
        f"stills shown at {STILL_POINTS} points per classic pixel, the walk cycle at {WALK_POINTS}",
        "classic: the game's art with each pixel repeated",
        "scale2x: Scale2x on the palette's entries",
        "esrgan-anime / esrgan-video: Real-ESRGAN's ncnn build with those models, back in the game's palette",
        "metalfx: MetalFX spatial upscaling of the composed classic frame, as at run time"
        if args.metalfx is not None
        else "metalfx: left out (no --metalfx given)",
    ]
    sheet_rows = [
        Row(
            scene.title,
            [_cell(method, scene.frames[method], scene) for method in METHODS if method in scene.frames],
        )
        for scene in rows
    ]
    path: pathlib.Path = args.out / "sheet.html"
    path.write_text(render_sheet("M6 HD art prototype", notes, sheet_rows), encoding="utf-8")
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """Run the prototype; see the module's docstring."""
    args = parse_args(argv)
    try:
        check_output_path(args.out, REPO_ROOT)
    except OutputPathError as error:
        print(f"prototype: {error}", file=sys.stderr)
        return 2
    try:
        path = write_sheet(build_rows(load_subjects(args), args), args)
    except (ExtractError, OSError, UpscaleError, ValueError) as error:
        print(f"prototype: {error}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
