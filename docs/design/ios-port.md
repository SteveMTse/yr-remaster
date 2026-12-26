# The iOS port (M13)

M13 makes a skirmish fully playable by touch on an iPhone and an iPad (PLAN.md, M13). It comes in
five parts, each a PR stacked on the one before:

| Part | What | Design |
|------|------|--------|
| M13a | The foundations: Retina, frame pacing, the audio session, backups, the app's life cycle, re-signing | this note |
| M13b | Touch controls | `touch-controls.md`, the scheme Wenbo approved; `touch-input.md`, how it is built |
| M13c | The adaptive UI: the iPhone's drawer, 44-point targets, the safe area, the UI scale | `adaptive-ui.md` |
| M13d | Game files installed from the Files app | this note |
| M13e | Frame rate and memory in a mid-game skirmish, the full skirmish on both devices, the report | this note |

M12's report ends with sixteen risks. M13a settles risks 1 (Retina), 11 (120 Hz), 13 (energy, in part) and 14
(backups), and the pause and audio session that M12 left to M13.

## Retina

On iOS the engine lays out and draws at one pixel per point, and the drawable is stretched two or three
times onto the screen, so text and the UI look soft. SDL measures windows, sizes and positions in
points on macOS and iOS alike, but the engine expects points only on macOS: `Platform.CurrentPlatform`
is `OSX` there and `Unknown` on iOS. That matters in three places, which engine patch 0130 makes hold
on iOS as well:

- the window's scale, the drawable's pixels over the window's points (`Sdl2PlatformWindow`'s
  constructor);
- positions of input events, which on other platforms come in pixels and are scaled down
  (`Sdl2Input.EventPosition`);
- the hardware cursor, which the engine doubles in size on dense screens where SDL measures in
  pixels: macOS scales it itself, and iOS shows none.

The scale is taken again as the window changes size (`WindowSizeChanged`) on macOS alone, where a
window can move to a display of another density. An iOS app's screen keeps its density, and the app's
window keeps its size: it is full screen, in landscape. The two workarounds for macOS's legacy
full-screen mode stay macOS-only.

Layout keeps counting in points, so nothing changes size; fonts and the UI are drawn at the screen's own
density. The world is drawn into a buffer at the artwork's resolution whatever the window's scale
(`Renderer.SetWorldRenderScale`), so its cost doesn't grow. The drawables do: about 15 MB each on
Wenbo's iPhone.

*Rejected:* reporting iOS as `OSX` would also bring the full-screen workarounds, which turn the dense
screen off, and the macOS ways of opening folders and links. MetalFX doesn't apply: nothing is drawn at
less than the screen's resolution and scaled up, except the world, whose artwork is pixel art.

## Frame pacing

The engine's frame limiter is off by default and VSync on, so the display sets the frame rate: 60 frames a
second on an iPhone, which allows more only with `CADisableMinimumFrameDurationOnPhone` in the app's
Info.plist, and 120 on a ProMotion iPad.

On iOS the Metal layer's window presenter presents each frame no sooner than a fixed interval after the
last one (`MTLCommandBuffer.present(_:afterMinimumDuration:)`):

- 1/60 of a second normally;
- 1/30 of a second in Low Power Mode, or while the device is too hot (thermal state `serious` or
  `critical`).

The presenter reads both once a second, because both can change while the game runs. When a frame
comes too soon, the next drawable is late and the engine's loop waits for it, as it waits for VSync.
The simulator's Metal has no such call, so there frames come at the pace of the Mac's display.

Why 60: at the default speed the simulation ticks 25 times a second, so frames beyond 60 only make
scrolling smoother, at up to twice the energy. Risk 11 is decided this way, not by 120 Hz.

The engine draws at least one frame per tick, so a waiting presenter also limits ticks: at 30 frames a
second, the default speed and "fast" (35 ms ticks) keep their pace, and faster speeds run slower in Low
Power Mode. Wenbo plays at the default speed (D-245).

*Rejected:*
- **The engine's own limiter** (`Graphics.CapFramerate`, `MaxFramerate`). It is a saved setting: lowering
  it for Low Power Mode would be saved with the next change in the settings menu.
