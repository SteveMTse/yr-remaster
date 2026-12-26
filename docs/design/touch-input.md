# Touch input (M13b)

How the touch scheme that Wenbo approved (`touch-controls.md`, D-274) is built. It ends where the
adaptive UI begins: M13c gives the iPhone its drawer, its 44-point targets and its layout; M13b makes every
gesture work and places its few new controls where the iPad's layout has room.

## The parts

| Part | Where | What it does |
|------|-------|--------------|
| The gesture recognizer | `OpenRA.Platforms.Metal/TouchGestures.cs` | Pure logic: fingers and the time in; the mouse input and the key that each gesture stands for out |
| The touch window | `OpenRA.Platforms.Metal/TouchWindow.cs` | On iOS only, the engine's SDL window, whose fingers an SDL event watch hands to the recognizer |
| The keyboard | `OpenRA.Platforms.Metal/OnScreenKeyboard.cs` | Raises iOS's keyboard for a touch or a key that gives a text field the focus, and lowers it for a press elsewhere |
| The hold and the ring | `OpenRA.Mods.YR/Widgets/CommandRingWidget.cs` | A hold on the map opens the ring of four commands; a hold elsewhere is a right click |
| The control-group strip | `OpenRA.Mods.YR/Widgets/ControlGroupButtonWidget.cs`, `Logic/ControlGroupStripLogic.cs` | Ten buttons that fold away: a tap selects a group, a second tap shows it, a hold makes the selection that group |
| The minimap | `OpenRA.Mods.YR/Widgets/MinimapTouchWidget.cs` | A tap on the minimap moves the view there, and a drag moves it along |
| Their loading | `OpenRA.Mods.YR/Traits/TouchControls.cs`, `mods/yr/chrome/touch.yaml` | A world trait adds the widgets to the player's on iOS, as `MissionView` loads its own |
| Lists | engine patch 0131 | A finger dragged over a list's items scrolls the list |
| The host | `platform/ios/YRHost/Program.cs` | The settings that the gestures assume, and lists that scroll by dragging |
| Tests | `OpenRA.Platforms.Metal.Tests/TouchGesturesTest.cs`, `TwoFingerGesturesTest.cs`, `VanishedFingersTest.cs`, `OnScreenKeyboardTest.cs`, `mods/yr/maps/test/touch/`, `platform/ios/DeviceTests.swift` | Scripted fingers through the recognizer and presses through the keyboard's rule; a map set up for every gesture, played on the simulators and the devices |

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
| Two-finger drag | the midpoint moves the two-finger drag distance or more, which is at least the slop | a move and the right button down at the first midpoint, moves with the right button held, the right button up when a finger lifts |
| Pinch | the distance between the fingers changes by the pinch slop | a mouse-wheel step at the midpoint for each zoom step in the change of the distance's natural logarithm, out positive, in negative; the rest of a step is kept for the next |

A gesture lasts from a finger's touch on an empty screen until every finger has lifted, and only its first
two fingers count: a second finger that comes after a drag or a hold has begun, or a third, is ignored. Once
one of two fingers lifts, only the two-finger tap can still come. A two-finger drag and a pinch run together,
as on a map in any phone app; a pinch rules out the two-finger tap. `Cancel`, for an app that loses the
screen, lets go of any button that the recognizer holds and forgets every finger. A finger's lift counts as
its last move, so a flick past the slop with no move between is a drag, and a held move to the spot last
given is left out, as it would change nothing.

A finger can also leave with no lift: iOS cancels a touch that a gesture of its own takes, and SDL 2's
compatibility layer drops the cancel. `KeepOnly` is given the fingers still on the screen. One of the
gesture's counted fingers that has vanished ends the gesture as `Cancel` does, letting go of a held button
where it last was, with no tap and no two-finger tap; the fingers left give nothing until they lift. A
vanished finger that didn't count is just forgotten. Either way the next finger on an empty screen begins a
new gesture, whose tap counts one.

