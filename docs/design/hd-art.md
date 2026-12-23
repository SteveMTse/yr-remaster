# Design: HD art (M6)

## Purpose

Optional HD versions of the game's palette-indexed 2D art (infantry, buildings, terrain,
overlays, animations, cameos), made on this Mac from Wenbo's own files and kept only in the
content folder, with a setting that switches between classic and HD art. PLAN.md's M6 section is
the brief; `classic-art-formats.md` specifies the files.

Two kinds of art go another way:

- **Voxels** (vehicles, most aircraft): the engine draws them in 3D. Their lever is the size at
  which it draws them ("The run time").
- **The interface** (the sidebar's and menus' frames and buttons) is full-colour PNG images, not
  sprites. All but two of them, one side's radar insignia and flag, come with upstream's mod at the
  classic size, so larger ones of those two would only stand out. It stays as it is; the cameos in
  it are sprites and are made larger. The engine takes an image of twice the size beside each
  (`Image2x` in the chrome's YAML), should upstream draw them anew.

The art style is Wenbo's call (CLAUDE.md §2), so M6 runs in two parts with a stop between:

1. **M6a, the pipeline and the pick:** one infantry type, one building and one terrain tile set
   through every candidate upscaler, plus MetalFX on the classic frame, on one comparison sheet.
   Wenbo picked two styles (D-162), between which a player chooses: the **natural** one, all of it
   by Real-ESRGAN's video model, and the **crisp** one, whose units and buildings are by its anime
   model and whose ground is the natural one's.
2. **M6b, the batch and the run time** for both styles: every file, the HD setting, screenshots,
   measured memory.

## What the engine offers (release-20250330)

- **Its loaders read the classic formats at any size.** `ShpTSLoader` and `TmpTSLoader` take a
  frame's or a tile's size from the file.
- **A sprite has a scale of its own** (`Sprite`'s constructor). Its size in the world is its
  pixels times that scale, whatever draws it.
- **Sequence classes are the mod's choice** (`SpriteSequenceFormat` in `mod.yaml`), and the
  sequences are built anew for every map.
- **Cameos are sprites too:** the sidebar draws the `icon` sequence of an image through a palette,
  at the sprite's size in the world (`ProductionPaletteWidget`), so they go the way of the others.
- **RGBA sprites from PNG sheets** (`PngSheetLoader`), with `PlayerColorShift` for the player's
  colour: the way that HD art in full colour would take.

What it lacks, and patches 0060 and 0061 add:

- **The world is drawn into a buffer of one texel per world pixel** (`Renderer.BeginWorld`), which
  `BeginUI` then stretches over the window. A larger sprite drawn at a smaller scale into that
  buffer comes out at the classic resolution: without a change there is no HD at all. The engine
  has only the opposite, `WorldDownscaleFactor`, for zooming out.
- **Three places drop a sprite's own scale** when they make one sprite from another:
  `DefaultSpriteSequence.ResolveSprites`, `SpriteWithSecondaryData` and `DefaultTileCache`.
- **A sequence's bounds count texels as pixels of the world** (`OffsetSpriteBounds` in
  `DefaultSpriteSequence`): an HD sprite's would be *S* times too wide and high. They decide where
  the mouse finds an actor that names no bounds of its own, such as a tree, a rock or a wall, and
  what is left out because it is off the screen.
- **A sheet of sprites is 2,048 texels wide and high** unless the mod says otherwise
  (`IndexedSheetSize`), and the engine doesn't check that a frame fits it.
- **Nothing can take the place of the stretching** in `BeginUI`, which is where MetalFX would run.

## Why HD art stays in the palette

An HD file keeps its classic file's format and palette, and is only larger (D-160):

- **Everything that works through palettes goes on working:** player colours, shadows, cloaks
  and the lightning storm's darkness. Full-colour art takes no part in cloaks and palette effects,
  and for the player's colour it needs a hue band that no other pixel may use.
- **One file serves every theatre.** Units, buildings and the cities' art are drawn with another
  palette in each theatre, so full colour would need a file for each.
- **It takes far less memory.** A pixel of a sprite takes one byte in the palette, as each of the
  four channels of a sheet's texels holds another sprite, and four bytes in full colour. A pixel of
  terrain has a byte of depth beside it either way, so there the palette takes about half
  ("Memory").

The price is that an upscaler's new colours have to fall back on those of the palette. Whether
that shows is for the eye, so Wenbo sees the same pictures both ways beside the sheet: a picture
in full colour has the models' own colours wherever the pipeline takes their nearest entries, and
is the same in everything else.

## The pipeline

In `tools/art/`. Every output goes to `generated/hd/` (git-ignored) and, after the batch, the
content folder.

1. **Extract** the files from the MIX archives (`extract_game_files.py`).
2. **Decode** them into palette entries (`shp_ts.py`, `tmp_ts.py`, `palette.py`).
3. **Sort the palette's entries into kinds** (`entries.py`): nothing, shadow, the player's colour,
   entries that have another colour in another theatre, and plain ones. A larger pixel may only
   become an entry of its own kind. So the player's colour and the shadow stay exactly where they
   belong, and a plain pixel never takes an entry that looks different in the snow.
4. **Upscale** (`enlarge.py`, with one of the ways in `hd_methods.py`). A file keeps only the part of
   each frame that something is drawn in, and an upscaler can only guess what lies past the edge of a
   picture. So it sees a pixel of the empty canvas on every side where the canvas goes on, which is
   taken off again: otherwise the same head would be square in one frame of an animation and round in
   the next, whose picture is cropped in another way.
   - *Scale2x* (`pixel_scale.py`) works on the entries and only repeats what it finds.
   - *Real-ESRGAN* (`upscale.py`) works on colours. It sees a frame's own colours with the holes
     filled from their nearest pixels (`layers.py`), so that no edge mixes with black, and the
     player's entries in grey, as the engine reads only their brightness. Each pixel of its picture
     then takes the nearest entry in OkLab (`colour.py`) of the kind that Scale2x gives the pixel.
     A frame with entries of a kind that changes with the theatre goes through the model in the
     palette of each theatre that draws it, once for each way that it looks. A pixel then
     takes the entry that suits all of them best: the one whose squared distances from their
     pictures add up to the least. By one picture alone, two entries that are alike there but not
     in another theatre would be mixed up.

   A high bridge's piece, which a deck repeats from cell to cell, goes through the upscaler a second
   time, among copies of itself laid as the engine lays a deck, each over those before it: at least
   two on either side, and as far out as a copy still draws on or beside it. Where it shows in that
   deck, it takes that picture's pixels, so that its edges get its neighbours' colours, not ones
   bled from its own; where a later piece draws over it, it keeps its own (D-168).
5. **Outline.** A sprite has the outline that Scale2x draws, of the entries themselves in the first
   way and of their kinds in the second, so that the two differ by a few pixels at some corners. Art
   that joins its neighbours edge to edge, such as walls and bridges, keeps its classic outline pixel
   for pixel. A classic shadow ends where the drawing that casts it starts, but the two are separate
   frames, so rounding the corners of each alone would open holes between them. Where the outline of
   both together has a pixel that neither has, the one keeps it whose classic pixel lies there. Tiles
   have rules of their own, below.
6. **Write** the classic format (`write_shp`, `write_tmp`).

### Where a larger frame lies

The engine's loader gives a frame of an odd size one more empty column or row, and takes as its
offset how far its middle lies from the middle of the canvas, cut to a whole pixel. The renderer
then goes back by half the size, cut to a whole pixel again. So the larger frame is padded in the
same way before it is enlarged, and placed on its canvas so that the loader gives it exactly the
classic size and offset, times the scale. Drawn at one part in so many, it covers the very pixels
of the world that the classic one does.

### Tiles

A diamond's edge runs in steps of two pixels across for each one down. Enlarged pixel for pixel,
those steps would become as many times as coarse. So a larger tile has the edge of a larger
diamond, in steps as fine as the classic ones, and such diamonds meet without gaps or overlaps as
the classic ones do:

- inside the larger diamond, a pixel past the classic edge goes on with what its nearest pixel of
  the classic diamond has, a hole included;
- outside it lies a tile's extra image (a cliff's face), pixel for pixel, and of the ground only
  what touches that image, so that the two stay joined. Elsewhere the neighbour's own diamond fills
  the step;
