"""Tests of the prototype's two ways to make a picture larger, with a stand-in for Real-ESRGAN's program."""

from __future__ import annotations

import pathlib
import sys
from collections.abc import Sequence

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "art"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "import"))

import hd_methods
from enlarge import Picture
from entries import Colours, file_colours
from hd_methods import RealEsrgan, scale2x
from layers import scale_nearest
from palette import Palette
from ui_art import Image

# Entry i is the grey (i, i, i). The tests use those that are a level of the engine's palettes.
COLOURS = file_colours(
    [Palette(tuple((entry, entry, entry) for entry in range(256)))],
    remap=frozenset({16, 20}),
    shadow=frozenset({1}),
)
BINARY = pathlib.Path("realesrgan-ncnn-vulkan")


class Model:
    """Stands in for `upscale.realesrgan`: keeps the images that it gets, and repeats their pixels or, with a
    `grey`, paints them all over with it."""

    def __init__(self, grey: int | None = None) -> None:
        self.grey = grey
        self.runs: list[list[Image]] = []

    def __call__(
        self, images: Sequence[Image], *, model: str, scale: int, binary: pathlib.Path, workdir: pathlib.Path
    ) -> list[Image]:
        assert (model, binary, workdir) == ("some-model", BINARY, pathlib.Path("work"))
        self.runs.append(list(images))
        return [self._larger(image, scale) for image in images]

    def _larger(self, image: Image, scale: int) -> Image:
        width, height = image.width * scale, image.height * scale
        if self.grey is None:
            return Image(width, height, scale_nearest(image.pixels, image.width, image.height, 4, scale))
        return Image(width, height, bytes([self.grey, self.grey, self.grey, 255]) * (width * height))


def esrgan(
    monkeypatch: pytest.MonkeyPatch, model: Model, pictures: Sequence[Picture], colours: Colours = COLOURS
) -> list[bytes]:
    """What RealEsrgan makes of the pictures at twice their size with the stand-in."""
    monkeypatch.setattr(hd_methods, "realesrgan", model)
    return RealEsrgan("some-model", colours, BINARY, pathlib.Path("work"))(pictures, 2)


def test_scale2x_makes_each_picture_larger_by_itself() -> None:
    """The pictures come back in order; x4 is x2 twice."""
    pictures = [Picture(b"\x05", 1, 1), Picture(b"", 0, 0), Picture(b"\x06\x07", 2, 1)]
    assert scale2x(pictures, 2) == [b"\x05" * 4, b"", b"\x06\x06\x07\x07" * 2]
    assert scale2x(pictures, 4) == [b"\x05" * 16, b"", (b"\x06" * 4 + b"\x07" * 4) * 4]


def test_the_model_sees_every_coloured_frame_in_one_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """It sees neither a hole nor a shadow, but the colours around them. A frame of nothing or of shadow alone
    isn't sent, and stays as it is."""
    model = Model()
    pictures = [
        Picture(bytes([130, 0]), 2, 1),
        Picture(b"", 0, 0),
        Picture(b"\x01", 1, 1),
        Picture(bytes([40, 16, 1]), 3, 1),
    ]
    assert esrgan(monkeypatch, model, pictures) == [
        bytes([130, 130, 0, 0]) * 2,
        b"",
        b"\x01" * 4,
        bytes([40, 40, 16, 16, 1, 1]) * 2,
    ]
    grey = {entry: bytes([entry, entry, entry, 255]) for entry in (16, 40, 130)}
    assert model.runs == [[Image(2, 1, grey[130] * 2), Image(3, 1, grey[40] + grey[16] * 2)]]


def test_the_colours_are_the_models_and_the_kinds_scale2xs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scale2x rounds the corner of the hole, whatever the model paints there. A player's pixel finds its
    colour among the player's entries, though another entry has the model's own grey."""
    corner = Picture(bytes([0, 0, 0, 0, 40, 40, 0, 40, 40]), 3, 3)
    player = Picture(bytes([16, 40]), 2, 1)
    assert esrgan(monkeypatch, Model(grey=203), [corner, player]) == [
        bytes([0] * 12 + [0, 0, 0] + [203] * 3 + ([0, 0] + [203] * 4) * 3),
        bytes([20, 20, 203, 203]) * 2,
    ]


def test_the_outline_goes_by_the_kinds_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scale2x fills the corner between two plain pixels, though one is darker than the other."""
    corner = Picture(bytes([40, 40, 130, 0]), 2, 2)
    [larger] = esrgan(monkeypatch, Model(), [corner])
    assert larger == bytes([40] * 8 + [130, 130, 40, 0] + [130, 130, 0, 0])


def test_the_model_sees_a_frame_in_every_theatre_that_changes_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """The second frame alone has entries that change, so the model sees it in each palette. The two are alike
    in the first one, and each comes back as itself. The third frame is the first again, and isn't sent."""
    temperate = Palette(((0, 0, 0), *[(90, 90, 90)] * 255))
    snow = Palette((*temperate.colours[:200], (255, 255, 255), *temperate.colours[201:]))
    other = Palette((*temperate.colours[:201], (0, 0, 0), *temperate.colours[202:]))
    model = Model()
    pictures = [Picture(b"\x28", 1, 1), Picture(bytes([200, 201]), 2, 1), Picture(b"\x28", 1, 1)]
    colours = file_colours([temperate, snow, other])
    assert esrgan(monkeypatch, model, pictures, colours) == [
        b"\x01" * 4,
        bytes([200, 200, 201, 201]) * 2,
        b"\x01" * 4,
    ]
    grey, white, black = (bytes([level, level, level, 255]) for level in (90, 255, 0))
    seen = [grey, grey + grey, white + grey, grey + black]
    assert [[image.pixels for image in run] for run in model.runs] == [seen]


def test_each_picture_goes_with_its_own_palette(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two entries that change places from one palette to the other come back as themselves, as long as the
    pictures and the palettes keep the same order."""
    greys = [(90, 90, 90)] * 256
    black_and_white, white_and_black = (
        Palette((*greys[:200], first, second, *greys[202:]))
        for first, second in (((0, 0, 0), (255, 255, 255)), ((255, 255, 255), (0, 0, 0)))
    )
    colours = file_colours([black_and_white, white_and_black])
    pictures = [Picture(bytes([200, 201]), 2, 1)]
    assert esrgan(monkeypatch, Model(), pictures, colours) == [bytes([200, 200, 201, 201]) * 2]


def test_the_program_doesnt_run_without_colours(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shadows and empty frames need no model."""
    model = Model()
    assert esrgan(monkeypatch, model, [Picture(b"", 0, 0), Picture(b"\x01\x00", 2, 1)]) == [
        b"",
        b"\x01\x01\x00\x00" * 2,
    ]
    assert model.runs == []
