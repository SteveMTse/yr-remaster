# The iOS layouts that Wenbo picked (M13f)

After M13c, Wenbo asked for a battlefield and menus that fit a phone the way recent phone games do, on iOS and
iPadOS. A Design canvas drew three in-game layouts and two main menus on the iPhone, the iPad and the open and
closed iPhone Duo, and he picked (D-291):

- **In-game, option A:** the minimap in a corner and the build bar along the bottom edge, on every touch screen;
- **the main menu's 2:** a list at the left, the chosen mode's preview at the right;
- **the unit commands in a column at the right edge**, under the game's menu button: deploy, stop, guard and
  attack-move, and a button that opens the rest beside them;
- **placing by drag, then confirm:** the building's outline follows the finger, and a check mark places it, an X
  cancels. It replaces the approved touch scheme's tap-to-place (`touch-controls.md`, D-274).

The Mac keeps ra2's sidebar and menus: nothing here changes a screen without touch.

It comes in two PRs, as together they would pass CLAUDE.md's 3,000 lines:

| Part | What |
|------|------|
| M13f1 | The touch layout's switch; the game screen of option A on the iPhone, the iPad and both screens of the Duo: the minimap, the status, the menu button, the build bar, the command column |
| M13f2 | Placing by drag, then confirm; main menu 2; the import's runs on the simulators, once the Mac has restarted |

## Which screens

A screen takes the **touch layout** when the game runs on a touch screen: on iOS always, on the Mac only when a
test or a picture asks for it. Engine patch 0135 adds a graphics setting, `TouchLayout`, false by default, which
the iOS host forces on as it forces its other settings (`adaptive-ui.md`, "The menus"), and a layout
substitution, `TOUCH_LAYOUT`, 1 where the setting is on and 0 where it isn't, beside patch 0132's window
substitutions. On the Mac, `Graphics.TouchLayout=True` with a window of a device's size in points draws that
device's layout, which is how the pictures of this part are made while the simulators wait for a restart.

Within the touch layout, the sizes follow M13c's classes, by the safe area in the UI's units:

| Class | Rule | Screens |
|-------|------|---------|
| compact | under 600 high | every iPhone |
| narrow | compact and under 700 wide | the closed Duo |
| regular | 600 high or more | every iPad in landscape, the open Duo |

As in `adaptive-ui.md`, a field gives each layout's value as a sum, now with the touch layout's term:
`X: 10 * TOUCH_LAYOUT + <ra2's X> * (1 - TOUCH_LAYOUT)`.

## The game screen of option A

```
+--------------+                +----------------+                  +----+
| minimap      |                | $ credits power|                  | M  |
|              |                +----------------+                  +----+
+--------------+                                                    | Dp |
                                                                    | St |
                               world                                | Gd |
                                                                    | AM |
                                                                    | .. |
+---------------------------------------------------------------------------+
| [B][S][I][V][A][N] | [card][card][card][card][card][card]  ... | [$][W] |
+---------------------------------------------------------------------------+
```

Sizes in points, from the canvas; every target is at least 44 by 44:

| Part | compact | narrow | regular |
|------|---------|--------|---------|
| Margin from the safe area's edges | 10 | 12 | 16 |
| The minimap, top left | 156 × 108 | 124 × 86 | 240 × 170 |
| The status (credits, power), top centre | 196 × 40 | 182 × 38 | 220 × 44 |
| The menu button, top right | 44 × 44 | 44 × 44 | 48 × 48 |
| The build bar, bottom, across the safe area | 80 high | 76 high | 104 high |
| A production tab | 44 × 44 | one tab that cycles | 48 × 48 |
| A build card | 62 × 64 | 62 × 64 | 80 × 84 |
| The sell and repair buttons | 44 × 44 each | one button that opens both | 48 × 48 each |
| A command button | 44 × 44 | 44 × 44 | 48 × 48 |

- **The minimap** is ra2's `Radar@RADAR_MINIMAP` in a dark frame, without the sidebar's art behind it. A tap or a
  drag on it moves the view, as M13b's `MinimapTouchWidget` already does.
- **The status** holds ra2's cash counter and power bar, laid out in a row. The radar's sounds and the cash
  counter's ticks go on as before: they were the reason the closed drawer kept ticking (M13c1), and nothing here
  hides them.
- **The menu button** is ra2's `OPTIONS_BUTTON` under its `MenuButtonsChromeLogic`; the drawer's rail and its
  second menu button go.
