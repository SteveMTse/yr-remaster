# The films: Bink played by the engine (M14)

The original's films are Bink videos. The engine plays only VQA and WSA, so until M14 no film played. A mission's
film actions did nothing (`mission-player.md`), and the film keys of `[Basic]` were read but left unused
(`mission-maps.md`). Wenbo chose PLAN.md's third option on 24 December (D-230): a Bink decoder in C# in
`OpenRA.Mods.YR`, so the engine plays the films straight from his archives. Nothing is converted, and no tool is
needed on the Mac or on iOS.

The decoder is a port of FFmpeg's (`docs/CREDITS.md`). FFmpeg licenses it under the LGPL 2.1 or later, whose
section 3 lets the port carry our GPL-3.0. Nothing here comes from Wenbo's files. The decoder reads Bink 1's
revisions f to i and RDFT sound (D-232); `--check-films` fails any film that needs more, and prints verdicts only.

## The pieces

| Class (`OpenRA.Mods.YR`) | Does |
| --- | --- |
| `VideoLoaders/BinkLoader` | the `IVideoLoader`: takes a stream whose header is a Bink 1 film it can play, and declines anything else |
| `FileFormats/Bink/BinkHeader` | the header: size, frame count, picture size, frame rate, flags, sound tracks; the frame index |
| `FileFormats/Bink/BinkBitReader` | reads bits least significant first, as Bink writes them; reads past the end give zeros |
| `FileFormats/Bink/BinkTables` | FFmpeg's tables: the scan order, the 16 Huffman trees, the run patterns, the two quantizers |
| `FileFormats/Bink/BinkTree` | one of a plane's Huffman trees: which of the 16 codes, and the order of its 16 symbols |
| `FileFormats/Bink/BinkDsp` | the integer inverse DCT, the 2×2 scaling of a 16×16 block, the residue's addition |
| `FileFormats/Bink/BinkVideoDecoder` | decodes one frame's packet into its three planes, or four with alpha |
| `FileFormats/Bink/BinkAudioDecoder` | decodes one track's packets into interleaved samples |
| `FileFormats/Bink/InverseRealDft` | the inverse real DFT the sound needs |
| `FileFormats/Bink/BinkVideo` | the `IVideo`: frames as BGRA, the first track as 16-bit PCM |
| `Missions/FilmPlayer` | hands a film to the engine's players only if it plays to its end; plays films full screen in turn |
| `Missions/FilmSchedule` | when the films play and end, and what they hold: the game, until the last film that holds it ends; the radar; the screen |
| `Traits/Missions/MissionFilms` | a mission's films: the trigger actions' films, in the radar or full screen, and the won mission's two |

`mod.yaml` adds `Bink` to `VideoFormats` and `.bik` to the asset browser's film extensions.

## The picture

A frame's packet holds its planes in order: alpha first if the header's flags say so, then Y, then the two chroma
planes. Revisions h and i send V before U, and i puts 32 bits before the Y plane, and 32 more before the alpha plane
when there is one. Each plane ends on a 32-bit boundary. A plane is 8×8 blocks, row by row. Each row reads its share of
nine bundles (block types, sub-block types, colours, patterns, x and y motion, intra and inter DC, runs). A bundle reads
a new batch only once the last batch is used up. The ten block types are FFmpeg's: skip, scaled (16×16), motion, run,
residue, intra DCT, fill, inter DCT, pattern and raw.

The port keeps FFmpeg's integer arithmetic exactly, wrapping included. The inverse DCT, the residue and the
motion's additions write their results into bytes as FFmpeg's C code does: a sum past 255 wraps, and nothing is
clamped. Two frame buffers take turns. A block's motion and skip read the previous frame. The first frame has none,
so they read the frame being decoded, as FFmpeg's do. A plane is allocated in whole 16×16 blocks, so that a scaled
block in the last column or row stays inside it. A frame whose packet breaks the format (a run past its block, a
motion vector out of the plane, a bundle past its end) stops where it breaks. The planes keep what they hold, so
the picture shows the last good frame where the broken one would be.