The two-finger drag is a right-button drag, the engine's scroll button in the classic style. The view takes
the drag's release once it has scrolled, which is once the pointer has gone past its deadzone
(`MouseScrollDeadzone`, in the UI's units); the touch window keeps the drag distance three units beyond that
at any UI scale, so the drag's first move scrolls, and the drag neither deselects nor cancels a building's
placement. The view measures from the press to the move in whole units, rounded down, and the two are rounded to
whole units, which can take up to the square root of 2 off the distance between them.
One that begins over a build icon holds that production, as a mouse's right-button drag there does; the
middle button, which the view could take instead, would cancel it.

```csharp
/// <summary>The thresholds of the gestures, in the UI's units and milliseconds.</summary>
sealed class TouchGestureSettings
{
	public float Slop = 10;
	public long HoldTime = 500;
	public long DoubleTapTime = 300;
	public float DoubleTapDistance = 40;
	public long TwoFingerTapTime = 300;
	public float TwoFingerDragDistance = 10;   // at least the slop
	public float PinchSlop = 0.1f;   // the share by which the distance must change
	public float ZoomStep = 0.04f;   // the engine's ZoomSpeed: the natural log of one wheel step's zoom

	// The least two-finger drag distance whose first move the view scrolls for: the deadzone and 3
	public static float DragDistancePast(int scrollDeadzone);
}

sealed class TouchGestures
{
	public TouchGestures(TouchGestureSettings settings);
	public Modifiers Modifiers { get; set; }   // given with every input: an iPad's keyboard may hold Shift
	public bool AnyFingerDown { get; }
	public void FingerDown(long finger, float2 position, long time, IInputHandler input);
	public void FingerMoved(long finger, float2 position, long time, IInputHandler input);
	public void FingerUp(long finger, float2 position, long time, IInputHandler input);
	public void Tick(long time, IInputHandler input);   // a hold comes from the time alone
	public void Cancel(IInputHandler input);
	public void KeepOnly(IReadOnlySet<long> fingersOnScreen, IInputHandler input);   // fingers gone with no lift
}
```

## The touch window

On iOS `MetalPlatform.CreateWindow` returns a `TouchWindow` around the engine's window; on a Mac it returns a
`DesktopWindow`, which takes text only for the widget that has the keyboard's focus ([mac-app.md](mac-app.md),
"Text input"), so the Mac never meets the recognizer. Both derive from `SdlWindowWrapper`, which forwards every
member to the engine's window but `PumpInput`.

SDL's queue can't be read for the fingers alone: the engine pumps it too, after the window, and throws away
every event that it doesn't know, fingers included. So the window adds an event watch, which SDL calls for
each event as it queues it, in whichever pump; the watch copies the finger events into a list. It is marked
`UnmanagedCallersOnly` and passed to SDL as a function pointer, which .NET's runtimes call from native code
on iOS too, with the interpreter or compiled ahead of time. SDL2-CS takes the watch as a delegate, which on
iOS needs a mark of Xamarin's that the platform doesn't reference, so the window declares
`SDL_AddEventWatch` and `SDL_DelEventWatch` itself. Each frame `PumpInput`:

- pumps SDL's events, and hands the fingers that the watch has listed since the last frame, in their order,
  to the recognizer: those of a touch screen (`SDL_GetTouchDeviceType` is `SDL_TOUCH_DEVICE_DIRECT`), their
  positions scaled from SDL's 0 to 1 to the UI's units by `EffectiveWindowSize`, the slops and the distance
  from points by the UI's units per point, and their times SDL's;
- while the recognizer has a finger down, reads SDL's list of the fingers on each touch device and gives it
  to `KeepOnly`, for the touches that iOS cancelled;
- ticks the recognizer with `SDL_GetTicks`, so that a hold fires on time;