- **A `CADisplayLink` that drives the frames.** The engine runs its own loop on the main thread.

## The app's Swift layer

The host calls no Apple API itself (D-257). A second Swift package, `platform/apple/services`, gives it
what it needs of iOS through a small C header, `yrservices.h`, as the Metal layer does for the renderer.
It is a framework of its own because it belongs to the app, not the renderer:

```c
int32_t yrs_exclude_from_backup(const char *path);  // 0, or the error's code
void yrs_begin_background_work(void);
void yrs_end_background_work(void);
int32_t yrs_start_audio_session(void);              // 0, or the error's code
int32_t yrs_pick_folder(char *path, int32_t capacity); // M13d: the game's files from the Files app, below
int32_t yrs_download(const char *path);
```

On macOS the package builds too, so its logic is tested by `swift test`. There the background work's two
functions and the audio session's do nothing, as a Mac app isn't suspended and has no audio session, and the
folder picker reports a cancel.

### Backups

iOS backs up `Documents/` to iCloud and to a Mac, and the game's archives are in `Documents/Content/`.
At each start, before the engine runs, the host creates that folder if it is missing and marks it as kept
out of backups (`URLResourceValues.isExcludedFromBackup`). It marks it at every start because the mark is
lost when the folder is replaced, as an install from the Files app (M13d) or Finder may do. Saves, settings
and logs stay in the backups.

### The audio session

The game's sound goes through OpenAL Soft, whose output stops when another app's audio interrupts it (a
call, an alarm, Siri) and doesn't start again by itself.

- `yrs_start_audio_session` sets iOS's default category, `soloAmbient`, so that the choice is written
  down: the silent switch mutes the game, and the game stops other apps' audio. It then makes the session
  active.
- When an interruption begins, the services layer pauses OpenAL's device.
- When the interruption ends, or the app becomes active again, it makes the session active and resumes the
  device. iOS doesn't promise to report an interruption's end.
- When the app comes back from the background, it pauses and resumes the device, which starts the output
  again. It may have stopped while iOS had the app suspended, and iOS 16 and later no longer say so (the
  interruption reason `appWasSuspended` is deprecated).
- Pausing and resuming use OpenAL Soft's `ALC_SOFT_pause_device` (`alcDevicePauseSOFT`,
  `alcDeviceResumeSOFT`), on the device of the context that the engine made current. The package declares
  these few functions in a C target of its own and links OpenAL Soft's framework on iOS.

The state machine is platform-neutral and tested on the Mac: events in (began, ended, back from the background,
active), calls to pause and resume out. iOS's notifications only feed it.

*Not handled:* a reset of iOS's media services, which would need the engine to open its sound again. It is
rare, and a known gap.

## The app's life cycle

SDL's UIKit backend turns the app's changes of state into SDL app events, which the host watches with
`SDL_AddEventWatch`. A watch runs inside UIKit's own call, so the background time is asked for before
`applicationDidEnterBackground` returns. Then `Game.RunAfterTick` passes the event to the game's loop,
which keeps running until iOS suspends the app.

**When the app leaves the screen** (`SDL_APP_WILLENTERBACKGROUND`, sent as it resigns active: Control
Center, the app switcher, the side button), in a game that the in-game menu would offer to save (one human
player, saves enabled, not a replay, and not yet won or lost) and that isn't still loading from a save:

1. The host asks for background time.
2. The game saves itself as `autosave.orasav`, a normal save that the Load menu also lists.
3. The game pauses, unless the player had paused it.
4. Once the save is written, a marker file next to it says the game may need resuming, and the host gives
   the background time back. The client learns that the server has written the save from `GameSaved`,
   through a world trait (`INotifyGameSaved`).

**When the app comes back** (`SDL_APP_DIDENTERFOREGROUND`, as it becomes active) to a game that it saved
as it left:

- The marker goes, and a save still on its way marks nothing.
- The game goes on, if the app paused it.

iOS also reports the app as becoming active when it starts. With no game left, that changes nothing: a
marker found then is the main menu's to offer.

