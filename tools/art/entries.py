"""What each entry of a palette stands for, and the entry that comes nearest to an upscaled pixel.

HD art keeps the game's palettes (docs/design/hd-art.md, "Why HD art stays in the palette"). An upscaler
works in full colour, so each of its pixels has to find an entry again, among those that stand for the
same as the classic pixel's: the engine draws some entries as nothing, as shadow or in the colour of the
owner, and some have another colour in another theatre, where their nearest entry may be another one."""

from __future__ import annotations

from array import array
from collections.abc import Sequence, Set
from dataclasses import dataclass
from enum import IntEnum
from functools import cached_property, lru_cache

from colour import RGB, OkLab, oklab
from palette import ENTRIES, Palette, widened


class Kind(IntEnum):
    """What a palette entry stands for in a file: NOTHING and SHADOW have no colour of their own, and the
    engine gives PLAYER the colour of the sprite's owner. A THEATRE entry has another colour in another
    theatre's palette, a PLAIN one has the same in all."""

    NOTHING = 0
    SHADOW = 1
    PLAYER = 2
    THEATRE = 3
    PLAIN = 4


# The kinds that have a colour of their own to upscale.
BODY = frozenset({Kind.PLAYER, Kind.THEATRE, Kind.PLAIN})


@dataclass(frozen=True)
class Colours:
    """What a file's entries look like: each palette that the game draws it in, and each entry's kind, a
    byte an entry."""

    palettes: tuple[Palette, ...]
    kinds: bytes

    def shown(self, entry: int, palette: Palette) -> RGB:
        """The colour that the upscaler sees the entry in, in one of the palettes. One that takes the
        player's colour is grey, as the engine reads only its largest channel: the palette's own ramp would
        run into the pixels beside it."""
        colour = palette.colours[entry]
        return _grey(colour) if self.kinds[entry] == Kind.PLAYER else colour

    def views(self, kinds: bytes) -> tuple[Palette, ...]:
        """The palettes that an upscaler has to see a frame in whose pixels are of these `kinds`: all of them
        if an entry that it may come out with looks different in one, the first alone if none does, and none
        if the frame has no colour of its own."""
        body = BODY.intersection(kinds)
        if body & self._changing:
            return self.palettes
        return self.palettes[:1] if body else ()

    @cached_property
    def _changing(self) -> frozenset[int]:
        """The kinds of which an entry looks different in another palette."""
        return frozenset(
            kind
            for entry, kind in enumerate(self.kinds)
            if len({self.shown(entry, palette) for palette in self.palettes}) > 1
        )


def file_colours(
    palettes: Sequence[Palette], *, remap: Set[int] = frozenset(), shadow: Set[int] = frozenset()
) -> Colours:
    """The colours of a file that each theatre draws with its own of `palettes`, or every one with the
    same. The entries in `remap` take the player's colour, and those in `shadow` are shadow."""
    kinds = bytearray()
    for entry in range(ENTRIES):
        if entry == 0:
            kind = Kind.NOTHING
        elif entry in shadow:
            kind = Kind.SHADOW
        elif entry in remap:
            kind = Kind.PLAYER
        elif len({palette.colours[entry] for palette in palettes}) > 1:
            kind = Kind.THEATRE
        else:
            kind = Kind.PLAIN
        kinds.append(kind)
    return Colours(tuple(palettes), bytes(kinds))


class EntryFinder:
    """Finds the entries of a file that come nearest to the colours of its upscaled frames.

    It remembers what it found for the latest pixels, as a frame in one view repeats its colours. In several
    views hardly a pixel has the same colours as another in all of them, but each view still repeats its own:
    so it remembers the distances of those as well."""

    # Brings a channel to a level that palettes have, which spares searches for the colours in between.
    _LEVELS = bytes(widened(value >> 2) for value in range(256))
    # How many pixels and how many colours it remembers: each takes a few tens of megabytes at most.
    _PIXELS = 1 << 16
    _COLOURS = 1 << 14

    def __init__(self, colours: Colours) -> None:
        self._colours = colours
        self._entries: dict[int, list[int]] = {
            kind: [entry for entry, its in enumerate(colours.kinds) if its == kind] for kind in Kind
        }
        # What each kind's entries look like, in each palette.
        self._looks: list[dict[int, list[OkLab]]] = [
            {kind: [oklab(colours.shown(e, palette)) for e in self._entries[kind]] for kind in Kind}
            for palette in colours.palettes
        ]
        self._nearest = lru_cache(self._PIXELS)(self._search)
        self._distances = lru_cache(self._COLOURS)(self._measure)

    def find(self, pictures: Sequence[bytes], kinds: bytes) -> bytes:
        """The entry of each pixel of a frame, among those of the kind that `kinds` gives the pixel.
        `pictures` are the frame's upscaled RGBA pictures, one for each of its `views` in their order."""
        views = len(self._colours.views(kinds))
        if len(pictures) != views:
            raise ValueError(f"{len(pictures)} pictures of a frame that has {views} views")
        colours = []
        for picture in pictures:
            if len(picture) != len(kinds) * 4:
                raise ValueError(f"{len(picture)} bytes of picture for {len(kinds)} pixels")
            levels = picture.translate(self._LEVELS)
            colours.append(zip(levels[0::4], levels[1::4], levels[2::4], strict=True))
        return bytes(map(self._nearest, kinds, *colours))

    def _search(self, kind: int, *views: RGB) -> int:
        """The entry of a kind that comes nearest to a pixel with these colours in the frame's views."""
        entries = self._entries[kind]
        if kind not in BODY:  # It has no colour to compare, so the first entry of the kind does for all.
            return entries[0]
        distances = [self._distances(view, kind, colour) for view, colour in enumerate(views)]
        sums = [sum(each) for each in zip(*distances, strict=True)]
        # index() finds the first of two that are as near, so the lowest entry wins.
        return entries[sums.index(min(sums))]

    def _measure(self, view: int, kind: int, colour: RGB) -> array[float]:
        """The squares of how far a colour, as a view shows it, looks from each entry of a kind."""
        seen = oklab(_grey(colour) if kind == Kind.PLAYER else colour)
        return array("d", [_distance(seen, look) for look in self._looks[view][kind]])


def _distance(one: OkLab, other: OkLab) -> float:
    """The square of how far apart two colours look."""
    return (one[0] - other[0]) ** 2 + (one[1] - other[1]) ** 2 + (one[2] - other[2]) ** 2


def _grey(colour: RGB) -> RGB:
    """The grey of the colour's largest channel, which is the brightness that the engine gives to a
    player's colour."""
    level = max(colour)
    return (level, level, level)
