# The adaptive UI (M13c)

M13c fits the game to the screens of an iPhone and an iPad (PLAN.md, M13, step 2), as the touch scheme that
Wenbo approved lays it out (`touch-controls.md`, "iPad and iPhone"; D-274): on the iPad, the Mac's layout; on
the iPhone, the sidebar in a drawer at the right edge with the minimap in it, the command bar as a column at the
left edge, and targets of at least 44 points. The world fills the screen, and the UI keeps clear of the Dynamic
Island, the rounded corners and the home indicator (D-285). It answers M12's risk 2: the iPhone's screen is
smaller than any the engine's windows were laid out for.

It comes in two PRs, as together they would pass CLAUDE.md's 3,000 lines:

| Part | What |
|------|------|
| M13c1 | The safe area; the iPhone's game screen: the drawer, the command column, 44-point targets; the iPad's UI scale, which Wenbo picked from screenshots |
| M13c2 | The world over the whole screen, at Wenbo's word; the menus on a skirmish's path (the first start's prompts, the main menu, the lobby and its map chooser, the game's menu, the end of a game and the observer's view that follows it) on the iPhone; the settings that the host forces, hidden on iOS; the lobby's device tests on the iPhone; tooltips on a touch screen; at Wenbo's word too, an iPhone Duo: the UI laid out again as it folds, and its closed screen's narrow layouts |

## Screens, in points

Layout counts in points since M13a (engine patch 0130), divided by the UI scale. In landscape:

| Device | Screen | Where its safe area is cut |
|--------|--------|----------------------------|
| iPhone 18 Pro (the simulator) | 874 × 402 | both sides, for the Dynamic Island and the corners, and the bottom, for the home indicator |
| iPhone 17 Pro Max (Wenbo's) | 956 × 440 | as above |
| iPad Pro 13-inch (the simulator) | 1376 × 1032 | the bottom, for the home indicator |
| iPhone Duo, closed (the simulator) | 678 × 466 | the camera's side, and the bottom |
| iPhone Duo, open or half open (the simulator) | 951 × 669 | the bottom |

The insets are UIKit's, read at run time (`UIWindow.safeAreaInsets`), never written down here or in code.

A screen is **compact** when its height, as the layout counts it (`WINDOW_HEIGHT`: the safe area's height over
the UI scale), is under 600: the height that the engine's windows, the lobby first, were laid out for. Every
iPhone is compact and every iPad in landscape isn't, whatever the scale picked, and a layout asks the screen,
never the device's model. The layout expressions have no conditional, but they count a comparison as 1 where it
holds and 0 where it doesn't, so chrome YAML gives a field both layouts' values as a sum:
`Height: 26 * (WINDOW_HEIGHT >= 600) + 44 * (WINDOW_HEIGHT < 600)`.

A compact screen is also **narrow** when it is under 700 points wide (D-287): the closed screen of an iPhone
Duo, whose safe area is about 594 by 433. The phones that the compact layouts were made for are 750 or more. A
narrow layout takes points off a compact one, `- c * (WINDOW_WIDTH < 700)`, and a window as wide as the screen
less 20 at most is `a * (WINDOW_WIDTH >= b) + (WINDOW_WIDTH - 20) * (WINDOW_WIDTH < b)`, as the expressions have
no minimum.

## The safe area

The world fills the screen, under the Dynamic Island, the rounded corners and the home indicator too, and the UI
is laid out inside UIKit's safe area (D-285). M13c1 drew all of the game inside the safe area, with black bands
around it (D-278), which Wenbo turned down.

- The Metal layer, which holds the game's view, reads its window's insets and hands them over as four floats in
  points: `yrm_window_safe_area(context, &top, &left, &bottom, &right)`, zero on the Mac. It lays the window out
  first, as UIKit may not have worked the safe area out before its first layout pass. The window's, not the
  view's: SDL moves the view up while the on-screen keyboard would cover the text field being typed in, and the
  view's own safe area, which UIKit works out from where the view stands, would grow by as much and push the UI
  back down under the keyboard.
- `TouchWindow` reports the whole window to the engine and hands the fingers on where they are. Its `SafeArea`
  is the window less the insets, each rounded up to whole points and taken into the UI's units
  (`SafeAreaInsets.Of`). It reads the insets as it is made, before the engine lays out any UI, and again once a
  frame.
- Engine patch 0132 gives every platform window a `SafeArea`, all of the window on SDL 2, and lays the UI out in
  it: the root widget stands at its corner, and `WINDOW_WIDTH` and `WINDOW_HEIGHT` are its size, so that every
  window keeps clear of the covered edges with no change to its file. A widget meant to fill the screen reaches
  the window's edges with `SAFE_INSET_LEFT`, `SAFE_INSET_TOP`, `SAFE_INSET_RIGHT` and `SAFE_INSET_BOTTOM`: yr's
  copy of common's `ingame.yaml` stretches the world's two controllers so, which then take fingers on the world
  under the island, and its copy of `ingame-fmvplayer.yaml` the video's backdrop, with the video inside the safe
  area. A dropdown's mask covers the whole window; a dropdown's panel, a tooltip and the production palette's
  rows turn back at the safe area's edges. ra2's power meter, whose bars have no parent, stands them where its
  bounds say on the screen from the root's corner.
- The engine draws the world over the whole window, as it always has, and the Metal layer's window pass draws
  the engine's frame over the whole drawable.
- On iOS the view's one accessibility element, `GameAreaElement`, covers the safe area, rounded in to whole
  points: VoiceOver hands a finger on it straight to the game (direct interaction), and the device tests read
  from it where the UI is and make their two-finger gestures on it. A second element over all of the view would
  cover this one's centre, where XCUITest makes its gestures; the tests find the world's centre at the screen's.
- On the Mac, and wherever the insets are zero, nothing changes.

*Rejected:* the safe area as the window, as M13c1 had it, with a world larger than the window, which needs a
second size for the world's buffer and view all through the renderer; the insets added by hand to every window
of every chrome file, which needs the same substitutions and leaves the windows that the engine lays out in
code, its dropdowns and tooltips, under the island.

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
    closes it, and the start of a structure's placement closes it, so that the placement has the whole map; so
    does a switch to another structure's placement, which the player may pick from the drawer opened while
    placing. The control-group strip, which reaches under the open drawer, hides while it is open. Each close
    empties the tooltip container: a finger leaves the pointer where it lifted, and the engine looks again for
    what is under it only when it moves, so the tooltip of the icon that started a placement would stay over the
    map until the next touch. The engine's `Ui.ResetTooltips` would raise instead the tooltip of whatever the map
    has under that spot, which the player didn't touch. Not compact: always open, with no rail, as ra2 has it.
  - **Closed, the sidebar ticks on.** It is a `TickWhileHiddenContainer` (yr): the engine stops a hidden
    widget's whole subtree, and the sidebar's ticks play the radar's sounds as it comes up or goes down and the
    cash counter's ticks. It draws nothing and takes no input while closed, so the iPhone pays what the iPad
    pays for an open sidebar, without its drawing.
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

On a compact screen the first four grow to at least 44 by 44 points; the ring's buttons and the build icons
are already as large. The last four keep ra2's size, known gaps for Wenbo's play-test:

| Widget | ra2's size | Compact |
|--------|------------|---------|
| The command buttons | 33 × 26 | 44 × 44, the icon centred |
| The stance buttons | about 22 × 21 | 44 × 44 |
| The strip's buttons, its fold button | 38 × 36, 24 × 36 | 44 × 44 |
| The game's menu, the drawer's tab | (new on the rail) | 44 × 44, 44 × 88 |
| The sidebar's repair, sell and beacon buttons | about 43 × 34 | Unchanged: they fill slots in the sidebar's art, which a taller button would overrun |
| The sidebar's six production tabs | 30 × 32 | Unchanged: six of 44 points don't fit the sidebar's 234 |
| The palette's scroll buttons | 77 × 27 | Unchanged: they stand below the palette's last row, in ra2's art |
| The debug menu's button | 62 × 23 | Unchanged: it shows only in the debug mode |

## The UI scale

Wenbo picked it from screenshots of a skirmish's start (`touch-controls.md`). The engine resets any scale
above 1 that leaves the safe area, divided by it, smaller than 1024 by 720 points (`MinEffectiveResolution`,
which the load screen checks), and its settings menu offers only the scales that stay above that size; it never
resets a scale of 1. So the 13-inch iPad takes 1 or 1.25 (1.5 would leave 917 points across), and the iPhone,
under that size already at 1, takes 1 only, which its command column needs too. Wenbo picked 1.25 for the iPad
(D-282).

The host asks for it at the first start only, before the engine has saved any settings, on a screen that isn't
compact, so that the settings menu still changes it: a launch argument at every start would undo the menu's
change. The engine keeps it where the safe area allows it and drops it to 1 on the iPads smaller than 13 inches
at iPadOS's default display zoom (an 11-inch one's 1210 by 834 points leave 968 across at 1.25), where its menu's
scale is disabled. The touch and lobby tests ask for 1, whatever the host asks for; M12's unit-order test plays
at the device's scale.

## The menus (M13c2)

The windows on a skirmish's path are taller or wider than the smallest safe area among Wenbo's devices and the
simulators, 750 by 381 points: the first start's prompts (700 by 525 and 600 by 430), the lobby, its map
chooser and the settings (900 by 600 each), and the game's info window (580 by 500), which shows a game's end
too. The main menu's box and the game menu's start 30 points left of the screen there, and the main menu's
profile panel covers its first button. yr takes its own copies of the files that hold them and lays them out
again by the compact rule, as the game screen's; on a screen that isn't compact each keeps its upstream layout.
On a compact screen:

- **Targets.** The buttons and tabs on a skirmish's path are 44 points high where their window has the room:
  the main menu's, the lobby's tabs, its start, back and map buttons and its slots, the map chooser's, the
  settings' buttons, the first start's prompts and notice. Two engine logics stack their buttons by a fixed
  stride, a literal that the YAML can't vary by screen: the game menu's buttons take 36 of its 40 points, its
  seven in a skirmish in 360, and the settings' tabs 31 of their 35. The controls inside lists keep the
  engine's 25 points, and so do the info window's tabs, which would take its list's room, and the dialogs'
  buttons: a dropdown keeps a square at its right, as high as it is, for its arrow, so 44-point dropdowns in
  the lobby's rows would need about 700 points beside the map. They are known gaps for Wenbo's play-test, as
  the game screen's are.
- **The first start's prompts** take the screen's height less 20 points; their lists scroll.
- **The main menu.** Its box stands 20 points from the left edge, its buttons 44 high, 48 apart; the news
  stands at the top right, the logo below it. The profile panel hides: it covers the menu's first button, and
  its forum account serves the multiplayer that the iPhone's path doesn't take.
- **The lobby** takes the whole screen:

```
+--------------------------------------------------------------------+
| [Players][Options][Music]                          [Slots       v] |
|  name     color  faction   team  handicap  spawn  status           |
| [row .........................................................]    |
| [row .........................................................]    |
|  ... the list scrolls                                              |
| [Change map]                                      [Start] [Back]   |
+--------------------------------------------------------------------+
```

  The players' rows keep the engine's columns, 661 points, which the screen's width holds once the map
  doesn't stand beside them. The map's preview, title and author show with the options tab, beside the
  options (`CompactLobbyMapLogic`); the change-map button stays below at all times. The chat and the lobby's
  title hide: a skirmish's chat holds only the game's notices, and the multiplayer that needs it is off the
  iPhone's path.
- **The map chooser** takes the whole screen; its cards are smaller, with a 144-point preview, and its filters
  stand in a row above its buttons.
- **The settings** take the whole screen; their panels scroll as they do.
- **The game's menu** stands at the left edge, 160 points wide, on any screen under 1100 wide, where common's
  would cover the info window's left edge (D-287); on a compact screen the info window reaches from it to the
  safe area's right edge less 10, takes the screen's height less 20 points, and the lists of a skirmish's
  panels, its players, its objectives and its options, follow its height. A mission's briefing keeps its own,
  with the mission browser off the path. The cheats tab (cheats.md) shows only the cheats there: its
  visualizations, a developer's overlays, would fall below the window.
- **The frames** that the main menu and the game menu draw at the screen's edges stand at the window's edges,
  past the safe area (D-285).
- **The observer's view**, which takes the player's place at the end of every game, stands its radar, the view's
  selector and its timer in a column at the right, 200 points wide; the options button, the statistics' menu and
  the view's selector are 44 points high, and a table or a graph takes the width it needs above the timer. On any
  screen a table or a graph that shows over the radar or the selector hides it (`HideWhileCoveredLogic`): ra2's
  widest cover them on any screen under about 1020 wide, the unfolded iPhone's among them. On iOS a tap on its
  minimap moves the view, as a tap on the player's does: the overlay of touch-input.md lies over it, for iOS
  only (`TouchScreenOnly`), as the Mac's chrome has the same view.
- **Where the room is short across**, each of the first start's prompts takes the screen's width less 20 points
  once the screen is less than 20 points wider than the prompt (under 720 and 620 units wide), and the main
  menu's news takes the room beside the menu's column once it would reach the column (under 670): thresholds of
  their own, from their widths, as is the game menu's 1100. **On a narrow screen** (D-287) the players' columns
  close up to 520 points (yr's copy of common's `lobby-players.yaml`), the map chooser's filters narrow, the
  info window's tabs, statistics and cheats close up, the cheats' buttons two to a row, and the control groups'
  strip stands at the top left with the support powers below it, clear of the rail's menu button.

On iOS the settings and the first start's prompt hide the input settings that the host sets at each start:
the mouse's style and its descriptions, the zoom's modifier key, edge scrolling, the alternate scroll button
and the scroll type (`ForcedInputSettingsLogic`, D-284). The scroll and zoom speeds stay, which a keyboard's
arrows and a pinch use. The input panel's reset sets the engine's defaults, the modern mouse style among them,
under which a tap no longer orders units: the logic gives the forced settings their values back when the
settings window closes.

Off that path (the server browser, replays, the mission browser, the asset browser, the music player, the
credits and the game saves) the windows stay as they are, a known gap on the iPhone.

Rejected:

- A smaller UI scale for the menus alone: at 0.64, which fits the lobby, its text would be 9 points high and
  its controls 16.
- An engine patch that lets a mod's chrome file override fields of another's widgets: smaller copies, but an
  engine change for a layout; D-279 keeps copies.
- A fourth lobby tab for the map: the lobby's panel is LobbyLogic's private state, and a tab of yr's would
  have to wrap the engine's tab handlers.
- 44-point dropdowns in the lobby's rows, narrower columns beside the map: the row's dropdowns would be all
  arrow.

Tooltips, which touch-input.md leaves to M13c, are M13c2's too: the engine raises them for what is under the
pointer, which a finger leaves where it lifted, so a tap's spot keeps its tooltip, the map's included, until
the next touch elsewhere. On a touch screen the world's tooltip stays hidden (`HideTooltipsOnTouchScreenLogic`
on the tooltips' container, D-288): it named what lay under every tap's spot, over the map. A widget's tooltip,
an icon's cost and time or a button's text, shows as before, where a tap leaves it until the next touch.

## Folding (M13c2)

An iPhone Duo folds: closed it shows on its outer screen, compact and narrow; open or half open on its inner one,
which isn't compact. SDL's window follows the screen it shows on; engine patch 0133 has the engine follow SDL's
window: its size, drawable size and scale, the viewport, ra2's production palette's rows, and the radar, which
placed its map only while its opening animation ran (D-286). The engine also reads the window's size once SDL has
made it: an open Duo's window is made at the outer screen's size, the display mode's, and its first change of
size, to the inner screen's, is one that SDL 2's layer on SDL 3 drops.

The UI follows in yr's code. `FollowWindowLogic`, on the roots of the main menu, the game and the first notice,
lays the UI out again once the window's size or safe area changes. `WidgetRelayout` evaluates every widget's
layout for the old window and for the new one, and moves and sizes it by the difference: what a logic set in
code stays set, as the game menu's buttons, which IngameMenuLogic stacks, or a list's rows. A logic that places
widgets in code itself (`INotifyRelayout`) places them again afterwards, as the control groups' strip does.
The lobby, its options and the map chooser copy their rows from templates that they take out of the UI's
tree, where a layout can't reach them: `RelayoutTemplatesLogic`, before their own logic, lays the templates
out again too, so the next rows that they copy fit the new screen. The compact rule's logics read the screen at
every frame, the drawer closes as the screen turns compact, and the keyboard goes down as its field hides.
ra2's power meter stands its bars where the meter now stands.

Rejected: loading each window again for the new screen, which loses what the player set in it (a typed chat
line, a list's scroll, an open dropdown, the drawer); the larger screen's layout on both, which the outer
screen can't hold.

## yr's copies

Each copy is the upstream file as this repository had it, laid out again, or with its widgets that fill the
screen stretched over the whole window (D-285); an engine or mod update brings the upstream changes over by hand
(D-279).

| yr's file | Copied from | Part |
|-----------|-------------|------|
| `mods/yr/chrome/ingame-player.yaml` | `mods/ra2/chrome/ingame-player.yaml` as of 707d083d | M13c1 |
| `mods/yr/chrome/mainmenu.yaml` | `mods/common/chrome/mainmenu.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/mainmenu-prompts.yaml` | `mods/common/chrome/mainmenu-prompts.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/mainmenu-prerelease-notification.yaml` | `mods/ra2/chrome/mainmenu-prerelease-notification.yaml` as of 707d083d | M13c2 |
| `mods/yr/chrome/lobby.yaml` | `mods/common/chrome/lobby.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/lobby-options.yaml` | `mods/common/chrome/lobby-options.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/lobby-players.yaml` | `mods/common/chrome/lobby-players.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/map-chooser.yaml` | `mods/common/chrome/map-chooser.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/settings.yaml` | `mods/common/chrome/settings.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/ingame-menu.yaml` | `mods/common/chrome/ingame-menu.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/ingame-info.yaml` | `mods/common/chrome/ingame-info.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/ingame-infostats.yaml` | `mods/common/chrome/ingame-infostats.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/ingame-info-lobby-options.yaml` | `mods/common/chrome/ingame-info-lobby-options.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/ingame.yaml` | `mods/common/chrome/ingame.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/ingame-fmvplayer.yaml` | `mods/common/chrome/ingame-fmvplayer.yaml` as of the engine's release-20250330 | M13c2 |
| `mods/yr/chrome/ingame-observer.yaml` | `mods/ra2/chrome/ingame-observer.yaml` as of 707d083d | M13c2 |
| `mods/yr/chrome/missionbrowser.yaml` | `mods/common/chrome/missionbrowser.yaml` as of the engine's release-20250330 | M13g1 |
| `mods/yr/chrome/gamesave-browser.yaml` | `mods/common/chrome/gamesave-browser.yaml` as of the engine's release-20250330 | M13g1 |
| `mods/yr/chrome/replaybrowser.yaml` | `mods/common/chrome/replaybrowser.yaml` as of the engine's release-20250330 | M13g1 |
| `mods/yr/chrome/multiplayer-browser.yaml` | `mods/common/chrome/multiplayer-browser.yaml` as of the engine's release-20250330 | M13g1 |
| `mods/yr/chrome/multiplayer-browserpanels.yaml` | `mods/common/chrome/multiplayer-browserpanels.yaml` as of the engine's release-20250330 | M13g1 |
| `mods/yr/chrome/musicplayer.yaml` | `mods/common/chrome/musicplayer.yaml` as of the engine's release-20250330 | M13g1 |
| `mods/yr/chrome/credits.yaml` | `mods/common/chrome/credits.yaml` as of the engine's release-20250330 | M13g1 |

## Interfaces

```csharp
// Engine patch 0132 (D-285): the window's safe area in the UI's units; the whole window on SDL 2
interface IPlatformWindow { Rectangle SafeArea { get; } }
class Renderer { public Rectangle SafeArea { get; } }      // the window's
class Widget
{
	// WINDOW_WIDTH and WINDOW_HEIGHT, the safe area's size, and SAFE_INSET_LEFT, _TOP, _RIGHT and _BOTTOM
	public static void AddWindowSubstitutions(Dictionary<string, int> substitutions, Rectangle safeArea,
		Size window);
}

// OpenRA.Platforms.Metal: the insets in whole points, from the Metal layer; none on the Mac
readonly struct SafeAreaInsets
{
	public readonly int Top, Left, Bottom, Right;
	public Rectangle Of(Size window, float unitsPerPoint);   // the safe area in the UI's units, inside the window
}

// TouchWindow: SafeArea, read as the window is made, after each pump and as the UI's scale changes

// OpenRA.Mods.YR: the compact rule of D-279, for chrome logic
static class CompactScreen
{
	public const int Height = 600;
	public static bool IsCompact(int windowHeight);
	public static int ScreenHeight();   // the safe area's height in the UI's units, now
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
	public void Update(bool compact, object placement);   // once a tick: the screen, and the placement or null
}

// Shows the sidebar while the drawer is open, moves the rail, labels the tab, hides the strip while open,
// empties the tooltip container as it closes
sealed class SidebarDrawerLogic : ChromeLogic

// A container whose subtree ticks while it is hidden too: the sidebar
class TickWhileHiddenContainerWidget : ContainerWidget

// M13c2. After LobbyLogic: on a compact screen, the map shows only while the options do
class CompactLobbyMapLogic : ChromeLogic

// M13c2. After the settings' or the prompt's logic: on iOS, hides the widgets that ForcedInputWidgets names and
// lays their lists out again; gives the GameSettings fields that ForcedInputSettings names their values back as
// the window closes
class ForcedInputSettingsLogic : ChromeLogic

// M13c2. A window's size and safe area; Current is the renderer's
readonly struct WindowLayout : IEquatable<WindowLayout>
{
	public readonly Size Window;
	public readonly Rectangle SafeArea;
	public static WindowLayout Current { get; }
}

// M13c2. A logic that places widgets in code, again once WidgetRelayout has laid its widget out again
interface INotifyRelayout
{
	void Relayout(WindowLayout before, WindowLayout after);
}

// M13c2. Moves and sizes a widget and everything inside it by what their layouts give for the two windows
static class WidgetRelayout
{
	public static void Relayout(Widget widget, WindowLayout before, WindowLayout after);
	public static void Relayout(Widget widget, WindowLayout before, WindowLayout after, Size parentBefore,
		Size parentAfter);   // for a template outside the tree, whose parent has changed since
}

// M13c2. Which window each of the UI's windows was laid out for; once a tick, lays out again those laid out for
// another window at the same UI scale
sealed class WindowFollower
{
	public void Follow(Widget root, WindowLayout window, float scale);
}

// M13c2. On a root: a WindowFollower of the UI's root, once a tick (D-286)
class FollowWindowLogic : ChromeLogic

// M13c2. Before a logic that copies rows from templates it takes out of the tree: lays them out again too
sealed class RelayoutTemplatesLogic : ChromeLogic, INotifyRelayout

// M13c2. On a tooltips' container: on iOS, hidden while it holds a listed tooltip (D-288)
sealed class HideTooltipsOnTouchScreenLogic : ChromeLogic

// M13c2. Hides each listed widget beside its widget while one of its listed parts shows over it (D-283)
sealed class HideWhileCoveredLogic : ChromeLogic

// M13c2. The minimap's overlay (touch-input.md) takes taps on iOS only where TouchScreenOnly is set: the
// observer's view, which the Mac's chrome shares
class MinimapTouchWidget : Widget { public bool TouchScreenOnly; }
```

## Tests

- NUnit: `SafeAreaInsets`' arithmetic, the safe area's rectangle, with odd, negative, zero and impossible
  insets and at a UI scale; the compact rule
  and the two logics that it decides; the drawer's states: compact or not, the tab, a placement's start, one
  that goes on, the next one, a switch to another; the minimap's taps under a hidden parent; the container
  that ticks while hidden, and draws and takes nothing. `TouchWindow` reads SDL's events and
  `SidebarDrawerLogic` needs a world and the mod's buttons, which need the mod's data: the device tests play
  them, and their minimap and placement cases fail if the tab doesn't open the drawer or a placement doesn't
  close it.
- Swift: the safe area read through the C API; the window's and the framebuffers' scissors, flipped and
  clipped.
- The touch test map grows a placement case: a tap builds the sidebar's first structure, a tap on it once ready
  starts its placement, and a tap places it, which Lua finds. On an iPhone the drawer opens for the minimap and
  the build icon, the placement's start must close it, and the ground tapped is under where it was. The device
  tests lay their taps on the UI out from the safe area, which they read from the game view's accessibility
  element, and on the world from the screen's centre, and the other cases move with the strip.
- Screenshots on both simulators, and the Mac's game screen against ra2's, which must not change.
- M13c2: NUnit for the lobby's map, shown with the options on a compact screen only, and the forced input
  settings, hidden on iOS only and given back as the window closes; a list's layout needs the chrome's metrics
  and the mod's data, and the screenshots show it. The lobby and keyboard tests run on an iPhone too, from the
  compact layout's places. Screenshots of each window on the iPhone simulators, and of the main menu, the lobby
  and the settings on the iPad and the Mac, which must not change. The world under the island and the corners,
  and the UI clear of them, on the iPhones, the iPad and an iPhone Duo, closed and open.
- M13c2's fold: NUnit for the relayout (a widget moved and sized by its layout's difference, what a logic set
  kept, the logics that place in code called after), the window's follower (a change of size or safe area
  relays out, the scale's change doesn't, each window from what it was made for, a covered one as it shows
  again), the templates (one taken out of the tree laid out for the new window and its parent's new size, one
  in the tree once, both ways), the power meter's bars where it moved and from the corner of a root that
  stands off the window's corner, whatever its parents' places, the compact rule read again, the drawer closed
  as the screen turns compact, the keyboard lowered for a field that hides and raised for none hidden, and the
  world's tooltip hidden on a touch screen only. A list's rows, which its layout stacks again, need the mod's
  data, as a list reads the mod's rules as it is made: the Duo's folds in the lobby and its options play them.
  The three roots that carry a follower never share the UI's tree, as the engine empties it between them, so
  one follows at a time.
  On the Duo's simulator: each menu and the game closed, open and half open, and folds in the lobby (its rows
  copied afterwards), the map chooser and a game with the drawer open, the minimaps of a player's sidebar and
  of the observer's view drawn and tapped where they stand after a fold.
- The observer's view: NUnit for the covering rule (a table that reaches the radar hides it, one clear of it or
  hidden doesn't, a graph hides the whole column, each widget only where it is covered, the statistics' own
  place counted, a covered widget's own condition kept) and for the minimap's overlay off iOS; a skirmish of two
  bots watched from the lobby on the iPhones and the Duo, closed and open, with a narrow table, a wide one and a
  graph, and a tap on the minimap.
- `make check`, `make test`, the per-commit checks, as before.