A single-player game talks to a server in the same app over a loopback socket, and iOS may take back a
suspended app's sockets (Technical Note TN2277). If that happens, the game reports its connection lost, and
the autosave is still in the Load menu. On the iPhone 17 Pro Max it survived ten minutes of suspension, in
one run with the screen unlocked (M13e, "The life cycle on the device"). Loading the autosave by itself
after a lost connection would be code that nothing here can test.

**When the main menu opens** and finds the marker, its first entry is Continue, which names the
autosave's map (`ios-layouts.md`, "Main menu 2"; D-294, which replaced M13a's load at the app's start). A
save that can't be read, or whose map has gone, is forgotten with its marker instead. Continue deletes the
marker and loads the autosave, as the Load menu would (`Game.CreateAndStartLocalServer` with
`LoadGameSave`); deleting first means a save that fails to load can't offer itself again. Starting another
game leaves the marker, so Continue stays until that game is continued or a later game left in the
background takes its place. There is one autosave: a later game that leaves the screen even for a moment, as for
a call, saves itself over the waiting game's save, and its return takes the marker away, so the waiting game is
gone without the app's end (D-294). The Load game panel, which the menu opens, can delete or rename the autosave
while the menu waits behind it: Continue leaves the list as the panel closes, and its button looks for the save
again before it loads, showing on the card first a save that took the autosave's name (`ios-layouts.md`). The
game then opens on its in-game menu, as every loaded save does (`LoadWidgetAtGameStart`), and the player goes on
with Resume.

The parts, all but the host's in `OpenRA.Mods.YR`, portable and inert where nothing calls them:
- `TimeAway`, the game's side of the time away apart from the world: the save and the pause as the app
  leaves, the mark once the save is written, the return. It acts through an interface of steps and is
  tested with NUnit, as the audio session's state machine is with Swift's tests;
- the world trait `ResumableGame`, which says whether the game can be saved, takes those steps on the
  world and the files, finds the marked save that the main menu offers and continues it. The engine keeps
  its current world to itself, so the trait names the one on the screen, from the moment it has loaded
  until it is disposed;
- `InterruptedGame`, the save's and the marker's files, tested with NUnit;
- the event watch and the background time, in the host.

**Restoring takes time.** An OpenRA save is the game's orders. Loading one plays the game again from its
start, as fast as the device can, at five frames a second. M13's report gives the time per minute of
play on Wenbo's iPhone.

*Rejected:*
- **Saving only at `SDL_APP_DIDENTERBACKGROUND`.** By then a locked phone gives the app little time.
- **A save of the world's state.** The engine has none.
- **An engine launch argument for saves.** It would be an engine patch where a call after the menu's
  map has loaded does.

## The game's files from the Files app

An app on iOS may read only the files that the player gives it, so the game can't look for its files in
folders, as on the Mac. M13d lets the player choose the game's folder in the Files app, and installs from it
through the engine's own installer, as the Mac app does (D-241, D-289).

### What the player sees

On a start without the game's files the engine opens `yr-content`, its content installer. Its prompt, one
text for the Mac and for iOS, says where the folder goes on each. "Advanced Install", then "Detect Disc or
Installation", opens the Files app's folder picker over the installer. The folder may be on the device, in
iCloud Drive or on a drive. The installer then works as on the Mac: it tells the release by its ID files'
SHA-1, lists the packages that the release installs, and copies the ticked ones' files whole into
`Documents/Content/yr`, with their progress. The main menu's "Manage Content" opens the same installer later,
for the music or the missions.

This is the logic of `install_content.py`, from the same file: `yr-content`'s `origin.yaml` gives the
archives' names, the folder they come from and the ID file's hash, and only the identified release's
packages are copied. Each copy takes its name only once it is whole and its hash is the game's file's, as
the tool compares its copies. A run that fails deletes the files it copied.

### How

The services' two functions for it, `yrs_pick_folder` and `yrs_download`, are documented with their codes
in `yrservices.h`. Both wait, for the player or for a download, so both refuse the main thread, the game's.