- a slope reaches out of its own diamond, and its raised edges run along the diamonds of tiles a step
  higher. Wherever it ends at the lower edge of one, it draws the steps that the larger diamond there
  adds, each with the depth of the classic pixel above it, as the tile below leaves them out.

A tile's depths are enlarged pixel for pixel and never mixed: they say how far a pixel stands out
from the ground in pixels of the world, which HD art doesn't change. A depth where nothing is drawn
outside the diamond is dropped. In an extra image the engine ignores a depth of 32 or more, so the
format can't hold one there; in a diamond it can.

So the ground's depth still steps once a row of the world, across two rows of the world buffer
(D-163), while that of a sprite that lies flat on it (`ZRamp: 1`) slopes evenly across them: on the
upper row, such a sprite lies a quarter of a pixel further back than in classic. Upstream lifts a
low bridge's pieces only half a pixel above the ground, which the ground then won on every other
row, so the mod lifts them a pixel more (D-169).

## The batch

`batch.py` runs one job for each file. It can be stopped and resumed, keeps a log, and lists every
file that failed when it was last tried. It makes a file again when its source or the recipe (the
way, the scale, the palettes) changes. A file whose art can't be made loses its old HD file, stays
classic and isn't tried again until one of those changes. What would stop every other file too, such
as a missing program, a full disk, a source that can't be read or a fault in the tools, ends the run
instead, and the next run goes on from there. So does an upscaler that fails on three files without
making one in between, in one run or over several: it is more likely broken than they are, and going
on would cost every old HD file. Those three have lost theirs, and stay classic until the failures
are forgotten (`forget_failures`), which makes the next runs try them again. The batch runs in short
chunks, because the upscaler loads the GPU that builds, games and the local models share. That is why
no run has an option to try failed files again: every chunk would try the same ones and get no
farther.

