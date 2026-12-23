# Touch controls (M13)

**Status:** approved by Wenbo on 23 December 2026, with the three choices as proposed (D-274). M13b
builds it.

The game takes a finger's touches as the classic mouse style takes clicks, the style of the original
game, where the left button both selects and gives orders. The M12 spike played that way on the iPad,
the iPhone and a real iPhone. M13 adds what one finger can't: the camera, zoom, deselecting, the
commands that need a modifier key, and control groups.

## The scheme

### On the map

| Gesture | What it does | The mouse's way |
|---------|--------------|-----------------|
| Tap a unit or building of yours | Selects it | Left click |
| Tap, with units selected | Gives the order for that spot: move to ground, attack an enemy, or a unit's own action (enter a transport, repair, capture…) | Left click |
| Double-tap a unit | Selects every unit of its kind on the screen | Double click |
| Drag one finger | Draws a selection box | Left drag |
| Drag two fingers | Moves the camera | Right drag |
| Pinch | Zooms in and out, around the fingers | Mouse wheel |
| Tap with two fingers | Deselects all, or leaves a mode such as force-fire or placing a building | Right click |
| Press and hold half a second | Opens a ring of four commands around the finger: force-fire, force-move, attack-move, guard. A tap on one gives it at the spot held | Ctrl, Alt or A with a click |

### On the game's panels

| Gesture | What it does |
|---------|--------------|
| Tap | Clicks a button, a build icon or a list item |
| Press and hold a build icon | Holds or cancels its production, as a right click does |
| Drag a list | Scrolls it |
| Tap the minimap | Moves the camera there |
| Tap a text field | Raises the keyboard |

### Buttons on the screen

- **The command bar.** The ra2 mod already has one: attack-move, force-move, force-fire, guard, deploy,
  scatter, stop, and queue orders, which stands for holding Shift. Its buttons take taps as they are.
  On the iPhone they grow to at least 44 points, Apple's smallest comfortable target.
- **Control groups.** A strip of buttons, 1 to 0, that folds away:
  - a tap selects the group;
  - a second tap moves the camera to it;
  - press and hold makes the current selection that group.
- **The camera.** No edge scrolling: two fingers or the minimap move the camera.

### iPad and iPhone

- **iPad:** the Mac's layout, with the full sidebar, the command bar and the control-group strip.
- **iPhone:** the screen is too small for the sidebar to stay open.
  - The sidebar becomes a drawer at the right edge, opened and closed by a tap on its tab.
  - The minimap goes into the drawer.
  - The command bar is a column at the left edge.
  - Nothing is drawn under the Dynamic Island or the rounded corners.
- **The UI's scale** comes with the adaptive UI. I'll send screenshots of two or three scales on each
  device for you to pick.
- **A trackpad, mouse or keyboard** on an iPad keeps working as on the Mac.

### Your choices

1. **Press and hold on the map:**
   - **Proposed:** the ring of four commands.
   - **Or:** force-fire at that spot straight away. It's faster, but force-move and attack-move are then
     only on the command bar.
2. **One finger dragged on the map:**
   - **Proposed:** a selection box, as PLAN.md has it.
   - **Or:** moving the camera, as most phone games do. The selection box then needs a button first.
3. **Deselecting:**
   - **Proposed:** a two-finger tap.
   - **Or:** a deselect button beside the command bar.

## How it is built

- **Touches stay touches.** On iOS, SDL stops making mouse events of touches
  (`SDL_HINT_TOUCH_MOUSE_EVENTS`). It reports each finger's touches as finger events, and the engine's
  SDL input never reads those.
- **A gesture recognizer reads them.** It lives in `OpenRA.Platforms.Metal`, inside a wrapper around
  the engine's SDL window.
  - Before the engine pumps its input, the wrapper takes the finger events out of SDL's queue
    (`SDL_PeepEvents`, finger events only); everything else stays for the engine.
  - The recognizer turns them into the mouse input that each gesture stands for in the tables above.
  - A hold presses the context-menu key, `Keycode.MENU`, at the finger.
  - So the engine's own widgets do almost all of it as they would for a mouse:
    - the selection box, orders and double-click selection: `WorldInteractionControllerWidget`;
    - the camera's right drag and the wheel's zoom: `ViewportControllerWidget`;
    - a right click on a build icon, and the minimap.
  - A real mouse or trackpad never passes through the recognizer.
- **The recognizer is pure logic.** It takes timed finger events and gives timed inputs. NUnit tests
  play scripted touches through it (taps, double taps, drags, holds, two-finger pans, pinches, and a
  finger added or lifted mid-gesture) and check what comes out.
- **The host's settings on iOS:**
  - the classic mouse style;
  - a mouse scroll of `Standard`, so that a right drag moves the camera;
  - no edge scrolling;
  - zoom on the wheel without a modifier.
- **New widgets in `OpenRA.Mods.YR`:** the ring of commands, which the menu key opens over the map; the
  control-group strip, on `ControlGroups`; and the iPhone's drawer. Chrome YAML lays out the iPhone
  and the iPad apart.
- **Dragging a list.** A finger's drag on a list's items must scroll it, which `ScrollPanelWidget`
  doesn't do. The implementation picks between a small engine patch and a widget of our own, by which
  touches less.
- **On the devices.** XCUITest can tap, double-tap, hold, drag, pinch and tap with two fingers. The
  device test of M12 grows into one that plays each gesture on Wenbo's iPhone and iPad and keeps the
  screens before and after each.

### Rejected

- **UIKit's gesture recognizers in Swift**, which PLAN.md hints at.
  - They take a view's touches before SDL sees them and cancel the touches that SDL reports, so the
    two would fight over every finger.
  - The timing of a tap, a hold and a drag would be split between Swift and C#.
  - They can't be tested on the Mac.
- **A new kind of input in the engine**, touch events handed to every widget: a large engine patch,
  when mouse input and one key already say everything the gestures mean.
- **SDL's own touches as mouse events**, as in M12: one finger only, with no camera, zoom or hold.