`BinkVideo` turns the planes into BGRA with BT.601's limited-range matrix, in integer fixed point, each chroma
sample covering 2×2 pixels. The alpha plane, when there is one, is the alpha byte, else 255; the colours are
premultiplied by it, as the engine blends them. The engine's
`VideoPlayerWidget` asks for padded frames and uploads them to a texture `NextPowerOf2(Width)` by
`NextPowerOf2(Height)` in size. With padding, the frame is that size, its rows that texture's width apart (D-233).
Without padding it is `Width` by `Height`. The frame rate is the header's ratio, rounded, at least 1: the engine's
`IVideo` takes a whole number. Its players time a film's pictures by its sound at that rate, so a film with sound
whose ratio isn't whole would drift from its sound, and `--check-films` fails it.

## The sound

Each frame's packet starts with every track's part. `BinkVideo` decodes the first track whole when the film loads,
because the engine's `IVideo` hands its sound over in one piece, as `VqaVideo` does. It decodes no further track. A
track's part starts with the length in bytes of the samples it decodes to, then holds blocks, each padded to 32 bits.
That length may end inside the last block, whose samples past it are left out, since FFmpeg's demuxer times the next
part from it. FFmpeg's decoder gives whole blocks, but its players place each part by those times; the engine plays the
sound in one piece, so samples past a part's length would push the rest of the sound behind the pictures. It cuts the
samples but never sizes their buffer, which grows as blocks come. A part whose blocks fall short of it gives what they
hold, and the films' check fails its film.

A block is a spectrum. Two floats (the DC and the Nyquist terms), then a quantizer for each critical band, then the
coefficients in runs whose width the run gives. The inverse real DFT of the spectrum gives `frame_len` samples:
512, 1024 or 2048 by the sample rate, doubled for stereo, whose channels the RDFT keeps interleaved. The last
sixteenth of each block is held back and crossfaded into the start of the next. Samples become 16-bit PCM,
clamped.

Floats are fine here: the sound is played, never simulated. A DCT track makes the
film play without sound and leaves one line in the log.

## Where the films play (D-231)

| The original's | Ours |
| --- | --- |
| `Brief` of `[Basic]` | `MissionData.BriefingVideo`: the mission browser's button plays it beside the briefing's text |
| `Intro` of `[Basic]` | `MissionData.StartVideo`: full screen as the mission starts |
| `Win` of `[Basic]` | `MissionFilms.Win` on the world: full screen when the mission is won |
| `PostScore` of `[Basic]` | `MissionFilms.PostScore`: full screen right after the win film |
| `Lose` of `[Basic]` | `MissionData.LossVideo`: full screen when the mission is lost |
| `Action`, `PreMapSelect` of `[Basic]` | not played: ours has no second film as a mission starts nor a map-selection screen, where these two would play |
| trigger action `play-movie` | full screen, the game held: the engine's `Media.PlayFMVFullscreen` |
| trigger action `play-movie-in-game` | in the radar, the game going on |
| trigger action `play-movie-paused` | in the radar, the game held until the film ends |

`build_missions.py` writes the `[Basic]` films into the map's rules, each as its name in lower case with `.bik`, as
the engine's list of the archives' names spells films and finds no other case (D-235). The engine's
`MissionData` can play one film when a game ends, and the original plays two after a win, so the win's pair goes to
`MissionFilms`. It is an `IGameOver` on the world, and it starts the films after the tick that ended the game. By
then the engine's own handler has closed the game's windows and opened the game-end view, so the films play over
that view and then leave it in place. Like the engine's handler, it plays nothing after a fatal script error.

The film actions play through `MissionFilms`, which every mission's world has (`rules/campaign.yaml`). Like the win's
films, theirs reach the engine's players (`FilmPlayer`) only once each is sure to play to its end: the game's window
shows pictures, the mounted files hold the film, and `BinkLoader` takes its header. The engine's players move a film
on only as they draw it, and the full-screen one holds the game until its film ends, so a film that nothing draws,
or one nobody can read, would hold the game forever: its `PlayThen` never calls back without a video. Nothing draws
while the window is minimized, nor on the test maps' headless platform, whose window is always suspended. A film
that can't play is passed over, as every film was before M14 (D-234).

The radar's films don't go through the engine's `Media.PlayFMVInRadar`. Its player ignores a film it loaded last,
so the same film wouldn't play twice in a game, and a game held for it would stay held. `MissionFilms` loads the film
as that does, off the game's thread, and plays it in the same player. A film that comes to the radar while another
plays takes its place, and of two asked for close together the later plays, whichever loads first. The radar's player
moves its film on, and sees its end, only as it draws it, which it doesn't while the radar is hidden: in the compact
layout's closed drawer, or under the game menu. The film's sound plays on meanwhile, so a radar film ends by its
length at the latest, a second after it (`FilmSchedule.EndMargin`), and lets go of its hold then. The player calls a
film's end a tick late, for whatever film it shows by then, so an end that comes before half the film's length is
taken for the film before's, and the film ends by its length.

