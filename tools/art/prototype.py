#!/usr/bin/env python3
"""Make M6's HD prototype: a comparison sheet of the candidate upscalers on a few of the game's
sprites and terrain templates, for Wenbo to pick the HD art style from.

It extracts an infantry sprite, a building, a terrain template and a cliff from the yr mod's
archives, makes HD frames of them with each method, composes the same scenes for each (with each
player colour), and writes one HTML page. Everything it writes is game data and goes under
generated/hd/prototype/ (git-ignored) unless --out says otherwise; it refuses any path git could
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
from collections.abc import Callable, Sequence
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "import"))

from colour import HueBand
from compose import classic_rgba, tint_for_player
from extract_game_files import ExtractError, extract
from hd_methods import (
    SHADOW,
    Source,
    choose_band,
    esrgan_frames,
    nearest_frames,
    scale2x_frames,
    sprite_sources,
    tile_sources,
)
from layers import scale_nearest
from output_paths import OutputPathError, check_output_path
from palette import read_palette
from recombine import HdFrame, hd_offset
from scenes import TileArt, building_scene, ground, infantry_scene, render
from sheet import Cell, Row, render_sheet
from shp_ts import ShpError, read_shp
from tmp_ts import TmpError, read_tmp
from ui_art import Image, write_png
from upscale import UpscaleError, metalfx

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
METHODS = ("classic", "scale2x", "esrgan-anime", "esrgan-video", "metalfx")
# The methods that make HD frames of each subject; classic and MetalFX work on whole scenes.
FRAME_METHODS = ("scale2x", "esrgan-anime", "esrgan-video")
# Every scene is shown at the same size on the sheet: this many screen points per classic pixel.
POINTS_PER_PIXEL = 2
Player = tuple[int, int, int]


@dataclass(frozen=True)
class Subjects:
    """The prototype's sources: the infantry's frames, the building and its shadow, and the
    terrain template's and the cliff's tiles with their cells."""

    infantry: list[Source]
    building: list[Source]
    tiles: list[tuple[Source, int, int]]
    cliff: list[tuple[Source, int, int]]
    tile_width: int
    tile_height: int


@dataclass(frozen=True)
class Scene:
    """One row of the sheet: its title, its scale, and an image per method, in METHODS order."""

    title: str
    scale: int
    images: dict[str, Image]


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
        "--building", default="gapowr.shp", help="the building sprite (its shadow is its second half)"
    )
    parser.add_argument("--tiles", default="clear01.tem", help="the terrain template for the ground")
    parser.add_argument("--cliff", default="cliff01.tem", help="a template drawn on the ground")
    parser.add_argument("--unit-palette", default="unittem.pal", help="the palette of the sprites")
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


def _player(text: str) -> Player:
    if len(text) != len("RRGGBB") or any(c not in "0123456789abcdefABCDEF" for c in text):
        raise argparse.ArgumentTypeError(f"{text} is not a colour RRGGBB")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def load_subjects(args: argparse.Namespace) -> Subjects:
    """Extract the files named on the command line into `out / "source"` and decode the subjects."""
    source = args.out / "source"
    names = [args.infantry, args.building, args.tiles, args.cliff, args.unit_palette, args.terrain_palette]
    extract(REPO_ROOT, args.mod, names, source)
    unit_palette = read_palette((source / args.unit_palette).read_bytes())
    terrain_palette = read_palette((source / args.terrain_palette).read_bytes())
    infantry = read_shp((source / args.infantry).read_bytes())
    first, last = args.infantry_frames
    if last >= len(infantry):
        raise ValueError(f"{args.infantry} has {len(infantry)} frames; frame {last} was asked for")
    building = read_shp((source / args.building).read_bytes())
    tiles = read_tmp((source / args.tiles).read_bytes())
    return Subjects(
        sprite_sources(infantry[first : last + 1], unit_palette),
        sprite_sources([building[0], building[len(building) // 2]], unit_palette),
        tile_sources(tiles, terrain_palette),
        tile_sources(read_tmp((source / args.cliff).read_bytes()), terrain_palette),
        tiles.tile_width,
        tiles.tile_height,
    )


def method_frames(
    subjects: Subjects, method: str, k: int, band: HueBand, args: argparse.Namespace
) -> dict[str, list[HdFrame]]:
    """Each subject's HD frames by one method at scale `k`, keyed infantry, building, tiles, cliff."""
    by_subject = {
        "infantry": subjects.infantry,
        "building": subjects.building,
        "tiles": [source for source, _, _ in subjects.tiles],
        "cliff": [source for source, _, _ in subjects.cliff],
    }
    frames = {}
    for name, sources in by_subject.items():
        if method == "classic":
            frames[name] = nearest_frames(sources, k, band)
        elif method == "scale2x":
            frames[name] = scale2x_frames(sources, k, band)
        else:
            workdir = args.out / "work" / f"{method}-{name}-x{k}"
            frames[name] = esrgan_frames(
                sources, k, band, method=method, binary=args.realesrgan, workdir=workdir
            )
    return frames


def tile_art(frames: Sequence[HdFrame], tiles: Sequence[tuple[Source, int, int]]) -> list[TileArt]:
    """The tiles' frames with their placement."""
    return [
        TileArt(frame, source.x, source.y, u, v) for frame, (source, u, v) in zip(frames, tiles, strict=True)
    ]


