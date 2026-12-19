"""The prototype's ways to make a picture larger: Scale2x on its palette entries, and Real-ESRGAN on its
colours.

See docs/design/hd-art.md ("The pipeline" and "The prototype and its comparison sheet").
"""

from __future__ import annotations

import pathlib
from collections.abc import Sequence

from enlarge import Picture
from entries import Colours, EntryFinder
from layers import colour_layer
from pixel_scale import scale_indices
from ui_art import Image
from upscale import realesrgan


def scale2x(pictures: Sequence[Picture], scale: int) -> list[bytes]:
    """The pictures made larger by Scale2x, which only repeats the entries that it finds."""
    return [scale_indices(p.entries, p.width, p.height, scale) for p in pictures]


class RealEsrgan:
    """Makes pictures of one file's colours larger with a Real-ESRGAN model, all in one run of its
    program.

    The model sees their colours alone, so each pixel of what it gives finds its entry again among those
    of the kind that Scale2x gives the pixel: nothing, shadow and the player's colour keep to their own
    places. A picture that looks different in another theatre goes through the model in each theatre's
    colours, and its entries suit them all. What looks the same goes through it once."""

    def __init__(self, model: str, colours: Colours, binary: pathlib.Path, workdir: pathlib.Path) -> None:
        self._model = model
        self._colours = colours
        self._finder = EntryFinder(colours)
        self._binary = binary
        self._workdir = workdir

    def __call__(self, pictures: Sequence[Picture], scale: int) -> list[bytes]:
        kinds = [p.entries.translate(self._colours.kinds) for p in pictures]
        shown = [
            [
                Image(p.width, p.height, colour_layer(p.entries, (p.width, p.height), self._colours, palette))
                for palette in self._colours.views(k)
            ]
            for p, k in zip(pictures, kinds, strict=True)
        ]
        images = list(dict.fromkeys(image for views in shown for image in views))
        upscaled = (
            realesrgan(images, model=self._model, scale=scale, binary=self._binary, workdir=self._workdir)
            if images
            else []
        )
        larger = dict(zip(images, upscaled, strict=True))
        return [
            self._finder.find(
                [larger[image].pixels for image in views], scale_indices(k, p.width, p.height, scale)
            )
            for p, k, views in zip(pictures, kinds, shown, strict=True)
        ]
