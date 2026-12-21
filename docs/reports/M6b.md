# M6b — HD art, part b (the art and the game): report

**Branches:** `m6b-1-hd-runtime`, `m6b-2-hd-art` · **Claude Code setting:** Opus 5.5, high · **Date:** 2026-12-21

## Summary

The game now draws its world with art of twice the size, in either of the two styles that Wenbo picked
(D-162), and a setting chooses between them and the classic art. The art is made on this Mac from his own
files and stays in the content folder. Vehicles, which have no such files, are drawn with twice the detail
as well.

| | Classic | Natural | Crisp |
|---|---|---|---|
| Made by | nobody | Real-ESRGAN's video model | its anime model for units and buildings, on natural's ground |
| Files | the game's | 4,162, 525 MB | 1,485 more, 362 MB |

**To see it:** Settings, Display, "Artwork". The change shows from the next map on.

## Acceptance

| Criterion (PLAN.md, M6) | Result |
|---|---|
| HD toggle works on the Mac | Yes. Seen on the settings screen: Classic, "HD, natural" and "HD, crisp" are offered, and the one chosen is still set after a restart. The same replay drawn with each of the three shows that style |
| Player colours remap correctly in HD | Yes. On the `render-parity` scene the two players' blue and red are the same in all three styles: on the blue side's buildings, soldiers and vehicles, and on the red side's tanks and tesla coil. The art keeps the palette entries of the player's colour as they are (M6a) |
| No halo artifacts on transparent edges at 100 % zoom | None seen in either style. Looked at in screenshots at 100 %, enlarged two to four times: a building, soldiers, vehicles and their shadows in both styles, trees in the natural one |
| Texture memory measured and reported for ×2 and ×4 | See "Memory" |

## What was built

| Item | What it is | Where |
|---|---|---|
| The world's render scale | The world is drawn with a power of two of texels for each of its pixels, voxels too (D-163) | `engine-patches/0060` |
| Art of a higher resolution | A sequence or a tileset can say how fine its files are; everything else about them stays classic (D-164) | `engine-patches/0061` |
| The styles | Which styles the player has files for, which one the setting means, and the larger file of each classic one | `WorldArtwork.cs`, `Graphics/LargerSpriteSequence.cs`, `Terrain/LargerTerrain.cs`, `Traits/World/RendersWorldArtwork.cs` |
| The setting | A dropdown in the display settings; it can't be opened without HD files | `Widgets/Logic/WorldArtworkSettingsLogic.cs` |
| Which palettes a file needs | Read from the rules, by the engine's own marks on their fields (D-165) | `ArtPalettes.cs`, `--list-art-palettes` |
| The run | Makes a style's files, in chunks, several at once, and installs them | `tools/art/make_hd_art.py` |
| Memory | The most that Metal held for the game, in `graphics.log` when it ends | the Metal layer |

Seen in the game for the first time, one fault of M6a's enlarging came to light: a building and its shadow
are two frames whose corners are rounded each alone, so specks of ground showed between them. The two now
close (`enlarge.py`).

Looking at every sprite brought two more. A civilian building and its rubble lie in one file, each for a
palette of its own, and the first run matched every frame in both, so the rubble had specks. The infantry's
deaths had a milder form of it. The listing of the palettes now says which frames each goes with, and some
450 files of each style were made again. And upstream draws one tower (`canewy05`) in the units' palette, in
which it is noise in the classic game too, and worse when enlarged. It has a palette of its own now
(`rules/misc.yaml`).

The same listing showed a fault of the classic game's in the snow, mended in `sequences/defaults.yaml`: a
SEAL that burned there would play its whole file in place of the fire, and the muzzle flash of the flak
cannon the whole cannon. It was found by reading the rules; the mend is checked in the listing, and no
burning SEAL was watched in the game.

## Memory

The most that Metal held for the whole game at the end of a frame, on the scene of the `render-parity` map
(temperate, a window of 1,600 by 1,000 points at two pixels each):

| Art | Most memory |
|---|---:|
| ×1 (classic) | 586 MiB |
| ×2 (what the game has, either style) | 1,521 MiB |
| ×4 (measured, not offered) | 5,302 MiB |

×4 was measured once, some hours before the others. Runs of that time gave 658 MiB for ×1 and 1,593 for ×2,
so 72 MiB more for each; where those come from is unknown, and they change nothing in the comparison.

The upscaler itself held at most 224 MiB for the natural style and 1.96 GiB for the crisp one.

## Verification