def tinted(frames: Sequence[HdFrame], band: HueBand, player: Player) -> list[HdFrame]:
    """The frames as the shader draws them for `player`."""
    return [dataclasses.replace(frame, rgba=tint_for_player(frame.rgba, band, player)) for frame in frames]


def scene_names(players: Sequence[Player]) -> list[str]:
    """The scenes, in sheet order: the infantry and the building for each player, then the terrain."""
    names = []
    for player in players:
        colour = "".join(f"{c:02x}" for c in player)
        names += [f"infantry, player {colour}", f"building, player {colour}"]
    return [*names, "terrain"]


def _scenes(
    subjects: Subjects,
    k: int,
    players: Sequence[Player],
    units: Callable[[str, Player], list[HdFrame]],
    tiles: dict[str, list[HdFrame]],
) -> dict[str, Image]:
    """Every scene at scale `k`, with `units(subject, player)` giving the infantry's and building's
    frames for a player."""
    base = ground(
        tile_art(tiles["tiles"], subjects.tiles),
        tile_art(tiles["cliff"], subjects.cliff),
        subjects.tile_width,
        subjects.tile_height,
        k,
    )
    names = iter(scene_names(players))
    images = {}
    for player in players:
        images[next(names)] = render(infantry_scene(base, units("infantry", player), k), k)
        building, shadow = units("building", player)
        images[next(names)] = render(building_scene(base, building, shadow, k), k)
    images[next(names)] = render(base, k)
    return images


def classic_scenes(subjects: Subjects, players: Sequence[Player]) -> dict[str, Image]:
    """Every scene as the game draws the classic art, at scale 1, keyed by scene name."""

    def classic(source: Source, player: Player) -> HdFrame:
        if source.width == 0 or source.height == 0:
            return HdFrame(0, 0, b"", 0.0, 0.0)
        rgba = classic_rgba(source.indices, source.palette, remap=source.remap, shadow=SHADOW, player=player)
        if source.tile:
            return HdFrame(source.width, source.height, rgba, 0.0, 0.0)
        return HdFrame(
            source.width,
            source.height,
            rgba,
            hd_offset(source.canvas_width, source.x, source.width, 1),
            hd_offset(source.canvas_height, source.y, source.height, 1),
        )

    sprites = {"infantry": subjects.infantry, "building": subjects.building}
    # Terrain has no player colour, so any player gives the same tiles.
    tiles = {
        name: [classic(s, players[0]) for s, _, _ in getattr(subjects, name)] for name in ("tiles", "cliff")
    }
    return _scenes(
        subjects, 1, players, lambda name, player: [classic(s, player) for s in sprites[name]], tiles
    )


def hd_scenes(
    frames: dict[str, list[HdFrame]], subjects: Subjects, k: int, band: HueBand, players: Sequence[Player]
) -> dict[str, Image]:
    """Every scene from one method's HD frames at scale `k`, keyed by scene name."""
    return _scenes(subjects, k, players, lambda name, player: tinted(frames[name], band, player), frames)


def build_rows(subjects: Subjects, band: HueBand, args: argparse.Namespace) -> list[Scene]:
    """Every scene at every scale, by every method."""
    classic = classic_scenes(subjects, args.players)
    names = scene_names(args.players)
    rows = []
    for k in args.scales:
        by_method = {
            method: hd_scenes(method_frames(subjects, method, k, band, args), subjects, k, band, args.players)
            for method in FRAME_METHODS
        }
        for name in names:
            image = classic[name]
            images = {
                "classic": Image(
                    image.width * k,
                    image.height * k,
                    scale_nearest(image.pixels, image.width, image.height, 4, k),
                )
            }
            images |= {method: by_method[method][name] for method in FRAME_METHODS}
            if args.metalfx is not None:
                images["metalfx"] = metalfx(
                    image, scale=k, tool=args.metalfx, workdir=args.out / "work" / "metalfx"
                )
            rows.append(Scene(f"x{k} {name}", k, images))
    return rows


def write_sheet(rows: Sequence[Scene], band: HueBand, args: argparse.Namespace) -> pathlib.Path:
    """The comparison sheet, written to `out / "sheet.html"`."""
    notes = [
        f"player-colour band at hue {band.hue:.4f}",
        f"scales {', '.join(f'x{k}' for k in args.scales)}; "
        f"every scene shown at {POINTS_PER_PIXEL} points per classic pixel",
        "classic: the game's art with each pixel repeated",
        "scale2x: Scale2x on the palette indices",
        "esrgan-anime / esrgan-video: Real-ESRGAN's ncnn build with those models",
        "metalfx: MetalFX spatial upscaling of the composed classic frame, as at run time"
        if args.metalfx is not None
        else "metalfx: left out (no --metalfx given)",
    ]
    sheet_rows = [
        Row(
            scene.title,
            [
                Cell(
                    method,
                    write_png(image),
                    image.width * POINTS_PER_PIXEL // scene.scale,
                    image.height * POINTS_PER_PIXEL // scene.scale,
                )
                for method in METHODS
                if (image := scene.images.get(method)) is not None
            ],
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
        subjects = load_subjects(args)
        band = choose_band(subjects.infantry + subjects.building)
        print(f"band hue {band.hue:.4f}")
        path = write_sheet(build_rows(subjects, band, args), band, args)
    except (ExtractError, UpscaleError, ShpError, TmpError, ValueError) as error:
        print(f"prototype: {error}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
