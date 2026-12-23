# Touch input (M13b)

How the touch scheme that Wenbo approved (`touch-controls.md`, D-274) is built. It ends where the
adaptive UI begins: M13c gives the iPhone its drawer, its 44-point targets and its layout; M13b makes every
gesture work and places its few new controls where the iPad's layout has room.

## The parts

| Part | Where | What it does |
|------|-------|--------------|
| The gesture recognizer | `OpenRA.Platforms.Metal/TouchGestures.cs` | Pure logic: fingers and the time in; the mouse input and the key that each gesture stands for out |
| The touch window | `OpenRA.Platforms.Metal/TouchWindow.cs` | On iOS only, the engine's SDL window with the fingers taken out of SDL's queue for the recognizer; it also raises the keyboard while a text field has the keyboard's focus |
| The hold and the ring | `OpenRA.Mods.YR/Widgets/CommandRingWidget.cs` | A hold on the map opens the ring of four commands; a hold elsewhere is a right click |
| The control-group strip | `OpenRA.Mods.YR/Widgets/ControlGroupButtonWidget.cs`, `Logic/ControlGroupStripLogic.cs` | Ten buttons that fold away: a tap selects a group, a second tap shows it, a hold makes the selection that group |
| Their loading | `OpenRA.Mods.YR/Traits/TouchControls.cs`, `mods/yr/chrome/touch.yaml` | A world trait loads the widgets into the world's root on iOS, as `MissionView` loads its own |
| Lists | engine patch 0131 | A finger dragged over a list's items scrolls the list |
| The host | `platform/ios/YRHost/Program.cs` | The settings that the gestures assume, and lists that scroll by dragging |
| Tests | `OpenRA.Platforms.Metal.Tests/TouchGesturesTest.cs`, `TwoFingerGesturesTest.cs`, `mods/yr/maps/test/touch/`, `platform/ios/DeviceTests.swift` | Scripted fingers through the recognizer; a map set up for every gesture, played on the simulators and the devices |

## The recognizer

It reads positions in the UI's units and times in milliseconds, and writes to the engine's own
`IInputHandler`, so that what it gives is what a mouse would give. Before each press it moves the pointer to
the press, because a finger, unlike a mouse, never hovers: the engine learns where the pointer is from moves.

| Gesture | Recognized when | Gives |
|---------|-----------------|-------|
| Tap | one finger goes down and up within the hold time, moving less than the slop | a move, then the left button down and up where the finger went down; the press's tap count is one more than the last tap's if the last ended less than the double-tap time before, within the double-tap distance, or else one |
| Drag | one finger moves the slop or more before the hold time | a move and the left button down where it went down, moves with the left button held, the left button up where it lifts |
| Hold | one finger stays within the slop for the hold time | a move to it, then the context-menu key (`Keycode.MENU`) down and up; the finger gives nothing more |
| Two-finger tap | a second finger goes down before the first is a drag or a hold, and both lift within the two-finger tap time of the first's touch, neither moving the slop | a move, then the right button down and up at the fingers' midpoint |
| Two-finger drag | the midpoint moves the slop or more | a move and the right button down at the first midpoint, moves with the right button held, the right button up when a finger lifts |
| Pinch | the distance between the fingers changes by the pinch slop | a mouse-wheel step at the midpoint for each zoom step in the change of the distance's natural logarithm, out positive, in negative; the rest of a step is kept for the next |

A gesture lasts from a finger's touch on an empty screen until every finger has lifted, and only its first
two fingers count: a second finger that comes after a drag or a hold has begun, or a third, is ignored. Once
one of two fingers lifts, only the two-finger tap can still come. A two-finger drag and a pinch run together,
as on a map in any phone app; a pinch rules out the two-finger tap. `Cancel`, for an app that loses the
screen, lets go of any button that the recognizer holds and forgets every finger. A finger's lift counts as
its last move, so a flick past the slop with no move between is a drag, and a held move to the spot last
given is left out, as it would change nothing.

The two-finger drag is a right-button drag, the engine's scroll button in the classic style. The view takes
the drag's release once it has scrolled, which the drag has by its first move, so the drag neither deselects
nor cancels a building's placement. One that begins over a build icon holds that production, as a mouse's
right-button drag there does; the middle button, which the view could take instead, would cancel it.

```csharp
/// <summary>The thresholds of the gestures, in the UI's units and milliseconds.</summary>
sealed class TouchGestureSettings
{
	public float Slop = 10;
	public long HoldTime = 500;
	public long DoubleTapTime = 300;
	public float DoubleTapDistance = 40;
	public long TwoFingerTapTime = 300;
	public float PinchSlop = 0.1f;   // the share by which the distance must change
	public float ZoomStep = 0.04f;   // the engine's ZoomSpeed: the natural log of one wheel step's zoom
}

sealed class TouchGestures
{
	public TouchGestures(TouchGestureSettings settings);
	public Modifiers Modifiers { get; set; }   // given with every input: an iPad's keyboard may hold Shift
	public void FingerDown(long finger, float2 position, long time, IInputHandler input);
	public void FingerMoved(long finger, float2 position, long time, IInputHandler input);
	public void FingerUp(long finger, float2 position, long time, IInputHandler input);
	public void Tick(long time, IInputHandler input);   // a hold comes from the time alone
	public void Cancel(IInputHandler input);
}
```

## The touch window

On iOS `MetalPlatform.CreateWindow` returns a `TouchWindow` around the engine's window; elsewhere it
returns the engine's window as before, so the Mac never meets the recognizer. The window forwards every
member to the engine's but `PumpInput`, which first:

