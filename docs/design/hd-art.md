# Design: HD art (M6)

## Purpose

Optional HD versions of the game's palette-indexed 2D art (infantry, buildings, terrain,
overlays, animations), made on this Mac from Wenbo's own files and kept only in the content
folder, with a setting that switches between classic and HD art. Voxels (vehicles, most
aircraft) are drawn in 3D by the engine and take no part: rendering settings are their only
lever. PLAN.md's M6 section is the brief; `classic-art-formats.md` specifies the formats the
decoders read.

The art style is Wenbo's call (CLAUDE.md §2). So M6 runs in two halves with a stop between:

1. **The prototype:** one infantry type, one building and one terrain tile set through every
   candidate upscaler, plus MetalFX spatial upscaling of the classic frame at run time, on one
   comparison sheet. Wenbo picks.
2. **The batch and the run time,** for the pick: every sequence, the HD toggle, player colour
   and shadows in HD, edges without halos, texture memory at ×2 and ×4.

## What the engine already offers (release-20250330)

Studied before designing, as PLAN.md asks:

- **RGBA sprites from PNG sheets.** `PngSheetLoader` reads an RGBA PNG whose `tEXt` chunks
  `Frame[i]` give each frame's region and offset (`x,y,w,h;ox,oy`). Loaders are picked by the
  file's content, not its name, so an HD sheet can stand under the classic file's name. The
  engine premultiplies alpha as it copies a frame into its sheet (`Util.FastCopyIntoSprite`).
- **A sequence's `Scale`.** `DefaultSpriteSequence` multiplies a sprite's size by it (and
  `Sprite` its bounds), so a ×2 sprite drawn at `Scale: 0.5` covers the classic sprite's
  footprint.
- **Player colour on RGBA art: `PlayerColorShift`.** The combined shader shifts the hue,
  saturation and value of every RGBA pixel whose hue lies in `[MinHue, MaxHue]` towards the
  player's colour (`ColorShift` in `combined.frag`, and in our Metal shader). Paletted art
  uses `PlayerColorPalette`'s remap indices instead (16 to 31 in `mods/ra2/rules/palettes.yaml`);
  RGBA art has no indices, so its player colour must sit in a hue band no other pixel uses.

What it lacks, and M6 must add:

- **The world is drawn into a framebuffer of one texel per world pixel** (`Renderer.BeginWorld`:
  the viewport is in world pixels, then `BeginUI` scales the buffer to the window with the
  pixel-art filter). A ×2 sprite drawn at `Scale: 0.5` into that buffer is downsampled to the
  classic resolution before it reaches the screen: without a change there is no HD at all.
  The engine already has the opposite, `WorldDownscaleFactor`, for zooming out.
- **Terrain tiles have no scale.** `TerrainRenderer` builds `DefaultTileCache` directly and
  draws every tile at scale 1.
- **No hook for an upscaler** where the world buffer is drawn to the screen, which is where
  MetalFX would run.

## The pipeline (`tools/art/`)

Every output goes to `generated/hd/` (git-ignored) and, after the batch, the content folder.

1. **Extract** the named files from the MIX archives with `extract_game_files.py` (the engine
   utility, as M2's importers do).
2. **Decode** (`palette.py`, `shp_ts.py`, `tmp_ts.py`): indices, frame rectangles, tiles.
3. **Split into layers** (`layers.py`): for each frame, an RGBA colour layer (index 0 and the
   shadow index transparent), a remap mask (indices in `RemapIndex`) and a shadow mask
   (`ShadowIndex`), all at ×1. The colour layer's transparent pixels take the colour of their
   nearest opaque pixel ("bleed"), so an upscaler never blends an edge with black: this is
   what keeps halos out, together with step 5.
4. **Upscale** (`upscale.py`): the colour layer through the chosen upscaler, ×2 or ×4 (a
   setting; iOS will want ×2). The masks are scaled nearest-neighbour, so remap and shadow
   stay crisp and exact.
5. **Recombine** (`recombine.py`): alpha from the nearest-scaled opacity, its edge softened
   by at most one HD texel (never wider than a classic pixel's share, so tiles still
   tessellate); remap pixels recoloured into the reference hue band (below); every other
   pixel whose hue falls in the band nudged just out of it; shadows as black at the shadow
   index's alpha. Then the frames are packed into one PNG sheet per file, with the engine's
   frame offsets (`classic-art-formats.md`, "What the decoder returns") multiplied by the
   scale, and a `Scale` key.
6. **Batch** (`batch.py`): every sequence of the mod's sequence files, resumable, with a
   progress log and an error report per file; run under the lock in short chunks, because
   the upscaler loads the GPU that builds, games and the local model share.

### Player colour in HD

A remap pixel of the HD sheet is stored as HSV `(H_ref, S_ref, V)`, where `V` is its
upscaled brightness; `PlayerColorShift` with `ReferenceHue: H_ref`, `ReferenceSaturation:
S_ref` and the band `[H_ref - δ, H_ref + δ]` then gives it the player's hue and saturation
and scales its brightness, as the classic ramp does. Which `H_ref`: the hue the unit and
building art uses least, found by a histogram over the batch's colour layers (the prototype
measures it on its three subjects). Mixed pixels at a remap edge count as remap where the
nearest-scaled mask says so; the upscaler's colour inside them is replaced, so no off-hue
fringe is left.

### Shadows

RA2's shadow frames are the second half of a sprite's frames, drawn with the shadow index.
Their HD frames are the nearest-scaled shadow mask, softened like alpha, as black at the
shadow index's alpha (140 of 255, `ImmutablePalette`). Nothing is upscaled by a network:
a shadow has no detail to gain.

## The run time

