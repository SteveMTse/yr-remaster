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
never the device's model. The layout expressions have no conditional, but they count a comparison as 1 where it
holds and 0 where it doesn't, so chrome YAML gives a field both layouts' values as a sum:
`Height: 26 * (WINDOW_HEIGHT >= 600) + 44 * (WINDOW_HEIGHT < 600)`.

## The safe area

The game is drawn into the safe area alone, and the rest of the screen stays black: the letterbox that the
approved scheme's "nothing is drawn under the Dynamic Island or the rounded corners" asks for.

- The Metal layer, which holds the game's view, reads its insets and hands them over as four floats in points:
  `yrm_window_safe_area(context, &top, &left, &bottom, &right)`, zero on the Mac. It lays the view out first,
  as UIKit may not have worked the safe area out before its first layout pass.
- `TouchWindow` reports the safe area as the window: `NativeWindowSize`, `EffectiveWindowSize` and
  `SurfaceSize` lose the insets, rounded up to whole points. It reads them as it is made, before the engine
  lays out any UI, and again once a frame, and moves the fingers' and the mouse's positions by the insets, so
  that the engine counts from the safe area's corner; a finger on a black band acts at the safe area's edge.
- The engine draws its frame into a screen buffer of `SurfaceSize` and puts it on the window as one quad
  (`Renderer.EndFrame`). The Metal layer's window pass draws into the safe area's rectangle of the drawable,
  which it clears black first: `yrm_set_window_insets(context, left, top, right, bottom)`, in pixels.
- On iOS the view's one accessibility element, `GameAreaElement`, covers that rectangle, the view inside its safe
  area rounded out to whole points: VoiceOver hands a finger on it straight to the game (direct interaction), and
  the device tests read from it where the game is.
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
 closed                                             open
+----+---+----------------------------------+----+  +----+---+-------+----+-----------+-----------+
|    | P | [<][1][2][3][4][5][6][7][8][9][0] | M  |  |    | P |       | M  | credits,  | tabs      |
| C  | O | timers                           |    |  | C  | O |       |    | power,    |           |
| O  | W |                                  | T  |  | O  | W | world | T  | minimap   | build     |
| L  | E |              world               | A  |  | L  | E |       | A  |           | icons     |
|    | R |                                  | B  |  |    | R |       | B  | repair,   |           |
|    | S | [stances]                        |    |  |    | S |[stanc.|    | sell      |           |
+----+---+----------------------------------+----+  +----+---+-------+----+-----------+-----------+
```

- **The drawer.** One above the other, the sidebar's two parts need 541 points or more, and the smallest safe
  area is 381 points high. So on a compact screen they stand side by side at the right edge: ra2's top part
  (credits, power, the minimap, the repair, sell and beacon buttons, the menu), and right of it the production
  (its tabs and rows of build icons). `Container@SIDEBAR` holds both, and on a screen that isn't compact it
  puts them where ra2 has them.
  - **It shows; it doesn't slide.** The drawer opens by showing that container and closes by hiding it. The
    power meter draws its bars where its own bounds say on the screen, which a moving parent would leave
    behind, and a hidden container takes no taps.
  - **The rail.** On the drawer's left edge, a rail holds the game's menu button (M) and the drawer's tab
    (TAB), each at least 44 points. It moves by the sidebar's width as the drawer opens and closes, so the
    menu stays at hand with the drawer closed. Its menu button is a second `OPTIONS_BUTTON` under its own
    `MenuButtonsChromeLogic`, which opens the same game menu as the sidebar's own.
  - **`SidebarDrawerLogic`** (yr) opens and closes it. Compact: closed at the start; a tap on the tab opens or
    closes it, and the start of a structure's placement closes it, so that the placement has the whole map.
    The control-group strip, which reaches under the open drawer, hides while it is open. Not compact: always
    open, with no rail, as ra2 has it.
  - **Its rows.** The production logic counts the rows that fit from `SIDEBAR_PRODUCTION`'s Y, as if on the
    screen; the container stands at the top, so up to six rows show on the iPhone, and the palette scrolls
    past them as ra2's does on a short screen.
- **The command column and the stance row.** ra2's own buttons, laid out again by the compact rule: the
  command bar's eight in a column at the left edge, the stance bar's four in a row at the bottom beside it, an
  L at the bottom left where ra2's bar stands, each 44 points with its icon centred. ra2's art for the bar, a
  strip, can't stand behind a column, so it
  hides on a compact screen (`HideOnCompactScreenLogic`), and ra2's dark tooltip panel stands behind the
  buttons instead (`ShowOnCompactScreenLogic`).
- **The strip and the support powers** begin right of the column; the strip's buttons are 44 points square,
  and the timers keep their place below the strip.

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
// OpenRA.Platforms.Metal: the insets in whole points, from the Metal layer; none on the Mac
readonly struct SafeAreaInsets
{
	public readonly int Top, Left, Bottom, Right;
	public Size Inside(Size window, float unitsPerPoint);                 // the window less the insets
	public (int Left, int Top, int Right, int Bottom) InUnits(float unitsPerPoint);
	public float2 FromWindow(float2 point, float unitsPerPoint, Size inside);  // from the safe area's corner
	public float2 ToWindowPoints(float2 point, float unitsPerPoint);      // back, for the keyboard's field
}

// OpenRA.Mods.YR: the compact rule of D-279, for chrome logic
static class CompactScreen
{
	public const int Height = 600;
	public static bool IsCompact(int windowHeight);
}

// Show or hide their widget on a compact screen
class ShowOnCompactScreenLogic : ChromeLogic
class HideOnCompactScreenLogic : ChromeLogic

// Whether the drawer is open: the tab's taps and the starts of a placement
sealed class SidebarDrawer
{
	public SidebarDrawer(bool compact);
	public bool IsCompact { get; }
	public bool IsOpen { get; }
	public void Toggle();
	public void Update(bool placingStructure);   // once a tick
}

// Shows the sidebar while the drawer is open, moves the rail, labels the tab, hides the strip while open
sealed class SidebarDrawerLogic : ChromeLogic
```

## Tests

- NUnit: `SafeAreaInsets`' arithmetic, with odd, negative and zero insets and at a UI scale; the compact rule
  and the two logics that it decides; the drawer's states: compact or not, the tab, a placement's start, one
  that goes on, the next one; the minimap's taps under a hidden parent. `TouchWindow` reads SDL's events and
  `SidebarDrawerLogic` needs a world and the mod's buttons: the device tests play them.
- Swift: the Metal layer's window pass inside the insets, its bands black, scissors moved and clipped, and
  insets reset or out of range.
- The touch test map grows a placement case: a tap builds the sidebar's first structure, a tap on it once ready
  starts its placement, and a tap places it, which Lua finds. On an iPhone the drawer opens for the minimap and
  the build icon, the placement's start must close it, and the ground tapped is under where it was. The device
  tests lay their taps out from where the game draws, which they read from the game view's accessibility
  element, and the other cases move with the strip.
- Screenshots on both simulators, and the Mac's game screen against ra2's, which must not change.
- `make check`, `make test`, the per-commit checks, as before.
