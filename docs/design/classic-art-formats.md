# The classic art formats: SHP (TS), TMP (TS) and PAL

M6's tools (`tools/art/`) read the game's 2D art from these three formats and write HD art in
two of them, SHP and TMP. This note is their specification. It follows the engine's own loaders
(`ShpTSLoader`, `TmpTSLoader`, `ImmutablePalette` in `release-20250330`), because what the
engine draws is what the HD art must match pixel for pixel at ×1. Where the engine and older
format notes disagree, the engine wins, and the difference is named.

Every number is little-endian. `u8`, `u16`, `u32` are unsigned; `i32` is signed.

## PAL: a palette

- Exactly 768 bytes: 256 entries of three bytes, red, green, blue, in index order.
- Each byte is a 6-bit VGA level (0 to 63). The engine shifts it left by two, keeping only
  the low 8 bits, and fills the two bits that this leaves empty with the highest two: 63
  becomes 255, 32 becomes 130 and 0 stays 0. The decoder does the same.
- A file of any other length is an error.
- The palette has no transparency of its own. The mod's palette definitions say which
  indices mean what:
  - index 0 is transparent in every palette;
  - `ShadowIndex` (index 1 in the unit, building and terrain palettes) is a shadow: black
    at alpha 140 of 255;
  - `RemapIndex` (16 to 31, in `PlayerColorPalette`) are the player-colour ramp: those
    pixels take the player's colour.
  The decoder knows none of this: `read_palette` gives the 256 colours alone, and
  `entries.file_colours` is told which entries of a file mean what.

## SHP (TS): a sprite of many frames

The format RA2 uses for infantry, buildings, animations, overlays and cameos.

### File header, 8 bytes at offset 0

| Offset | Type | Field |
|---|---|---|
| 0 | u16 | zero: always 0; anything else is not this format |
| 2 | u16 | `width`: the canvas width every frame shares |
| 4 | u16 | `height`: the canvas height |
| 6 | u16 | `count`: the number of frames; at least 1 |

### Frame headers, 24 bytes each, starting at offset 8, `count` of them

| Offset | Type | Field |
|---|---|---|
| 0 | u16 | `x`: left edge of the frame's data on the canvas |
| 2 | u16 | `y`: top edge |
| 4 | u16 | `w`: width of the frame's data |
| 6 | u16 | `h`: height of the frame's data |
| 8 | u8 | `format`: how the data is stored (below) |
| 9 | 11 bytes | ignored (padding, a radar colour, a reserved word) |
| 20 | u32 | `offset`: where the frame's data starts, from the start of the file |

A frame whose `offset` is 0 has no data: it is empty, fully transparent, whatever its `w` and
`h` say. A frame with `w` or `h` of 0 is also empty.

### Frame data

- `format` 0 or 1: `h` rows of exactly `w` bytes each, back to back.
- `format` 2: `h` rows, each a `u16` length that counts itself, then `length - 2` bytes of
  pixels. The engine reads this differently: one length, then every row of that many bytes,
  back to back. The decoder reads the format as it was meant, and a row whose length differs
  from `w + 2` is an error.
- `format` 3: `h` rows, each a `u16` length that counts itself, then `length - 2` bytes of
  RLE-zero data, decoded left to right:
  - a byte `0` is followed by a count byte `n`: `n` transparent pixels (index 0);
  - any other byte is one pixel of that index.
  A row that decodes to fewer than `w` pixels leaves the rest of the row transparent. A zero
  run may reach past the row's end, even past the padded width (the game's own files do
  this): the engine clears those bytes in a buffer that is still all zeros, so the decoder
  clips the run. Only a run past the end of the whole frame's buffer stops the engine; the
  decoder clips that too. A pixel past the row's end is an error.
- Any other `format` is an error, where the engine takes the data for `format` 0's.
- Reading past the end of the file is an error, whatever the format.

### What the decoder returns

For each frame: the canvas size (`width`, `height`), the data's rectangle (`x`, `y`, `w`,
`h`) and its `w * h` palette indices, row by row from the top. An empty frame returns
`w = h = 0` and no indices.

The engine pads odd `w` and `h` by one transparent column and row, and places the frame by
its centre (`Offset = (x + (w' - width) / 2, y + (h' - height) / 2)` with the padded `w'`,
`h'`, in integer division, which truncates towards zero). The decoder doesn't pad. The HD
pipeline does, before it writes a larger frame, and places it on its larger canvas so that the
engine's rule gives the classic size and offset, times the scale: HD and classic frames cover
the same pixels of the world (`hd-art.md`).

### What the writer writes

`write_shp` takes frames as the decoder returns them, which must share one canvas, and writes
a file that the decoder reads back as the same frames and that the engine loads:

- the file header, then one frame header for each frame, with the ignored bytes 0;
- every frame has `format` 3, an empty one too: the engine takes a frame without a size and
  with `format` 0 as the sign of another format;
- an empty frame has `w`, `h` and `offset` 0, and no data;
- the other frames' data follow the headers back to back, in the frames' order, without
  padding between them. In a row, each run of transparent pixels becomes a `0` and its
  length, a run longer than 255 several of them, and any other pixel is itself.

It refuses, with the decoder's error, an empty list of frames, a frame whose canvas isn't the
first one's, a frame whose `pixels` aren't `w * h` bytes, and a number that its field can't
hold, a row's length included.

### Shadows

A unit's or building's shadow frames are the second half of the frames: frame `i + count / 2`
is the shadow of frame `i`. Their pixels are 0 (none) or the shadow index. The format
doesn't mark them; the sequence definitions do (`ShadowStart`, or the importer's split).