- pumps SDL's events and takes the finger events out of its queue (`SDL_PeepEvents`, `SDL_GETEVENT`, from
  `SDL_FINGERDOWN` to `SDL_FINGERMOTION`), leaving every other event to the engine;
- passes those of a touch screen (`SDL_GetTouchDeviceType` is `SDL_TOUCH_DEVICE_DIRECT`) to the recognizer,
  their positions scaled from SDL's 0 to 1 to the UI's units by `EffectiveWindowSize`, the slops and the
  distance from points by the UI's units per point, and their times SDL's;
- ticks the recognizer with `SDL_GetTicks`, so that a hold fires on time;

then lets the engine pump the rest. Afterwards it starts SDL's text input, which raises the keyboard, when a
widget has taken the keyboard's focus, and stops it when none has. When the window loses the input's focus
the recognizer is cancelled. At its creation it sets `SDL_HINT_TOUCH_MOUSE_EVENTS` to 0, so that SDL stops
making a mouse of the first finger: a trackpad or a mouse on an iPad still reaches the engine as a mouse.

## The hold and the ring

`CommandRingWidget` takes the context-menu key:

- With the pointer over the map (`Ui.MouseOverWidget` is the world's `WorldInteractionControllerWidget` or
  `ViewportControllerWidget`), something selected and no mode on but the command bar's (the world's order
  generator is a `UnitOrderGenerator`), it opens the ring around the pointer, kept inside the world's part of
  the screen. Over the map in any other case, such as while a building is being placed, the hold does
  nothing.
- With the pointer anywhere else, it gives a right click there, the button down and up through
  `Ui.HandleInput`. On a build icon that holds or cancels the production, as a mouse's right click does.

The ring's four buttons are the command bar's own: force-fire, force-move, attack-move and guard, with its
icons (`command-icons`) and its buttons' disabled states. A tap on one closes the ring,
presses the command bar's button unless its mode is on already, and then clicks once at the held spot, the
left button down and up through `Ui.HandleInput`. The engine's world interaction then gives the order as it
would for a click in that mode, and the mode ends with the click; if the mode is still on, as a guard with
nothing to guard there leaves it, the ring ends it. A tap anywhere else, an empty selection or another hold
closes the ring and does nothing more. So the ring holds no order logic of its own and can't drift from the
command bar.

## The control-group strip

Ten buttons, 1 to 0, beside a button that folds them away. A `ControlGroupButtonWidget` is a
`ButtonWidget` that also takes the right button, which a hold gives. A tap selects the group; a second tap
within the double-tap time selects it and centres the view on it, as a second press of the group's key does;
a hold makes the current selection that group. A button whose group has units is highlighted. The strip
sits at the top left, beside the column in the corner where ra2 shows the support powers.

## Lists

`ScrollPanelWidget` doesn't scroll when its items are dragged: an item takes the press, and with it the
moves. Engine patch 0131 gives the panel a switch, `ScrollPanelWidget.ScrollByDragging`, that the iOS host
turns on. With it on, the panel holds back a left press on its items:

- the press turns into a scroll as soon as the pointer has moved the slop, and the item never sees it;
- a release before then gives the item the press and the release together, so that a tap clicks it;
- a press on the scroll bar, or on a slider, which has its own drag, goes on at once as before.

Touch makes that hold invisible: the recognizer gives a tap's press and release together. `Widget`'s
`HandleMouseInputOuter` becomes virtual so that the panel can see a press before its items do. The other
way, a panel of our own, would mean replacing every list in the engine's and the ra2 mod's chrome.

## The host

`Program.cs` adds the classic mouse style (a tap orders), `MouseScroll` Standard (a right-button drag moves
the view as far as the fingers move) and `ZoomModifier` None (the wheel zooms without a key) to the edge scrolling that it already turns off, and turns on `ScrollByDragging`. They
are given on every launch, so that a change in the settings menu can't break a gesture.

## Rejected

- **A recognizer that knows the widgets,** to make a drag over a list a scroll by itself: the platform
  would depend on the mods' widgets. The list knows best what a drag over it means.
- **The ring's own orders,** made with the order generators that the command bar makes: a second copy of
  the command bar's logic that would drift from it.
- **A hold that gives a right click everywhere:** a right click on the map deselects.
- **Edge scrolling, hover and tooltips:** a finger doesn't hover. Tooltips are M13c's to show some other way.

## Tests

| What | How |
|------|-----|
| The recognizer | NUnit: each gesture of the table from scripted fingers, each boundary of the thresholds, double and triple taps, a pinch out and in with the rest of a step kept, a drag and a pinch together, a third finger, a finger lifted mid-gesture, a cancel mid-drag, fingers it doesn't know |
| The window, the ring, the strip | `platform/ios/device-test.sh TEAM DEVICE TouchTests` on the iPad and iPhone simulators: XCUITest plays the touch test map, whose Lua checks what reaches the simulation and logs `TEST touch` lines. A tap selects and orders, a double tap selects every unit of a type, a drag draws a box, a hold on the strip makes a group and a tap selects it, a two-finger tap deselects, and a hold opens the ring, whose force-move and attack-move order a unit to the spot held. The screen after each step is kept, and a person judges the two that Lua can't see: a hold on a build icon holds its production, and a pinch zooms |
| Lists, the keyboard | By hand on the simulators, where a click is a finger: a list dragged by its items scrolls, and a text field raises the keyboard |
| The two-finger drag | XCUITest has no two-finger drag, and the simulator's two fingers need Option and Shift held through a drag, which the tools that play the simulator here can't do: NUnit covers the recognizer's part, and Wenbo's hands on the devices the rest |
| The same on the devices | The same device test on Wenbo's iPhone and iPad |