- **Checks:** `make check` and `make test`; 965 C# tests, 125 of the Metal platform's and 229 Swift tests;
  coverage of the three changed or new art tools 98 % to 100 %; ruff, mypy `--strict` and shellcheck; no
  warnings.
- **Every sprite lies where it lay.** Art whose every pixel is only repeated has to look like the classic
  art. On the `render-parity` scene, from one replay in both, all buildings, infantry, trees, ore, effects
  and cameos do, up to a difference of 16 in 255 that stretching the picture over the window makes. What
  differs more is meant to: the edges of the ground's tiles, which run in finer steps, the vehicles, and the
  trails of missiles, which the engine draws as lines.
- **The same comparison without the game** is a test (`LargerSpriteSequenceTest.cs`): flipped, combined,
  moved, padded and with depths, a larger sprite has the classic one's size, offset, depths and bounds.
- **Every sprite, by numbers:** a script compared up to six frames of each HD sprite with the classic ones.
  None has another place, size or number of frames, none lost or gained a pixel of its outline, and none has
  the player's colour where the classic one has none. Where a sprite has it, its share is 94 % to 101 % of the
  classic one's, but for one in a hundred at either end (88 % and 108 % at the most). The sprites whose
  colours differed most were looked at one by one, which showed the two faults above.
- **Buildings beside their rubble,** in all three theatres and styles, in the map editor: clean, and the tower
  has its right colours in the temperate and the urban theatre.
- **Every theatre,** in the map editor: temperate, snow and urban, a map of each in both styles. No gap, no
  missing tile, no misplaced sprite. Two things that catch the eye in the snow are the original art's own:
  dark blue specks at the edges of the trees, and slopes a shade darker than the flat ground beside them.

## Known gaps

- **The interface stays classic.** All but two of its images come with upstream's mod at the classic size.
- **41 files stay classic,** since no palette of the game's files is theirs, or because they are the
  engine's own in another format.
- **A style changes with the next map,** not at once: one style is in memory at a time.
- **The ruin of the White House (`cawash01.rubble`) has blue patches in the snow,** in the classic art as in
  HD: upstream draws it there in a palette that isn't its own. A few others may have the same fault, since
  only six kinds of ruins were looked at in the game.
- **Two commandos may wear the SEAL's art in the snow** (`ccomand`, `ptroop`): upstream's sequences take
  it over with the SEAL's. Whether the original does so, too, wasn't looked up.
- **The slopes' edges in the snow** show a little more than in the classic art, whose grain hid them.
- **One crash at the start** of the game, once, on 21 December at 00:11, with the natural style and a map of
  the city: a jump to a wrong address on the main thread. It never came back, in 28 starts of the same map
  and all the later ones, and its cause is unknown.
- **A file can wait an hour for the upscaler in vain,** if others are always first, and then counts as
  failed. That takes turns of about six minutes each, and they take seconds.
- **HD art needs a run of the tool** after `make import`. Nothing makes it by itself.

## Delegation

No draft of a local model is in M6b, so its share is 0 % of the lines. The four tasks sent out before it,
the writers of the art formats and their tests, went into M6a's report. The engine patches, the Metal layer
and what must fit them are Claude's own work by CLAUDE.md §8, and the tool and the palette finder were
written while the queue was busy with M5c and M7.

## Independent review

The `code-reviewer` read all of it in three rounds, each with fresh context, and the last one confirmed the
last mends.

1. **Changes required:** five blocking findings and fourteen others. The gravest: the palette finder
   overlooked overlays without an image of their own and all smudges; the tool made files from sources that
   it had extracted once and for all; runs that shared the files kept separate notes; and nothing on the
   engine's side tested that a larger sprite takes the classic one's place.
2. **Changes required:** the mend of the first of these had made building overlays lose their palette, three
   tests of the Metal layer failed, and workers outlived a run that was killed.
3. **Approved,** after two more small mends: the Chronoshift's footprints are listed in the palettes that
   the engine draws them in, and a worker that is killed while the run writes a file ends the batch with a
   clear, logged error. No finding is left.
4. **Changes required, then approved:** a fourth reader took the last change, by which only one upscaler has
   the GPU at a time. The one of a worker that was killed could still run beside the next one. It holds the
   turn itself now.
5. **Changes required** on the frames' palettes: a trait that reads a sequence without drawing it still gave
   the buildings the rubble's palette, and the tower was speckled in the urban theatre. Then the deaths, and
   two cameos. All are mended, and the last look **approved** them.

## Next

M7 and M5c go on beside this. For M6 nothing is left to build. What only the player can judge: which of the
two styles to keep as the one that a new installation starts with. Today that is natural.