then lets the engine pump the rest. When the window loses the input's focus the recognizer is cancelled. At
its creation the window sets SDL's hints: `SDL_HINT_TOUCH_MOUSE_EVENTS` to 0, so that SDL makes a mouse of
neither the first finger nor an Apple Pencil, which comes as a finger (on iOS, SDL 2's compatibility layer gives
the pen the fingers' hint); `SDL_HINT_MOUSE_TOUCH_EVENTS` to 0, so that a trackpad or a mouse on an iPad stays a
mouse; and `SDL_RETURN_KEY_HIDES_IME` to 1, as an iPhone's keyboard has no key of its own to lower it.

## The keyboard

The engine gives a text field the keyboard's focus with no press too: the lobby's chat field takes it as the
lobby opens. A keyboard that came up then would cover half of an iPhone's screen, so the keyboard follows touches
and keys, not the focus alone. Every input of the frame, a finger's or a mouse's, passes `OnScreenKeyboard` on
its way to the engine. After the engine has handled a press, the keyboard comes up if the press lies inside the
widget that has the keyboard's focus, which a text field takes when pressed; SDL's text input is started with
that widget's bounds, and SDL moves the view up to keep it clear of the keyboard. A release or a move raises it
too if it gave the focus to a widget that it lies inside: a list that a finger drags holds a press on its items
back and hands it to the item with the release, or with a move across the list (patch 0131), so a field in a list
that scrolls takes the focus only then. So does a key that gives a widget the focus, as the chat key does: keys
come from a hardware keyboard, with which iOS shows no keyboard of its own, and what it types reaches a field
only while SDL takes text. Any other press lowers the keyboard, and so does the widget's losing the focus, which
the keyboard checks once a frame. A field that the layout hides with its parent keeps the focus, as a compact
screen's lobby hides its chat: it raises nothing, and the keyboard goes down once its field no longer shows, as
when a foldable iPhone closes over the lobby's chat (M13c2). The engine's focus is never changed, so a field
keeps it as on the Mac. A Mac takes text for a field that took the focus by itself (D-262); iOS gives text only
while SDL takes it, which the keyboard starts only for a tap or a key, so an iPad's hardware keyboard types into
such a field only once it has been tapped.

## The hold and the ring

`CommandRingWidget` takes the context-menu key:

- With the pointer over the map (`Ui.MouseOverWidget` is the world's `WorldInteractionControllerWidget` or
  `ViewportControllerWidget`), something selected and no mode on but the command bar's (the world's order
  generator is a `UnitOrderGenerator`), it opens the ring around the pointer, kept inside the screen. Over
  the map in any other case, such as while a building is being placed, the hold does nothing.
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
sits at the top left, beside the column in the corner where ra2 shows the support powers, and the support
powers' timers, which ra2 shows there, move down below it. The strip takes every press in it, the fold
button's too, so that a hold there never reaches the map, where its right click would deselect.

On the closed iPhone Duo a Groups button opens the ten groups in a pad that folds after each pick, where a
second tap on the group that is the selection shows it (docs/design/ios-layouts.md, D-300).

## The minimap

The engine's minimap moves the view for the cancel button only, and takes the action button, which a tap is
in the classic style, as an order at the spot. `MinimapTouchWidget` lies over the minimap and hands it each
input of the action button as the cancel button's, so that a tap moves the view and a drag moves it along.
It holds the pointer from the press, so the rest of a drag that leaves the minimap orders nothing in the
world, though the view stops at the minimap's edge: the minimap moves it only for a point on its map. It takes
nothing while the minimap is hidden. `RadarWidget` is sealed, so the widget wraps it rather than extends it.
The observer's view, which takes the player's place at the end of every game, has one over its minimap too,
which takes the taps on iOS only (`TouchScreenOnly`): the Mac's chrome has the same view, whose minimap keeps
its own buttons there (M13c2).

## Lists

`ScrollPanelWidget` doesn't scroll when its items are dragged: an item takes the press, and with it the
moves. Engine patch 0131 gives the panel a switch, `ScrollPanelWidget.ScrollByDragging`, that the iOS host
turns on. With it on, the panel holds back a left press on its items:

