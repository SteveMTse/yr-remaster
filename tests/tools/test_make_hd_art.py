"""Tests of the tool that makes the mod's art larger: which files it makes, from which palettes, by which
name, and what it puts into the content folder. The upscaler here is Scale2x, which needs no model."""

from __future__ import annotations

import json
import pathlib
import re
import sys
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import make_hd_art
from art_builders import ShpFrameSpec, TmpTileSpec, diamond_widths, make_pal, make_shp, make_tmp
from batch import BatchError, Job
from colour import oklab
from enlarge import Picture
from entries import Colours, Kind
from hd_methods import scale2x
from make_hd_art import (
    STYLES,
    DrawnFile,
    DrawnPalette,
    DriftCheck,
    ListingError,
    Maker,
    drawn_files,
    install,
    larger_name,
    main,
)
from palette import widened
from shp_ts import read_shp
from tmp_ts import read_tmp

SNOW = DrawnPalette("snow.pal", frozenset({1}), frozenset({7}))
CITY = DrawnPalette("city.pal", frozenset({1}), frozenset())


def palette(tileset: str | None, file: str, shadow: list[int], player: list[int]) -> dict[str, Any]:
    return {"Tileset": tileset, "Filename": file, "Shadow": shadow, "PlayerColor": player}


def use(file: str, tileset: str, drawn_in: str | None, **others: Any) -> dict[str, Any]:
    fields = {
        "Frames": None,
        "Image": "cat",
        "Sequence": "idle",
        "IsBody": False,
        "IsJoined": False,
        "DeckStep": None,
    }
    return {"Filename": file, "Tileset": tileset, "Palette": drawn_in, **fields, **others}


def listing(*uses: dict[str, Any]) -> dict[str, Any]:
    palettes = {
        "own": [palette("SNOW", "snow.pal", [1], [7]), palette("URBAN", "city.pal", [1], [])],
        "fire": [palette(None, "fire.pal", [], [])],
    }
    return {"palettes": palettes, "uses": list(uses)}


def test_a_file_has_the_palettes_of_the_theatres_that_draw_it() -> None:
    drawn, classic = drawn_files(
        listing(use("a.shp", "SNOW", "own"), use("b.shp", "SNOW", "own"), use("b.shp", "URBAN", "own"))
    )

    assert [(file.name, file.palettes) for file in drawn] == [("a.shp", (SNOW,)), ("b.shp", (CITY, SNOW))]
    assert classic == []


def test_a_palette_without_a_theatre_serves_them_all() -> None:
    drawn, _ = drawn_files(listing(use("a.shp", "SNOW", "fire"), use("a.shp", "URBAN", "fire")))

    assert [[p.file for p in file.palettes] for file in drawn] == [["fire.pal"]]


def test_each_palette_goes_with_the_frames_that_are_drawn_in_it() -> None:
    drawn, _ = drawn_files(
        listing(
            use("a.shp", "SNOW", "own", Frames=[0, 1]),
            use("a.shp", "SNOW", "own", Frames=[4]),
            use("a.shp", "SNOW", "fire", Frames=[3]),
            use("b.shp", "SNOW", "own", Frames=[0]),
            use("b.shp", "SNOW", "fire"),
            use("c.shp", "SNOW", "own", Frames=[2]),
            use("c.shp", "SNOW", "fire", Frames=[2]),
            use("d.shp", "SNOW", "own", Frames=[0]),
            use("d.shp", "SNOW", "made-by-a-trait", Frames=[1]),
            use("d.shp", "SNOW", None, Frames=[2]),
        )
    )

    a, b, c, d = drawn
    assert [[p.file for p in a.palettes_of(frame)] for frame in range(5)] == [
        ["snow.pal"],
        ["snow.pal"],
        ["fire.pal", "snow.pal"],
        ["fire.pal"],
        ["snow.pal"],
    ]
    assert [[p.file for p in b.palettes_of(frame)] for frame in (0, 1)] == [
        ["fire.pal", "snow.pal"],
        ["fire.pal"],
    ]
    assert c.frames == ()
    assert c.palettes_of(0) == c.palettes
    assert (a.drawn, b.drawn, c.drawn) == (frozenset({0, 1, 3, 4}), None, frozenset({2}))
    assert [c.draws(frame) for frame in range(4)] == [False, False, True, False]
    # A trait's palette draws d's second frame; its third is of a sequence that nothing that the listing
    # sees plays.
    assert d.palettes == (SNOW,)
    assert [d.draws(frame) for frame in range(3)] == [True, True, False]


@pytest.mark.parametrize("unknown", [None, "made-by-a-trait"])
def test_a_file_without_a_palette_of_the_games_stays_as_it_is(unknown: str | None) -> None:
    drawn, classic = drawn_files(
        listing(use("a.shp", "SNOW", unknown), use("b.shp", "SNOW", unknown), use("b.shp", "SNOW", "fire"))
    )

    assert [file.name for file in drawn] == ["b.shp"]
    assert classic == ["a.shp"]