With several workers, one run makes as many files at once, each in a process of its own, while the
one that started them alone writes the files and the notes. Several runs that share the files would
each need notes of its own, and a file that moved from one to another would be made again.
However many work, only one upscaler runs at a time for one `--out` folder, also while the program of
a killed worker still ends its file, and it takes a picture apart into tiles of 100 pixels: so it held
at most 2 GiB in the runs over all the art (natural 0.2 GiB, crisp 1.96 GiB; ×2, 21 December). Most of a
file's time goes into finding each pixel's palette entry again, on the CPU, so the others are seldom
kept waiting.

A file that is cut short while it is written leaves the old one whole, and a file counts as made only
once it has its name. So whatever cuts a run short, no file ever counts as made from another source
or recipe than its own. Two runs at once would each lose what the other noted, so the second is
refused, by a lock that Windows doesn't have: the batch runs on the Mac. A job that would write over
any job's source, or where git could track the HD file, is refused before the first one starts.

`make_hd_art.py` writes the list of jobs, from what the mod itself says (D-165). Which palettes a file
is drawn with, whether it belongs to a unit or a building, and whether it must keep its outline stand
in the traits, projectiles and warheads that draw it, not in the sequences. The engine marks their
fields that name a sequence and those that name a palette, for its own checks of the rules, so a
utility command (`--list-art-palettes`, `ArtPalettes.cs`) reads them all and writes a line for every
use of every file. A field that names a sequence takes the palette field named like it (its own
name with `Palette` in place of `Sequence`), or like the field that names the sequence's image, or
else the one called just `Palette`; where that says nothing, the art is in the palette of the actor's
image. A few fields follow no such rule and are listed, by the class that declares them: some whose
palette field is named otherwise; the footprint of a power that grants a condition
(`GrantExternalConditionPower`), which the engine draws in the terrain palette; the muzzle flashes of
soldiers in a building, which a garrisoned building draws in a palette that it names, and nothing
draws without such a building; the flash of an order, whose fields have none of the marks; the tiles
that show where a building goes, which the engine draws from the `overlay` image by names in its
code, in the palette of the building's preview; and the sequence of a building's sequence preview,
which the engine draws in the palette of the building's own sprites. So are the smudges, whose layer
draws every sequence of an image that no mark names. Where the engine draws a theater's own tile in a
tile's place, as `build-valid-snow` in the snowy theater, and so the Chronosphere's tile where a unit
may go, the listing gives each theater its own, or the bare one where it has none, with that
theater's files alone, and nothing where the image has neither: there the game throws instead, unless
the mod names the bare tiles, as #101 does for the yr mod. Of what a wall, a gate or a bridge draws,
only what its body trait draws, or what no trait names, meets its neighbours edge to edge: not its
icon, nor anything that it draws from another image. A high bridge's pieces have no trait of a
bridge, though upstream's template for them, `^ElevatedBridgePlaceholder`, shares its name with the
map world's trait that marks the deck's cells. The listing knows them by their radar colour, the
bridge's terrain, which upstream gives a low bridge's ramps too, and a lint checks that the pieces
that the mission importer places keep it (D-167). For each of those pieces the listing also gives
where the next piece of its deck is drawn, in pixels: one cell along the way that the importer's
table gives the piece's deck, as an isometric map grid draws it. A rectangular grid, which no mod of
ours has, would draw a deck along x in no set order, so there it gives none (D-168). A transport
whose passengers fire from inside it (`AttackGarrisoned`) draws their muzzle flashes in a palette of
its own, where the listing takes the one that the passenger's armament names (`MuzzlePalette`); both
are `effect` unless the rules name others. A file that nothing draws in a palette of the game's
files stays classic, as does one of the engine's own in another format, and the tool names them.

The theaters that M7 added find a file that no sequence names by the original's rule for its name
(`TheaterSpriteSequence`, D-198). The listing asks the same rule (`TheaterFiles.ForUnnamed`) with the
mod's files, so the batch makes those files larger too. Before that, it made only the few that the
sequences name, for all three.

The sequences do say which frames of a file they draw, and each line has them. A building and its
rubble lie in one file, each for a palette of its own, and in the other's both are noise. So a frame is
made in the palettes of the lines that have it alone. One that no line has is made in all the file's.
A sequence that no mark names but whose name ends like another's, as `damaged-idle` does, is played in
that one's place, and so in its palettes. A trait that names a sequence only to count its facings
draws nothing, so it is left out. An infantryman's deaths are drawn in two palettes by a trait each, which
name them by one prefix and tell them apart by the kinds of damage, so those are read too.

