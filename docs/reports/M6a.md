# M6a — HD art, part a (the pipeline and the pick): report

**Branches:** `m6a-1-formats`, `m6a-2-palette-way`, `m6a-3-batch-memory` ·
**Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-19

Written from 16 to 19 December, beside M4 (D-087).

## Summary

M6 makes larger versions of the game's 2D art on this Mac, from Wenbo's own files, for a setting that
switches between classic and HD art. It stops in the middle, because the art style is Wenbo's to pick
(CLAUDE.md §2). M6a is the part before the pick:

- **readers and writers of the game's art formats** (palettes, sprites, terrain templates), as the
  engine's own loaders read them;
- **three kinds of upscaler:** Scale2x, which repeats pixels by a rule; Real-ESRGAN, a neural network, with
  two of its bundled models; and MetalFX, which would enlarge the finished picture while the game runs
  (D-161);
- **a way to keep HD art in the game's own palettes and formats** (D-160), so that player colours, shadows,
  cloaks and palette effects go on working, one file serves every theatre, and the sprites take a quarter
  of the memory that full colour would;
- **the comparison sheet** from which Wenbo picks;
- **what the batch of M6b needs:** the batch itself, which can be stopped and resumed, the list of the
  mod's art files, and an estimate of the texture memory at ×1, ×2 and ×4.

Nothing in M6a changes the game: no rule, no C# and no engine patch. M6b, after the pick, makes the files
and has the engine draw them.

**The sheet** went to Wenbo on 19 December with eight pictures that show the same art in the models' own
colours and in the palette's, and he picked that day (D-162; see "What comes next"). It holds the game's
art, so it stays on his Mac and never goes into git.

## Acceptance

PLAN.md's acceptance for M6 is checked at the end of M6b. M6a's share of it:

| Criterion | M6a |
|-----------|-----|
| HD toggle works on the Mac | M6b. The design says how: files under a name of their own, a render scale, and a setting that takes effect at the next map |
| Player colours remap correctly in HD | The player's palette entries stay exactly where the classic art has them and never run into another colour, which tests pin. The screenshots from the game come with M6b |
| No halo artifacts on transparent edges at 100 % zoom (screenshots) | No pixel is half transparent, and an upscaler never sees an empty pixel, so no edge can mix with black. The screenshots come with M6b |
| Texture memory use measured and reported for ×2 and ×4 | Estimated with the engine's own packing ("Memory"). M6b measures it |

Of PLAN's steps, M6a does 1 (decode), 2 (upscale), 5 (the prototype, its sheet, and the stop) and the code
of 6 (the batch). Steps 3 and 4, the format that the engine draws and the setting, are M6b's. Step 3 asks
to copy the engine's own way for HD art, full-colour sheets; D-160 says why we don't.

## What was built

| Item | What it is | Where |
|------|------------|-------|
| Formats | A palette with the levels that the engine gives it; sprites in the SHP (TS) format and terrain templates in the TMP (TS) format, read and written. Every malformed file is refused by what is wrong with it. Specified in `docs/design/classic-art-formats.md` | `tools/art/palette.py`, `shp_ts.py`, `tmp_ts.py` |
| Scale2x | Makes a picture twice as large, or four times in two passes, from the palette's entries alone | `tools/art/pixel_scale.py` |
| Real-ESRGAN | Runs the ncnn build of it over a folder of pictures, checks what it writes, and ends it if it hangs | `tools/art/upscale.py` |
| MetalFX | `YRMetalFX`, the code that the game would use at run time, and `yr-metalfx-upscale`, which runs it on one picture | `platform/apple/metal` |
| The palette way | Sorts the palette's entries into kinds (nothing, shadow, the player's colour, a colour that changes with the theatre, a plain one), shows an upscaler a picture without holes or player colours, and turns each pixel of its answer into the nearest entry of the right kind, in OkLab | `tools/art/entries.py`, `layers.py`, `colour.py`, `hd_methods.py` |
| Enlarging | Places a larger frame so that the engine draws it over the very pixels of the classic one, and gives a larger tile the edge of a larger diamond, so that tiles still meet | `tools/art/enlarge.py` |
| The comparison sheet | Draws the same scenes by the engine's rules, with each upscaler, at ×2 and ×4, in two players' colours and with a walk cycle, on one HTML page | `tools/art/compose.py`, `scenes.py`, `sheet.py`, `prototype.py` |
| The batch | One job for each file, with a log and a list of failures; a file is made again when its source or the recipe changes; what would stop every file ends the run | `tools/art/batch.py` |
| The list of files | Every art file that the mod's sequences and tilesets name, where, and as what kind | `tools/art/art_files.py` |
| The memory estimate | The sprites by the engine's own sheets, the terrain by a port of its packing | `tools/art/art_memory.py`, `sheet_memory.py` |

Two helpers of `tools/import` changed with them. When the engine's utility crashes, the message gives its
exception, such as the name of the file that the archives lack, and no longer the last line of its stack
trace. And a file is on the disk before it is renamed into place, so that a power cut can't leave an empty
one under the right name.

## What Wenbo picks from

