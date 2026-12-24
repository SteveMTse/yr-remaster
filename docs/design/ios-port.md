# The iOS port (M13)

M13 makes a skirmish fully playable by touch on an iPhone and an iPad (PLAN.md, M13). It comes in
five parts, each a PR stacked on the one before:

| Part | What | Design |
|------|------|--------|
| M13a | The foundations: Retina, frame pacing, the audio session, backups, the app's life cycle, re-signing | this note |
| M13b | Touch controls | `touch-controls.md`, the scheme Wenbo approved; `touch-input.md`, how it is built |
| M13c | The adaptive UI: the iPhone's drawer, 44-point targets, the safe area, the UI scale | `adaptive-ui.md` |
| M13d | Game files installed from the Files app | this note, later |
| M13e | Frame rate and memory in a mid-game skirmish, the full skirmish on both devices, the report | this note, later |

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
```

On macOS the package builds too, so its logic is tested by `swift test`. There the last three functions do
nothing: a Mac app isn't suspended, and has no audio session.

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
marker found then is the start's to resume.

A single-player game talks to a server in the same app over a loopback socket, and iOS may take back a
suspended app's sockets (Technical Note TN2277). If that happens, the game reports its connection lost, and
the autosave is still in the Load menu. M13e checks on Wenbo's iPhone whether the connection survives long
times in the background. Loading the autosave by itself then would be code that nothing here can test.

**When the app starts** and finds the marker, it deletes the marker and loads the autosave, as the Load
menu would (`Game.CreateAndStartLocalServer` with `LoadGameSave`), at the tick after the menu's map has
loaded (`Game.OnShellmapLoaded`). The engine drops whatever was asked of its ticks before the mod loaded.
Deleting first means a save that fails to load can't trap the app in a loop. It doesn't do this when the
launch arguments start a game of their own. The game then opens on its in-game menu, as every loaded save
does (`LoadWidgetAtGameStart`), and the player goes on with Resume.

The parts, all but the host's in `OpenRA.Mods.YR`, portable and inert where nothing calls them:
- `TimeAway`, the game's side of the time away apart from the world: the save and the pause as the app
  leaves, the mark once the save is written, the return. It acts through an interface of steps and is
  tested with NUnit, as the audio session's state machine is with Swift's tests;
- the world trait `ResumableGame`, which says whether the game can be saved, takes those steps on the
  world and the files, and resumes a marked save at the start. The engine keeps its current world to
  itself, so the trait names the one on the screen, from the moment it has loaded until it is disposed;
- `InterruptedGame`, the save's and the marker's files, tested with NUnit;
- the event watch, the background time and the resume once the menu's map has loaded, in the host.

**Restoring takes time.** An OpenRA save is the game's orders. Loading one plays the game again from its
start, as fast as the device can, at five frames a second. M13's report gives the time per minute of
play on Wenbo's iPhone.

*Rejected:*
- **Saving only at `SDL_APP_DIDENTERBACKGROUND`.** By then a locked phone gives the app little time.
- **A save of the world's state.** The engine has none.
- **An engine launch argument for saves.** It would be an engine patch where a call after the menu's
  map has loaded does.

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

## Tests

| What | How |
|------|-----|
| Retina | Screenshots on the iPhone and iPad simulators and on Wenbo's iPhone, before and after |
| Frame pacing | Swift tests of the interval the presenter chooses. Then frame rates on the device, normally and in Low Power Mode, which only Wenbo can turn on |
| Backups | A Swift test on the Mac: a folder's mark, read back. On the simulator, the mark on `Documents/Content` |
| Audio session | Swift tests of the state machine. By hand on the device: sound after a timer's alarm |
| Life cycle | NUnit tests of the state machine and of the save's and the marker's files. On the simulators, driven by `simctl`: home and back (the save and its marker, the marker gone again, the game timer going on, the pause and unpause in the next save's orders), then home and ended (the next start resumes the game). Then the same on the iPhone |
| Re-signing | `resign.sh` on a copy of the device build, with the profile's renewal and the install left out. Then on Wenbo's iPhone: the app starts, its files still there |