def test_one_use_is_enough_to_make_a_file_a_bodys_or_joined() -> None:
    drawn, _ = drawn_files(
        listing(
            use("a.shp", "SNOW", "own", IsBody=True),
            use("a.shp", "SNOW", "fire"),
            use("b.shp", "SNOW", "own", IsJoined=True),
            use("b.shp", "SNOW", "fire"),
            use("c.sno", "SNOW", "own", Image=None),
        )
    )

    assert [(f.is_body, f.is_joined, f.is_terrain) for f in drawn] == [
        (True, False, False),
        (False, True, False),
        (False, False, True),
    ]


def test_a_frame_that_a_deck_repeats_has_the_step_to_the_next_piece() -> None:
    """Two uses that agree on a frame's step are one. A frame that a deck repeats is upscaled among its
    copies also where another use draws it on its own, as a frame is joined if one of its uses is. A
    use of all the frames, as a sequence of any length has, gives each of them its step."""
    deck, whole = drawn_files(
        listing(
            use("deck.shp", "SNOW", "own", Frames=[0], IsJoined=True, DeckStep={"X": 3, "Y": 1}),
            use("deck.shp", "URBAN", "own", Frames=[0, 3], IsJoined=True, DeckStep={"X": 3, "Y": 1}),
            use("deck.shp", "SNOW", "own", Frames=[2], IsJoined=True, DeckStep={"X": -3, "Y": 1}),
            use("deck.shp", "SNOW", "own", Frames=[1], IsJoined=True),
            use("deck.shp", "SNOW", "own", Frames=[3]),
            use("whole.shp", "SNOW", "own", IsJoined=True, DeckStep={"X": -3, "Y": 1}),
        )
    )[0]

    assert [deck.step_of(frame) for frame in range(5)] == [(3, 1), None, (-3, 1), (3, 1), None]
    assert [whole.step_of(frame) for frame in range(3)] == [(-3, 1)] * 3


@pytest.mark.parametrize(("first", "second"), [([0], [1, 0]), (None, [2])])
def test_a_frame_that_decks_lead_from_two_ways_is_refused(first: list[int] | None, second: list[int]) -> None:
    """It could only be upscaled for one of them."""
    with pytest.raises(ListingError, match=re.escape("deck.shp")):
        drawn_files(
            listing(
                use("deck.shp", "SNOW", "own", Frames=first, DeckStep={"X": 3, "Y": 1}),
                use("deck.shp", "SNOW", "own", Frames=second, DeckStep={"X": -3, "Y": 1}),
            )
        )


@pytest.mark.parametrize(
    "broken", [{}, {"palettes": {}}, {"palettes": {}, "uses": [{}]}, {"palettes": 1, "uses": 2}]
)
def test_a_listing_that_lacks_something_is_refused(broken: dict[str, Any]) -> None:
    with pytest.raises(ListingError):
        drawn_files(broken)


@pytest.mark.parametrize(
    ("name", "larger"), [("cat.shp", "cat@2x.shp"), ("cat.sno", "cat@2x.sno"), ("zoo|cat.shp", "cat@2x.shp")]
)
def test_a_larger_file_is_named_after_the_classic_one(name: str, larger: str) -> None:
    assert larger_name(name, "@2x") == larger


def test_the_two_picked_styles_have_names_of_their_own() -> None:
    assert STYLES["natural"].ending(2) == "@2x"
    assert STYLES["crisp"].ending(2) == "@crisp2x"
    assert not STYLES["natural"].bodies_only
    assert STYLES["crisp"].bodies_only