- the press turns into a scroll once the pointer has gone past the engine's `MouseScrollDeadzone`, more up
  or down than across, and the item never sees it;
- a release before then gives the item the press and the release together, so that a tap clicks it, and a
  drag across, such as of a slider's thumb, gives the item the press and then the moves;
- a press on the scroll bar or its arrows goes on at once as before.

Touch makes that hold invisible: the recognizer gives a tap's press and release together. `Widget`'s
`HandleMouseInputOuter` becomes virtual so that the panel can see a press before its items do. The other
way, a panel of our own, would mean replacing every list in the engine's and the ra2 mod's chrome.

## The host

`Program.cs` adds the classic mouse style (a tap orders), `MouseScroll` Standard (a right-button drag moves
the view as far as the fingers move) and `ZoomModifier` None (the wheel zooms without a key) to the edge
scrolling that it already turns off, and turns on `ScrollByDragging`. They are given on every launch, so
that a change in the settings menu can't break a gesture; M13c's settings hide them on iOS.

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
| The recognizer | NUnit: each gesture of the table from scripted fingers, each boundary of the thresholds, double and triple taps, a pinch out and in with the rest of a step kept, a drag and a pinch together, a third finger, a finger lifted mid-gesture, a cancel mid-drag, fingers it doesn't know, fingers that vanish in each phase, and a two-finger drag whose first move is past the view's deadzone from every start and in every direction |
| The keyboard's rule | NUnit: presses, releases, moves and keys through `OnScreenKeyboard` with a recorded text input and an engine that gives a field the focus at a press, a release, a move or a key: a focus with no press raises nothing; a press on the field raises it, and so do a release or a move on it and a key that give it the focus, but not those that leave the focus where it was, or a release elsewhere; a press elsewhere, a key that takes the focus away, or a lost focus lowers it |
| The window, the ring, the strip, the minimap | `platform/ios/device-test.sh TEAM DEVICE TouchTests` on the iPad and iPhone simulators: XCUITest plays the touch test map, whose Lua checks what reaches the simulation and logs `TEST touch` lines. A tap selects and orders, a double tap selects every unit of a type, a drag draws a box, a hold on the strip makes a group and a tap selects it, a two-finger tap deselects, a hold opens the ring, whose force-move and attack-move order a unit to the spot held, a hold on the fold button keeps the selection, and a tap on the minimap moves the view. The screen after each step is kept, and a person judges the two that Lua can't see: a hold on a build icon holds its production, and a pinch zooms |
| The keyboard on a device | `device-test.sh TEAM DEVICE KeyboardTests`: in the skirmish lobby, whose chat field has the focus, no keyboard shows until the local player's name field is tapped; a tap elsewhere and the return key lower it. XCUITest sees iOS's own keyboard as a keyboard, and one from another app that the device types with, such as Google's, only as its keys, its return key among them: the test takes either. With a hardware keyboard, as on a simulator with the Mac's keyboard connected, iOS lists its keyboard off the screen while SDL takes text: the checks follow SDL's text input there, and the return key isn't played. A return key on the screen that something covers fails the test. Skipped on a compact screen under 700 points wide, a closed iPhone Duo's, which lays the lobby out narrower (D-287) |
| Lists | `device-test.sh TEAM DEVICE ListTests`: in the skirmish lobby, two drags of a finger over the faction dropdown's list carry it to its end and choose nothing, and a tap then chooses its last item. The game draws the list, which XCUITest doesn't see, so the screens kept show it. Skipped as `KeyboardTests` is. The engine saves the skirmish lobby at each change and opens it so next time, so the script keeps that file aside for the lobby's two tests, which start from the engine's own lobby, and puts it back. On the Mac the patch's switch is off, and its lists are as before |
| The two-finger drag | XCUITest has no two-finger drag, and the simulator's two fingers need Option and Shift held through a drag, which the tools that play the simulator here can't do: NUnit covers the recognizer's part, and Wenbo's hands on the devices the rest |
| The same on the devices | The same device test on Wenbo's iPhone and iPad |