- `GameFolderSourceResolver` tries its folders first, as on the Mac. Where none holds the release and the
  host has set `FolderAccess.Current`, it asks for a folder, downloads the release's ID files and checks
  them. The engine calls it on a task of its own, so the picker can wait for the player while the
  installer's screen goes on drawing. A cancel, a folder that isn't the release and any error of the host's
  count as no folder, with a line in `install.log`: the installer then says so, and "Retry" opens the picker
  again.
- `CopyWholeSourceAction` downloads each file before it copies it, and shows the file's name meanwhile. A
  download that fails stops the run before the file is written.
- Both find a file by its name in any case and download it (`FolderAccess.Fetch`). iCloud Drive may show a
  file that is only in the cloud as a hidden stand-in, `.<name>.icloud`, until it is downloaded, and knows it
  by its own name in its own case, which an iPhone's disk minds: where no file is found, the stand-in, found
  without regard to case, gives that name.
- The iOS host sets `FolderAccess.Current` to the services' two functions. On the Mac it stays unset.
- The engine found each name of a path without regard to case by listing every folder from the root, which
  an iOS app may not do above the folder that the player gives it. Engine patch 0134 takes a path that is
  there as written as it is, and resolves any other below the deepest of its directories that is, so
  nothing above the chosen folder is read.
- The picker opens the folder in place. Its access starts as the player chooses it, and lasts until the next
  choice or until the app ends. A sheet that UIKit closed without a word to the picker doesn't keep it busy:
  the next call, from the installer's "Retry", shows a new one.

| Case | What happens |
|------|--------------|
| The player cancels | The installer finds no release and offers "Retry", which opens the picker again |
| A folder that isn't the release, or holds another | The same; the installer names the release that it looks for |
| The release's folder without a file that a ticked package needs | The run stops; its copies are deleted; `install.log` names the file |
| Files only in iCloud Drive | Downloaded as the installer reaches them, which names each meanwhile; the ID file, which the detection reads, under "Searching" alone. With no network the run stops as above |
| Not enough room | The run stops as above |
| A copy that differs from the game's file, as a bad read leaves it | The run stops as above, before the copy takes its name |
| The app goes to the background while it copies | iOS suspends it, and the copy goes on when it comes back. If iOS ends the app, the next run copies that file again (D-241) |
| The files are installed already | The installer offers nothing to copy, as on the Mac |

*Rejected:*

- **A screen of our own.** The engine's installer already tells the release, shows the progress and the
  errors, and serves the Mac.
- **The picker's copy of the folder** (`asCopy`). It would copy everything in the folder, the videos
  included, and need room for all of it.
- **The app's `Documents` shown in the Files app**, to put the folder into. It would show the game's files,
  saves and logs, which the game keeps for itself.
- **A prompt for each platform.** The engine's prompt takes its text from one message; a second one would
  need a copy of `common-content`'s layout and a logic of our own, for a screen seen once.
- **The hash of every archive,** as `install_content.py`'s manifest keeps it. Those come from Wenbo's files,
  which stay out of the repo; the ID file tells the release, as for the engine and the tool.

## Re-signing