@pytest.fixture
def source(tmp_path: pathlib.Path) -> pathlib.Path:
    """A folder with a sprite, a tile and the palettes, which differ in one entry."""
    folder = tmp_path / "source"
    folder.mkdir()
    grey = [(entry // 4, entry // 4, entry // 4) for entry in range(256)]
    (folder / "snow.pal").write_bytes(make_pal(grey))
    (folder / "city.pal").write_bytes(make_pal([*grey[:9], (63, 0, 0), *grey[10:]]))
    (folder / "cat.shp").write_bytes(
        make_shp(4, 4, [ShpFrameSpec(1, 1, 2, 2, (bytes([9, 1]), bytes([7, 9])))])
    )
    return folder


def maker(source: pathlib.Path, *files: DrawnFile) -> Maker:
    return Maker({file.name: file for file in files}, source, 2, None, source, source)


def test_a_sprite_becomes_twice_as_large(source: pathlib.Path) -> None:
    made = maker(source, DrawnFile("cat.shp", (SNOW,), True, False, False))(
        Job("cat.shp", source / "cat.shp", source / "out"), (source / "cat.shp").read_bytes()
    )

    (frame,) = read_shp(made)
    assert (frame.width, frame.height) == (4, 4)
    assert set(frame.pixels) == {0, 1, 7, 9}


def test_each_frame_is_upscaled_in_its_own_palettes(
    source: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pictures of one look go together to the model, and come back to their places."""
    asked = []

    class Model:
        def __init__(self, _model: str, colours: Colours, *_: object) -> None:
            self.palettes = len(colours.palettes)

        def __call__(self, pictures: Sequence[Picture], scale: int) -> list[bytes]:
            asked.append((self.palettes, len(pictures)))
            return scale2x(pictures, scale)

    monkeypatch.setattr("make_hd_art.RealEsrgan", Model)
    sprite = make_shp(4, 4, [ShpFrameSpec(1, 1, 1, 1, (bytes([entry]),)) for entry in (9, 7, 9, 8)])
    frames = (frozenset({0, 2}), frozenset({1}))
    file = DrawnFile("cat.shp", (SNOW, CITY), True, False, False, frames)
    made = Maker({"cat.shp": file}, source, 2, "a-model", source, source)(
        Job("cat.shp", source, source), sprite
    )

    assert asked == [(1, 2), (1, 1), (2, 1)]
    assert [set(frame.pixels) - {0} for frame in read_shp(made)] == [{9}, {7}, {9}, {8}]


def test_a_joined_sprite_keeps_its_outline(source: pathlib.Path) -> None:
    corner = make_shp(
        8, 8, [ShpFrameSpec(1, 1, 4, 4, tuple(bytes([9] * n + [0] * (4 - n)) for n in (4, 3, 2, 1)))]
    )
    outlines = []
    for joined in (False, True):
        file = DrawnFile("wall.shp", (SNOW,), True, joined, False)
        (frame,) = read_shp(maker(source, file)(Job("wall.shp", source, source), corner))
        outlines.append(
            [frame.pixels[y * frame.width : (y + 1) * frame.width].count(9) for y in range(frame.height)]
        )

    rounded, kept = outlines
    assert kept == [8, 8, 6, 6, 4, 4, 2, 2]
    assert rounded != kept


def test_a_pieces_deck_goes_through_the_model_in_the_pieces_palettes(
    source: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After the frames, each deck with its own frame, whose palettes may be others than the next deck's
    frame's: the model of each palette sees its frames and their decks, and no other."""
    asked = []

    class Model:
        def __call__(self, pictures: Sequence[Picture], scale: int) -> list[bytes]:
            asked.append([set(picture.entries) - {0} for picture in pictures])
            return scale2x(pictures, scale)

    monkeypatch.setattr("make_hd_art.RealEsrgan", lambda *_: Model())
    sprite = make_shp(4, 4, [ShpFrameSpec(1, 1, 1, 1, (bytes([entry]),)) for entry in (9, 7, 5)])
    frames = (frozenset({0}), frozenset({1}), frozenset({2}))
    steps = ((frozenset({0}), (1, 0)), (frozenset({1}), (1, 0)))
    file = DrawnFile("deck.shp", (SNOW, CITY, SNOW), True, True, False, frames, steps=steps)
    made = Maker({"deck.shp": file}, source, 2, "a-model", source, source)(
        Job("deck.shp", source, source), sprite
    )

    assert asked == [[{9}, {5}, {9}], [{7}, {7}]]
    assert [set(frame.pixels) - {0} for frame in read_shp(made)] == [{9}, {7}, {5}]


def test_a_tile_becomes_a_larger_tile(source: pathlib.Path) -> None:
    size = sum(diamond_widths(8, 4))
    template = make_tmp(1, 1, 8, 4, [TmpTileSpec(bytes([9]) * size, bytes(size))])
    made = maker(source, DrawnFile("clear.sno", (SNOW,), False, False, True))(
        Job("clear.sno", source, source), template
    )

    larger = read_tmp(made)
    assert (larger.tile_width, larger.tile_height) == (16, 8)


def test_a_sprite_and_its_shadow_are_joined(source: pathlib.Path) -> None:
    """Only the file's palettes tell that the second half is of shadows, by the entry that they are in."""
    body = [b"\0\0\11\0\0\0", b"\0\11\11\11\0\0", b"\11\11\11\11\11\0", b"\0\11\11\11\0\0"]
    beside = [bytes(int(not entry) for entry in row) for row in body]
    sprite = make_shp(8, 8, [ShpFrameSpec(1, 1, 6, 4, tuple(rows)) for rows in (body, beside)])
    plain = DrawnPalette("snow.pal", frozenset(), frozenset())
    drawn = []
    for palette_of in (SNOW, plain):
        file = DrawnFile("cat.shp", (palette_of,), True, False, False)
        frames = read_shp(maker(source, file)(Job("cat.shp", source, source), sprite))
        drawn.append(sum(len(frame.pixels) - frame.pixels.count(0) for frame in frames))

    assert drawn[0] > drawn[1]


def test_the_colours_are_those_of_every_palette(source: pathlib.Path) -> None:
    file = DrawnFile("cat.shp", (CITY, SNOW), True, False, False)

    kinds = maker(source, file).colours(file.palettes).kinds

    assert [kinds[entry] for entry in (0, 1, 7, 9, 10)] == [
        Kind.NOTHING,
        Kind.SHADOW,
        Kind.PLAYER,
        Kind.THEATRE,
        Kind.PLAIN,
    ]


def test_one_palette_is_enough_to_make_an_entry_shadow_or_the_players(source: pathlib.Path) -> None:
    one = DrawnPalette("snow.pal", frozenset({3}), frozenset())
    other = DrawnPalette("snow.pal", frozenset(), frozenset({4}))
    for palettes in ((one, other), (other, one)):
        file = DrawnFile("cat.shp", palettes, True, False, False)
        kinds = maker(source, file).colours(palettes).kinds
        assert (kinds[3], kinds[4]) == (Kind.SHADOW, Kind.PLAYER)


def test_the_recipe_changes_with_all_that_a_file_depends_on(source: pathlib.Path) -> None:
    files = [
        DrawnFile("cat.shp", (SNOW,), True, False, False),
        DrawnFile("cat.shp", (CITY,), True, False, False),
        DrawnFile("cat.shp", (CITY, SNOW), True, False, False),
        DrawnFile("cat.shp", (CITY, SNOW), True, False, False, (frozenset({0}), None)),
        DrawnFile("cat.shp", (CITY, SNOW), True, False, False, (frozenset({1}), None)),
        DrawnFile("cat.shp", (SNOW,), True, True, False),
        DrawnFile("cat.shp", (SNOW,), True, False, True),
        DrawnFile("cat.shp", (DrawnPalette("snow.pal", frozenset(), frozenset({7})),), True, False, False),
        DrawnFile("cat.shp", (SNOW,), True, True, False, steps=((frozenset({0}), (3, 1)),)),
        DrawnFile("cat.shp", (SNOW,), True, True, False, steps=((None, (3, 1)),)),
        DrawnFile("cat.shp", (SNOW,), True, True, False, steps=((frozenset({0}), (-3, 1)),)),
    ]
    recipes = {maker(source, file).recipe(file) for file in files}
    before = maker(source, files[0]).recipe(files[0])
    # Which frames are drawn matters to the check at install alone, so a new listing makes no file again.
    assert maker(source, files[0]).recipe(replace(files[0], drawn=frozenset({0}))) == before
    (source / "snow.pal").write_bytes((source / "city.pal").read_bytes())

    assert len(recipes) == len(files)
    assert maker(source, files[0]).recipe(files[0]) != before


SNOW_PRINT = "8370c7ed7f6671c519b4b6c482dad4e49c6f4971d39c68fb7886f5edf10e12d7"
CITY_PRINT = "fd3bbac965b1be1296f62c4c6ade35c84ebad17d6e362bbcc8d7db1090486559"


@pytest.mark.parametrize(
    ("file", "recipe"),
    [
        (DrawnFile("cat.shp", (SNOW,), True, True, False), f'[[["{SNOW_PRINT}", [1], [7]]], true, false]'),
        (
            DrawnFile("cat.shp", (CITY, SNOW), True, True, False, (frozenset({0}), None)),
            f'[[["{CITY_PRINT}", [1], []], ["{SNOW_PRINT}", [1], [7]]], true, false, [[0], null]]',
        ),
    ],
)
def test_a_file_that_no_deck_repeats_has_the_recipe_that_it_had(
    source: pathlib.Path, file: DrawnFile, recipe: str
) -> None:
    """Word for word the recipe that the batch gave it before decks were listed, so that no file is
    made again but the pieces of decks: with palettes for all its frames, and for some."""
    assert maker(source, file).recipe(file) == recipe


def folder_with(path: pathlib.Path, **files: bytes) -> pathlib.Path:
    path.mkdir(exist_ok=True)
    for name, data in files.items():
        (path / name.replace("_", "@")).with_suffix(".shp").write_bytes(data)
    return path


def installed(made: pathlib.Path, content: pathlib.Path, *, dry_run: bool = False) -> tuple[int, int]:
    return install(made.iterdir(), [], content, "@2x", dry_run=dry_run)


def names(folder: pathlib.Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in folder.iterdir()}


def test_installing_copies_what_is_new_and_takes_away_what_is_stale(tmp_path: pathlib.Path) -> None:
    made = folder_with(tmp_path / "made", a_2x=b"new", b_2x=b"same", c_2x=b"changed")
    content = folder_with(tmp_path / "content", b_2x=b"same", c_2x=b"old", d_2x=b"stale", e_crisp2x=b"other")

    assert installed(made, content) == (2, 1)
    assert names(content) == {
        "a@2x.shp": b"new",
        "b@2x.shp": b"same",
        "c@2x.shp": b"changed",
        "e@crisp2x.shp": b"other",
    }


def test_a_dry_run_only_says_what_installing_would_do(tmp_path: pathlib.Path) -> None:
    made = folder_with(tmp_path / "made", a_2x=b"new")
    content = folder_with(tmp_path / "content", d_2x=b"stale")

    assert installed(made, content, dry_run=True) == (1, 1)
    assert names(content) == {"d@2x.shp": b"stale"}


def test_nothing_to_install_takes_nothing_away(tmp_path: pathlib.Path) -> None:
    made = folder_with(tmp_path / "made")
    content = folder_with(tmp_path / "content", d_2x=b"made on another day")

    with pytest.raises(ValueError, match="nothing to install"):
        installed(made, content)
    assert names(content) == {"d@2x.shp": b"made on another day"}


def test_installing_makes_the_content_folder(tmp_path: pathlib.Path) -> None:
    made = folder_with(tmp_path / "made", a_2x=b"new")

    assert installed(made, tmp_path / "deep" / "content") == (1, 0)
    assert names(tmp_path / "deep" / "content") == {"a@2x.shp": b"new"}


ROCK = DrawnFile("rock.shp", (SNOW,), False, False, False)
CLEARING = DrawnFile("clear.sno", (SNOW,), False, False, True)
# The snow palette's greys, of which entry 100 is the rock's.
GREY = 100
# A limit for these tests alone: what they make drifts either not at all or far past it.
LIMIT = 0.05


def sprite(*entries: int) -> bytes:
    """A sprite with a frame of 10 by 10 pixels for each entry, all of it, enough for its colours to count."""
    return make_shp(10, 10, [ShpFrameSpec(0, 0, 10, 10, (bytes([entry]) * 10,) * 10) for entry in entries])


@pytest.fixture
def rock(source: pathlib.Path) -> Job:
    """A rock of a hundred pixels of one grey."""
    (source / "rock.shp").write_bytes(sprite(GREY))
    return Job("rock.shp", source / "rock.shp", source / "rock@2x.shp")


def recolouring(old: int, new: int) -> Any:
    """A model that draws what Scale2x does, with one entry in place of another; it takes the arguments
    that RealEsrgan does."""

    def upscale(pictures: Sequence[Picture], scale: int) -> list[bytes]:
        return [larger.replace(bytes([old]), bytes([new])) for larger in scale2x(pictures, scale)]

    return lambda *_: upscale


def grey_lightness(entry: int) -> float:
    level = widened(entry // 4)
    return oklab((level, level, level))[0]


def between_limits() -> int:
    """A grey that lies farther off from the rock's than the natural model's limit, and not the crisp
    one's."""
    natural, crisp = STYLES["natural"].drift_limit, STYLES["crisp"].drift_limit
    assert natural is not None and crisp is not None
    return next(
        entry for entry in range(GREY, 256) if natural < grey_lightness(entry) - grey_lightness(GREY) < crisp
    )


def made_by_model(source: pathlib.Path, file: DrawnFile, job: Job, data: bytes) -> tuple[Maker, bytes]:
    """The maker of a style with a model, and the file that it made of `data`, which it also writes."""
    model = Maker({file.name: file}, source, 2, "a-model", source, source)
    made = model(job, data)
    job.output.write_bytes(made)
    return model, made


def test_a_file_whose_colours_drift_is_installed_as_scale2x_draws_it(
    source: pathlib.Path, rock: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY, 40))
    model, made = made_by_model(source, ROCK, rock, rock.source.read_bytes())
    check = DriftCheck(model, LIMIT, {rock.output: rock})

    installed = check(rock.output)
    assert installed != made
    assert installed == maker(source, ROCK)(rock, rock.source.read_bytes())
    assert check.redrawn == ["rock.shp"]
    assert rock.output.read_bytes() == made


def test_a_file_that_keeps_its_colours_is_installed_as_the_model_made_it(
    source: pathlib.Path, rock: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Entry 101 has entry 100's grey, so the file differs from Scale2x's in its entries alone."""
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY, GREY + 1))
    model, made = made_by_model(source, ROCK, rock, rock.source.read_bytes())
    check = DriftCheck(model, LIMIT, {rock.output: rock})

    assert check(rock.output) == made != maker(source, ROCK)(rock, rock.source.read_bytes())
    assert check.redrawn == []


def test_a_file_that_lies_as_far_off_as_the_limit_is_kept(
    source: pathlib.Path, rock: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY, 40))
    model, made = made_by_model(source, ROCK, rock, rock.source.read_bytes())
    limit = model.drift(rock, rock.source.read_bytes(), made)

    assert DriftCheck(model, limit, {rock.output: rock})(rock.output) == made


def test_each_model_has_a_limit_of_its_own(
    source: pathlib.Path, rock: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A grey that lies between the two limits is too far off for the natural model's files, and not for
    the crisp one's, which lie farther off where they look right."""
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY, between_limits()))
    model, made = made_by_model(source, ROCK, rock, rock.source.read_bytes())

    assert DriftCheck(model, STYLES["natural"].drift_limit, {rock.output: rock})(rock.output) != made
    assert DriftCheck(model, STYLES["crisp"].drift_limit, {rock.output: rock})(rock.output) == made


@pytest.mark.parametrize("kept_in_place", [0, 1, 7], ids=["nothing", "shadow", "player"])
def test_nothing_the_shadow_and_the_players_colour_do_not_count(
    source: pathlib.Path, rock: Job, monkeypatch: pytest.MonkeyPatch, kept_in_place: int
) -> None:
    """A model that puts nothing, or the snow palette's shadow or player entry, in place of half of the
    rock's grey leaves the grey alone among the colours that count."""

    def halving(pictures: Sequence[Picture], scale: int) -> list[bytes]:
        pair, half = bytes([GREY, GREY]), bytes([GREY, kept_in_place])
        return [larger.replace(pair, half) for larger in scale2x(pictures, scale)]

    monkeypatch.setattr(make_hd_art, "RealEsrgan", lambda *_: halving)
    model, made = made_by_model(source, ROCK, rock, rock.source.read_bytes())

    assert DriftCheck(model, LIMIT, {rock.output: rock})(rock.output) == made


@pytest.mark.parametrize(("second", "kept"), [(GREY, True), (8, False)], ids=["grey", "the-first-ones"])
def test_each_frame_is_measured_in_the_palettes_that_draw_it(
    source: pathlib.Path, monkeypatch: pytest.MonkeyPatch, second: int, kept: bool
) -> None:
    """The model draws entry 8 as 9, which look alike in the snow palette alone. That one draws only the
    first frame, of entry 8; the city's draws the second, which drifts there if it is of entry 8 too."""
    data = sprite(8, second)
    (source / "rubble.shp").write_bytes(data)
    rubble = DrawnFile("rubble.shp", (SNOW, CITY), False, False, False, (frozenset({0}), frozenset({1})))
    job = Job("rubble.shp", source / "rubble.shp", source / "rubble@2x.shp")
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(8, 9))
    model, made = made_by_model(source, rubble, job, data)

    assert (DriftCheck(model, LIMIT, {job.output: job})(job.output) == made) == kept


@pytest.mark.parametrize(("drawn", "kept"), [(frozenset({0}), True), (None, False)], ids=["first", "all"])
def test_a_frame_that_nothing_draws_does_not_count(
    source: pathlib.Path, monkeypatch: pytest.MonkeyPatch, drawn: frozenset[int] | None, kept: bool
) -> None:
    """The second frame is the one that drifts."""
    data = sprite(GREY, GREY + 4)
    (source / "rock.shp").write_bytes(data)
    rock = replace(ROCK, drawn=drawn)
    job = Job("rock.shp", source / "rock.shp", source / "rock@2x.shp")
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY + 4, 40))
    model, made = made_by_model(source, rock, job, data)

    assert (DriftCheck(model, LIMIT, {job.output: job})(job.output) == made) == kept


