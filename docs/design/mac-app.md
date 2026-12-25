# Design: the macOS app

## Purpose

`build/YR Remaster.app` is the game without this checkout. It brings the engine, the
mods, the .NET runtime and our Metal renderer, starts with a double click, and runs from
`/Applications` in every account of the Mac that built it. It needs Apple silicon and
macOS 15, the oldest that the renderer's library loads on.

The app also holds the values and pictures that `make import` took from Wenbo's files, so
it is never distributed and never enters git ([pre-commit-hook.md](pre-commit-hook.md)). The
original archives are not in it: each account installs them once (below).

The development app of `platform/macos/dev-app.sh` is something else, a launcher for this
checkout's own build.

## What it is made of

| In `Contents/` | What | From |
|----------------|------|------|
| `Info.plist` | name, version, category, Game Mode, oldest macOS | the engine's template, completed by the script |
| `MacOS/Launcher` | starts the game | the engine's `launcher.m` |
| `MacOS/apphost-arm64` | asks for the Metal renderer, and becomes `game-host` | `platform/macos/start-game.sh` |
| `MacOS/game-host` | loads the .NET runtime and has it run `OpenRA.dll` | the engine's `apphost.c` |
| `MacOS/arm64/` | the assemblies, the .NET runtime, SDL and the other native libraries, the renderer with its shaders | `dotnet publish`, `platform/apple/metal/build.sh` |
| `Resources/mods/` | our mods, and of the engine's `common`, `common-content` and `ts` | `mods/`, `engine/mods/` |
| `Resources/` | the icon; the engine's version, authors, licence and OpenGL shaders | `packaging/artwork/`, `engine/` |

The engine's other content mods stay out: they offer downloads of game files.

## How it is built

`platform/macos/package-app.sh VERSION` (D-242):

1. `make` gets the engine when it lacks one of this checkout's patches, builds the checkout,
   and ends by checking that the imported files are the game's and not placeholders.
2. The app is put together in `build/package-app/`. Our mods take VERSION in place of
   `{DEV_VERSION}`. The test maps stay behind, as the player would find them among the
   missions, and so does their folder: the mod mounts it only where it exists.
3. Its files are opened to every account of the Mac, since the importers write theirs for
   one account alone. `tools/macos/check_app.py` then looks for what a trial run on this Mac
   would hide or not explain: a part that is missing or empty, a start script that isn't
   ours, a file that another account can't use, an archive of the original game, and code
   that isn't for Apple silicon, needs a newer macOS than the app names, or loads a library
   that the app lacks.
4. The app is signed and its signature checked.
5. Two renames put it in the place of the earlier one. When a step up to here fails, the
   earlier app keeps its place, and `build/package-app/` shows how far the new one came.
6. The earlier app is deleted. When that fails, the new one is in place all the same, and the
   script names the folder that is left to delete.

The build needs the network for what this Mac doesn't have yet: the .NET runtime that goes
into the app, from NuGet, and the engine's country database, from GitHub, each time that one
is older than 30 days. Only servers for other players read the database.

## Signing

`codesign --force --deep --sign -`: ad hoc, with no identity, entitlements or hardened
runtime. macOS runs no unsigned code on Apple silicon, and asks no more than this of an app
that was built on the same Mac. `--deep` signs every part alike, which would be wrong if one
of them needed an entitlement of its own.

The files in `Contents/MacOS` that aren't programs, our script among them, keep their
signatures in their extended attributes. Finder, `cp -R` and `ditto` copy those. After
`cp -RX` the app no longer verifies.

Signing fails for a library that was cut off, and the strict check of the signature for a
link that leads out of the app, so `check_app.py` looks for neither.

## How it starts

The launcher starts the game's host by the name `apphost-arm64`, with the mod and the
player's own arguments. In the app that is our script. It puts `Game.Platform=Metal` before
them and becomes the engine's host, `game-host` (D-240). The game restarts itself through the
launcher, so every start goes this way. It keeps the last value of a key, so
`open "YR Remaster.app" --args Game.Platform=Default` draws with OpenGL.

The host ends with the game's exit code, for which the engine needs a patch (D-243). After an
error the launcher says so and offers to open the logs.

The host lies beside the launcher, not with the assemblies, because macOS counts a program's
windows to the app only when it lies in `Contents/MacOS` itself. `lsappinfo` shows the running
game as the app, with its name and bundle, and the launcher as a program in the background.
Nobody has looked at the icon in the Dock yet.

Settings, saves, replays and the player's maps lie in the account's
`~/Library/Application Support/OpenRA/`, together with the development build's. The engine
keeps the last three in a folder for each version, because a save plays the game's orders
again and needs the rules it was made with. An app with a new VERSION therefore starts with
empty lists, and the older files stay where they are.

## Text input