## TMP (TS): a terrain template of isometric tiles

The format RA2 uses for terrain (`.tem`, `.sno`, `.urb` and the other theatre extensions).

### File header, 16 bytes at offset 0, then the tile index

| Offset | Type | Field |
|---|---|---|
| 0 | u32 | `columns`: the template's width in cells |
| 4 | u32 | `rows`: its height in cells |
| 8 | i32 | `tile_width`: a cell's width in pixels (60 in RA2) |
| 12 | i32 | `tile_height`: a cell's height in pixels (30 in RA2) |
| 16 | u32 × `columns * rows` | `offsets`: each cell's tile, row by row; 0 is an empty cell |

`tile_height` must be even and `tile_width` must be `2 * tile_height`: the diamond below
depends on both, and the engine assumes them.

### Tile header, 52 bytes at the cell's `offset`

| Offset | Type | Field |
|---|---|---|
| 0 | i32 | `x` (ignored) |
| 4 | i32 | `y` (ignored) |
| 8 | i32 | `extra_offset` (ignored: the extra data follows the depth data directly) |
| 12 | i32 | `depth_offset`: always `52 + tile_width * tile_height / 2`; the engine identifies the format by it |
| 16 | i32 | `extra_depth_offset` (ignored) |
| 20 | i32 | `extra_x`: the extra image's left edge, relative to the template's top-left |
| 24 | i32 | `extra_y`: its top edge, relative to the same point |
| 28 | i32 | `extra_width` |
| 32 | i32 | `extra_height` |
| 36 | u32 | `flags`: bit 0 set means the tile has an extra image |
| 40 | u8 | `height`: the cell's height level |
| 41 | u8 | `terrain_type` |
| 42 | u8 | `ramp_type` |
| 43 | 9 bytes | radar colours and padding (ignored) |

### Tile data, straight after the header

1. **The diamond**, `tile_width * tile_height / 2` bytes. Row `j` (0 to `tile_height - 1`)
   holds `width_j` pixels, centred on the tile: it starts at column
   `(tile_width - width_j) / 2`. `width_0 = 4`, and
   `width_{j+1} = width_j + 4` if `j < tile_height / 2 - 1`, else `width_j - 4`. For a
   60 × 30 tile the rows are 4, 8, …, 60 (row 14), 56 (row 15), …, 4 (row 28), 0 (row 29):
   the last row is empty, and the rows add up to `tile_width * tile_height / 2` = 900.
2. **The diamond's depth**, the same shape and size, one byte per pixel.
3. If bit 0 of `flags` is set: **the extra image**, `extra_width * extra_height` bytes, row
   by row; then **its depth**, the same size.

### Placement of the extra image

The cell at column `u`, row `v` of the template sits at
`(u - v) * tile_width / 2, (u + v) * tile_height / 2` from the template's top-left. The
extra image's rectangle relative to the cell's own top-left is
`(extra_x - (u - v) * tile_width / 2, extra_y - (u + v) * tile_height / 2, extra_width,
extra_height)`. The decoded tile's bounds are the union of the diamond's rectangle
`(0, 0, tile_width, tile_height)` and that one, so they may start at negative coordinates.

Over the diamond, an extra pixel of index 0 is transparent: it leaves the diamond's pixel.
An extra depth byte of 32 or more is ignored the same way (the engine's rule, from XCC).

### What the decoder returns

For each cell: `None` for an empty cell; otherwise the cell's bounds (left, top, width,
height, relative to the cell's top-left), the bounds' pixels and depth bytes, row by row,
0 where nothing is drawn, and `height`, `terrain_type`, `ramp_type`.

### What the writer writes

`write_tmp` takes a template as the decoder returns it, and writes a file that the decoder
reads back as the same template and that the engine loads, if it has a tile at all: the engine
knows the format by its first tile. The file holds the file header, the index, then each tile
back to back, in the index's order.

- The diamond holds the tile's pixels and depths inside its rows.
- The tile has no extra image when its bounds are `(0, 0, tile_width, tile_height)` and every
  pixel and depth outside the diamond is 0. Otherwise its extra image covers the tile's whole
  bounds: outside the diamond it holds the tile's pixels and depths, inside it pixels of 0 and
  depths of 32, which leave the diamond's own.
- In the tile's header, `x` and `y` are the cell's place in the template, `extra_offset` and
  `extra_depth_offset` say where the extra image and its depth start, counted from the header,
  or 0 without one, `extra_x` to `extra_height` are its rectangle from the template's
  top-left, or 0, `flags` is 1 with an extra image and 0 without, and the ignored bytes are 0.

It refuses, with the decoder's error, a tile size that the diamond can't have, a number of
cells that isn't `columns * rows`, and, naming the cell, bounds that don't hold the diamond's
rectangle, `pixels` or `depth` of the wrong length, and a depth of 32 or more outside the
diamond, which the format can't hold.

## Checks the decoders make

Each format's decoder raises its own error, a `ValueError` subclass that says what was wrong
and in which frame or cell, for: a short file, a bad zero word, no frames, a frame or tile
offset past the end, data that runs past the end, an unknown `format`, a row of the wrong
length, a tile size the diamond can't have (above), a `depth_offset` that isn't
`52 + tile_width * tile_height / 2`, a negative extra width or height, and a tile that its
extra image makes larger than a texture may be (16,384 pixels either way). They never print,
and never read anything but the bytes they are given.