@pytest.mark.parametrize(
    ("made", "why"),
    [(sprite(GREY, GREY), "the larger file has 2 frames, the classic one 1"), (b"\0\0cut short", "")],
    ids=["frames", "cut-short"],
)
def test_a_made_file_that_cannot_be_measured_is_named(
    source: pathlib.Path, rock: Job, made: bytes, why: str
) -> None:
    rock.output.write_bytes(made)
    check = DriftCheck(maker(source, ROCK), LIMIT, {rock.output: rock})

    with pytest.raises(ValueError, match=rf"^rock\.shp: {re.escape(why)}"):
        check(rock.output)


def test_without_a_limit_every_file_is_installed_as_it_was_made(
    source: pathlib.Path, rock: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY, 40))
    model, made = made_by_model(source, ROCK, rock, rock.source.read_bytes())
    check = DriftCheck(model, None, {rock.output: rock})

    assert check(rock.output) == made
    assert check.redrawn == []


def test_a_template_whose_colours_drift_is_installed_as_scale2x_draws_it(
    source: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scale2x's template has the HD size, so a tileset with it stays HD."""
    size = sum(diamond_widths(16, 8))
    template = make_tmp(1, 1, 16, 8, [TmpTileSpec(bytes([GREY]) * size, bytes(size))])
    (source / "clear.sno").write_bytes(template)
    job = Job("clear.sno", source / "clear.sno", source / "clear@2x.sno")
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY, 40))
    model, made = made_by_model(source, CLEARING, job, template)
    check = DriftCheck(model, LIMIT, {job.output: job})

    installed = check(job.output)
    assert installed == maker(source, CLEARING)(job, template) != made
    assert (read_tmp(installed).tile_width, read_tmp(installed).tile_height) == (32, 16)
    assert check.redrawn == ["clear.sno"]