When the films play and end, and what they hold meanwhile, is kept by `FilmSchedule`, apart from the engine so that
its tests need no game; `MissionFilms` gives it the engine's side (`IFilmHost`). The engine's
pause isn't counted, so it counts the films that hold the game: the game stays held until the last of them ends,
the one cut short included, and a film's hold is let go whatever its load meets. The engine's two players share
one sound for their films, and each stops that sound as it starts or stops a film of its own. So a full-screen film
ends the radar's film at once as it starts, and takes over its hold, as the full-screen player holds the game
until its film ends. A radar film that loads while a full-screen film is up, or after the game's end, is passed
over. A full-screen film asked for while another is up plays after it, so that the films' order holds. When the
last full-screen film ends, the game stays held only if a radar film still holds it. The game menu holds the game
while it is open and, as it closes, puts back the pause it found, so the films let the game go only once no menu is
open; otherwise the menu would hold it again for good. When the game ends, the radar's film ends and a full-screen
film's sound stops, before the engine's handler closes the full-screen film's window without ending the film, and
plays a film of the game's end; the full-screen films still waiting are dropped. A mission's end comes a while after
its win or loss, by the clock, even while a film holds the game, so a film asked for at the win is cut there.

While a saved game loads, which it does by playing the game again from its start, no film plays: its films played as
the game was first played, and the engine's sound would play them over the loading screen, where a full-screen film
would also take the window that the load closes as it ends. The engine lets the game go as the load ends, so a game
saved while a film held it loads going on.

The mission browser plays the films of `MissionData` itself and checks them its own way: its button for the
briefing film says so when the film isn't installed, and it starts a mission without its start film if that isn't
there. A team script's film step has no class of ours: like every step without one, it stands as `NotPlayed`.

The original plays `Intro` before the briefing and `Brief` with it. The engine's mission browser shows the briefing
first and plays the start film after the player presses Play, so `Intro` comes after the briefing here.

## Content

The films' archives of both games are optional content. They form a package of their own, `films`, in
`mods/yr-content`, which both installers copy: the engine's, and `install_content.py`, which reads the same
definitions. `mods/yr/mod.yaml` mounts the archives as optional (`~`). Without them every mission plays as before,
without its films.

## Edge cases