The sources and palettes are extracted again for every run, so that a file counts as made only from
what the game has now. Installing asks the same: it takes the files that the notes call made from
today's sources, and refuses to empty the content folder where there are none. What is only still to be
made again stays installed as it was, since a tileset that lacks one file is classic altogether.

The natural style has a job for every other file. The crisp one has jobs only for what it draws in
its own way: the images of units and buildings, with the animations that belong to them. The ground
and what lies or grows on it (ore, rocks, trees), the effects and the cameos are the natural style's
in both, so they are made once and look the same.

## Colours that drift

A model can turn a pattern finer than it can follow into another one, in other colours: the fine
stripes of the desert's pyramid, two browns, become black and yellow bands. Such a file looks
another colour than its classic one, so installing draws it with Scale2x instead (D-166), which
only repeats the classic file's entries. Its file keeps the HD size, so a tileset with one stays HD,
and it gets its outline and hard edges as the `scale2x` style's files do.

`drift.py` says how far a file lies from its classic one. In each palette that draws a frame (or a
tile of a template), it takes the colours of the frame's drawn pixels as a spread in OkLab, and
compares the classic one's with the larger one's: on each of the three axes, the area between their
cumulative distributions, which is the earth mover's distance on a line, and the three are added.
The entries of nothing, of the shadow and of the player's colour are left out: the kinds keep them
in their places, and the palette doesn't give the colour that the game draws them in. A frame counts
in a palette where it has 64 drawn pixels or more, as a few pixels move the spread of their colours
too easily; it lies as far off as in the palette where it lies farthest, and a file as its farthest
frame. A frame that nothing draws, in a palette of the game's files or in one that a trait makes,
doesn't count: a building's file has pictures that the mod's sequences leave out, and the listing
gives no palette to a sequence that nothing it sees plays. It doesn't see a sequence that a field
without the mark names, or that the engine names in its code, unless its tables list it; nor the
animations that missions' triggers play, nor maps' own rules: a frame that only those draw, in a file
that something else draws, is made and installed but not measured. One drawn only in a trait's
palette is measured in the palettes that the model drew it in, all the file's; where the trait's
palette is of one colour, as the tints are, that can only send to Scale2x a file that didn't need
it. The check reads the listing of the run that installs, so a frame that the mod comes to draw
counts from the next install on.

Averages miss the pyramid. Black and yellow average out about as its two browns do, and by their
averages in linear light its pieces ranked among the files that change least; in OkLab, among the
many that change a little. A comparison pixel by pixel finds every edge that a model sharpens.

Each model has a limit (`Style.drift_limit`): 0.07 for the natural one and 0.09 for the crisp one,
where the files on sheets from either side of them began to look wrong beside their classic ones.
The crisp model darkens and sharpens everything, as it was picked to, so its files lie farther from
the classic ones even where they look as they should. The `scale2x` style has none. The limits were
judged on the files at x2, the scale that the game draws. The measure compares the spreads of the
colours, which don't depend on the scale, so a batch at x4 takes the limits as they are, though
nobody has looked at its files yet.

The check is part of installing, not of the jobs. A job's recipe names all that its file depends
on, so a check in the jobs would have had the models make every file again, hours of the GPU, for a
verdict that needs only the file that a model made and the classic one. So the models' files stay
in `generated/hd/` as they made them, and another limit needs no run. Installing measures every
file that the notes call made, a dry run too, and says which ones Scale2x draws.

## The run time

- **Files:** an HD file has its classic file's name with its style and scale, for example
  `gi@2x.shp` in the natural style and `gi@crisp2x.shp` in the crisp one, in a package of its
  own (`Content/yr-hd`), which `mod.yaml` mounts if it exists. No two files share a name, so no order
  of packages decides which one is seen. A file that the crisp style lacks is taken from the natural
  one. `WorldArtwork` (a section of `mod.yaml`) lists the styles and the resolution *S*.
- **The world's render scale** (engine patch 0060, D-163): the world buffer gets *S* texels each way
  for a pixel of the world, and everything that divides by `WorldDownscaleFactor` multiplies by *S*:
  `BeginWorld`, the scissors and the chrono vortex, whose shader shifts the picture by so many pixels
  of the world and so gets *S* too, in both renderers. The passes over the whole picture
  (`RenderPostProcessPassBase`) read the buffer texel for texel and need no change. A viewport too
  large for a buffer of 16,384 texels at *S* falls back to half of it, down to 1, before
  `WorldDownscaleFactor` grows. With classic art *S* is 1 and nothing changes. The world actor's
  `RendersWorldArtwork` sets it and puts it back.