@pytest.fixture
def mod(monkeypatch: pytest.MonkeyPatch, source: pathlib.Path) -> pathlib.Path:
    """The tool with a mod of one unit's sprite, one effect and one file in a palette that no file holds;
    returns the folder for --out."""
    art = listing(
        use("cat.shp", "SNOW", "own", IsBody=True),
        use("puff.shp", "SNOW", "own"),
        use("odd.shp", "SNOW", None),
    )

    def fake_extract(_root: pathlib.Path, _mod: str, names: list[str], folder: pathlib.Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        for name in names:
            kept = source / (name if (source / name).exists() else "cat.shp")
            (folder / name).write_bytes(kept.read_bytes())

    monkeypatch.setattr(make_hd_art, "utility_stdout", lambda *_: json.dumps(art))
    monkeypatch.setattr(make_hd_art, "extract", fake_extract)
    return source.parent / "hd"


def test_a_run_makes_every_file_and_the_next_one_none(
    mod: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command = ["--style", "scale2x", "--out", str(mod)]

    assert main(command) == 0
    assert sorted(names(mod / "scale2x2x")) == ["cat@2x.shp", "puff@2x.shp"]
    assert "2 made, 0 made before, 0 failed, 0 left\n1 stay as they are" in capsys.readouterr().out
    assert main(command) == 0
    assert "0 made, 2 made before" in capsys.readouterr().out


def test_each_scale_has_files_of_its_own(mod: pathlib.Path) -> None:
    for scale in ("2", "4"):
        assert main(["--style", "scale2x", "--scale", scale, "--out", str(mod)]) == 0

    widths = [read_shp((mod / f"scale2x{s}x" / f"cat@{s}x.shp").read_bytes())[0].width for s in (2, 4)]
    assert widths == [4, 8]


def test_a_limited_run_leaves_the_rest(mod: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--style", "scale2x", "--out", str(mod), "--limit", "1"]) == 0
    assert "1 made, 0 made before, 0 failed, 1 left" in capsys.readouterr().out


def test_workers_make_the_same_files(mod: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--style", "scale2x", "--out", str(mod), "--workers", "2"]) == 0
    assert "2 made" in capsys.readouterr().out
    by_two = names(mod / "scale2x2x")
    assert main(["--style", "scale2x", "--out", str(mod / "again")]) == 0
    assert names(mod / "again" / "scale2x2x") == by_two


@pytest.mark.parametrize("changed", ["cat.shp", "snow.pal"])
def test_a_file_is_made_again_when_the_games_changed(
    mod: pathlib.Path, source: pathlib.Path, changed: str, capsys: pytest.CaptureFixture[str]
) -> None:
    command = ["--style", "scale2x", "--out", str(mod)]
    main(command)
    (source / changed).write_bytes(
        make_shp(4, 4, [ShpFrameSpec(1, 1, 1, 1, (bytes([9]),))])
        if changed == "cat.shp"
        else (source / "city.pal").read_bytes()
    )
    capsys.readouterr()

    assert main(command) == 0
    assert "2 made, 0 made before" in capsys.readouterr().out


def test_a_new_version_of_the_tools_makes_every_file_again(
    mod: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    command = ["--style", "scale2x", "--out", str(mod)]
    main(command)
    monkeypatch.setattr(make_hd_art, "VERSION", make_hd_art.VERSION + 1)
    capsys.readouterr()

    assert main(command) == 0
    assert "2 made, 0 made before" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("style", "model", "files"),
    [
        ("natural", "realesr-animevideov3", ["cat@2x.shp", "puff@2x.shp"]),
        ("crisp", "realesrgan-x4plus-anime", ["cat@crisp2x.shp"]),
    ],
)
def test_each_style_makes_its_files_with_its_model(
    mod: pathlib.Path, monkeypatch: pytest.MonkeyPatch, style: str, model: str, files: list[str]
) -> None:
    models = set()

    def fake_model(model: str, *_: object) -> Any:
        models.add(model)
        return scale2x

    monkeypatch.setattr(make_hd_art, "RealEsrgan", fake_model)

    assert main(["--style", style, "--out", str(mod)]) == 0
    assert sorted(names(mod / f"{style}2x")) == files
    assert models == {model}


def test_a_sprite_in_another_format_stays_as_it_is(
    mod: pathlib.Path, source: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (source / "cat.shp").write_bytes(b"\1\0 is how the older games' sprites start")

    assert main(["--style", "scale2x", "--out", str(mod)]) == 0
    said = capsys.readouterr().out
    assert "0 made, 0 made before, 0 failed" in said
    assert "3 stay as they are" in said
    assert "cat.shp odd.shp puff.shp" in said


def test_a_file_that_cannot_be_made_is_named(
    mod: pathlib.Path, source: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (source / "cat.shp").write_bytes(b"\0\0cut short")

    assert main(["--style", "scale2x", "--out", str(mod)]) == 1
    assert "cat.shp: " in capsys.readouterr().err


def test_a_run_that_cannot_go_on_says_why(
    mod: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(*_: object, **__: object) -> Any:
        raise BatchError("another run is at work")

    monkeypatch.setattr(make_hd_art, "run", refuse)

    assert main(["--style", "scale2x", "--out", str(mod)]) == 1
    assert "error: another run is at work" in capsys.readouterr().err


def test_the_command_installs(
    mod: pathlib.Path, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command = ["--style", "scale2x", "--out", str(mod)]
    content = tmp_path / "content"
    main([*command, "--limit", "1"])
    (mod / "scale2x2x" / "left@2x.shp").write_bytes(b"of a file that the mod no longer has")

    assert main([*command, "--install", "--content", str(content), "--dry-run"]) == 0
    assert not content.exists()
    assert main([*command, "--install", "--content", str(content)]) == 0
    assert list(names(content)) == ["cat@2x.shp"]
    said = capsys.readouterr().out
    assert "copied 1 files, and took away 0; 1 are still to be made, 0 can't be" in said
    assert "Scale2x drew" not in said


def test_the_command_draws_with_scale2x_the_files_whose_colours_drift(
    mod: pathlib.Path,
    source: pathlib.Path,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The effect is darker, and enough of it is drawn to count; the unit's sprite is too small to."""
    (source / "puff.shp").write_bytes(sprite(GREY))
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY, 40))
    command = ["--style", "natural", "--out", str(mod)]
    content = tmp_path / "content"
    assert main(command) == 0
    made = names(mod / "natural2x")

    assert main([*command, "--install", "--content", str(content), "--dry-run"]) == 0
    assert not content.exists()
    assert "Scale2x would draw 1, as their colours drift: puff.shp" in capsys.readouterr().out
    assert main([*command, "--install", "--content", str(content)]) == 0
    assert "Scale2x drew 1, as their colours drift: puff.shp" in capsys.readouterr().out
    installed = names(content)
    assert installed["cat@2x.shp"] == made["cat@2x.shp"]
    assert installed["puff@2x.shp"] != made["puff@2x.shp"]
    assert names(mod / "natural2x") == made


def test_the_command_measures_each_style_against_its_own_limit(
    mod: pathlib.Path,
    source: pathlib.Path,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The unit's sprite drifts too far for the natural model's files, and not for the crisp one's. So does
    the effect, which the mod's extraction gives the same pixels; the crisp style has no file of it."""
    (source / "cat.shp").write_bytes(sprite(GREY))
    monkeypatch.setattr(make_hd_art, "RealEsrgan", recolouring(GREY, between_limits()))
    content = tmp_path / "content"
    for style in ("natural", "crisp"):
        assert main(["--style", style, "--out", str(mod)]) == 0
        assert main(["--style", style, "--out", str(mod), "--install", "--content", str(content)]) == 0
    made, installed = names(mod / "crisp2x") | names(mod / "natural2x"), names(content)

    assert installed["cat@crisp2x.shp"] == made["cat@crisp2x.shp"]
    assert installed["cat@2x.shp"] != made["cat@2x.shp"]
    said = capsys.readouterr().out
    assert "Scale2x drew 2, as their colours drift: cat.shp puff.shp" in said
    assert "Scale2x drew none, as no file's colours drift" in said


def test_a_batch_that_has_begun_anew_leaves_the_installed_files(
    mod: pathlib.Path, source: pathlib.Path, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Terrain needs every one of its files, so an installation midway mustn't take away what comes last."""
    command = ["--style", "scale2x", "--out", str(mod)]
    installing = [*command, "--install", "--content", str(tmp_path / "content")]
    main(command)
    main(installing)
    before = names(tmp_path / "content")

    monkeypatch.setattr(make_hd_art, "VERSION", make_hd_art.VERSION + 1)
    assert main([*command, "--limit", "1"]) == 0
    assert main(installing) == 0
    assert names(tmp_path / "content") == before

    (source / "puff.shp").write_bytes(b"\0\0cut short")
    main(command)
    main(installing)
    assert list(names(tmp_path / "content")) == ["cat@2x.shp"]


@pytest.mark.parametrize(
    "wrong",
    [
        ["--workers", "0"],
        ["--limit", "0"],
        ["--limit", "some"],
        ["--scale", "3"],
        ["--dry-run"],
        ["--install", "--limit", "9"],
        ["--install", "--workers", "2"],
    ],
)
def test_a_command_that_makes_no_sense_is_refused(wrong: list[str]) -> None:
    with pytest.raises(SystemExit) as refused:
        main(["--style", "scale2x", *wrong])

    assert refused.value.code == 2
