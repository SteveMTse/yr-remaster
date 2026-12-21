"""Makes the game's sprites and terrain templates larger, in the palette and the file formats that they
have.

The engine's own loaders read an enlarged file. Each frame of it lies where the classic one does, only
that much farther from everything, and its tiles meet as the classic ones do. See docs/design/hd-art.md
("The pipeline")."""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterator, Sequence
from dataclasses import dataclass, replace

from layers import bleed, nearest_opaque, scale_nearest
from pixel_scale import scale_indices
from shp_ts import ShpFrame, drawn_from
from tmp_ts import Spans, TmpTemplate, TmpTile, diamond_spans


@dataclass(frozen=True)
class Picture:
    """A frame's palette entries, `width * height`, row by row from the top."""

    entries: bytes
    width: int
    height: int


_DRAWN = bytes(1) + b"\1" * 255

# Makes each picture so many times as large each way: the entries of the larger ones, in the same order.
Upscaler = Callable[[Sequence[Picture], int], list[bytes]]


def enlarge_sprite(
    frames: Sequence[ShpFrame],
    scale: int,
    upscale: Upscaler,
    *,
    hard_edges: bool = False,
    shadow: Collection[int] = (),
) -> list[ShpFrame]:
    """The sprite at `scale` times its size. With `hard_edges` it keeps its outline, pixel for pixel, as a
    wall or a bridge must, which joins its neighbours edge to edge. `shadow` has the entries that are
    drawn as shadow."""
    rims = [_Rim.of(f) for f in frames]
    pictures = [rim.put_on(f) for rim, f in zip(rims, frames, strict=True)]
    if hard_edges:
        pictures = [replace(p, entries=bleed(p.entries, p.width, p.height)) for p in pictures]
    upscaled = upscale(pictures, scale)
    enlarged = [rim.taken_off(e, f, scale) for rim, e, f in zip(rims, upscaled, frames, strict=True)]
    if hard_edges:
        outlines = [scale_nearest(f.pixels, f.width, f.height, 1, scale) for f in frames]
        enlarged = [_cut(entries, outline) for entries, outline in zip(enlarged, outlines, strict=True)]
    for drawn, cast in _shadowed(frames, shadow):
        pair = [(frames[i], enlarged[i]) for i in (drawn, cast)]
        enlarged[drawn], enlarged[cast] = _joined(pair, scale)
    return [_enlarged_frame(f, scale, entries) for f, entries in zip(frames, enlarged, strict=True)]


def _shadowed(frames: Sequence[ShpFrame], shadow: Collection[int]) -> list[tuple[int, int]]:
    """Each frame that something is drawn in and the one with its shadow: a sprite that has shadows has them
    in its second half, in the order of the first."""
    half = len(frames) // 2
    of_shadow = {0, *shadow}
    if len(frames) % 2 or not all(of_shadow.issuperset(f.pixels) for f in frames[half:]):
        return []
    return [(i, half + i) for i in range(half) if frames[i].pixels and frames[half + i].pixels]


def _joined(pair: Sequence[tuple[ShpFrame, bytes]], scale: int) -> list[bytes]:
    """A frame's and its shadow's upscaled entries, without the holes between the two.

    The classic shadow ends where the drawing starts. The corners of both are rounded, each without the
    other, and the ground would show through where they meet. So where neither has a pixel, but the outline
    of the two together has, the one whose classic pixel lies there keeps it."""
    left = min(f.x for f, _ in pair) - 1
    top = min(f.y for f, _ in pair) - 1
    width = max(f.x + f.width for f, _ in pair) + 1 - left
    height = max(f.y + f.height for f, _ in pair) + 1 - top

    def mask(frame: ShpFrame, entries: bytes, by: int) -> int:
        """Where `entries`, the frame's at `by` times its size, draw something on the canvas of the two."""
        drawn = entries.translate(_DRAWN)
        across = frame.width * by
        before = bytes((frame.x - left) * by)
        after = bytes((left + width - frame.x - frame.width) * by)
        rows = b"".join(before + drawn[i : i + across] + after for i in range(0, len(drawn), across))
        above = bytes((frame.y - top) * by * width * by)
        return int.from_bytes((above + rows).ljust(width * height * by * by, b"\0"), "big")

    classic = [mask(f, f.pixels, 1) for f, _ in pair]
    together = (classic[0] | classic[1]).to_bytes(width * height, "big")
    outline = int.from_bytes(scale_indices(together, width, height, scale), "big")
    holes = outline & ~(mask(*pair[0], scale) | mask(*pair[1], scale))

    kept = []
    for frame, entries in pair:
        its = holes & mask(frame, scale_nearest(frame.pixels, frame.width, frame.height, 1, scale), scale)
        filled = bytearray(entries)
        for hole in _positions(its.to_bytes(width * height * scale**2, "big")):
            y, x = divmod(hole, width * scale)
            x -= (frame.x - left) * scale
            y -= (frame.y - top) * scale
            filled[y * frame.width * scale + x] = _beside(entries, frame, x, y, scale)
        kept.append(bytes(filled))
    return kept


