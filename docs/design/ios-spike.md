# Design: the iOS feasibility spike (M12)

## Purpose

M12 answers one question before M13 builds the real port: can the engine and the `yr` mod
run on iOS at all? Done means, on the iPad simulator, the iPhone simulator and one of
Wenbo's devices: the main menu renders, a skirmish map loads, and units move when ordered.
The report adds measured frame rates, memory and a go/no-go (PLAN.md, M12).

This is a spike. It proves the runtime, the native libraries and the renderer. Touch
controls, the adaptive UI, the content import screen and the polish belong to M13. Wenbo
moved M12 forward beside the campaigns on 22 December (D-250).

## The toolchain

- **Xcode 27.3**, picked with `DEVELOPER_DIR` in each command, never system-wide with
  `xcode-select` (as `platform/apple/metal/build.sh` already does). Its first-launch
  components need an administrator, so Wenbo installs them.
- **.NET 10 SDK 10.0.405 with the iOS workload set 10.0.405.2** (iOS 27.3.10074, made for
  Xcode 27.3). .NET 6 can't build for iOS any more: its iOS workload stops at Xcode 14.
  .NET 10 runs iOS apps on Mono, with ahead-of-time compilation and the interpreter as a
  fallback, which is the approach this note builds on. .NET 11 moved iOS to CoreCLR, new in
  that release (D-251). The SDK lives beside 6.0 in `~/.dotnet`. The repository's
  `global.json` keeps the Mac build on 6.0, and `platform/ios/global.json` picks 10.0 for
  the iOS host alone.
- The iOS 27.2 simulator runtime is already on this Mac. The app asks for iOS 18, the
  oldest that the Metal renderer's Swift package supports.
- **CMake** from Homebrew, for the native libraries' own builds.

## How the app is put together

```
platform/ios/
  YRHost/            the app: a net10.0-ios project, its Main, the native-library resolver, Info.plist
  native/            scripts that build the native libraries as xcframeworks, and the helper all share
  build-app.sh       builds the engine, the libraries and the app for the simulator or a device
  run-simulator.sh   installs and starts the app in a simulator, with Wenbo's content copied in
  provision.sh       has Xcode register the app with a team and make its profile, for a device
  device-test.sh     plays M12's unit order on a device with XCUITest (DeviceTests.swift)
  xcode-project.sh   writes the Xcode projects of the two scripts above
  global.json        the .NET SDK that builds the app
platform/apple/
  game-data.sh       stages the game's files, for the Mac app and the iOS app alike
```

**Managed code.** The host references the engine's and our mod's assemblies as `make` built
them in `engine/bin`: the same IL that the Mac runs, for `net6.0`. A `net10.0` app may
reference `net6.0` libraries. So the engine is built once, by the toolchain that every
other milestone uses, and the iOS build only adds the host. Assemblies that .NET 10 itself
provides (`System.Text.Json` and its kin) come from the framework.

**Startup.** iOS starts the app through UIKit, and SDL has to own UIKit's application
delegate. So the host's `Main` installs the native-library resolver (below), since
`SDL_UIKitRunApp` is already a call into SDL, and calls it: SDL runs UIKit and calls back
into the host once the application has launched. The callback, a static method marked
`MonoPInvokeCallback` as Mono's ahead-of-time compiler requires for calls from native
code, then:

1. writes a fatal error to the exception log, as the engine's launcher does;
2. makes `Documents/` the support folder before anything is logged, so that an error of
   the steps below lands there too (the engine then refuses `Engine.SupportDir` among the
   launch arguments);
3. registers the assemblies that the host has built in (engine patch 0120, below);
4. runs `Game.InitializeAndRun` with `Game.Mod=yr`, `Game.Platform=Metal`, the two
   settings below, and then the arguments that the app was launched with, which take
   precedence. .NET's iOS runtime hands `Main` only
   those given as `--app-arg=VALUE`, so `run-simulator.sh` passes settings such as
   `Game.UseClassicMouseStyle=True` in that form. The engine folder and the mods' folder
   default to the folder of the assemblies, which is the app bundle.

