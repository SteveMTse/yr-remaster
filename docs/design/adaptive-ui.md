# The adaptive UI (M13c)

M13c fits the game to the screens of an iPhone and an iPad (PLAN.md, M13, step 2), as the touch scheme that
Wenbo approved lays it out (`touch-controls.md`, "iPad and iPhone"; D-274): on the iPad, the Mac's layout; on
the iPhone, the sidebar in a drawer at the right edge with the minimap in it, the command bar as a column at the
left edge, targets of at least 44 points, and nothing drawn under the Dynamic Island or the rounded corners. It
answers M12's risk 2: the iPhone's screen is smaller than any the engine's windows were laid out for.

It comes in two PRs, as together they would pass CLAUDE.md's 3,000 lines:

| Part | What |
|------|------|
| M13c1 | The safe area; the iPhone's game screen: the drawer, the command column, 44-point targets; the UI scale, which Wenbo picks from screenshots |
| M13c2 | The menus on a skirmish's path (the first start's prompts, the main menu, the lobby and its map chooser, the game's menu, the end of a game) on the iPhone; the settings that the host forces, hidden on iOS; the lobby's device tests on the iPhone |

## Screens, in points

Layout counts in points since M13a (engine patch 0130), divided by the UI scale. In landscape:

| Device | Screen | Where its safe area is cut |
|--------|--------|----------------------------|
| iPhone 18 Pro (the simulator) | 874 × 402 | both sides, for the Dynamic Island and the corners, and the bottom, for the home indicator |
| iPhone 17 Pro Max (Wenbo's) | 956 × 440 | as above |
| iPad Pro 13-inch (the simulator) | 1376 × 1032 | the bottom, for the home indicator |

The insets are UIKit's, read at run time (`UIWindow.safeAreaInsets`), never written down here or in code.

A screen is **compact** when its height, as the layout counts it (`WINDOW_HEIGHT`: the safe area's height over
the UI scale), is under 600: the height that the engine's windows, the lobby first, were laid out for. Every
iPhone is compact and every iPad in landscape isn't, whatever the scale picked, and a layout asks the screen,
never the device's model. Chrome YAML says it with the layout expressions' conditional:
`Height: WINDOW_HEIGHT < 600 ? 44 : 26`.

## The safe area

The game is drawn into the safe area alone, and the rest of the screen stays black: the letterbox that the
approved scheme's "nothing is drawn under the Dynamic Island or the rounded corners" asks for.

- The Swift layer reads the key window's insets and hands them over as four floats in points:
  `yrs_safe_area_insets(float *top, float *left, float *bottom, float *right)` in `platform/apple/services`.
- `TouchWindow` reports the safe area as the window: `NativeWindowSize`, `EffectiveWindowSize` and
  `SurfaceSize` lose the insets. It takes them again when the window's size changes, and moves the fingers' and
  the mouse's positions by the insets, so that the engine counts from the safe area's corner.
- The engine draws its frame into a screen buffer of `SurfaceSize` and puts it on the window as one quad
  (`Renderer.EndFrame`). The Metal layer's window pass draws into the safe area's rectangle of the drawable,
  which it clears black first: `yrm_set_window_insets(context, left, top, right, bottom)`, in pixels.
- On the Mac, and wherever the insets are zero, nothing changes.

*Rejected:* drawing the world to the screen's edges and only the chrome inside the safe area, which is what
many games do. The engine lays out the world's view and the chrome in one space, so this would need engine
patches for two spaces, and it draws under the island, which the approved scheme rules out. Moving only the
chrome by substitutions such as `SAFE_LEFT` needs an engine patch for substitutions that every widget sees,
and leaves the world under the island too.

## The iPhone's game screen

yr takes its own copy of ra2's `chrome/ingame-player.yaml`, in place of ra2's in the manifest, as it does with
`settings-display.yaml`, and lays it out by the compact rule. On a screen that isn't compact, every position
and size stays as ra2's.

```
 closed                                              open
+----+------------------------------------+----+    +----+-------------------+----+-----------------+
| C  | [<][1][2][3][4][5][6][7][8][9][0]   | M  |    | C  | strip             | M  | credits, power  |
| O  | powers, timers                      |    |    | O  |                   |    | minimap         |
| M  |                                     | T  |    | M  |       world       | T  | tabs            |
| M  |               world                 | A  |    | M  |                   | A  | build icons     |
| A  |                                     | B  |    | A  |                   | B  |                 |
| N  | [stances]                           |    |    | N  | [stances]         |    |                 |
+----+------------------------------------+----+    +----+-------------------+----+-----------------+
```

- **The drawer.** The sidebar's widgets, ra2's siblings at `X: WINDOW_WIDTH - 234`, go into one container,
  `Container@SIDEBAR_DRAWER`, at the right edge. A rail on its left edge holds the game's menu button (M) and
  the drawer's tab (TAB), each at least 44 points, so that the menu stays at hand with the drawer closed.
  `SidebarDrawerLogic` (yr) opens and closes it:
  - compact: closed at the start; a tap on the tab opens or closes it, and so does the start of a structure's
    placement, which then has the whole map; the drawer's X moves by the sidebar's width, at once;
  - not compact: always open, with no rail, as ra2 has it.
  Widgets are looked up by id through the whole tree, so the engine's logic still finds every one in the
  container.
- **The command column.** The command bar's eight buttons stand in a column at the left edge, 44 points each;
  the four stance buttons in a row at the bottom, beside it. The art keeps its size and is centred.
- **The strip and the support powers** begin right of the column; the strip's buttons are 44 points square.

## Targets of 44 points

On a compact screen these grow to at least 44 by 44 points; the rest are already as large (the ring's buttons,
the build icons):

| Widget | ra2's size | Compact |
|--------|------------|---------|
| The command buttons | 33 × 26 | 44 × 44, the icon centred |
| The stance buttons | about 22 × 21 | 44 × 44 |
| The strip's buttons, its fold button | 38 × 36, 24 × 36 | 44 × 44 |
| The game's menu, the drawer's tab | (new on the rail) | 44 × 44, 44 × 88 |
| The sidebar's repair, sell and beacon buttons | about 43 × 34 | 44 high, where their art allows; else a known gap |

## The UI scale

Wenbo picks it from screenshots of a skirmish's start (`touch-controls.md`): the iPad at 1, 1.25 and 1.5; the
iPhone at 1, the only scale at which its sidebar fits. The host then sets that scale at the first start, by
the screen's size, and the settings menu still changes it.

## The menus (M13c2)

The windows on a skirmish's path are taller than 381 points, the smallest safe area among Wenbo's devices and
the simulators: the first start's prompts, the main menu (whose profile panel covers its first button on the
iPhone), the lobby with its tabs and map chooser, the game's menu, the end of a game. yr takes its own copies of
those common files and lays them out by the compact rule, as above. The settings menu hides on iOS the mouse
settings that the host sets at each start (M13b's known gap). Off that path (the server browser, replays, the
mission browser, the asset browser) the windows stay as they are, a known gap on the iPhone.