The sheet shows an infantry type, a building with its shadow, and the ground with a cliff, in five
columns: classic, Scale2x, Real-ESRGAN with the anime model and with the video model, and MetalFX. This is
what I saw in it:

- **Real-ESRGAN, video model:** natural and steady, in the walk cycle too. My recommendation, for all art.
- **Real-ESRGAN, anime model:** the crispest building, but it draws the grass like cracks in dry
  ground. It could make the buildings and units, with the video model for the ground.
- **Scale2x:** the classic look with smoother edges, and no new detail.
- **MetalFX:** soft and steady. It needs no files and no more memory for art.

The eight pictures beside the sheet show the price of D-160, with the models' own colours on the left and
the palette's on the right.

## Memory

What the art would take as textures, by the engine's own packing, for the `yr` mod:

| Tileset | Art | ×1 | ×2 | ×4 |
|---|---|---:|---:|---:|
| each | sprites | 128 MiB | 512 MiB | 2,048 MiB |
| temperate, snow | terrain | 64 MiB | 128 MiB | 320 MiB |
| urban | terrain | 64 MiB | 128 MiB | 448 MiB |

A map has the sprites and one tileset's terrain in memory. In full colour the sprites alone would take
1,984 MiB at ×2 and 7,936 at ×4, by the estimate that M6's first version made.

## Verification

- **Python:** 3,687 tests pass at the last commit, 609 of them the art tools' own. Line coverage is 99 % on
  `tools/art/` (1,342 statements, 4 missed) and on all of `tools/` (9,978, 28 missed). `ruff check`,
  `ruff format --check` and `mypy --strict` are clean. Each of the 18 commits passed the same checks on its
  own.
- **Swift:** the MetalFX library's tests run on this Mac under Metal's API validation, as part of
  `make test`. CI runs on Linux and has no Swift, so there they don't run.
- **CI's own targets** pass at the tip of each part.
- **Against the engine:** the reviewer wrote the engine's loaders and its packing again, apart from ours.
  8,024 made-up sprite frames and 1,407 made-up terrain templates, enlarged, came out at exactly the classic
  size and place times the scale, and flat tiles meet without a gap or an overlap at ×2 and ×4.
- **On Wenbo's own files,** in private: every sprite that the mod names is read, written and read again
  without a difference, and every terrain template of the three theatres is enlarged and written at ×2
  and ×4.
- **Deliberate faults:** the fourth review put 175 into the code, one at a time, and the tests caught
  165. Of the other ten it proposed tests for five, which are in since; the rest are equivalent or not worth a
  test. Thirteen more, in what changed after that review, are all caught.
- **The sheet:** I looked at every row of it at both sizes, and at the walk cycle.

## Known gaps

- **The sheet shows one of each kind.** Other buildings, cameos and effects may suit another upscaler
  better. A mix by kind of art is easy, as the batch takes the way with each job.
- **The palettes of each file** aren't in the mod's sequences but in the traits that use them, and so is
  whether a piece of art joins its neighbours. M6b adds a small committed table.
- **The pairs in the models' own colours** come from a script outside the repository, which runs the same
  pipeline once more. Full colour isn't a way that the tools offer.
- **The upscalers themselves have no test:** the tests use stand-ins, since a run needs the GPU.
- **Vehicles stay as they are.** They are drawn in 3D, so M6b tries drawing them at the HD size.

## Delegation

Thirty-nine tasks went to the local models: 25 on 16 December to Qwen 35B and Gemma 26B on the three
Macs, and 14 on 18 and 19 December to Qwen3.5 122B on the three Macs together.

| Outcome | Tasks |
|---|---|
| Accepted as drafted, 2 | the SHP reader's tests (6004) and the sheet (6022) |
| Edited, 23 | the formats (6001 to 6003, 6005), the upscalers and their parts (6006 to 6010, 6013, 6018, 6020), the scenes (6016, 6017, 6021), the prototype's tests (6023), the batch (6024, 6025, m6-8), the layers (m6-1, m6-2), the estimate (m6-9, m6-10) |
| Rejected or not used, 11 | tests of the upscalers (6015), the prototype (6019), the first way's sheets (m6-3, m6-4), the batch (m6-7), the list of files (m6-11, m6-12), the writers (m6-20 to m6-23) |
| Stopped, 3 | 6011 and 6012 gave no answer after 15,000 tokens and more, and went out again as 6021 and 6022; 6014 was split into three |

Another 23 drafts for the run time, which the local models wrote on their own overnight, were all
dropped: none built, and most did what the engine does already.

**Share of lines.** By `tools/llm/delegation_share.py`, 662 of the 2,082 lines of code that it counts started as
a draft (32 %), and 621 of the 2,818 lines of tests (22 %). That is far below the target of 70 %, for two
reasons. The drafts of 16 December were for art in full colour, and D-160 replaced much of that. And four
reviews changed most of what stayed.

**What went wrong most often:** offsets and sizes that were off by the padding the engine adds; tests with
sound cases but wrong expected messages; and, in the bigger modules, answers that never came.

## Independent review

The `code-reviewer` agent read the whole branch four times, each time against the engine's source.