def _positions(mask: bytes) -> Iterator[int]:
    """Where a mask has a 1."""
    position = mask.find(1)
    while position >= 0:
        yield position
        position = mask.find(1, position + 1)


def _beside(entries: bytes, frame: ShpFrame, x: int, y: int, scale: int) -> int:
    """The entry of the nearest upscaled pixel towards the middle of the classic one that `x` and `y` lie in,
    or that one's own where there is none."""
    inwards_x = x + (1 if x % scale < scale // 2 else -1)
    inwards_y = y + (1 if y % scale < scale // 2 else -1)
    across = frame.width * scale
    for near in (y * across + inwards_x, inwards_y * across + x, inwards_y * across + inwards_x):
        if entries[near]:
            return entries[near]
    return frame.pixels[y // scale * frame.width + x // scale]


@dataclass(frozen=True)
class _Rim:
    """How many empty pixels an upscaler sees on each side of a frame's data: one where the canvas goes on
    there, and none where it ends. An upscaler can only guess what lies past the edge of a picture, so
    without them the same drawing would get another outline each time that it is cropped in another way."""

    left: int
    top: int
    right: int
    bottom: int

    @classmethod
    def of(cls, frame: ShpFrame) -> _Rim:
        if not frame.pixels:
            return cls(0, 0, 0, 0)
        return cls(
            int(frame.x > 0),
            int(frame.y > 0),
            int(frame.x + frame.width < frame.canvas_width),
            int(frame.y + frame.height < frame.canvas_height),
        )

    def put_on(self, frame: ShpFrame) -> Picture:
        """The frame's data with the rim around it."""
        width = self.left + frame.width + self.right
        rows = [frame.pixels[y * frame.width : (y + 1) * frame.width] for y in range(frame.height)]
        around = b"".join(bytes(self.left) + row + bytes(self.right) for row in rows)
        entries = bytes(width * self.top) + around + bytes(width * self.bottom)
        return Picture(entries, width, self.top + frame.height + self.bottom)

    def taken_off(self, entries: bytes, frame: ShpFrame, scale: int) -> bytes:
        """What an upscaler made of the frame's data, out of what it made of them with the rim."""
        width = (self.left + frame.width + self.right) * scale
        rows = range(self.top * scale, (self.top + frame.height) * scale)
        starts = [y * width + self.left * scale for y in rows]
        return b"".join(entries[start : start + frame.width * scale] for start in starts)


def _enlarged_frame(frame: ShpFrame, scale: int, entries: bytes) -> ShpFrame:
    """The frame with its upscaled `entries`. An odd width or height first grows by an empty classic pixel,
    as the engine's loader lets it: the engine draws a frame from half its size away, in whole pixels."""
    canvas_width, x = _enlarged_axis(frame.canvas_width, frame.x, frame.width, scale)
    canvas_height, y = _enlarged_axis(frame.canvas_height, frame.y, frame.height, scale)
    width = (frame.width + frame.width % 2) * scale
    height = (frame.height + frame.height % 2) * scale
    drawn = frame.width * scale
    rows = b"".join(entries[i : i + drawn].ljust(width, b"\0") for i in range(0, len(entries), drawn or 1))
    return ShpFrame(canvas_width, canvas_height, x, y, width, height, rows.ljust(width * height, b"\0"))


def _enlarged_axis(canvas: int, start: int, size: int, scale: int) -> tuple[int, int]:
    """The enlarged canvas along one axis, and where the enlarged data starts on it, so that the engine
    places the data `scale` times as far from the middle as the classic one's. The canvas first grows by a
    pixel at both ends, for the padding of a frame at its edge, and an odd one by one more, since the
    engine has no halves of pixels."""
    middle = (canvas + canvas % 2) // 2 + 1
    return 2 * middle * scale, (middle + drawn_from(canvas, start, size)) * scale


def enlarge_template(template: TmpTemplate, scale: int, upscale: Upscaler) -> TmpTemplate:
    """The template at `scale` times its size, with the depths that the classic one has."""
    tiles = [cell for cell in template.cells if cell is not None]
    enlarged = upscale([Picture(bleed(t.pixels, t.width, t.height), t.width, t.height) for t in tiles], scale)
    tile_size = (template.tile_width, template.tile_height)
    larger = iter([_enlarged_tile(t, tile_size, scale, e) for t, e in zip(tiles, enlarged, strict=True)])
    return TmpTemplate(
        template.columns,
        template.rows,
        template.tile_width * scale,
        template.tile_height * scale,
        tuple(None if cell is None else next(larger) for cell in template.cells),
    )


def _enlarged_tile(tile: TmpTile, tile_size: tuple[int, int], scale: int, entries: bytes) -> TmpTile:
    """The tile with `entries`, upscaled from its bled picture, cut to its outline.

    The steps of a larger diamond's edge are as fine as the classic one's, not `scale` times as coarse, so
    its edge runs inside the classic pixels there. Inside it, a pixel past the classic edge goes on with
    what its nearest one of the classic diamond has, hole or not. Outside it lies the extra image, with
    the ground's own pixels that it stands on, so that the two stay joined: elsewhere the neighbour's own
    diamond fills the step. A slope's raised edges run along the diamonds of raised tiles, and there it
    fills the steps as a flat tile would."""
    width, height = tile.width, tile.height
    bounds = (tile.left, tile.top, width, height)
    diamond = _filled(bytes(width * height), b"\x01" * (width * height), diamond_spans(tile_size, bounds))
    nearest = nearest_opaque(diamond, width, height)
    extra = bytes(bool(entry and not within) for entry, within in zip(tile.pixels, diamond, strict=True))

    inside = bytes(bool(entry or tile.pixels[near]) for entry, near in zip(tile.pixels, nearest, strict=True))
    outside = bytes(
        bool(entry and (extra[p] or _is_beside(extra, p, width))) for p, entry in enumerate(tile.pixels)
    )
    depth_inside = bytes(
        tile.depth[p if entry else near]
        for p, (entry, near) in enumerate(zip(tile.pixels, nearest, strict=True))
    )
    spans = diamond_spans(
        (tile_size[0] * scale, tile_size[1] * scale),
        (tile.left * scale, tile.top * scale, width * scale, height * scale),
    )

    def enlarged(around: bytes, within: bytes) -> bytes:
        larger = scale_nearest(around, width, height, 1, scale)
        return _filled(larger, scale_nearest(within, width, height, 1, scale), spans)

    outline = bytearray(enlarged(outside, inside))
    depth = bytearray(enlarged(_cut(tile.depth, outside), depth_inside))
    if tile.ramp_type:
        for p, above in _steps_below(tile, tile_size[1], scale):
            if not outline[p]:
                outline[p] = 1
                depth[p] = tile.depth[above]
    return replace(
        tile,
        left=tile.left * scale,
        top=tile.top * scale,
        width=width * scale,
        height=height * scale,
        pixels=_cut(entries, bytes(outline)),
        depth=bytes(depth),
    )


def _steps_below(tile: TmpTile, tile_height: int, scale: int) -> Iterator[tuple[int, int]]:
    """The pixels that a slope has to draw below its classic ones, each with the classic pixel above it:
    wherever it ends at the lower edge of a raised tile's diamond, the steps that the larger diamond there
    adds. The tile below leaves them out."""
    width = tile.width
    for p in range(width, len(tile.pixels)):
        above = p - width
        if tile.pixels[p] or not tile.pixels[above]:
            continue
        x, y = tile.left + p % width, tile.top + p // width
        diamond = _raised_diamond_at(x, y - 1, tile_height)
        if _raised_diamond_at(x, y, tile_height) == diamond:
            continue
        for j in range(scale):
            for i in range(scale):
                if _raised_diamond_at(x * scale + i, y * scale + j, tile_height * scale) == diamond:
                    yield (p // width * scale + j) * width * scale + p % width * scale + i, above


def _raised_diamond_at(x: int, y: int, tile_height: int) -> tuple[int, int]:
    """Which diamond the pixel lies in, of those of the tiles a step higher than the slope, which is half a
    diamond."""
    down = 2 * y + 2
    return (x + down) // (2 * tile_height), (x - down) // (2 * tile_height)


def _is_beside(mask: bytes, p: int, width: int) -> bool:
    """Whether the pixel left of pixel `p`, right of it, above or below it is set in `mask`."""
    x = p % width
    return bool(
        (x > 0 and mask[p - 1])
        or (x + 1 < width and mask[p + 1])
        or (p >= width and mask[p - width])
        or (p + width < len(mask) and mask[p + width])
    )


def _filled(plane: bytes, other: bytes, spans: Spans) -> bytes:
    """`plane` with what `other` has in the spans."""
    out = bytearray(plane)
    for start, length in spans:
        out[start : start + length] = other[start : start + length]
    return bytes(out)


def _cut(plane: bytes, outline: bytes) -> bytes:
    """`plane` with 0 wherever `outline` has it."""
    return bytes(value if inside else 0 for value, inside in zip(plane, outline, strict=True))