- **The build bar** holds ra2's six production tabs (buildings, support, infantry, vehicles, aircraft, ships)
  with their icons, then one row of the chosen tab's build cards, then sell and repair. The cards are ra2's
  `ProductionPalette`, showing one row: it keeps the queue's clocks, its ready and on-hold texts, its tooltips
  and its hotkeys. Its columns are as many as the bar's width leaves room for (`ProductionBarLogic`, yr), which
  engine patch 0135 allows by making the palette's `Columns` settable at run time; ra2 reads it from YAML only. A
  swipe along the row, or the scroll wheel on the Mac, shows the next or the last row of cards, by
  the palette's own `IconRowOffset`, and two small chevrons at the row's ends say that more cards wait. A tab
  with nothing to build hides, as ra2's does.
- **On the narrow screen** the six tabs become one tab button that shows the chosen group's icon and moves to
  the next group with anything to build at each tap; sell and repair become one button that opens the two above
  it. Both are 44 by 44.
- **The command column** stands at the right edge under the menu button: deploy, stop, guard and attack-move, and
  a "more" button. "More" opens a second column beside it with the other commands and the four stances, and
  closes at the next tap anywhere. They are ra2's own command and stance buttons with their icons centred, as
  M13c laid out its column, and the bar's art and the dark panel behind M13c's column go.
- **The control groups' strip and the support powers** begin right of the minimap; the timers keep their place
  below the strip.
- **The world** keeps the whole screen, under the safe area's edges too (D-285): the bar, the minimap, the
  status, the menu and the commands stand over it. A finger on any of them is theirs; elsewhere it is the
  world's.

On a screen without the touch layout, every widget stands where ra2 puts it, which the Mac's tests and pictures
check.

*Rejected:*
- **M13c's drawer, kept for the iPad:** Wenbo picked option A for every touch screen, the iPad's board included.
- **A palette of yr's own for the bar:** it would copy the engine's queue clocks, texts, hotkeys and clicks,
  about 500 lines, for a change of one field's access in a patch of a few lines.
- **A fixed number of columns for each class:** the iPhones' safe areas differ by 80 points, and an iPad's width
  depends on its size and its display zoom; a fixed number would leave a gap on one and cut a card on another.
- **The commands above the build bar, shown while units are selected,** and **the long-press ring alone:** Wenbo
  picked the column.

## Placing by drag, then confirm (M13f2)

Today a tap on the ground places a structure at once. In the touch layout the start of a placement puts the
structure's outline at the middle of the view, the outline follows a finger that drags it, and two buttons of 44
points, a check mark and an X, stand beside it. The check mark places the structure where the outline stands,
as the tap did, with its legality shown as now; the X cancels the placement. A second finger still pans the
view, and the outline keeps its cell on the map while the view moves. The design of its order generator comes
with M13f2.

## Main menu 2 (M13f2)

The main menu in the touch layout lists its entries at the left (skirmish, the campaigns, multiplayer, settings,
extras) and shows the chosen entry's preview at the right. While a game waits to be resumed, the preview's first
card is "Last game": its map, "saved when you left it" and a Continue button. Its design comes with M13f2, from
the canvas's iPhone and closed Duo boards.

## Interfaces

```csharp
// Engine patch 0135 (D-292): the touch layout's switch, and the palette's columns set at run time
class GraphicSettings { public bool TouchLayout = false; }
class Widget
{
	// patch 0132's window substitutions, and TOUCH_LAYOUT: 1 where Graphics.TouchLayout is on, else 0
	public static void AddWindowSubstitutions(Dictionary<string, int> substitutions, Rectangle safeArea,
		Size window);
}
class ProductionPaletteWidget { public int Columns = 3; }    // was readonly

// OpenRA.Mods.YR
class ProductionBarLogic : ChromeLogic       // sets the palette's columns from the bar's width; the swipe
class ProductionGroupCycleLogic : ChromeLogic // the narrow screen's one tab button
class CommandColumnLogic : ChromeLogic       // "more": opens and closes the second column
```

## Tests

- **NUnit:** the columns that a bar's width leaves room for, at each class's card size and at every device's
  width; the cycle of the narrow tab over groups with and without anything to build; the "more" column opening
  and closing.
- **The Mac's pictures:** a skirmish's start with `Graphics.TouchLayout=True` at the iPhone 17 Pro Max's, the
  iPad Pro 11-inch's, the open and the closed Duo's safe areas, and without it at the Mac's usual size, which
  must look as before.
- **The device tests:** `TouchTests` and `SkirmishTests` tap the drawer's tab and the sidebar today; they tap the
  bar's tabs and cards instead, and pass on Wenbo's iPhone and iPad.
- **The simulators**, once the Mac has restarted: the same tests on the iPhone, iPad and Duo simulators.