- **Sprites:** `LargerSpriteSequence`, a subclass of M7's `TheaterSpriteSequence`, loads the HD file
  of every classic file that has one, after the theater's own file is found. Patch 0061 (D-164) lets a sequence say how many
  texels its file has for a pixel of the world. The engine then gives the sprites a scale of 1/*S* and
  1/*S* of their offsets, and counts their depth rectangle and bounds in pixels of the world. That also
  serves the code that ignores a sequence's `Scale`: cameos, bridges, placement previews, parachutes
  and pips. It is decided file by file: a sequence that combines several may have a classic one among
  them, as each covers the same pixels of the world in either size. `IndexedSheetSize` grows with
  *S*, so that every frame fits its sheet as it does today. A map may bring files of its own under the
  names of the game's; those are drawn as the map has them, since the HD file was made from another.
- **Terrain:** `LargerTerrain` hands the tile cache the HD files at 1/*S*, by the same patch. It takes
  them only if every file of the tileset has one: a classic tile among larger ones keeps its coarse
  steps, which they leave to finer ones, so gaps would open around it. A terrain layer takes at
  most eight sheets, so *S* can grow no farther than a tileset's memory below allows.
- **The setting** has three values: classic, natural (the default once the files are there) and
  crisp. It stands beside the engine's graphics settings, whose sections are fixed, so patch 0060
  adds the field; a logic of ours (`WorldArtworkSettingsLogic`) adds the dropdown, on the mod's copy of
  the display panel. It takes effect at the next map, when the sequences and tiles are built, so only
  one style is in memory at a time.
- **Voxels:** `ModelRenderer` draws them at *S* texels for a pixel of the world, so they gain detail
  without any files. Their depths stay those of the classic size, or a large model's would leave the
  range that the depth buffer has.

## Memory

`art_memory.py` counts what the art takes before any is made, from the engine's own packing: a
port of `SheetBuilder.Allocate` (`sheet_memory.py`) and the sheets that the engine's utility writes
for the classic sprites. The table was measured before M7 brought its three theaters. For the `yr` mod:

| Tileset | Art | ×1 | ×2 | ×4 |
|---|---|---:|---:|---:|
| each | sprites | 128 MiB | 512 MiB | 2,048 MiB |
| temperate, snow | terrain | 64 MiB | 128 MiB | 320 MiB |
| urban | terrain | 64 MiB | 128 MiB | 448 MiB |

A map has the sprites and one tileset's terrain in memory. In full colour, by the estimate that
M6 first made for it, the same sprites would take 1,984 MiB at ×2 and 7,936 at ×4, and the terrain
256 to 320 MiB at ×2 and 704 to 960 at ×4.
Metal's own count (`currentAllocatedSize`, the most at the end of a frame) for the whole game on the
scene of the `render-parity` map, which adds the world's buffers and what the driver keeps, is about
600 MiB at ×1, 1,550 at ×2 and 5,300 at ×4 (M6b's report has the runs). ×4 is left out for that: the
art of ×2 has as many texels as a window at twice the zoom shows.

The engine doesn't check that a frame fits its sheet and would write outside its texture, so the
tool refuses such art.

## The prototype and its comparison sheet

- **Subjects:** the GI (`gi.shp`), standing and walking; the Allied power plant with its shadow, as
  every theatre but the snow has it (`ggpowr.shp`; `gapowr.shp` is the snow's); the temperate clear
  tiles (`clear01`) with a cliff. So the sheet shows an infantry type, a building in the player's
  colour, and ground whose tiles must meet.
- **Columns:** classic; Scale2x; Real-ESRGAN with two of its bundled models
  (`realesrgan-x4plus-anime` and `realesr-animevideov3`); and MetalFX on the composed classic frame,
  as the run time would do it, through a small Swift tool on the code that the run time would use
  (`yr-metalfx-upscale`, under `platform/apple/metal`).
- **Rows:** each scene at ×2 and ×4, with the infantry and the building in two players' colours. The
  walk plays in a loop, since an upscaler that works on single frames may flicker from one to the
  next.
- **The scenes** are drawn by the engine's rules: its placement of frames and tiles, its blending,
  its shadow and its player colours (`compose.py`, `scenes.py`).
- **The sheet** (`prototype.py`, `sheet.py`) is one HTML file with the images inlined, in
  `generated/hd/prototype/`, sent to Wenbo and never committed. With it go the pairs of "Why HD art
  stays in the palette", which a script outside the repository makes: it runs the same pipeline once
  more and draws each pixel that has a colour of its own in the model's colour instead of its entry's.

## Alternatives rejected

- **HD art in full colour** (RGBA PNG sheets, the player's colour in a hue band that
  `PlayerColorShift` turns): M6's first version, and the engine's own way for HD art. It keeps every
  colour that an upscaler makes, but see "Why HD art stays in the palette".
- **A mask texture for the player's colour and shaders of our own:** a second texture for each
  sprite, and changes to sprite batching and to both renderers' shaders.
- **A larger `MapGrid: TileSize`,** which makes a world pixel smaller instead of drawing several
  texels for each: every offset, margin and zoom limit of the mod is in world pixels, so each would
  have to change with the setting.
- **Soft edges:** an outline mixed with what lies behind it needs an alpha that palette entries
  don't have. Scale2x already rounds the steps of the classic outline.
- **PyTorch on MPS for the ESRGAN models:** the same networks as the ncnn build, for a far larger
  install and no gain in quality.
- **Upscaling whole screenshots offline:** it can't follow animation, player colour or the camera;
  only MetalFX at run time works on the composed frame.
- **MetalFX at run time** (`MTLFXSpatialScaler` on the world buffer, in `BeginUI`): it needs no files
  and no memory for art, but its picture is soft, and Wenbo picked the files' (D-162).
- **Keeping a file whose colours drift classic:** a tileset with a classic file is classic altogether,
  and a classic sprite keeps its coarse steps among the HD ones.
- **Another model or other settings for such files:** hours of the GPU for each try, and no sign that
  any model follows patterns that fine. Wenbo picked Scale2x (D-166).
- **A wider rim of bled colours around a high bridge's piece,** so that the edge of what the upscaler
  sees lies farther from where pieces meet: tried on the pieces, it left the lines between them as
  they were. They come from the colours bled past a piece's edge, which aren't its neighbour's.
- **A piece upscaled among its copies alone,** also where a later piece covers it: a deck's last
  piece would show the start of a next one that isn't there.
- **The piece drawn over its copies in that picture,** so that what a later piece covers is its own:
  where the two meet, the upscaler would see the piece's own hidden pixels instead of its neighbour's,
  and in the trial the lines only grew fainter.
- **Whole decks upscaled from the maps,** each piece cut from its own deck's picture: the HD files
  hold pieces, which the maps lay in decks of any length, so a piece would need a file for each
  place on each deck, and the rules a way to pick one.
- **Telling a deck's way from its art,** by trying both diagonals: a guess, where the mission
  importer knows the way.
- **A trait in the rules for that way:** rules that only the batch would read, beside the importer's
  own table (D-167 rejected one for telling the pieces apart).

## Edge cases

| Case | Handling | Test |
|---|---|---|
| A frame without pixels | stays empty, in its place | `test_enlarge.py` |
| A frame of shadow alone | no model sees it; Scale2x draws its outline | `test_hd_methods.py` |
| The same drawing cropped in another way | has the same outline | `test_enlarge.py` (every crop of one) |
| A drawing that meets its shadow | no hole opens between the two | `test_enlarge.py` (drawn by chance, too) |
| A cameo, which fills its canvas | keeps its corners | `test_enlarge.py` |
| A frame or a canvas of an odd size | padded like the engine's, then enlarged | `test_enlarge.py` (the engine's rule, for every place and size) |
| The player's entries beside others | each keeps its place, and no colour runs from one into the other | `test_hd_methods.py`, `test_entries.py` |
| An entry whose colour changes with the theatre | becomes only such entries, the one that suits every theatre's picture best | `test_entries.py`, `test_hd_methods.py` |
| Tiles side by side | every pixel of the ground is drawn once | `test_enlarge.py` |
| A slope beside its neighbours | no gap opens along its raised edges | `test_enlarge.py` (rising each of the four ways) |
| A tile with a hole, or with an extra image | the hole stays; the image stays joined, with the ground that touches it | `test_enlarge.py` |
| A tile that its extra image makes larger than a texture | refused, so that a broken file can't take all the memory | `test_tmp_ts.py` |
| An upscaler that fails or hangs on a file, or writes a damaged picture | the file stays classic, the report names it, the batch goes on | `test_batch.py`, `test_upscale.py` |
| An upscaler that fails on every file | the batch ends after three, however short its runs, and the others keep their HD files | `test_batch.py` |
| A missing program, a full disk, a source that can't be read | the run ends, and the next one goes on from there | `test_batch.py` |
| A batch cut short | resumes; a file made from another source or recipe is made again, also where the cut came between the file and its note | `test_batch.py`, `test_output_paths.py` |
| Two jobs that would write one file, a job that would write over a source or where git tracks files | refused before the run starts | `test_batch.py` |
| Several workers, one of which fails | the same files as with one; what ends a run ends them all | `test_batch.py` |
| A worker that is killed | ends the run and the other workers; the run names the files that were at work or waiting for it | `test_batch.py` |
| A run that is killed | its workers end with it | `test_batch.py` |
| An upscaler's program whose worker is killed | ends with its file, and the next upscaler waits for that; the folder with its pictures stays in `work/` | `test_upscale.py` |
| An upscaler that hangs after its worker was killed | the files that wait for it fail after an hour, and three of them end the batch | `test_upscale.py`, `test_batch.py` |
| A file that changed since it was made | made again by the next run; not installed before | `test_make_hd_art.py`, `test_batch.py` |
| A second run while one is at work | refused; the first goes on | `test_batch.py` |
| A frame larger than a sheet | refused | `test_sheet_memory.py` |
| A file without a palette of the game's files | stays classic; the tool counts it | `test_make_hd_art.py` |
| A building and its rubble in one file, in different palettes | each frame is made in its own | `ArtPalettesTest.cs`, `test_make_hd_art.py` |
| The footprint of a power that grants a condition | in the terrain palette, where the engine draws it | `ArtPalettesTest.cs` |
| The muzzle flashes of soldiers in a building | in each palette that a garrisoned building names for them, also one whose trait derives from the garrison's; in none where it names none, without such a building, or without an image of a flash | `ArtPalettesTest.cs` |
| An order's flash, whose fields have no marks | in the palette that its trait names | `ArtPalettesTest.cs` |
| The tiles that show where a building goes, which the engine names in its code | in the palette of the building's preview, also one whose trait derives from it; in each theater its own tile, or the bare one where it has none, and none where it has neither; the tile where it may not by its bare name alone; never joined to their neighbours, also for a wall | `ArtPalettesTest.cs` |
| The sequence of a building's sequence preview | in the palette of the building's own sprites, whatever the preview's says | `ArtPalettesTest.cs` |
| The Chronosphere's tile where a unit may go | in each theater its own, or the field's where it has none, and none where it has neither; never one whose name only starts like it | `ArtPalettesTest.cs` |
| What a wall draws besides its body: its icon, or art of another image | not joined to its neighbours, as the body's sprites are | `ArtPalettesTest.cs` |
| A high bridge's pieces, which have no trait of a bridge | joined to their neighbours, as their radar colour is the bridge's terrain | `ArtPalettesTest.cs` |
| A trait that only the world or a player may have, on the joined list | a test fails: it draws no actor's sprites | `ArtPalettesTest.cs` |
| A piece of a high bridge that the mission importer places, which upstream's rules lose, or give another radar colour than the bridge's terrain | the YAML check fails, and names the piece | `CheckHighBridgePiecesTest.cs` |
| A piece of a high bridge's deck, whether its next piece is drawn to the left or the right | upscaled a second time among copies of itself, laid as the engine lays a deck; where it shows there, it takes that picture's pixels, so that it meets its neighbours in their colours, and where a later piece covers it, it keeps its own | `test_enlarge.py`; the high-bridge test map, which lays a deck of each piece, looked at in each style |
| A piece's deck under hard edges | bled as the piece's own picture is, so that no edge mixes with nothing | `test_enlarge.py` |
| A piece without pixels | its deck is empty, and it stays empty | `test_enlarge.py` |
| A piece with holes | a copy draws over it only where the copy draws: under a later copy's hole, the piece shows and takes its deck's pixels; its own holes take none | `test_enlarge.py` |
| A piece that a copy further than two steps on still draws on or beside, across or diagonally, from below or above | its deck reaches out to the farthest such copy on either side, so that what such a copy covers stays the piece's own, and where it meets the piece the upscaler sees it | `test_enlarge.py` |
| A step that leads nowhere | refused, whether the piece draws or not: the pieces would lie on one another | `test_enlarge.py` |
| The decks of several frames of a file, whatever order the listing gives them in | upscaled after the frames, in frame order, each in its frame's palettes | `test_enlarge.py`, `test_make_hd_art.py` |
| Where the next piece of a deck is drawn | a cell on along the deck's way, as an isometric grid draws it: half a tile across and half down | `ArtPalettesTest.cs` |
| A deck on a rectangular grid | no step: no mod of ours has one, and it would draw a deck along x in no set order | `ArtPalettesTest.cs` |
| The way that a piece's deck leads | as the importer's table gives it, which a test holds to upstream's names: a piece whose name ends in 1 lies on a deck along x | `HighBridgeDecksTest.cs` |
| What a piece draws by another trait, of its own image or another, or a piece that doesn't meet its neighbours | no step: upscaled on its own | `ArtPalettesTest.cs` |
| A sequence of a piece's own image that no trait plays | listed as the piece's own: it gives the step where the piece meets its neighbours | `ArtPalettesTest.cs` |
| A frame that decks lead away from two ways | the listing is refused, and the file named | `test_make_hd_art.py` |
| A frame that a deck repeats, which another use draws on its own | upscaled among its copies: the file has one picture of it for both | `test_make_hd_art.py` |
| A file that no deck repeats | keeps the recipe that it had, so that the batch doesn't make it again | `test_make_hd_art.py` |
| A table of the listing's that names a field that the engine has renamed or moved to another class, or two tables that tell one field's palette | a test fails | `ArtPalettesTest.cs` |
| A tileset that lacks one HD file | all of its tiles stay classic, and the log says so | `LargerTerrainTest.cs` |
| A larger sprite that is flipped, combined, moved or padded, or that has depths | takes the classic one's place | `LargerSpriteSequenceTest.cs` |
| A map with a file of its own | drawn as the map has it | `LargerSpriteSequenceTest.cs` |
| A style that isn't there, or no HD files at all | another style that is there, or classic art | `WorldArtworkTest.cs` |
| A file whose colours drift past its model's limit | installed as Scale2x draws it, under the style's name | `test_make_hd_art.py` |
| A template whose colours drift | installed as Scale2x draws it, so its tileset stays HD | `test_make_hd_art.py` |
| A frame of fewer than 64 drawn pixels, or of shadow alone | doesn't count; a file of only such frames never drifts | `test_drift.py` |
| A frame that no sequence draws, or only sequences that the listing gives no palette | doesn't count; one that only a trait's palette draws counts, in all the file's palettes | `test_make_hd_art.py` |
| A frame that only a mission's trigger, a field without the mark or a name in the engine's code that the listing's tables don't have, or a map's own rules draw | made and installed, but not measured, as the listing doesn't see them | known gap |
| The muzzle flash of a passenger who fires from inside a transport (`AttackGarrisoned`) | listed in the palette that the passenger's armament names, where the transport draws it in its own; the same while both are `effect` | known gap |
| A sequence that another trait has a joined actor's body play, as a make animation | listed as that trait's, so not joined; no wall, gate or bridge has one | known gap |
| The ends of a high bridge's deck | a piece is one file wherever it lies on a deck: inside the last pieces, where a later one would cover them, their own pixels meet those taken from their deck, and the first piece's back edge is upscaled as if the deck went on. Neither shows at the ends of the test map's decks, in pictures of the game enlarged two and three times | known gap |
| A low bridge's pieces and ramps, which lie flat on the ground | lifted a pixel and a half above it, where upstream lifts them half a pixel, which the ground won on every other row in HD; in classic only a scorch or crater on a ramp's cells changes, which now lies under the ramp (D-169) | the `low-bridges` test map's pictures; `test_sequences_from_art.py` holds every piece to the lift |
| Where the pieces of a wall or a low bridge meet | each is upscaled on its own, as a high bridge's pieces were before D-168, so their edges get colours bled from their own pixels. Looked at in each style (task 129): a concrete low bridge's centre lines jog where two pieces meet, and in the natural style a faint light line shows where two of `cakrmw`'s meet; the other walls and the wooden low bridge show none | known gap |
| A building's placement grid, whose tiles aren't listed as joined | they meet without a seam, but a few single pixels of the natural file overlap a neighbour's near the corners where cells meet, a shade more opaque where they're drawn twice: looked at on a sheet of a 3x3 footprint (task 127); joined, its outline would likely step, as a joined high bridge's sides do | known gap |
| A made file that can't be read, or has other frames than its classic one | the install stops and names the file | `test_make_hd_art.py`, `test_drift.py` |
| A larger frame that lost every drawn pixel of a classic one that counts | lies infinitely far off | `test_drift.py` |
| A frame that several palettes draw | lies as far off as in the one where it lies farthest | `test_drift.py` |
| The `scale2x` style | never measured, as it repeats the entries | `test_make_hd_art.py` |

## Interfaces (Python)

```text
palette.read_palette(data) -> Palette
shp_ts.read_shp(data) -> list[ShpFrame]            shp_ts.write_shp(frames) -> bytes
tmp_ts.read_tmp(data) -> TmpTemplate               tmp_ts.write_tmp(template) -> bytes
entries.file_colours(palettes, *, remap, shadow) -> Colours
entries.Colours.views(kinds) -> tuple[Palette, ...]
entries.EntryFinder(colours).find(pictures, kinds) -> bytes
enlarge.Upscaler = Callable[[Sequence[Picture], int], list[bytes]]
enlarge.enlarge_sprite(frames, scale, upscale, *, hard_edges=False, shadow=(), steps=None)
    -> list[ShpFrame]
enlarge.enlarge_template(template, scale, upscale) -> TmpTemplate
hd_methods.scale2x                                 hd_methods.RealEsrgan(model, colours, binary, workdir)
batch.run(jobs, make, state_dir, *, recipe, limit, workers) -> BatchReport
batch.standing(jobs, state_dir, *, recipe) -> Standing
batch.forget_failures(state_dir)
make_hd_art.drawn_files(listing) -> tuple[list[DrawnFile], list[str]]
make_hd_art.DrawnFile.draws(frame) -> bool
make_hd_art.DrawnFile.step_of(frame) -> tuple[int, int] | None
drift.Look(colours, left_out)
drift.file_drift(classic, larger, looks) -> float
drift.frame_drift(classic, larger, looks) -> float | None
make_hd_art.Maker.drift(job, source, made) -> float
make_hd_art.DriftCheck(maker, limit, jobs)(made) -> bytes, naming the files that Scale2x draws in .redrawn
make_hd_art.install(made, left, content, ending, *, dry_run, contents) -> tuple[int, int]
```

## Delegation

The local models draft the decoders (from `classic-art-formats.md`), the Scale2x scaler, the
upscaler adapters, the sheet generator, the batch, the list of files, the estimate and their tests,
with synthetic sprites (`tests/tools/art_builders.py`). Claude writes this note, the palette's kinds
and the enlarging, the builders, the engine patches, the Swift MetalFX code and the reviews.