SDL 2 takes text from the start of its video on a desktop, with its caret at the window's top-left corner. On
the second MacBook macOS brought up its input method's UI there whenever the window became key, and, with that
corner touching another display, the game and another app took the front in turn several times a second, and the
pointer flickered (D-262); on this Mac a watcher saw no window of that UI. So on a Mac the game takes text only
while it has the keyboard and a widget has the keyboard's focus, a text field or the hotkey entry while it waits
for a key, in the app and in the development build alike:

- the Metal graphics API stops SDL's text after SDL starts and before it makes the window;
- `MetalPlatform.CreateWindow` returns a `DesktopWindow` around the engine's window. After each frame's input it
  asks `FocusedFieldText` whether the window has the keyboard and the widget that has its focus shows. If so, it
  starts SDL's text and then places SDL's caret on that widget's bounds, in the window's points, when the focus
  moves to it, when it moves, and when the window takes the keyboard back; if not, it stops the text. With the
  text stopped while the window is away, SDL starts none of its own as the window comes back, which it would
  place at the corner. A window that loses the keyboard and takes it back within one frame's input still has it
  at the frame's end, so `DesktopWindow` watches SDL's focus events as SDL queues them and has the text started
  again with the field's place after one; it does the same after a new UI scale, which moves a field's place in
  points;
- the lobby's chat field, a skirmish's as well as a server's, takes the focus as the lobby opens, so the lobby
  takes text from then on, with SDL's caret on the field.

The iPhone and iPad keep their own rule, which raises the keyboard only for a field that a finger or a key gave
the focus ([touch-input.md](touch-input.md)); both windows derive from `SdlWindowWrapper`, which passes every
other member to the engine's window. The OpenGL fallback keeps SDL's text on from the start.

## How it finds the game's files

When the original archives are missing from the content folder ([yr-mod.md](yr-mod.md)), the
engine opens `yr-content`, its content installer. The prompt asks for the game's folder at
`~/Games/RA2` or, for every account of the Mac, at `/Users/Shared/Games/RA2`. "Advanced
Install" and then "Detect Disc or Installation" copy the archives from there. Only those that
the game needs are ticked, so the prompt says to tick the music. The main menu's "Manage
Content" opens the same installer later.

Two classes in `OpenRA.Mods.YR` adapt the engine's installer (D-241), which finds them by the
keys in `mods/yr-content/installer/origin.yaml`.

`Type: GameFolder` is `GameFolderSourceResolver`. The engine's own types look in the Windows
registry, at Steam's and GOG's records, and on discs; this one looks in folders:

| Key | Meaning |
|-----|---------|
| `Variable` | an environment variable that may hold the folder, tried first: `YR_ORIGINAL_DIR`, as for our tools. An app started from the Finder doesn't see the shell's variables. |
| `Folders` | the folders to try after it, in order. `~` is the player's home folder. |

The source is the first folder whose `IDFiles` match by SHA-1. A relative path is skipped,
because it would depend on the folder the game was started in.

`CopyWhole` is `CopyWholeSourceAction`. It copies like the engine's `Copy`, but into a folder
beside the file's place, named after the file with `.partial` added, and moves the file out
of it once the contents are on the disk. The installer and the game take any file that is
there for a whole one, so a file that isn't must not have its name.

## Edge cases

| Case | What happens |
|------|--------------|
| Imported files are missing or placeholders | The script stops, even with `ALLOW_IMPORT_PLACEHOLDERS=1` set. |
| The engine lacks one of our patches | `make` fetches and patches it anew, or the script stops. |
| A build, the check, the signing or a rename fails | The script stops, and the earlier app stays. |
| A download is due and there is no network | The same. |
| The script is cut off between the two renames, or can't undo the first when the second fails | The earlier app lies in `build/package-app/`. The next run puts it back first, and stops when it can't. |
| The script is cut off while it deletes the earlier app | The new app is in place. The next run deletes what is left, also when the new app has been moved to `/Applications` since. |
| A file of the earlier app is locked | The new app takes its place. The script then names the folder that it couldn't delete, and the next run stops until that is gone. |
| A link lies among the mods | The app gets the file that it points to. |
| Finder left information on a file of the mods | It stays behind, since `codesign` refuses it. |
| The renderer can't start | The engine writes the reason to `graphics.log` and draws with OpenGL. |
| The game restarts itself from its settings | It draws with Metal, also when the player had started it with OpenGL: the engine doesn't pass the player's arguments on. |
| The game's folder is in neither place, or holds another release | The installer names the release it looks for, and can look again. |
| The folder is there, but its files are closed to this account | The same. Files keep their permissions when they are copied, so the account that shares a folder has to open it to the others: `chmod -R a+rX /Users/Shared/Games/RA2`. |
| An installation is cut off | The file that it was copying has no name yet. The next installation starts that file over. |
| An installation fails, on a full disk for example | The engine deletes what that installation had copied, and offers to try again. |
| The game stops with an error | The launcher offers the account's `OpenRA/Logs`, where `exception-….log` has the reason. |
| The development build runs beside the app | The engine tells them apart by their versions. |
| The game loses the keyboard while a field has the focus | The text stops, and starts again with the field's place once the game has the keyboard back. |
| The game loses the keyboard and takes it back within one frame, as during a long load | SDL starts the text anew with its caret at the window's corner; the window sees SDL's focus event as it is queued and places the caret on the field again at the frame's end. |
| The UI's scale changes while a field has the focus | The caret's place is set again, in the window's new points. |
| The focused field is hidden with its parent, or moves | The text stops while the field is hidden, and follows it when it moves. |