- **World render scale** (engine patch 0060): `Renderer` gains a world render scale `S`
  (1, 2 or 4); the world buffer is `S` times larger and `SpriteRenderer.SetViewportParams`
  takes a fractional downscale `1 / S`. With classic art `S` stays 1 and nothing changes.
  Upstream-able: it is the mirror of `WorldDownscaleFactor`, and any mod with art above the
  classic resolution needs it.
- **Sequences:** an HD-aware sequence type in `OpenRA.Mods.YR` (a subclass of the mod's
  `TilesetSpecificSpriteSequence`) takes `Scale` from the HD sheet's metadata, so the YAML
  doesn't change between classic and HD.
- **Terrain:** the tile cache gets the same scale from the sheet's metadata; whether that is
  a mod-side terrain renderer or a small engine patch is settled after the pick (its own
  DECISIONS entry).
- **The toggle:** HD sheets live in `Content/yr/hd/x<S>/`, mounted before the classic
  archives when HD is on, so the same file names resolve to the HD sheets. Where the setting
  lives, and whether it applies at once or at the next map, is settled after the pick.
- **MetalFX** (if picked, or as the fallback for art without HD sheets): engine patch 0061
  gives `IGraphicsContext` an optional upscaler that `Renderer.BeginUI` uses to draw the
  world buffer to the screen; `OpenRA.Platforms.Metal` implements it with
  `MTLFXSpatialScaler` in `libyrmetal` (Swift, D-014). No files on disk.
- **Texture memory** is measured through the Metal device's `currentAllocatedSize`, at ×1,
  ×2 and ×4, on the same map.

## The prototype and its comparison sheet

- **Subjects:** the GI (`gi.shp`), the Allied power plant (`gapowr` and its animations), and
  the temperate clear tiles (`clear01*.tem`) with a cliff template, so the sheet shows an
  infantry type, a building with remap, and terrain whose tiles must tessellate. All three
  are named in upstream's sequences and tilesets.
- **Columns:** classic (nearest, the reference); an in-house pixel-art scaler (deterministic,
  no model); Real-ESRGAN through `realesrgan-ncnn-vulkan` with two of its bundled models
  (`realesrgan-x4plus-anime` and `realesr-animevideov3`); and MetalFX spatial upscaling of the
  composed classic frame, as the run time would do it.
- **Rows:** each subject composed on its terrain at ×2 and at ×4, at 100 % (one screen pixel
  per HD texel) and magnified, in two player colours through the same hue shift the shader
  applies, so the sheet shows what the game would.
- **MetalFX's column** comes from a small Swift tool on the same `libyrmetal` code the run
  time would use (`yr-metalfx-upscale`, under `platform/apple/metal`), fed the composed
  classic scene; it writes nothing but the sheet's images.
- **The sheet** is one HTML file with the images inlined, in `generated/hd/prototype/`, sent to
  Wenbo with `SendUserFile` and never committed.

## Alternatives rejected

- **A separate player-colour mask texture and a shader of our own:** exact, but it needs a
  second texture per sprite and changes to the engine's sprite batching and both shaders; the
  hue band does the job with the engine's own mechanism.
- **Upscaling the indexed image and re-quantising to the palette:** it keeps paletted
  rendering, but quantising to 256 colours throws away what the upscaler added.
- **PyTorch on MPS for the ESRGAN models:** the same networks as the ncnn build, for a far
  larger install (PyTorch and its dependencies) and no gain in quality; `realesrgan-ncnn-vulkan`
  runs them on the GPU through MoltenVK in one self-contained binary.
- **Upscaling whole screenshots offline:** it can't follow animation, player colour or the
  camera; only the run-time MetalFX path works on the composed frame.

## Edge cases

| Case | Handling | Test |
|---|---|---|
| Empty frame (offset 0 or zero size) | stays empty in HD, keeps its index | decoder and recombine unit tests |
| Odd frame size | the engine's centring rule applied at ×1, then scaled | recombine unit test |
| Remap pixel at a transparent edge | alpha from the nearest mask; colour from the band | recombine unit test |
| Non-remap pixel whose hue is in the band | nudged out of it | recombine unit test |
| Terrain tile corners | alpha exactly the scaled diamond: tiles tessellate | recombine unit test, screenshot |
| Tile with an extra image (cliffs) | bounds as the decoder gives them | decoder test, screenshot |
| Upscaler failure on one file | that file stays classic, the error report names it, the batch goes on | batch unit test |
| A cut mid-batch | resume skips files whose sheet exists and whose source hash matches | batch unit test |
| Zoomed out below 1 | the world render scale falls to 1 before `WorldDownscaleFactor` grows | engine patch test |

## Interfaces (Python)

```text
palette.read_palette(data) -> Palette
shp_ts.read_shp(data) -> list[ShpFrame]
tmp_ts.read_tmp(data) -> TmpTemplate
layers.split_layers(indices, width, height, palette, remap, shadow) -> Layers
upscale.Upscaler.upscale(images, scale, workdir) -> list[Image]
recombine.hd_frame(layers, upscaled, scale, band) -> Image
recombine.write_sheet(frames, offsets, scale) -> bytes
sheet.render_sheet(columns, rows) -> str
batch.run(plan, upscaler, scale, state_dir) -> BatchReport
```

`Image` is `ui_art.Image` (8-bit RGBA, rows from the top), shared with the UI art importer.

## Delegation

The local models draft the decoders (from `classic-art-formats.md`), `layers.py`, the in-house
scaler, the upscaler adapters, recombination, the sheet generator, the batch and the tests
with synthetic sprites (`tests/tools/art_builders.py`). Claude writes this note, the stubs,
the builders, the engine patches, the Swift MetalFX code and the reviews.
