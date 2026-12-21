#!/usr/bin/env python3
"""Makes the mod's art larger, in one of the two styles that Wenbo picked (D-162), for the game to draw the
world with. See docs/design/hd-art.md ("The batch").

The mod itself lists which palettes each file is drawn in (`--list-art-palettes`), so build it and run
`make import` first. The natural style has a file for every one that is drawn in a palette of the game's. The
crisp one has only units and buildings of its own. The classic files and the larger ones go under
generated/hd/ (git-ignored). A run goes on from where the last one ended, and with --limit it ends after so
many files.

Examples:
    python3 tools/art/make_hd_art.py --style natural --workers 4 --limit 500
    python3 tools/art/make_hd_art.py --style natural --install

The second makes nothing: it copies what the runs have made into the content folder, where the game finds it.

Exit codes: 0, done; 1, a file couldn't be made or the run couldn't go on; 2, usage error.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "import"))

from batch import Job, fingerprint, run, standing
from enlarge import enlarge_sprite, enlarge_template
from entries import Colours, file_colours
from extract_game_files import ExtractError, UtilityError, extract, utility_stdout
from hd_methods import RealEsrgan, scale2x
from output_paths import write_bytes_atomically
from palette import read_palette
from shp_ts import is_shp, read_shp, write_shp
from tmp_ts import read_tmp, write_tmp

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
CONTENT = pathlib.Path("~/Library/Application Support/OpenRA/Content/yr-hd").expanduser()
# Goes up when these tools make another file of the same source, so that every file is made again.
VERSION = 2


class ListingError(ValueError):
    """The mod's list of its art isn't what this tool reads."""


@dataclass(frozen=True)
class Style:
    """A way to draw the world: the model that makes its files larger, or None for Scale2x, what their names
    end in before the scale, and whether it has only units and buildings of its own."""

    model: str | None
    mark: str = "@"
    bodies_only: bool = False

    def ending(self, scale: int) -> str:
        """What the names of its files at `scale` end in, as `WorldArtwork` in mod.yaml has it."""
        return f"{self.mark}{scale}x"


STYLES = {
    "natural": Style("realesr-animevideov3"),
    "crisp": Style("realesrgan-x4plus-anime", "@crisp", bodies_only=True),
    # Needs no model and no GPU: for trying the game's side out.
    "scale2x": Style(None),
}


@dataclass(frozen=True)
class DrawnPalette:
    """A palette's file, and the entries of it that are shadow or take the player's colour."""

    file: str
    shadow: frozenset[int]
    player: frozenset[int]


@dataclass(frozen=True)
class DrawnFile:
    """An art file and all that the mod draws it with, wherever it does: its palettes, whether it belongs to a
    unit or a building, whether it meets its neighbours edge to edge, and whether it is a tileset's."""

    name: str
    palettes: tuple[DrawnPalette, ...]
    is_body: bool
    is_joined: bool
    is_terrain: bool


def drawn_files(listing: Mapping[str, Any]) -> tuple[list[DrawnFile], list[str]]:
    """The files that the mod's listing names, sorted by name, and the names of those that have to stay as
    they are, since nothing that the rules name draws them in a palette of the game's."""
    try:
        return _drawn_files(listing)
    except (AttributeError, KeyError, TypeError) as error:
        raise ListingError(f"the mod's list of its art lacks something: {error!r}") from error


def _drawn_files(listing: Mapping[str, Any]) -> tuple[list[DrawnFile], list[str]]:
    palettes = listing["palettes"]
    by_file: dict[str, list[dict[str, Any]]] = {}
    for use in listing["uses"]:
        by_file.setdefault(use["Filename"], []).append(use)

    drawn = []
    classic = []
    for name, its in sorted(by_file.items()):
        shown = dict.fromkeys(
            DrawnPalette(palette["Filename"], frozenset(palette["Shadow"]), frozenset(palette["PlayerColor"]))
            for use in its
            for palette in palettes.get(use["Palette"], ())
            if palette["Tileset"] in (None, use["Tileset"])
        )
        if shown:
            drawn.append(
                DrawnFile(
                    name,
                    tuple(sorted(shown, key=lambda palette: palette.file)),
                    any(use["IsBody"] for use in its),
                    any(use["IsJoined"] for use in its),
                    any(use["Image"] is None for use in its),
                )
            )
        else:
            classic.append(name)
    return drawn, classic