## Playing test maps in the app

`run_test_map.py --app <app>` plays a test map in a packaged app as a new account of the Mac
would have it (D-248):

- **Its home** is a folder of its own, `build/testmaps/app-home`, made anew for each run. Its
  support folder holds links to the content that the app's installer installs, `yr`, and with
  `--hd-art` the HD art's too, and the map in the folder that the app's manifest names for the
  player's maps. It holds no settings, so the game starts from the engine's defaults.
- **Its environment** holds the home, the system's `PATH` and `TMPDIR`, and nothing else: none
  of this account's tools, `dotnet` included, reaches the app, which holds its own runtime.
  Like the Finder, it names no language.
- **The runner starts the app's launcher** from the root folder, as the Finder does, with the
  map, a window and no edge scrolling. The launcher starts the game as a task, in a process
  group of its own within the launcher's session, and shows a crash prompt when the game
  ends before it does. So the runner starts the launcher in a session of its own, stops every
  group in it, the launcher's first, and ends a run at the game's exception log rather than at
  its timeout.
- **The verdicts and pictures** come from the game, as in a checkout's run: the map's
  `lua.log`, and the pictures that its `InterfaceSteps` take (D-247), which are kept with the
  logs.

The content is linked rather than installed: the installer's check passes on Wenbo's copy, and
the files it would copy are the ones that this account's content holds, so a copy would only
cost the disk.

| Case | What happens |
|------|--------------|
| The app's game outlives its launcher | It is stopped through the launcher's session. |
| The game crashes | The launcher holds its prompt; the run ends at the exception log and fails. |
| The app is named by a relative path | The runner makes it absolute, as the app starts from the root folder. |
| The app lacks a launcher that runs, its manifest, or a folder for the player's maps | Nothing starts; the runner exits with 2. |
| The player has no content of the installer's | The same. |
| A game of the app or of a checkout already runs | The same. |

It doesn't show the Finder's start, through Launch Services, the Dock and Gatekeeper's check,
nor the installer's buttons, which M11a's rehearsal clicked with stand-ins for the archives.
Its account shares this one's user and permissions, so a content folder that another account
can't read would pass here; "Edge cases" says what the installer does then.

## The disk image for his other Macs

`platform/macos/make-dmg.sh APP CONTENT DMG` brings the game to Wenbo's other Macs with its files (D-249). The
image holds the app, a link to `/Applications` to drag it onto, `Game Files` with the account's `yr` and `yr-hd`
content, `Install Game Files.command` and `Read Me.txt`. It is compressed (`ULFO`), its volume is named after the
app, and its file system is HFS+, not hdiutil's default APFS, whose features a read-only image has no use for.

- **Signatures.** The .NET libraries in `MacOS/arm64/` keep their signatures in extended attributes, and a copy
  that leaves those out makes the app "not signed at all". The script copies with `ditto`, checks the app's
  signature before it starts, and attaches the new image read-only to check its copy too, and the installer's
  mode.
- **Only a checked image takes DMG's name.** The image is made and checked in a folder of the run's own beside
  DMG, on the same volume, which the run names as it starts. The stage it is made from, a copy of the game's
  files, is in that folder too, never in the system's temporary folder. The image moves to DMG's name by
  `mv -n` once it has passed, which leaves alone an image that another run put there first. A run that fails or
  is stopped by a signal removes its folder, after the command at hand has finished; one that a kill or a power
  cut ends leaves only that folder, with the image still attached if it was being checked (hidden from the
  Finder; `hdiutil info` lists it). Detaching is tried three times, then forced; if the volume stays attached,
  the run says where and keeps its folder.
- **Disk images.** `hdiutil` attaches the image to check it, so the script runs only on a Mac whose disk images
  work. The finished image is an ordinary file to copy. On macOS 27, hdiutil warns that its verbs are deprecated
  in favour of `diskutil image`; they still work, and the script keeps them (D-249).
