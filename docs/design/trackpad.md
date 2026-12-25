# Trackpad controls (M11e)

Wenbo's play-test of 24 December found that the Mac version "does not work very well with track pad". On a
trackpad the game had no way to move the map but its edges and the arrow keys, a two-finger swipe zoomed it,
and a pinch did nothing. This note covers what replaces that, D-266.

## What went wrong

SDL 2 hands a trackpad's two-finger scroll to the engine as mouse-wheel steps (`SDL_MOUSEWHEEL`), down the
window only, and drops AppKit's pinch. The engine's view zooms by every wheel step it gets
(`ViewportControllerWidget`, with the engine's default zoom modifier of none), so a swipe zoomed, a sideways
swipe did nothing, and the middle-button drag that moves the view on a mouse has no counterpart on a trackpad.
SDL 2 also registers the user default `AppleMomentumScrollSupported` off as it starts, by which AppKit drops the
glide that follows a flick, for the whole app.

## The parts

| Part | Where | What it does |
|------|-------|--------------|
| The monitor | `platform/apple/metal/Sources/YRMetal/PointerGestures.swift` | A local NSEvent monitor stops a trackpad's scrolls and pinches in the game's window as AppKit dispatches them, before SDL sees them, and keeps them, the newest 1024 at most |
| The C API | `yrm_window_watch_gestures`, `yrm_window_take_gestures`, `yrm_gesture` in `yrmetal.h` | Starts the monitor and hands its gestures to C#, oldest first |
| The glide | `TrackpadGlide` in `PointerGestures.swift`, through `yrm_allow_trackpad_glides` in `yrmetal.h`, called by `MetalGraphicsApi.Initialize` | Turns AppKit's glide back on before SDL starts |
| The translator | `OpenRA.Platforms.Metal/TrackpadGestures.cs` | Pure logic: each gesture in, the engine's mouse input out |
| The window | `OpenRA.Platforms.Metal/DesktopWindow.cs` | Takes the frame's gestures after SDL's input and hands them to the translator |
| The distance | engine patch 0125 | `MouseInput.ScrollDistance`: how far a scroll went, which wheel steps can't say |
| The view | `OpenRA.Mods.YR/Widgets/TrackpadViewportControllerWidget.cs`, `ViewportPan.cs` | Moves the view by a scroll's distance; everything else as the engine's view does |
| Tests | `PointerGestureTests.swift`, `TrackpadGesturesTest.cs`, `ZoomStepsTest.cs`, `ViewportPanTest.cs`, `NativeMethodsTest.cs` | The queue, the events' translation, the monitor's handler and AppKit's path to it, AppKit's drop of a glide and its return, each in a process of its own, the input given, the view's moves at any zoom and UI scale |

## What each gesture gives

| On the trackpad | Gives | Where |
|-----------------|-------|-------|
| Two fingers moving, and AppKit's glide after they lift | a scroll that carries its distance in the UI's units, and in `Delta` the whole wheel steps that the distance down the window has made, one per `UIScrollSpeed` units, so that a list keeps up with the fingers | where the pointer was as the fingers touched |
| A pinch | wheel steps, one per `ZoomSpeed` of the scale's logarithm as a touch screen's pinch gives them, with the zoom modifier held | where the pointer was as the pinch started |
| A mouse wheel, a smooth-scrolling one too | the steps SDL gives, as before | where the pointer is |

A Magic Mouse's stroke is a precise scroll with phases too, so it moves the map. A smooth-scrolling mouse wheel
gives distances as a trackpad does, but without the phases that every trackpad's and Magic Mouse's scroll has: its
scrolls go on to SDL, so that every mouse wheel still zooms.

## Feel defaults, for Wenbo to judge

CLAUDE.md leaves the feel of the controls to Wenbo. These are the defaults, picked as the Mac's own apps behave:

- a two-finger swipe moves the map, and a pinch zooms it;
- the map moves with the fingers or against them as the system's scroll direction says ("natural" by default);
- AppKit's glide after a flick moves the map on;
- a Magic Mouse's stroke moves the map, and a mouse wheel still zooms;
- a list in the menus moves about as far as the fingers go, a step for each `UIScrollSpeed` units.

## Rejected

- **SDL's own precise wheel values.** SDL 2.32 gives a wheel event's fraction (`preciseY`), but no phases, no
  glide by default and no pinch, and can't tell a trackpad from a wheel that turns smoothly.
- **A middle-button drag made up from the scroll.** The engine's default mouse scroll is the joystick kind, which
  sets a speed instead of following the fingers, and a made-up button press would reach the selection's widgets.
- **Wheel steps alone.** Steps move the view by a fixed amount each and drop the distance between them, so slow
  strokes would stutter and short ones do nothing; the distance has to reach the view, which needs the field.
- **The view in the engine.** Moving the engine's own `ViewportControllerWidget` by the distance would put more
  into the patch; a subclass in the mod keeps the patch to one field.
- **The glide's default anywhere but the argument domain.** Registering it on loses whenever SDL registers its own
  later; the app's own domain is written to disk and outlives the game; a launch argument depends on how the game
  is started; and SDL 2 has no hint for it.

## Edge cases

- The window loses the keyboard mid-gesture, and AppKit sends the gesture's end elsewhere: the translator forgets
  the gestures under way (`Cancel`), and the next goes where the pointer is then.
- The game takes no gestures for a while, as while it loads a map: the queue keeps the newest 1024, and a scroll
  whose start was dropped goes where the scroll before it went, or where the pointer is if none came before it.
- A pinch that AppKit takes below a scale of nothing stays finite: the scale counts as 0.01 at least.
- The view moves by whole world pixels only: `ViewportPan` keeps the rest for the next move, so a slow stroke
  moves the map as far as the fingers go at any zoom. A move that float rounding leaves within 1/1024 of a whole
  pixel counts as whole, so that the view doesn't fall a pixel behind until the next move.
- A scroll's distance is in the UI's units, each of which spans the UI's scale in the window's points, so the view
  moves by the distance times that scale, as the engine's `Viewport.ViewToWorldPx` converts the UI's units, and
  follows the fingers at any UI scale. The engine's middle-button drag hands the view the UI's units as they are,
  so at a UI scale above one it moves the map less far than the pointer; that is the engine's, and stays.
- A gesture that the monitor keeps must never reach SDL as well, which would zoom the view while it moves. AppKit
  calls a local monitor from `NSApplication.sendEvent`, which SDL's pump calls for every event, and dispatches no
  further an event that the monitor returns nil for. The tests check the monitor's handler, which events it keeps
  and which go on, and that `sendEvent` hands the monitor an event; AppKit makes no made-up scroll event in a
  window, so they tell the monitor which window an event is in. The trial in the game checks the whole path: a
  swipe posted into the game's queue moves the map the way the fingers went and leaves the zoom alone, and a glide
  after it moves the map on.
- SDL 2 registers `AppleMomentumScrollSupported` off as it starts, and AppKit then drops a glide's scrolls before
  any monitor sees them: in the trial's first run the map stopped where the fingers left it. AppKit reads the
  default once, as the app's first scroll comes, which may be before there is a monitor: SDL's switch to the full
  screen, the engine's default, waits for the new space and runs AppKit's queue meanwhile. So the Metal platform
  sets the default on before SDL starts (`MetalGraphicsApi.Initialize`), in the argument domain, which comes before
  the registration domain and is never written to disk, so that SDL's registration, before it or after, can't turn
  the glide off again. The tests post a swipe and its glide in processes of their own, since AppKit reads the
  default once in a process: one with SDL's registration alone, whose glide AppKit drops, and one each with the
  default turned on after SDL's registration and before it, whose glide reaches the monitor. Should Metal fail
  after the call, the OpenGL window that the engine falls back to keeps the glide without the monitor, so that a
  flick zooms on through it there, as in the editor.
- The map editor's view keeps the engine's viewport controller, so a swipe zooms it there as before, but now a
  step per `UIScrollSpeed` units and on through AppKit's glide, which SDL dropped (a known gap).