A free team's profile lasts seven days; then the app no longer starts. `platform/ios/resign.sh TEAM DEVICE
[VERSION]`:

1. renews the profile with `provision.sh`, first, since a build signs with it;
2. with VERSION, builds the app again (`build-app.sh device VERSION`, about twenty minutes), for when the
   code has changed;
3. signs the device build in `build/ios/device/` again with the newest valid profile: each framework, then
   the app, which keeps the entitlements that the build gave it. The identity is found by the SHA-1 of the
   profile's certificate, so nothing prints whose it is;
4. installs the build over the old app, which keeps the app's data, the game's files included.

Renewing the profile needs the Mac unlocked, because Xcode keeps the account's credentials in the keychain.

*Rejected:* building again every week, which takes twenty minutes where signing takes one, and gains
nothing while the code hasn't changed.

## On the devices (M13e)

M13e measures the game on Wenbo's iPhone and iPad and plays a skirmish there by touch. On 24 December he asked for
tests to do the playing for him, so each run is an XCUITest that `device-test.sh` starts. His part is to connect
the devices and leave them unlocked, with Auto-Lock set to Never: the life-cycle check leaves a device alone for ten
minutes, and the script refuses a locked one.

The script keeps aside what a test changes of the game's files (the settings, the skirmish lobby, the autosave and
its mark) and lets each copy go once it is back. A game that a test plays saves itself whenever the app leaves the
screen, for the test's own trip to the background or for a call, an alert or Control Center over the game, so every
test keeps the autosave and its mark, and ends the app after it without that save (`GameTestCase`): left running, its
game would save itself over the autosave that the script had put back, the next time the app left the screen. The
main menu offers a game that the player left in the background as its first entry, Continue, which moves the entries
that the lobby's two tap: they refuse to run while a game is marked, as the script can't take a mark away on a
device. The copies go to `~/Library/Application Support/yr-remaster/device-test-kept/`, under each file's path in
the game's container:
outside any checkout, which removing a worktree would delete with its ignored files, and in a folder for each device,
named by its model, or a simulator's name, and a hash of its identifier, which stays the same whether the run names
the device or gives its identifier. No run empties that folder: a file that a run couldn't put back stays there, the
only copy of the player's own, and so does every file of a run stopped during its test, whose game may still be
running and would save itself over what was put back; the run fails, and the next run on that device refuses to start
until they have been copied back. One gap is known: a test whose runner dies, which iOS may end for memory as it runs
in the background throughout, or whose device drops its connection, ends without the teardown that ends the app, and
the files go back all the same; a look at the device's processes before the put-back would close it. The copies are
made in a `.partial` folder that becomes the kept one once all are made and written to the disk, so that a run cut
short as it copies, or by a power cut, leaves nothing to mistake for the only copies.

On a device the script tells a file that isn't there from a copy that failed by a listing of the game's Documents,
read before the run (`devicectl device info files`). The listing names each file by its path below Documents, its
folders' files too, as on Wenbo's iPhone on 24 December: `settings.yaml`, `Content/yr/<archive>`, `Logs/lua.log`. A
file that the listing missed would go unkept and the test would write over it, so the script first requires the
game's content in `Content/yr`, which every run needs, and changes nothing without it.

### Frame rate and memory

The scene is `perf-skirmish`, the renderers' benchmark (D-027): four AIs build from their corners on rich purses and
fight while the camera tours the map, and the game ends by itself at tick 18000, after 12 minutes. Its first three
minutes are the early game, minutes 5 to 8 the mid-game that PLAN names, and its last three the late game.

The run uses the engine's benchmark mode (`Launch.Benchmark`): at the game's end the engine writes each of its
performance series by tick (`render`, `tick_time` and the rest) and quits. Those are times on the CPU. What a player
sees is the frame rate after the presenter's pacing, and what makes iOS end an app is its memory, so the host adds
both:

- **The host's log.** While `Launch.Benchmark` is among the launch arguments, the host writes `<prefix>device.csv`
  beside the engine's series, one line a second: the frames that the engine drew in that second (it counts them in
  `Game.RenderFrame`), the app's footprint, the memory left to it before iOS ends it, the thermal state and Low
  Power Mode. Each line is flushed as it is written, so a run that iOS ends still leaves its numbers.
- **`yrs_read_device_load`**, in the Swift services, reads the footprint (`phys_footprint`, the number that iOS holds
  against an app's limit), the memory left (`os_proc_available_memory`), the thermal state and Low Power Mode, as
  plain C numbers (D-014). The host's log reads it once a second, on a thread of its own.
- **`device-test.sh TEAM DEVICE PerformanceTests`** puts the map into the game's folder of maps, starts it with the
  benchmark on and the device's own UI scale, waits until the game has quit, and copies the series back into
  `build/perf/ios/`, each run named after the test, the device's model (not the name its owner gave it) and the
  run's start. `tools/perf/device_summary.py` prints each window's frames a second (median, 5th percentile, lowest),
  the footprint's peak against the limit, the seconds spent hot or in Low Power Mode, and the engine's render and
  tick times. The test keeps a screen in each window, so a window's lowest second may be the screen's.

A test can't switch Low Power Mode, so the log records whether it was on; one run with it on, switched by Wenbo,
shows the cap of 30 frames.

*Rejected:*
- **Instruments (`xctrace`)**: a trace for each run, read by hand, where a CSV goes straight into the report.
- **`XCTMemoryMetric` around the run**: memory alone, without the frame rate.
- **The engine's performance text** (`Debug.PerfText`): on the screen only.
- **A count in the Metal presenter**: the engine already counts the frames it draws, and the presenter shows each.

### A skirmish by touch

`touch-skirmish`, a test map, holds a short skirmish: the player's MCV and a purse, and an enemy's reactor on the
same screen, with no AI and with build times cut short. `SkirmishTests` plays it with fingers alone, as M13b's touch
test plays its cases, through an iPhone's drawer and an iPad's sidebar:

1. two taps on the MCV select it and deploy it;
2. the sidebar builds a power plant and barracks, and a tap places each;
3. a tap selects the barracks and a tap on open ground sets their rally point; the infantry tab trains five
   soldiers, who gather there;
4. the app goes to the background for half a minute and comes back, as when a call comes in;
5. a box that a finger draws selects the soldiers, and a tap on the reactor sends them against it;
6. the reactor falls and the game declares the victory.

The map's script writes each step's verdict to `lua.log`, which `device-test.sh` reads back, as for the touch test.
The points reach 290 points right of the screen's centre, clear of an iPhone Pro Max's drawer rail and of an iPad's
sidebar; on a narrower screen, such as a closed iPhone Duo's, the test skips itself. The checks allow for a
building's footprint around the tapped cell. Played once on the Mac by orders in place of taps, a check of the map
that isn't kept, the steps pass, and the reactor falls 20 seconds after the order.

The fourth step makes the game save itself as the app leaves the screen, over the player's autosave, which the
script keeps aside with its mark, as for every test.

*Rejected:* a skirmish against an AI. Its moves differ from game to game, so taps planned ahead miss, and beating it
takes far longer than a test should.

### The life cycle on the device

M13a left three checks for the devices: whether the game's loopback connection survives a long time in the
background, how long a restore takes, and an interruption. `LifecycleTests` plays the benchmark map for four
minutes, sends the app to the background for ten, brings it back for one, then sends it away again and ends it
there, as iOS ends a suspended app. The next start opens on the main menu, whose first entry, Continue, offers the
autosave (D-294): the test taps the preview's button, and a screen every ten seconds, named by the seconds since the
launch, shows when the restore ends.

The host's log stops while iOS suspends the app. Under `xcodebuild test-without-building` on the iPhone 17 Pro Max
and the iPad Pro 11-inch (M4), iOS didn't suspend it: the log went on through the ten minutes without a frame. The
paused game ticked on all the same, as its tick counts the orders of the game's server, which a pause doesn't stop
(D-290). `device_summary.py` reports each stretch away: a gap in the log, or over five seconds without a frame in
which the game ticked on at half its speed or more, which a game that hangs or loads doesn't. It gives the game's
tick as the app left, as it came back and 30 seconds after the return, and leaves the stretch, the line before it
and the first line back out of the frame rates. A stretch that the log ends in, as the app's end in the background
ends it, has no return to report. The tick stands still after the return if the connection was lost, and plays on
only for the few ticks whose orders the game already had. The game went on if the log goes on for those 30 seconds
and the game played at least half its speed in them; `device-test.sh TEAM DEVICE LifecycleTests` fails otherwise
(`--require-return`). Only a suspension puts the connection at risk, so under Xcode a pass shows the game going on
after a time away, not after a suspension, and the summary marks such a stretch as not suspended.

M13e checked the suspension itself once, without Xcode: devicectl alone launched the game on the benchmark map,
brought Settings to the front for ten minutes, brought the game back for one and ended it, with the player's
settings, autosave and mark kept aside as `device-test.sh` keeps them. iOS suspended the game, its log stopping for
599.8 seconds, and the same process came back. In the 30 seconds after the return the game played 750 ticks, its
full speed: the connection survived. The iPhone stayed unlocked, as its Auto-Lock is off for the tests, so a
suspension with the screen locked wasn't tried. Its steps, for a run again (DEVICE as for `device-test.sh`, APP the
app's bundle ID from `app_bundle_id`, PREFIX a run's name ending in "-", and PID the process that the launch gives):

```sh
# First, as device-test.sh does: keep the player's Documents/settings.yaml and Documents/Saves/yr/<version>/
# autosave.orasav and autosave.resume aside with devicectl device copy from, and copy the benchmark map to
# Documents/maps/yr/<version>/perf-skirmish with devicectl device copy to.
xcrun devicectl device process launch --device DEVICE --terminate-existing APP --app-arg=Launch.Map=perf-skirmish \
	--app-arg=Launch.Benchmark=PREFIX --app-arg=Game.IntroductionPromptVersion=1 \
	--app-arg=Debug.SystemInformationVersionPrompt=6 --app-arg=Debug.SendSystemInformation=False