- **The installer** copies `Game Files/yr` and `yr-hd` into the content folder of the account that opens it,
  through a copy beside the target that is renamed when whole. A copy that matches is left as it is, a Finder's
  `.DS_Store` aside; one that differs is kept beside it under a dated name, which it prints, to delete once the
  game runs well; and one that a run cut off is started afresh. A failed or interrupted copy leaves the earlier
  one in place, also when a signal comes between its two renames. It changes nothing while that account's game
  runs, while another run is at work, or when it is opened away from the image's `Game Files`. Its lock is a
  link to the holding run's process id, made in one step; a lock whose run is gone, killed or with its process
  id now another program's, is taken over.
- **Gatekeeper.** The app is ad hoc signed and not notarized. Copied from an image that came by AirDrop or a
  download, it carries the quarantine flag, and macOS opens it only after "Open Anyway" in Privacy & Security;
  nothing in the image takes the flag away. That path is untried (M11d's known gaps).

## Alternatives rejected

- **The Mod SDK's `packaging/macos/buildpackage.sh`,** which the plan names (D-242).
- **An engine patch for the launcher, a launcher of our own, or a script in its place**
  (D-240).
- **A folder picker, or pointing the player to `install_content.py`** (D-241).
- **Trimming the assemblies.** The engine finds traits and widgets by the names in YAML, so
  the trimmer would take out what it sees no use of.
- **The .NET installed on the Mac.** Other accounts don't have it, and an update of it could
  stop the app.
- **The original archives inside the app.** The importer and the development build need them
  in the content folder anyway.
- **An image for any Mac, a package installer, or an installer that takes the quarantine flag away**
  (D-249).

## Tests

- `tests/tools/test_package_app.py` runs the script in a small checkout. The engine's
  build, the publishing and the renderer's build are stand-ins; the Makefile, the engine's
  packaging functions, the compiler and `codesign` are real. The new app must be open to every
  account, and each way to fail before it has its place must leave the earlier one there.
- `tests/tools/test_start_game.py` starts the script by itself, through the engine's launcher,
  and with the engine's host, whose exit code must come through.
- `tests/tools/test_check_app.py` takes each part away and empties it, closes files and
  folders to other accounts, adds archives, and builds libraries for Intel, for a newer macOS,
  and ones that load each other in every way, inside the app and outside it.
- `GameFolderSourceResolverTest` covers the folders and their order, `CopyWholeSourceActionTest`
  the copying, and `ContentModSourceTest` that the content mod's keys, assembly and prompt
  agree with the two classes, and the prompt with the engine's buttons.
- `tests/tools/test_precommit_hook.py` covers that neither an app nor an archive of one is
  added or committed.
- `FocusedFieldTextTest` covers when a Mac's window takes text: no focus, a field given it with no press, a
  field that keeps it, loses it, hides, shows again or moves, a field in a panel and a panel that moves, the focus
  moving to another field, the window losing the keyboard and taking it back, with a field, without one and with a
  hidden one, and the text taken again, within one frame, with no field and while the window is away.
  `SdlWindowWrapperTest` covers a field's bounds in points with no UI scale, at larger ones, also where a float's
  ratio would miss a point, and with parts of a point. `DesktopWindowTest` covers which of SDL's events have the
  text taken again. The calls to SDL and their order have no case: the comments in `DesktopWindow` and
  `TouchWindow` say why each platform's order is what it is.
- `tests/tools/test_make_dmg.py` runs the disk image's maker and installer through `/bin/bash`, with stand-ins
  for `ditto`, `codesign`, `hdiutil`, `pgrep`, `mv` and `sleep`, so that CI runs them too. For the maker: the
  image's contents and volume name, an account without the HD art, each refusal, each check and step of `hdiutil`
  that fails, its messages, a volume busy for a moment, until forced, or for good, a signal, a kill, after which
  the game's files are only beside the image, and an image that another run put at DMG first. For the installer:
  a fresh account, a matching copy, one with a `.DS_Store`, a differing one, a link to nothing and a half-done
  copy, a copy that fails or that a signal cuts off, also between its two renames, the game running, a lock held
  by a running installer, one whose run is gone, a stale lock that another run takes first or lets go of, and no
  `Game Files` beside it. The real tools ran on the second MacBook ([M11d's report](../reports/M11d.md)).

CI runs on Linux, which has neither the compiler for a Mac nor `codesign`. There
`test_package_app.py` runs only its checks of the arguments and of `mod.config`,
`test_start_game.py` skips the engine's programs, and `test_check_app.py` every case that
reads a library. So CI covers neither the packaging, nor the app that comes out of it, nor the
reading of libraries: after a change to one of them, `pytest tests/tools` on a Mac is what
tells.

`tests/tools/test_run_test_map.py` starts the app mode against a stand-in launcher that starts
its game in a group of its own, as the engine's does: the arguments, the environment, the
folder, the verdicts, the pictures and the stop.

Only a person can judge how the game feels, the picture on a Retina screen and in full screen,
and Game Mode.