def larger_name(name: str, ending: str) -> str:
    """The name of a file's larger version, as OpenRA.Mods.YR/WorldArtwork.cs finds it: a package that the
    name starts with is left out."""
    path = pathlib.PurePosixPath(name.rpartition("|")[2])
    return f"{path.stem}{ending}{path.suffix}"


@dataclass(frozen=True)
class Maker:
    """Makes the larger files of one style, for `batch.run`. Each worker has a copy."""

    files: Mapping[str, DrawnFile]
    source: pathlib.Path
    scale: int
    model: str | None
    realesrgan: pathlib.Path
    work: pathlib.Path

    def recipe(self, file: DrawnFile) -> str:
        """All but the art and the style that the larger file depends on."""
        palettes = [
            [fingerprint("", self._palette(p)), sorted(p.shadow), sorted(p.player)] for p in file.palettes
        ]
        return json.dumps([palettes, file.is_joined, file.is_terrain])

    def __call__(self, job: Job, source: bytes) -> bytes:
        file = self.files[job.name]
        colours = self.colours(file)
        upscaler = (
            scale2x if self.model is None else RealEsrgan(self.model, colours, self.realesrgan, self.work)
        )
        if file.is_terrain:
            return write_tmp(enlarge_template(read_tmp(source), self.scale, upscaler))
        frames = enlarge_sprite(
            read_shp(source), self.scale, upscaler, hard_edges=file.is_joined, shadow=_shadow(file)
        )
        return write_shp(frames)

    def colours(self, file: DrawnFile) -> Colours:
        """What the file's entries look like, in all the palettes that it is drawn in."""
        return file_colours(
            [read_palette(self._palette(palette)) for palette in file.palettes],
            remap=frozenset().union(*(palette.player for palette in file.palettes)),
            shadow=_shadow(file),
        )

    def _palette(self, palette: DrawnPalette) -> bytes:
        return (self.source / palette.file).read_bytes()


def _shadow(file: DrawnFile) -> frozenset[int]:
    return frozenset().union(*(palette.shadow for palette in file.palettes))


@dataclass(frozen=True)
class Batch:
    """All that a run needs: its jobs, what makes them, their recipe, and where the notes on them are. And
    the names of the files that stay as they are."""

    jobs: tuple[Job, ...]
    maker: Maker
    recipe: str
    state: pathlib.Path
    classic: tuple[str, ...]


def prepare(args: argparse.Namespace) -> Batch:
    """The batch of a style and a scale, for the art and the rules as they are now."""
    style = STYLES[args.style]
    drawn, classic = drawn_files(json.loads(utility_stdout(REPO_ROOT, args.mod, ["--list-art-palettes"])))
    if style.bodies_only:
        drawn = [file for file in drawn if file.is_body]

    # Extracted for every run, since the art, the palettes or the mod's own files may be others by now.
    source = args.out / "source"
    names = dict.fromkeys([*(f.name for f in drawn), *(p.file for f in drawn for p in f.palettes)])
    extract(REPO_ROOT, args.mod, list(names), source)

    # Some of the engine's own sprites are in an older game's format.
    readable = [f for f in drawn if f.is_terrain or is_shp((source / f.name).read_bytes())]
    others = {f.name for f in drawn} - {f.name for f in readable}

    name = f"{args.style}{args.scale}x"
    maker = Maker(
        {file.name: file for file in readable},
        source,
        args.scale,
        style.model,
        args.realesrgan,
        args.out / "work",
    )
    ending = style.ending(args.scale)
    jobs = tuple(
        Job(f.name, source / f.name, args.out / name / larger_name(f.name, ending), maker.recipe(f))
        for f in readable
    )
    return Batch(
        jobs,
        maker,
        f"{VERSION} {style.model} x{args.scale}",
        args.out / "state" / name,
        tuple(sorted({*classic, *others})),
    )