sleep 240
xcrun devicectl device process launch --device DEVICE com.apple.Preferences  # Settings to the front
sleep 600
xcrun devicectl device process launch --device DEVICE APP  # the same process back, as its PID shows
sleep 60
xcrun devicectl device process terminate --device DEVICE --pid PID
# Then copy Documents/Logs/PREFIXdevice.csv back, empty the map's map.yaml, put the kept files back, and run
# python3 tools/perf/device_summary.py PREFIX --logs <folder> --require-return.
```

As the menu's Continue begins to resume the save, the game writes a line in that start's `debug.log`
(`PendingResume`), and another once the save has loaded (`INotifyGameLoaded`), with the game's tick, the milliseconds
since the engine's start (the launch from there until the game plays, the menu's time before the tap included) and
those since its load began (the restore's own time). Every start writes `debug.log` anew, so the second line is there
only if that start resumed the game, and the script fails without it, saying whether the restore began and hadn't
finished within the test's four minutes, whose end waits for the log's five-second flush, or didn't begin. `lua.log`
wouldn't do: the engine writes it anew only for a map with a script, which the menu isn't, so a start that didn't
resume would leave the first start's in place. A resume whose load never ends, as when its server fails, is
forgotten when the menu's map loads again, which happens before the menu can continue a game and otherwise only after
a game; a later save of the same map, loaded from the Load menu, gives no line.

The interruption is the skirmish's fourth step. A test can't place a call, and to the app a call is what the home
button is: it resigns active.

## Tests

| What | How |
|------|-----|
| Retina | Screenshots on the iPhone and iPad simulators and on Wenbo's iPhone, before and after |
| Frame pacing | Swift tests of the interval the presenter chooses. Then frame rates on the device, normally and in Low Power Mode, which only Wenbo can turn on |
| Backups | A Swift test on the Mac: a folder's mark, read back. On the simulator, the mark on `Documents/Content` |
| Audio session | Swift tests of the state machine. By hand on the device: sound after a timer's alarm |
| Life cycle | NUnit tests of the state machine and of the save's and the marker's files. On the simulators, driven by `simctl`: home and back (the save and its marker, the marker gone again, the game timer going on, the pause and unpause in the next save's orders), then home and ended (the next start resumed the game, which since D-294 the main menu offers as Continue). Then the same on the iPhone |
| Re-signing | `resign.sh` on a copy of the device build, with the profile's renewal and the install left out. Then on Wenbo's iPhone: the app starts, its files still there |
| The Files app | NUnit tests of the resolver with a stand-in for the host: the picker after the folders, a cancel, a folder that isn't the release, a host that fails, the ID files downloaded before they are read, also from a hidden stand-in by the name in its own case; of the action: each file downloaded before it is copied, also from a stand-in, and named meanwhile; both inside a folder that can't be listed. CI's Linux job runs them on a disk that minds case, as an iPhone's does and the Mac's doesn't; they ran so here on a disk image too. Swift tests of a download on the Mac. `ImportTests` on Wenbo's iPhone and iPad, below: the game without the archives that the import installs, a cancel, an empty folder, and the game's archives chosen in the Files app, copied byte for byte, and the game started with them, its last screen kept; then the game started once loads `yr`. On the simulators the same steps, not yet run: the simulators hang until a restart of the Mac |
| Frame rate and memory | Swift tests of `yrs_read_device_load` on the Mac; pytest for `device_summary.py`; `PerformanceTests` on Wenbo's iPhone and iPad |
| A skirmish by touch | `SkirmishTests` on Wenbo's iPhone and iPad, judged by the map's verdicts; the steps played once by orders on the Mac first |
| Life cycle on the devices | pytest for the stretches away in `device_summary.py`; `LifecycleTests` on Wenbo's iPhone and iPad, judged by the return in the log and the restore's line in `debug.log`; NUnit for `PendingResume`; a suspension once, without Xcode, by devicectl alone |

### The import's test on a device

An iOS app's files can't be removed one by one from a Mac: `devicectl`'s removal empties the app's whole container
(D-281). Nor can `devicectl` reach the Files app's own storage, "On My iPhone". `device-test.sh` therefore builds
the import's stage from the two containers that it can write (D-304):

- **The game's files.** The installer asks for the game's files when a file that a required package tests for is
  missing. The script keeps the game's `Documents` in its kept folder, all but those archives, which it reads from
  `yr-content`'s `mod.yaml`, and checks each copy's size against the device's listing. It then copies them back as
  the game's whole `Documents`, with the removal, and checks the listing again. Before it keeps anything, the game's
  folder must hold each archive at the device's size, as the archives come back from there alone; just before the
  removal, the listing must still show what was kept, in case a game left running has saved since. The optional
  packages' archives stay, so the import installs the required ones, which the installer ticks. After the test,
  each archive comes back to the Mac and is compared byte for byte with the game's folder; one that isn't the
  game's own is copied over from that folder. A run that stops in between leaves the kept `Documents`: the next run
  refuses to start, and prints the copies that put them back. One that stops before the copy that empties
  `Documents` has changed nothing of the game's, and puts nothing back over files that may be newer.
  `tools/ios/import_stage.py` decides what is kept, an entry of `Documents` in one copy unless an archive lies below
  it, and makes these comparisons. Each run copies about 150 MB of the game's files to the Mac and back on Wenbo's
  devices, the optional packages' archives among them, and `devicectl` keeps their dates.
- **The folder to choose.** The test's two folders, one with those archives and an empty one, go into the
  `Documents` of the app that runs the tests. The Files app shows them there, among the device's own folders,
  once that app's `Info.plist` has `UIFileSharingEnabled` and `LSSupportsOpeningDocumentsInPlace`. Xcode makes
  the app from a template of its own and takes none of the project's keys for it. So the script adds the keys to
  the built app and signs it again, with the identity and entitlements that Xcode signed it with. It installs
  the app before Xcode does, which keeps the app's data, and empties it after the test. `devicectl` refuses to
  copy an empty folder to where nothing is yet, so the empty one holds a hidden file, which the Files app doesn't
  show.
- **The picker.** On an iPad, and on a Max iPhone in landscape, the picker lists its places in a sidebar, which may
  list the device's own storage below its first screenful; elsewhere they are under Browse. The test scrolls a list
  half a screen at a time until it shows what it opens, holding each drag still at its end so that the list doesn't
  coast past it.
- **Afterwards.** The copy with the removal brought `Content` back without the mark that keeps it out of the
  device's backups, which the game sets as it starts. So the script starts the game once, which also says on its
  console that it loads `yr`, with all of its files. That the test's own last taps reached the main menu is judged
  from the screen that it keeps last, as the game draws its menus without elements that XCUITest could read.
- On a simulator the same steps are plain copies in its containers, and nothing is started afterwards.

*Rejected:*

- **The game's `Documents` shown in the Files app**, rejected for players (D-289). A build for the test alone
  would test an app that players don't have.
- **A launch argument for a second support folder.** It would leave a second copy of the archives on the device,
  where nothing can remove it.
- **Uninstalling the game.** On 23 December iOS took its trust in the developer away with the developer's last app
  on the device, and only Wenbo can give it back.
- **An app of our own for the folders.** A free team registers only a few app IDs a week.
- **iCloud Drive.** It would upload the game's files.
- **The whole game folder as the test's.** 1.8 GB a run, where the import reads 629 MB of it.