The host calls no Apple API itself (D-257): .NET gives it `Documents/`
(`Environment.SpecialFolder.MyDocuments`) and the app's own folder, which holds the
frameworks, and SDL gives it the screen's size.

The two settings:
- `Graphics.FullscreenSize`, the screen's size in points, landscape. The app runs in
  landscape only, but iOS turns its scene only once the scene is active, and until then
  SDL reports the portrait size, which the engine's window would keep for good. The host
  starts SDL's video to ask it; the engine starts it again later and finds it running.
- `Game.ViewportEdgeScroll=False`. A touch screen has no pointer that hovers: SDL leaves
  the mouse where the last touch was, at first in the top-left corner, and the engine
  would scroll the map toward that edge for as long as the mouse stays there.

The engine's loop then runs on the main thread inside that callback, and SDL's event pump
lets UIKit run between frames, the way SDL's games on iOS work. When the game ends, the
host ends the process: SDL would keep the app running with nothing left on the screen.

**Files.** The app bundle is the engine folder. It holds the assemblies, the native
frameworks, the Metal shaders (`yrmetal/*.metal`, compiled at startup as on the Mac,
D-020), the engine's `VERSION`, `AUTHORS`, `COPYING`, `global mix database.dat`, IP2Location's
country database and the OpenGL renderer's `glsl/`, and
`mods/`: our `yr` and `ra2`, and the engine's `common`, `common-content` and `ts`, as the
Mac app copies them (design/mac-app.md). Like the Mac app, it holds the files that
`make import` wrote from Wenbo's game, so it is built only in the git-ignored `build/` and
installed only on his own simulators and devices. The original archives are not in it,
and neither are the test maps: the mod mounts their folder only where it exists.
`Documents/` is the support folder: settings, logs, replays, and `Content/yr/`, the
archives that `run-simulator.sh` copies there from the installed content, with
`Content/yr-hd/` when the Mac has the larger artwork. On a device, Finder's file sharing
copies them in (`UIFileSharingEnabled`). iOS backs up `Documents/` to iCloud and to a Mac
by default, the content with it: a build for longer use keeps `Content/` out of backups
(`NSURLIsExcludedFromBackupKey`, a Foundation call, so the Swift layer's: D-257), M13.

## Managed code without a JIT

iOS lets no app make executable code at run time. So Mono compiles every assembly ahead of
time for the device (`MtouchInterpreter=-all`: all assemblies compiled ahead of time, the
interpreter enabled for whatever needs code made at run time), and the app is not trimmed
(`MtouchLink=None`): OpenRA creates its traits by reflection, from names in YAML, and a
trimmer can't see those uses. The simulator is less strict: Mono may compile code there at
run time. That is why the device is part of the acceptance.

What the scan of the engine and of our three assemblies found, with how iOS copes:

| What | Where | When it runs | On iOS |
|------|-------|--------------|--------|
| `DynamicMethod` with `ILGenerator` | `Sync.cs`: a hash function for each type with synced fields | its first hash, then every tick | the interpreter runs the emitted IL; the cost per tick is measured on the device |
| `Expression.Compile` | `VariableExpression.cs`: conditions in the rules | once per expression at load, evaluated often | runs through the interpreter |
| `Expression.Compile` | `SyncReport.cs` | only for a desync report | the same |
| `AssemblyLoader` and `Assembly.LoadFile` | `ObjectCreator`: the mod's `Assemblies:`; `Game.CreatePlatform`: the renderer | startup | replaced by the built-in map, patch 0120 |
| calls from native code | Eluant: Lua's allocator, C functions and finalizers; the SDL startup callback | Lua: each map and mission script | Eluant hands Lua delegates of instance methods; Mono needs a wrapper for each, made ahead of time or by the interpreter; not yet run: no map that the spike played runs Lua, and the first mission played on iOS checks it (M13) |
| `Process.Start` | `Platform.GetCurrentPlatform` (`uname`), links, restarts | startup; a click | iOS refuses it. The `uname` call is caught and the platform is reported as unknown; the others run only on a click that the spike doesn't make |
| reflection over generic types | `FieldLoader`, `ObjectCreator`, `TypeDictionary` | rules load | what the compiler didn't see ahead of time goes to the interpreter |
| `FileSystemWatcher` | `MapCache`: each map folder | mod load | iOS has none; patch 0121 lets a folder show the maps it holds at startup (D-255) |
| `GCSettings.LargeObjectHeapCompactionMode` | `Game.StartGame` | each map's load | Mono can't compact that heap; patch 0122 runs the collection without it (D-256) |

The last two showed up only when the game ran: both setters throw
`PlatformNotSupportedException` on iOS. Our `OpenRA.Mods.RA2`, `OpenRA.Mods.YR` and
`OpenRA.Platforms.Metal` use none of these.

If the interpreter turns out too slow for `Sync.cs`, M13 can give `Sync` a path without
emitted code. If Eluant's callbacks fail on the device, the fix is a build of Eluant (MIT)
with static callbacks. Neither is done before the device shows the need.

### Engine patch 0120: assemblies built into the host

`ObjectCreator` loads each file that a mod's `Assemblies:` names from the engine's `bin`
folder through a load context of its own, and `Game.CreatePlatform` loads
`OpenRA.Platforms.<Name>.dll` the same way. On iOS the code of an assembly exists only if
it was compiled into the app, and the app's assemblies are already loaded in the default
context. So a host may give the engine a map from those file names to its own assemblies:

```csharp
namespace OpenRA
{
	public static class Platform
	{
		/// <summary>
		/// The assemblies that the host has built in, by the file names that mods and renderers
		/// are known by. A host that runs no code loaded from files, such as iOS, sets this before
		/// the game starts. Null, the default, loads them from <see cref="BinDir"/>.
		/// </summary>
		public static IReadOnlyDictionary<string, Assembly> BuiltInAssemblies { get; set; }
	}
}
```

When the map is set, `ObjectCreator` and `Game.CreatePlatform` take each assembly from it
and read no file. A name that the map lacks stops the game with a `FileNotFoundException`
that names the file, as a missing file does today. Unset, nothing changes. The patch is a
few lines in three files, written to upstream's standard (D-252).

Rejected:
- **A load context that finds the app's assemblies.** It would load each a second time,
  beside the copy already in the default context, which is what `ObjectCreator`'s comment
  warns of, and Mono on iOS finds ahead-of-time code only for the default context's.
- **The host replacing `ObjectCreator`.** The engine creates it inside `ModData`; replacing it
  means a larger patch, or a copy of the engine's mod loading in the host.
- **A list of the assemblies in the engine.** Which assemblies a host builds in is the host's
  business; the engine needs only to ask.

Tests (`OpenRA.Mods.YR.Tests/BuiltInAssembliesTest.cs`), on the Mac: a renderer and a mod's
assembly come from the map, the very `Assembly` objects given, though no such file exists
in `bin`; a name the map lacks names the file in its exception; and with no map, the
renderer still loads from `bin`.

## Native libraries

| `DllImport` name | Used by | Framework in the app | Built from |
|------------------|---------|----------------------|------------|
| `SDL2` | `SDL2-CS.dll` | `SDL2.framework` | below, "UIKit's scene life cycle" |
| `soft_oal` | `OpenAL-CS.dll` | `soft_oal.framework` | OpenAL Soft 1.23.1 |
| `freetype6` | `OpenRA.Platforms.Default.dll` | `freetype6.framework` | FreeType 2.13.0 |
| `lua51` | `Eluant.dll` | `lua51.framework` | Lua 5.1.5 |
| `yrmetal` | `OpenRA.Platforms.Metal.dll` | `yrmetal.framework` | `platform/apple/metal` |
| `libX11`, `user32.dll` | `OpenRA.Platforms.Default.dll` | none | called only on Linux and Windows |

The versions are those of the libraries that the Mac build runs. The scripts in
`platform/ios/native/` download each library's source release into `build/ios/native/`
(the SDL script two, SDL 3's and sdl2-compat's; the Metal layer comes from this
repository), check each one's SHA-256 against the one pinned in the script, build it for
`ios-arm64` and `ios-arm64-simulator`, and join both into an `.xcframework` with
`xcodebuild -create-xcframework`.

Each library is a **dynamic framework** named after its `DllImport` name, embedded in the
app. A resolver that the host installs on each assembly with such imports maps a name to
`<app>/Frameworks/<name>.framework/<name>` (D-253). Rejected: static libraries with
`__Internal`. The linker then has to keep every symbol that only a P/Invoke names, though
the iOS build strips what it sees no use for, and the Swift layer needs the Swift
runtime's link flags on the host's link line. Frameworks keep each library as on the Mac:
one binary that exports its API.

## UIKit's scene life cycle

An app built with the iOS 27 SDK must run UIKit's scene-based life cycle, or it fails to
launch (Apple's TN3187). SDL 2, the Mac's 2.32.0 included, runs the older one and is only
maintained now. SDL 3 runs scenes since 3.4.0, and its later releases fix more of iOS 27:
3.4.20 the window's orientation and the keyboard's focus. Two ways keep the engine's SDL 2
API, which `SDL2-CS` binds:

- **Plan: SDL 3 under sdl2-compat**, SDL's own implementation of the SDL 2 API on SDL 3,
  as `SDL2.framework`, with `SDL3.framework` beside it. Its release had never been built
  for iOS: its CMake links AppKit, it includes desktop OpenGL's headers, two of its
  iOS-only declarations don't compile, and it looks for SDL 3 only where a Mac keeps
  frameworks. `platform/ios/native/patches/sdl2-compat-ios.patch` fixes all five in a few
  lines each, of the kind upstream takes, and later iOS fixes come with SDL 3. The app's
  `Info.plist` names SDL 3's scene delegate in a scene manifest, which .NET's iOS SDK
  requires of an app built with the iOS 27 SDK (error MT7199).
- **Fallback: SDL 2 with SDL 3's scene support backported**, about 240 lines in two of its
  UIKit files. It keeps one library at the Mac's version, but every later iOS fix would be
  ours to backport.

The spike builds the plan first and keeps it if the engine runs on it; DECISIONS records
the outcome. Moving the engine itself to SDL 3 would change engine code beyond a small
patch, so it is Wenbo's call and not part of the spike.

## Graphics

Plan A is M2b's Metal renderer. Its Swift package already declares iOS 18 and draws into
the `UIView` that `SDL_Metal_CreateView` makes. The C# side asks SDL for a Metal window and
needs nothing of macOS. `platform/ios/native/build-yrmetal.sh` builds the package's
library for the device and the simulator. Plan B, only if Plan A is blocked, would be SDL
with OpenGL ES 3 or ANGLE. The report says which one runs.

The engine lays out and renders at one pixel per point, and the drawable, two or three
pixels per point, takes the frame scaled up. The engine treats a window as high-density
only where its platform is macOS; on iOS its platform is unknown. Rendering at the screen's
own density needs the engine's SDL window to take the drawable's size as it does on the
Mac: a small engine patch for M13, which also sets the UI scale.

## Building

`build-app.sh` builds the app from scratch each time (D-258). .NET's iOS SDK judges by file
dates what it needn't build again, and the engine's assemblies in `engine/bin` don't keep to
them: `make check` puts the engine's Debug build there, and `make` puts the Release build
back with its older dates. The first signed device build, made on top of an earlier one,
held a module compiled ahead of time against the Debug `OpenRA.Game` beside modules compiled
against the Release one, and Mono aborted as it started, as its check of the assemblies a
module was compiled against requires. The output and the SDK's stamps of what it has signed,
in `YRHost/obj`, go together: with the output gone and the stamps kept, the SDK copies its
runtime's libraries back with their old dates, takes them for signed, and iOS kills the app
as it loads the first one. The script also checks each library's own signature after a build
(`codesign --deep` doesn't look at libraries in the app's top folder). LLVM compiles the
device's code only: it takes most of a device build's twenty minutes, and the simulator
builds in a minute and a half without it.

## Lifecycle

SDL's UIKit backend sends a window event for each change of the app's state: a minimized
window as the app resigns active, a restored one as it returns. The engine already draws
nothing while its window is minimized (`Renderer.WindowIsSuspended`). In the background iOS
then suspends the app, main thread and all, so the game stops with it. The spike checked
this on the iPad simulator: in the background the process took almost no CPU time and the
game's clock stood still, and back in front the same process went on.

PLAN.md asks M12 to pause the game as well (item 5). That is still open for the time an app
is inactive but on the screen: while Control Center or the app switcher covers it, and on
its way to the background, the engine draws nothing but its game goes on. A pause on the
minimized window is left to M13, with the autosave in the background (M13, item 5) and the
audio session; the app keeps iOS's default audio category for now.

## Signing

The simulator needs no signing identity. A device needs a development signature from
Wenbo's free Apple ID team, which he adds in Xcode himself. A free team's profiles expire
after seven days, and a device takes only a few such apps. Xcode makes the profile for a
project of its own, so `platform/ios/provision.sh TEAM DEVICE` writes an empty Xcode project
with the app's bundle identifier and has Xcode build it for the device: Xcode registers the
device, makes the certificate and the profile, and `build-app.sh device VERSION` signs with
them. When the profile has expired, the two run again. No entitlements beyond those Xcode
gives a development build.

The script needs the team's ID, which Xcode 27 shows in none of its panes and `xcodebuild`
can't list. So the first time, the team is picked once by hand, under Signing & Capabilities
of the placeholder project, and Xcode writes its ID there; afterwards the ID is the OU of the
Apple Development certificate that Xcode made. The script's help says both.

## On a device

`xcrun devicectl device install app` puts the signed app on the device, and `xcrun devicectl
device copy to --domain-type appDataContainer --domain-identifier dev.yrremaster.ios` copies
each content folder into its `Documents/Content/`, which an install over an earlier one
keeps; never with `--remove-existing-content`, which empties the app's whole container
wherever it points (D-281). `xcrun devicectl device process launch --console` starts the
game and shows its log;
the iOS runtime hands the game only the arguments written as `--app-arg=SETTING`. `devicectl`
also takes screenshots and the device's crash reports (its `systemCrashLogs` domain), and
Instruments' Activity Monitor template (`xcrun xctrace record --all-processes`) records the
app's memory and CPU.

`platform/ios/device-test.sh TEAM DEVICE` plays the order of the milestone's acceptance with
XCUITest's taps, which reach the game as a finger's touches do (D-259). Xcode installs UI tests
on a device only with an app under test, which it builds itself, and the game isn't Xcode's to
build: the script's project has an empty stand-in with the game's bundle identifier, signed
with the game's profile, and after `xcodebuild build-for-testing` the script puts the game
that `build-app.sh` built in the stand-in's place, so that `xcodebuild test-without-building`
installs the game, over the copy on the device, whose Documents stay. The app that runs the
tests is the one new identifier, one of the ten a free team may register in a week; Xcode
registers it and makes its profile on the first run, which needs the Mac unlocked, as Xcode
can't read the Apple account from the keychain while the screen is locked. The device must be
unlocked, with UI Automation on in its Developer settings. XCUITest can read nothing in the
game's view, which Metal draws, so the test keeps the screen from before and after the order,
for a person to compare.

## Risks, in the order the spike retires them

0. SDL with UIKit's scene life cycle (above), without which no app built with this SDK
   launches. Retired: SDL 3 under sdl2-compat runs it (D-254).
1. The host starts through `SDL_UIKitRunApp`, and the engine boots to the menu in the
   simulator, where Mono may still compile at run time. Retired on both simulators, with a
   skirmish map loaded.
2. The device, where nothing compiles at run time: `Sync.cs`'s emitted code, the compiled
   conditions, and Eluant's callbacks from Lua. Retired for the first two, which ran on Wenbo's
   iPhone; Eluant's callbacks haven't run, as no map that the spike played runs Lua.
3. Frame rate and memory on the device, against iOS's memory limit for an app. Measured on
   Wenbo's iPhone (report M12); devices with less memory are M13's.
4. A free team's signing: the seven-day profile and the device's own settings (Developer
   Mode). Retired: the app runs on Wenbo's iPhone, signed for his free team.