| Case | What happens | Tested by |
| --- | --- | --- |
| Bink 2, revision b or k, a header that isn't Bink | `BinkLoader` declines; the film actions skip the film | `BinkLoaderTest` |
| A frame index that goes backwards or past the file | `BinkLoader` declines | `BinkHeaderTest` |
| A frame that breaks the format | the last good frame stays; the next frame decodes as usual | `BinkVideoDecoderTest` |
| A packet that ends early | the bits past its end read as zeros; the frame ends where its data does | `BinkBitReaderTest`, `BinkVideoDecoderTest` |
| A picture whose sides aren't multiples of 16 | the planes are allocated in whole blocks; BGRA keeps `Width` by `Height` | `BinkVideoTest` |
| An alpha plane | decoded first; it fills the alpha byte | `BinkVideoDecoderTest`, `BinkVideoTest` |
| No sound track, or several | silent; only the first track plays | `BinkVideoTest` |
| A DCT sound track | silent, one log line | `BinkVideoTest` |
| A sound part whose stated length ends inside its last block, or past its blocks | cut there; or all its blocks, and `--check-films` fails the film | `BinkAudioDecoderTest`, `CheckFilmsCommandTest` |
| A stereo part whose stated length splits a sample of the two channels | cut to whole samples, so the channels stay in place | `BinkAudioDecoderTest` |
| `Reset` mid-film | the first frame again, decoded anew | `BinkVideoTest` |
| A film named in another case than the engine's list of the archives' names spells it | named in lower case, as the list spells films (D-235) | `FilmPlayerTest`, `test_build_missions.py` |
| The films aren't installed | the film actions and `MissionFilms` pass over them; the mission browser says so, or starts without the start film | `FilmPlayerTest`, the trigger test map |
| The window is minimized, or the platform is headless | films are passed over, as nothing would draw them | `FilmPlayerTest`, the headless runs |
| A film comes to the radar while another plays | it takes that one's place, and lets go of that one's hold | `FilmScheduleTest` |
| Two radar films asked for close together | the later plays, whichever loads first; the earlier's hold is let go | `FilmScheduleTest` |
| A radar film that held the game ends, or its load fails or throws | its hold is let go; a throw is logged | `FilmScheduleTest`, for the failed load |
| The radar is hidden while its film plays: the compact layout's drawer is closed, or the game menu is open | the sound plays on; the film ends by its length, a second after it at the latest, and lets go of its hold | `FilmScheduleTest`; not run drawn |
| A radar film that held the game ends while the game menu is open | the game is let go once the menu has closed, as the menu puts back the pause it found | `FilmScheduleTest` |
| The same film twice in the radar | it plays both times: `MissionFilms` loads each anew, and compares no names | not run |
| A full-screen film starts while the radar plays a film | the radar's film ends at once, with its sound; the full-screen player holds the game in its place | `FilmScheduleTest` |
| A radar film loads under a full-screen film | passed over; a hold it took lasts until the full-screen film ends | `FilmScheduleTest` |
| Full-screen films asked for while one plays | each plays after the one before | `FilmScheduleTest` |
| The game ends during a radar film, or with full-screen films waiting | the radar's film ends before the engine's handler plays its film; the waiting films are dropped; a won mission's films play | `FilmScheduleTest` |
| The game ends while a full-screen film plays, as a mission's end comes by the clock a while after its win | the film's sound stops as the engine's handler closes its window; the film is cut there | `FilmScheduleTest`; not run drawn |
| A saved game loads | its films don't play again, full screen or in the radar | `FilmScheduleTest`; not run |
| The game is left while a radar film loads | the film is passed over; its hold goes with the game | not run |
| The player skips a full-screen film with Escape | the engine's player ends it as if it had played out: the next film plays, or the game goes on unless a radar film holds it | `FilmScheduleTest`, for the end; not run with the key |
| A radar film that starts within a tick of the last one's end | the engine's player calls the last one's end for it a tick late: that is ignored, and the film ends by its length | `FilmScheduleTest` |
| A film of the engine's own radar helper takes the place of ours | ours ends by its length at the latest; the helper's film is left alone | not run; none of our code calls the helper |

## Acceptance

PLAN.md gives M14 no criteria of its own, so these are ours:

1. Every film of both games decodes to its last frame, picture and sound, with no frame that breaks the format.
   This is checked headless over Wenbo's copy, and reported as booleans.
2. A campaign mission plays its films where the table above says: the briefing film in the mission browser, the
   start film, the win film followed by the post-score film, and the film actions during play (full screen, in the
   radar, and in the radar with the game held).
3. The films come from the content folder only. Nothing is converted and nothing goes into git.
4. Decoding keeps well inside real time on the Mac. A frame decodes in under a tenth of its time on screen.
5. CLAUDE.md §7a's bar: unit tests on synthetic streams, with ≥ 85 % line coverage of the decoder; `make check` and
   `make test` clean; the reviewer's last pass without blocking findings; pictures of a played film sent to Wenbo.

## Verification

The unit tests write their own streams with a small bit writer, and work their expected pixels and samples out from the
format's rules, by hand, or for a DCT's pixels with `BinkDsp`'s inverse DCT, which its own tests check by hand.
`--check-films` (a utility command) decodes every film that the mounted archives hold under a name the engine knows, or
the films it is given, frame by frame, to the end, and its sound whole. It prints each film's verdict, which our runs
mask, and a summary. The drawn runs play a mission's films in the game, and the pictures go to Wenbo.

## Rejected

- Converting at import time with ffmpeg into H.264 or HEVC, for a Swift decoder (PLAN.md's first option). It needs
  ffmpeg on the Mac, ties every import to Homebrew, and leaves iOS, which can't convert on the device, either
  copying converted films from a Mac or carrying an ffmpeg build.
- Converting into VQA, which the engine plays already (PLAN.md's second option). It needs ffmpeg as well as an
  encoder of our own, and VQA's 256 colours a film would make the picture worse than the original.
- FFmpeg's libraries built for the Mac and iOS, behind a C boundary. A native library on both platforms for one
  decoder, and the LGPL's relinking terms would follow it into the iOS app.
- AVFoundation, which can't decode Bink.
- Revision b, whose decoder is a second one, and revision k (D-232).