## yr's copies

Each copy is the upstream file as this repository had it, laid out again; an engine or mod update brings the
upstream changes over by hand (D-279).

| yr's file | Copied from | Part |
|-----------|-------------|------|
| `mods/yr/chrome/ingame-player.yaml` | `mods/ra2/chrome/ingame-player.yaml` as of 707d083d | M13c1 |

## Interfaces

```csharp
// OpenRA.Platforms.Metal: the insets in points, from the Swift layer; zero on the Mac
readonly struct SafeAreaInsets
{
	public readonly float Top, Left, Bottom, Right;
	public Size Inside(Size window);                 // the window without the insets
	public float2 FromWindow(float2 windowPoint);    // a point in the window, counted from the safe area's corner
}

// OpenRA.Mods.YR: opens and closes the sidebar's drawer
sealed class SidebarDrawerLogic : ChromeLogic
{
	public bool IsOpen { get; }
	public void Toggle();
}
```

## Tests

- NUnit: `SafeAreaInsets`' arithmetic, with odd and zero insets; `TouchWindow`'s positions through a recorded
  window; the drawer's states: compact or not, the tab, a placement's start, a game's end.
- The touch test map grows a case that opens the drawer, picks a structure, places it and checks with Lua that
  it stands; the other cases move with the strip.
- Screenshots on both simulators, and the Mac's game screen against ra2's, which must not change.
- `make check`, `make test`, the per-commit checks, as before.