def install(
    made: Iterable[pathlib.Path],
    left: Iterable[pathlib.Path],
    content: pathlib.Path,
    ending: str,
    *,
    dry_run: bool,
) -> tuple[int, int]:
    """Copy the larger files into the content folder, and take away any others there with this ending, but
    for those that are only `left` to be made again. Returns how many files were copied and taken away."""
    wanted = {path.name: path for path in made}
    if not wanted:
        raise ValueError("no file is made yet, so there is nothing to install")
    there = (
        {path.name: path for path in content.iterdir() if path.stem.endswith(ending)}
        if content.is_dir()
        else {}
    )
    copied = 0
    for name, path in sorted(wanted.items()):
        data = path.read_bytes()
        if name in there and there[name].read_bytes() == data:
            continue
        copied += 1
        if not dry_run:
            write_bytes_atomically(content / name, data)
    stale = sorted(there.keys() - wanted.keys() - {path.name for path in left})
    if not dry_run:
        for name in stale:
            there[name].unlink()
    return copied, len(stale)


def _count(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text} is not a number from 1 up")
    return int(text)


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """The command line."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--style", choices=STYLES, required=True)
    parser.add_argument(
        "--scale", type=int, choices=(2, 4), default=2, help="as mod.yaml's WorldArtwork has it (default: 2)"
    )
    parser.add_argument("--mod", default="yr", help="the mod whose art to make larger (default: yr)")
    parser.add_argument(
        "--workers", type=_count, default=1, help="how many files to make at once (default: 1)"
    )
    parser.add_argument("--limit", type=_count, help="how many files to try at most")
    parser.add_argument("--out", type=pathlib.Path, default=REPO_ROOT / "generated" / "hd")
    parser.add_argument(
        "--realesrgan",
        type=pathlib.Path,
        default=REPO_ROOT / "build" / "upscalers" / "realesrgan" / "realesrgan-ncnn-vulkan",
        help="Real-ESRGAN's ncnn binary, its models folder beside it",
    )
    parser.add_argument("--install", action="store_true", help="copy the files made into the content folder")
    parser.add_argument("--content", type=pathlib.Path, default=CONTENT, help="that folder")
    parser.add_argument("--dry-run", action="store_true", help="with --install: only say what it would do")
    args = parser.parse_args(argv)
    if args.dry_run and not args.install:
        parser.error("--dry-run goes with --install")
    if args.install and (args.limit is not None or args.workers != 1):
        parser.error("--install makes nothing, so it takes neither --limit nor --workers")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    """The command, which the module's docstring describes."""
    args = parse_args(argv)
    try:
        batch = prepare(args)
        if args.install:
            now = standing(batch.jobs, batch.state, recipe=batch.recipe)
            ending = STYLES[args.style].ending(args.scale)
            copied, removed = install(
                [job.output for job in now.made],
                [job.output for job in now.left],
                args.content,
                ending,
                dry_run=args.dry_run,
            )
            print(
                f"{'would copy' if args.dry_run else 'copied'} {copied} files, "
                f"and {'take' if args.dry_run else 'took'} away {removed}; "
                f"{len(now.left)} are still to be made, {len(now.failed)} can't be"
            )
            return 0
        report = run(
            batch.jobs,
            batch.maker,
            batch.state,
            recipe=batch.recipe,
            limit=args.limit,
            workers=args.workers,
        )
    except (ExtractError, OSError, UtilityError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(
        f"{len(report.made)} made, {len(report.skipped)} made before, {len(report.failed)} failed, "
        f"{report.remaining} left"
    )
    print(
        f"{len(batch.classic)} stay as they are, as the rules name no palette of the game's for them, or as "
        f"they are in another format: {' '.join(batch.classic)}"
    )
    for name, message in report.failed:
        print(f"{name}: {message}", file=sys.stderr)
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