1. **First round: changes required,** eight blocking findings. Frames of an odd size lay half a pixel off;
   the player's own colour leaked into its neighbours; the batch kept art that was made with another recipe,
   and a few broken files could stop it for good; terrain couldn't be made; the run time's design didn't fit the engine; and
   nothing said which palettes a file needs. The answer to most of them was D-160.
2. **Second round: changes required,** four. The palette's levels weren't quite the engine's; colours that
   change with the theatre were matched in one theatre alone; the sheet's wiring had no test that could
   fail; and the design missed four facts of the engine's.
3. **Third round: changes required,** one. A sprite's outline depended on how its file crops it. The sheet
   was made again after that fix, and that is the one that Wenbo has.
4. **Fourth round: approved,** with nothing blocking.

Its other findings are fixed as well, but for these: holding the failures of a broken upscaler back,
instead of marking its three files as failed, was left out, since three files that stay classic until the
next run cost little; and the edges aren't softened, which the first round asked for, since the palette has no
entry that is half transparent (D-160).

The reviewer's summary of the last round:

1. Independent review, fourth round: nothing blocks.
2. M6a makes larger SHP and TMP files in the game's own palettes, with Scale2x or Real-ESRGAN, and a sheet
   to compare the upscalers.
3. Against an independent port of the engine's loaders, 8,024 sprite frames and 1,407 enlarged templates
   (synthetic) showed no difference, and flat tiles meet exactly at x2 and x4.
4. A sprite's outline no longer depends on how its file crops it (19,200 random cases).
5. 2,888 Python tests pass with 99 % coverage; ruff and mypy --strict are clean.
6. The tests caught 165 of 175 deliberate faults; tests for five of the other ten proposed.
7. Not covered by this review: real GPU upscaler output, the Swift tool and the game itself.
8. To fix before M6b's batch: a broken upscaler goes unnoticed in chunks of one or two files.

The five tests of line 6 and the fix of line 8 are in.

### The pull requests' reviews

On 19 December 2026 each of the three pull requests was read once more by a reviewer of its own, and all three
needed changes. The branches were pushed by then, so the answers go up with those to the rest of the stack, in
pull requests of their own on top of it.

| Part | Finding | Answer |
|------|---------|--------|
| 1 | CREDITS.md gave half of the upscaler's checksum, and nobody for Scale2x | The whole checksum, and Andrea Mazzoleni |
| 1 | The terrain files of five theatres aren't among the files that git and the commit hook refuse | With M11's branch, which rewrites that hook |
| 2 | Larger tiles left gaps along the raised edges of slopes | Mended, and tested with slopes that rise each of the four ways beside their neighbours ([hd-art.md](../design/hd-art.md)). The sheet that Wenbo picked from shows flat ground only |
| 2 | A tile without HD art among larger ones opens gaps around it | M6b draws a theatre's HD ground only if every file of it is there |
| 2 | A damaged art file stopped the prototype without naming the file | Named |
| 2, 3 | The tools could write over the original game's folder, into another checkout's tracked folders, and over a job's own source | All refused before anything is written |
| 3 | A damaged picture from an upscaler that reported success counted as the art file's own fault | It counts as the upscaler's failure |
| 3 | Two runs of the batch at once would each lose what the other noted, and a run cut short between a file and its note could take an old file for a new one | The second run is refused, and the old note goes before the new file comes |
| 3 | With a limit on the files of a run, a run told to try failed files again never got past them | Forgetting the failures is a step of its own |
| 3 | A power cut could still take a file that was noted as done, since a Mac's `fsync` leaves it in the disk's own cache | `F_FULLFSYNC` |
| 3 | The memory was worked out for sheets of one size, whatever the mod sets | The mod's own size |

## Pull requests

M6a comes to 6,468 changed lines of code and tests, more than half of them tests, so it goes up as three
stacked PRs. None needs `make import`, and none changes the game.

| PR | Branch → base | Commits | Code and tests | Docs |
|----|---------------|---------|----------------|------|
| 1 | `m6a-1-formats` → `m4g-effects` | 6 | 2,119: Python 686 and its tests 1,112, Swift 319, TOML 2 | 535 |
| 2 | `m6a-2-palette-way` → part 1 | 7 | 2,777: Python 1,136 and its tests 1,641 | — |
| 3 | `m6a-3-batch-memory` → part 2 | 5 and this report's | 1,572: Python 652 and its tests 920 | this report |

The work was done on the branch `m6-hd-art`, which stays as the record; these three have its final state in
18 commits.

## What comes next

Wenbo picked on 19 December 2026 (D-162): two HD styles, natural and crisp, and the classic art, chosen by a
setting. So M6b, as `docs/design/hd-art.md` plans it:

1. the table of each file's palettes, the batch's list of jobs, and the batch, in short chunks beside the
   other work on this Mac;
2. the world's render scale (engine patch 0060) and a sprite's own scale (0061), each with its decision;
3. HD sprites, terrain and cameos, and the setting;
4. vehicles at the HD size, as a trial;
5. screenshots of player colours and edges at 100 % zoom, the memory measured at ×2 and ×4, the reviews, the
   report and the PR.

MetalFX is out, so nothing enlarges the finished picture.
