# The iOS layouts that Wenbo picked (M13f, M13g2)

After M13c, Wenbo asked for a battlefield and menus that fit a phone the way recent phone games do, on iOS and
iPadOS. A Design canvas drew three in-game layouts and two main menus on the iPhone, the iPad and the open and
closed iPhone Duo, and he picked (D-291):

- **In-game, option A:** the minimap in a corner and the build bar along the bottom edge, on every touch screen;
- **the main menu's 2:** a list at the left, the chosen mode's preview at the right;
- **the unit commands in a column at the right edge**, under the game's menu button: deploy, stop, guard and
  attack-move, and a button that opens the rest beside them;
- **placing by drag, then confirm:** the building's outline follows the finger, and a check mark places it, an X
  cancels. It replaces the approved touch scheme's tap-to-place (`touch-controls.md`, D-274).

The Mac keeps ra2's sidebar and its panels. Only its main menu changes: Wenbo picked menu 2 for the Mac as well
(D-297), so one menu serves both, sized for each screen.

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

As in `adaptive-ui.md`, a field gives each layout's value as a sum. A widget that both HUDs share, such as the
support powers, adds the touch layout's term: `X: <ra2's X> * (1 - TOUCH_LAYOUT) + <the touch X> * TOUCH_LAYOUT`.

## Two HUDs

`ingame-player.yaml` keeps what both HUDs share (the chat, the control groups' keys, the support powers and their
timers) and a container whose logic, `LoadPlayerHudLogic`, loads one HUD into it as the player's widgets load: ra2's
classic HUD, kept whole as `CLASSIC_HUD` at the file's end, or `TOUCH_HUD` of `ingame-touch-hud.yaml`. Loading one
rather than hiding the other keeps the unused HUD's logic from ever running: two production logics, radars and menu
buttons would each count, sound and take keys. The touch controls of `touch.yaml` (the strip, the minimap's taps, the
ring) load with the touch layout too, not only on iOS, so the Mac draws the whole touch screen.

## The game screen of option A

```
+------------+  [<][1][2][3][4][5][6][7][8][9][0]                   +----+
| minimap    |  support                                             | Me |
+------------+  powers                                    +-------+ +----+
| $ credits ⚡|                                            | more  | | Dp |
+------------+                world                       +-------+ | St |
                                                                    | Gd |
                                                                    | AM |
+--------------------------------------------------------+          | .. |
| [B][S][I][V][A][N] [card][card][card] ... [>] [$][W]   |          +----+
+--------------------------------------------------------+
```

Sizes in points; every target is at least 44 by 44:

| Part | compact | narrow | regular |
|------|---------|--------|---------|
| Margin from the safe area's edges | 10 | 12 | 16 |
| The minimap, top left | 148 × 108 | 124 × 86 | 240 × 170 |
| The credits and power, below the minimap | 148 × 40 | 124 × 38 | 240 × 44 |
| The menu button, top right | 44 × 44 | 44 × 44 | 48 × 48 |
| The command column, below it: five buttons | 44 wide | 44 wide | 48 wide |
| The build bar, bottom, left of the column | 80 high | 76 high | 104 high |
| The production tabs | folded behind one button of 44 | as compact | six of 48 in the bar |
| A build card, ra2's icon | 60 × 48 | 60 × 48 | 60 × 48 |
| The next row, sell and repair buttons | 44 × 44 each | 44 × 44 each | 48 × 48 each |

- **The minimap** is ra2's radar, with its fade and its films, in a dark frame without the sidebar's art. A tap or a
  drag on it moves the view, as M13b's `MinimapTouchWidget` does.
- **The credits and power** are ra2's cash and power counters in a row below the minimap. The canvas drew them at the
  top centre, where the control groups' strip, which the canvas left out, needs the room.
- **The menu button** is ra2's `OPTIONS_BUTTON` under its `MenuButtonsChromeLogic`.
- **The build bar** holds the production tabs, then one row of the chosen tab's build cards, then a button that shows
  the next row of cards, or the first after the last, and sell and repair. The cards are ra2's `ProductionPalette`
  showing one row: it keeps the queue's clocks, its ready and on-hold texts, its tooltips and its hotkeys, and the
  engine's `ClassicProductionLogic` keeps the tabs. `ProductionBarLogic` sets the palette's columns from its width as
  the layout changes, which engine patch 0135 allows by making them settable at run time. The canvas drew cards of 62
  by 64 with the unit's name; ra2's icons are 60 by 48 and carry the name already.
- **The production tabs on a compact screen** fold behind one button that shows the chosen tab; a tap opens the six,
  three by two, above the bar's left end, and choosing one closes them. Six tabs of 44 in the bar would leave a
  phone room for four cards; folded, the iPhones show seven or eight, the closed Duo four. A regular screen shows the
  six in the bar, as the canvas's iPad drew them. The canvas's closed Duo folded them too, and its one button for sell
  and repair isn't needed: the closed Duo has room for both.
- **ra2's art at its own size.** ra2 draws a tab's symbol, and sell's and repair's, in the button's art, which repeats
  rather than stretches. Each such button is a target of 44 or 48 points without art, holding a button of the art's
  own size that shows its state and passes it its presses. The folded tabs' button takes the chosen tab's art. The
  command and stance buttons need none: their icons are whole buttons, as in M13c's column, on a dark panel. M13g2
  replaces the art with flat frames and line icons ("The touch HUD's flat buttons", D-301).
- **The command column** stands at the right edge under the menu button: deploy, stop, guard, attack-move and "more".
  "More" opens the other commands in a row left of the column (force-move, force-attack, scatter, queue orders) and
  the four stances in a row below them; using one of them, or "more" again, closes them (`FlyoutLogic`, which also
  folds the tabs). Closing at a tap on the world too would take that tap from the world or need it twice.
- **The control groups' strip** begins right of the minimap at the top, or on the closed Duo below the credits, where
  the menu leaves it too little room at the top; the support powers and their timers stand below it (the touch
  controls' `BelowStrip`). M13g2 folds the closed Duo's groups into a pad behind a Groups button, and the support
  powers' places become the chrome's ("The closed Duo's groups", D-300).
- **The world** keeps the whole screen, under the safe area's edges too (D-285): the HUD stands over it. A finger on
  any part of it is the HUD's; elsewhere it is the world's.

*Rejected:*
- **M13c's drawer, kept for the iPad:** Wenbo picked option A for every touch screen, the iPad's board included. The
  classic HUD keeps it for a Mac window under 600 points high.
- **One file for both HUDs, by sums:** every widget of the two would carry both layouts' terms and their logic would
  run twice, as above.
- **A palette of yr's own for the bar:** it would copy the engine's queue clocks, texts, hotkeys and clicks, about
  500 lines, for a change of one field's access in a patch of a few lines.
- **A fixed number of columns for each class:** the iPhones' safe areas differ by 80 points, and an iPad's width
  depends on its size and its display zoom; a fixed number would leave a gap on one and cut a card on another.
- **A swipe along the cards:** a finger's press on a card starts its production, as a click does.
- **The commands above the build bar, shown while units are selected,** and **the long-press ring alone:** Wenbo
  picked the column.

## Placing by drag, then confirm (M13f2)

In the touch layout a tap on a ready building's card no longer waits for the tap that places it. The building's
outline appears, the player moves it, and two buttons beside it place it or cancel:

- **The start:** the outline stands at the middle of the view, its footprint centred there.
- **A drag:** one finger moves the outline by as many cells as it moves, wherever it touched: on the outline, on
  the building's picture, which rises above the footprint, or beside it, where it hides none of what it moves. A
  second finger pans and pinches the view as everywhere, and the outline keeps its cells while the view moves.
- **A tap** on the ground outside the footprint puts the footprint's lowest cell there, so that the building rises
  from where the finger touched; a tap inside the footprint changes nothing.
- **The buttons:** an X and a check mark, 44 points square and 8 apart, the X at the left, hang 8 points below the
  outline's lowest point, centred under it. Where they would leave the screen at the bottom they stand 8 points
  above its highest point instead, and they stay inside the screen at the sides. They follow the outline as it
  moves or the view does. The game's font has no check mark, so both marks are drawn with lines: the check mark in
  the accent's amber, the X in light grey, so that nothing of the touch HUD's own is red (Wenbo's word of 24
  December).
- **The check mark** places the building where the outline stands, as a click did: the same legality, the same
  refusal with its speech where the ground is taken, and the same order to units that stand in the way to move off.
  A placement that goes through ends the placing; one that doesn't leaves it on.
- **The X** cancels the placing, as a two-finger tap, the touch scheme's right click, still does.
- **A finger held** on either button presses it, as a slow tap means to. The right button goes through the buttons to
  the map, so that two fingers that start on them still pan the view, and a two-finger tap on them still cancels.

The rest of placing stays the engine's: a building that stops being ready ends it, the outline shows each cell's
legality, and a wall draws its line from the cell held. A keyboard on an iPad can still switch a building's
variants, of which yr has none; the buttons and the taps keep the first variant's footprint.

**How.** The engine's `PlaceBuildingOrderGenerator` puts the footprint under the mouse pointer
(`Viewport.LastMousePos`) and places it at the left button's press, and the palette creates it with `new`. Engine
patch 0136 (D-293) lets a subclass decide where the footprint stands and what the mouse does: `TopLeft` becomes
`protected virtual` and `Order` `virtual`, and `ProductionPaletteWidget` creates its order generator in a
`protected virtual` method. In the mod:

- `TouchPlaceBuildingOrderGenerator` keeps the footprint's top left cell in a `FootprintDrag`, pure, which moves it
  by the cells that a press crosses and puts its lowest cell where a tap outside it lands. Its `Order` passes the
  right button, whose release cancels, to the engine's, and ignores the left one, which comes from the map's drag
  widget. `Confirm` passes the engine's `Order` a left press at the footprint and issues what that returns, so the
  check mark places through the engine's own code; `Cancel` ends the placing.
- `PlacingDragWidget`, over the map's widgets and under the HUD (`ingame.yaml`), takes a left press that reaches the
  map while a touch placing is on and holds the pointer until it lets go, handing the press, its moves and its
  release to the generator. The map's interaction widget lets the pointer go after each event of a placing, so a
  press lifted over a build card would end there, and a mouse's moves, given by the frame, couldn't be told from
  another press's. It takes nothing else: the HUD's presses come first, and the right button's and the pointer's
  rests go to the map's widgets. It answers no cursor either, which would hide the map's widgets' order cursors on
  every layout.
- `TouchProductionPaletteWidget` creates it. The touch HUD's palette is one, so only the touch layout places this way.
- `PlacementButtonsWidget`, a container of the touch controls (`touch.yaml`), shows the two buttons while the
  world's order generator is a touch one and places them at each frame, before they are drawn, from the screen points
  of the footprint's cells: each cell's top and bottom corners. The UI's ticks, 25 a second, would leave them behind
  a drag or a pan. It finds its buttons by their ids once they are first placed: the widget loader adds a child
  before it reads the child's id.
- `PlacementButtonLayout`, pure: the lowest and the highest of an outline's points, where a tie takes the middle of
  the tied, and the two buttons' rectangles from them and the screen.
- `MarkButtonWidget`, a button that draws a check mark or an X with lines over its art. A hold on it comes as the
  context-menu key, whose right click elsewhere would reach the map and cancel the placing: the command ring gives
  it as a left click on these buttons instead (`CommandRingWidget`).

A tap puts a cell under the finger only if the engine finds the right cell under a point: engine patch 0137 (D-296)
mends its search on isometric maps, which gave the cell below for a quarter of every cell, its middle included.

## Main menu 2 (M13f2)

The main menu is a list at the left and the chosen entry's preview at the right, as on the canvas's boards "Main
menu 2" for the iPhone and the closed Duo and, at Wenbo's pick for the Mac, its board "Main" (D-297). One chrome
lays it out on both platforms by the screen's class:

```
+---------------+  +-----------------------------------------------+
| (mod's title) |  |                                               |
| > Continue    |  |               the menu's map                  |
|   Campaign    |  |                                               |
|   Skirmish    |  |-----------------------------------------------|
|   Load game   |  | LAST GAME                                     |
|   Settings    |  | (map's title)                  [  Continue  ] |
|   Extras      |  | Skirmish, saved when you left it              |
+---------------+  +-----------------------------------------------+
```

- **The entries:** Continue, only while a game waits; Campaign; Skirmish; Load game; Settings; Extras. The Mac
  adds Multiplayer after Skirmish, Replays after Load game and Quit at the end, as its board has them; on iOS,
  Multiplayer and Replays stand in Extras, and an iOS app offers no Quit. A tap or a click chooses an entry, and
  the preview shows what it does and a button that does it. The first entry is chosen as the menu opens. The arrow
  keys choose as well, and Return presses the preview's button; on the Mac the list's foot says so, beside the
  version. The entries stand at the list's top, 4 apart, and close up where Continue isn't. Three entries have the
  Mac's shortcuts: Cmd+O chooses Load game and opens it, Cmd+comma Settings, Cmd+Q Quit. The Mac's list shows them
  at their entries' right, the command key drawn as its sign, which the game's fonts lack; an iPad's keyboard has
  them too (D-297).
- **The preview** is a window onto the menu's map with a thin border and corners rounded to 24 points. The rest of
  the screen, out to its edges past the safe area, is the list's dark ground, into which the map fades towards the
  preview's foot. There stand the entry's kind in small capitals, a headline, a line of detail and the button: at
  the right, or, where that would leave the text less than 240 points (the closed Duo, and the open one, whose
  preview is 511 points wide), below the text and as wide as it. Extras shows its buttons there in as many rows as
  they need, in place of one.
- **The look** is the boards': flat fills drawn in code rather than ra2's button art; the chosen entry a lighter
  fill with an amber bar at its left edge; line icons drawn from the boards' shapes; the preview's button amber
  with dark text, the extras' buttons dark. The accent is amber, never red, at Wenbo's word; the panels that the
  menu opens keep ra2's look. Every text stands at least 4.5:1 against its ground: the entries' grey ink, #94A3B8,
  7.3:1 on the ground and 5.7:1 on the chosen fill; the version and the greyed-out buttons' text in the same grey;
  the button's dark text 8.3:1 on amber.

| Entry | Kind; headline; detail | Button |
|-------|------------------------|--------|
| Continue | LAST GAME; the map's title; "Skirmish, saved when you left it", or "Mission, …" | Continue: loads the save (D-294) |
| Campaign | CAMPAIGN; "Play the story missions"; "Choose any mission to start" | Choose a mission: the missions' browser |
| Skirmish | SKIRMISH; "Against the computer"; "Pick a map and your opponents" | Set up: the skirmish lobby |
| Multiplayer, the Mac's | MULTIPLAYER; "Play on your network"; "Find a game or host one" | Find games: the server browser |
| Load game | LOAD GAME; "Pick up a saved game"; "Every game you have saved" | Open: the saved games |
| Replays, the Mac's | REPLAYS; "Watch past games"; "Your recorded games" | Watch: the replays |
| Settings | SETTINGS; "Display, sound and controls"; "Kept for your next game" | Open: the settings |
| Extras | EXTRAS; "Music, credits and more"; "Everything else, in one place" | iOS: Replays, Multiplayer, Music, Credits, Game files. The Mac: Music, Credits, New map, Edit a map, Asset browser, Game files |
| Quit, the Mac's | QUIT; "Leave the game"; "Your settings are kept" | Quit |

- **Where the buttons lead:** each clicks the classic menu's button that does the same (Set up clicks
  `SKIRMISH_BUTTON`, Choose a mission `MISSIONS_BUTTON`, Game files `CONTENT_BUTTON` and so on), whose handler the
  engine's `MainMenuLogic` has set, so every panel opens, and comes back to the menu, as from the classic menu, and
  a button whose classic one is greyed out is greyed out too, as Load game's is with no game saved (D-295). The
  classic menus stay hidden on both platforms: menu 2 shows wherever one of them would, so it hides behind every
  panel and prompt as they do.
- **Left out:** the news, whose panel would open over the menu; the logo, 256 points square, more than a phone's
  list has room for, so the mod's title stands at the list's top in its place; the player's profile, which belongs
  to the multiplayer server's accounts; and on iOS, the version, and the map editor and the asset browser, which
  need a mouse.

| | compact | narrow | regular |
|-|---------|--------|---------|
| list: left, width | 0, 280 | 0, 200 | 40, 320 |
| an entry's height | 52 | 48 | 56 |
| preview: left | 298 | 212 | 400 |
| the preview's margin, on every side and from the list | 18 | 12 | 40 |
| an extras button's width | 130 | 164, two to a row | 134 |
| the headline's font | MediumBold, 18 | MediumBold, 18 | BigBold, 24 |

The Mac's window and the iPad are regular. Within its class a screen gives the preview whatever width is left, so a
wider window widens the map's window and nothing else. The preview's margin is the same on every side, inside the
safe area: a screen with no insets at its sides, as the closed Duo's or a Mac's window at a large UI scale, would
otherwise show the preview's edge at its own (`PreviewMenuChromeTest`). Two of the closed Duo's extras fill the row
that its margins and the text's inset leave, but for two points to spare for a safe area that rounds a point or two
narrower, so a change to either changes their width as well.

**The waiting game (D-294).** Until now the app's start loaded a game that iOS had ended the app with, at the tick
after the menu's map had loaded. The menu offers it instead, as the picked boards show: its first entry, Continue,
chosen as the menu opens. `ResumableGame.FindWaitingGame` reads the marked save, as the start did; a save that can't
be read, or whose map has gone, is forgotten with its mark, as before. Continue loads it as the start did, and takes
the mark. A game started another way leaves the mark: the card stays until the player continues that game, or
leaves a later one in the background, whose save and mark take its place. The Mac never marks a game, so its menu
never shows Continue unless a test puts a save and its mark in place. The Load game panel can delete or rename the
save while the menu waits behind it: Continue then leaves the list, and the entry that was chosen stays chosen
(`PreviewMenuLayout.ChosenAfterRemoval`). Its button reads the save again before it loads, and a save that took
the autosave's name shows its own map on the card first.

## M13g2: the closed Duo's groups, the flat HUD, the menu's base

On 25 December Wenbo picked four options for M13g (`flat-panels.md` has the panels' two, M13g1's). M13g2 builds the
other two, the closed Duo's groups folded (3A) and a lively base in the menu (2B), and finishes the work they touch:
the touch HUD's buttons that still take each side's art, red on the Soviets' side, and the controls in the iPhone's
sheets that are smaller than a finger.

### The closed Duo's groups (D-300)

The strip of ten groups crosses the closed Duo's battlefield below its credits. There a **Groups button** takes its
place, in the top row 8 points right of the minimap, 44 high: a grid icon, the word "Groups", a badge with the number
of groups that hold units, and a chevron, down while the groups are folded and up while they are open, when the
button is amber with dark ink as the boards draw it. A tap on it opens the **pad** 6 points below it: two rows of five
keys 44 square and 6 apart, 1 to 5 above 6 to 0 as on a keyboard, in a dark frame 8 points wide. A key whose group
holds units has an amber border, its number in white and the count of its units in amber below; an empty key is
dimmer. A line below the pad says what a key does.

- **A tap on a key** selects its group, as the key 1 to 0 does, and folds the pad. If its group is already the
  selection, the tap shows it too, centring the view on it: the strip's double tap, which a pad that folds after each
  pick can't take, becomes a second tap.
- **A hold on a key** makes the selection that group, as the strip's hold does, and folds the pad.
- **The Groups button again** folds the pad without a pick. A tap on the world leaves it open, as the "more"
  commands stay open (`FlyoutLogic`): closing it would take that tap from the world. The pad opens where the "more"
  commands do, so opening either folds the other.
- **The support powers** and their timers stand at the left edge below the credits, where the strip was below them
  before: four of them fit above the build bar there, where below the strip the fourth met it. On the other touch
  screens they stay below the strip. Their places are the chrome's on every screen, so the touch controls' trait no
  longer moves them below the strip, which its sums have done since M13f1.

The other touch screens keep the strip, and a Duo that opens or folds swaps the strip and the button at its relayout,
with the pad folded. One logic keeps both, as both are the same ten groups.

*Rejected:* the pad's keys in one row of ten, which is as wide as the strip it replaces; folding at a tap on the
world (above); **3B**, the groups in use in the top row with a "+", which Wenbo didn't pick.

### The touch HUD's flat buttons (D-301)

The production tabs and the button that shows the chosen one, sell, repair, the command column, the "more" row and
the stances, the hold's ring of four, and the credits' and power's icons draw ra2's sidebar art, each side's own. They
take the flat look of main menu 2 and the panels instead:

- **The frames** come from the flat chrome, in a collection of their own, `hud-button`: the panels' buttons' dark fill
  and border for its normal states, and amber with no border for its highlighted ones, a chosen tab, an active command
  or stance and the button that shows the chosen tab, as the boards draw them. The panels keep their navy chosen row
  with its amber bar, which a button too small for a bar couldn't show.
- **The icons** are line icons drawn in code, as main menu 2's are (`MenuIcons`), from a widget that is an image to
  the engine's logic, `LineIcon`. The engine names each image by its state: a tab's `infantry`, `infantry-disabled`
  and `infantry-alert` while something is ready, `sell` and `sell-active`, `power-normal` and `power-critical`. The
  name's stem picks the icon, and the name's suffix with its button's state picks the ink: dark on amber, grey when
  disabled, amber when something waits or power runs short, light otherwise. The engine's logic stays as it is.
- **Each icon** is a few strokes in a box 24 units square: a house for buildings, a wall with battlements and a gate
  for defences, a figure for infantry, a tank, an aircraft, a ship, a dollar sign for sell, a wrench for repair;
  deploy, stop, guard, attack-move, force-move, force-attack, scatter and queued orders; the four stances; a dollar
  sign and a bolt for the credits and power.

The Mac's sidebar keeps ra2's art, each side's own. The cameos on the build bar's cards are the units' own pictures.

*Rejected:* the Allies' art for every side, which isn't red but is a bevelled sidebar's art in a flat HUD; ra2's icons
tinted, which are drawn for their frames' bevels.

### The menu's base (D-302, engine patch 0138)

Main menu 2's preview is a window onto the menu's map, upstream ra2's Blank, an empty field. yr gets a map of its own,
`maps/menu/base`, on the same ground with the chrono-miner test map's two ore fields: a small Allied base by one of
them, its construction yard, power plants, barracks, refinery and war factory, the refinery's Chrono Miner at work,
three Grizzly tanks and a squad of GIs on patrol, and an allied patrol of another colour passing at the edge, as board
2B drew it. The map's script sends the patrols round their loops; the miner works by itself. No side fights: the
players are allies, as a menu runs for as long as the player leaves it open.

- **The view** centres on the map's waypoint `MenuFocus`, at the base's middle, so that it stands at the middle of
  the part of the preview above its caption, which lies right of the screen's middle and, on a phone, above it: main
  menu 2's logic centres it as the menu opens and at each relayout. The map's own view would put the base half behind
  the list, and the middle of the whole preview would leave the base's foot behind a phone's caption.
- **The map is chosen** by engine patch 0138. The engine picks a shellmap at random among the maps it can show, and
  yr shows ra2's maps (`SupportsMapsFrom: ra2`), Blank among them. With the patch the engine chooses among the
  shellmaps made for the running mod (their `RequiresMod`) where there are any, so yr shows its own and ra2 keeps
  Blank.
- **Both apps** carry it: `game-data.sh` copies the mod's maps but the test maps.

*Rejected:* editing ra2's Blank, which is upstream's, and which ra2 needs as its shellmap; listing ra2's maps one by
one (the manifest takes folders of maps); a world trait that builds the base on Blank, a map written in code that the
map editor and the lint wouldn't see; a load screen that picks the map, which needs the engine's internal
`StartGame`.

### Touch targets in the sheets

PLAN's M13 asks for touch targets of at least 44 points on an iPhone. M13g1's sheets made their bars and feet that
high; the controls inside them, the lobby's rows and a dropdown's rows kept common's 20 to 31 points. On a compact
screen these grow to 44 points, by a compact term in their sums as the sheets' others have (D-303), and what stands
below them moves down while the list above them gives up the room:

- **The sheets' own controls:** the missions' difficulty, speed, tabs and option rows, the map chooser's filters, the
  credits' tabs, the music player's slider and checkboxes, and the settings' tabs. The settings' logic stacks its tabs
  by a fixed stride of 35 points, which 44-point tabs would overrun, so `StackLogic`, after it, stands them in a
  column 10 apart, on each new layout too.
- **The replays:** their filters stand in two columns of rows inside the card that their button unfolds, and the three
  buttons that manage replays leave the card for the foot, beside Watch.
- **The lobby:** each row of the players' list is 44 points high, its controls with it, and so is each option of the
  options' list. On a narrow screen the players' columns close up (D-287): there the ready checkbox is as wide as its
  box, which ends where the list's scroll bar begins, and the team and spawn dropdowns stay 40 points wide.
- **The dropdowns' lists:** yr takes its own copy of common's `dropdowns.yaml`, whose rows grow, and the lobby's
  faction list grows with its rows.
- **Boxes and thumbs:** common's checkbox draws its box as high as itself and common's slider its thumb, which at 44
  points looked heavy beside the 14-point text. `TouchCheckbox` and `TouchSlider` keep the box and the thumb 24
  points across, centred in their height at common's place, and take presses over the whole 44; no taller than 24,
  they draw as common's do.

The controls inside the settings' five panels, in common's files, and the lobby's music tab keep common's sizes: a
skirmish doesn't need them, and they are left for a later part.

## Interfaces

```csharp
// Engine patch 0135 (D-292): the touch layout's switch, and the palette's columns set at run time
class GraphicSettings { public bool TouchLayout = false; }
class Widget
{
	// patch 0132's window substitutions, and TOUCH_LAYOUT: 1 where touchLayout is true, else 0
	public static void AddWindowSubstitutions(Dictionary<string, int> substitutions, Rectangle safeArea,
		Size window, bool touchLayout);
}
class ProductionPaletteWidget { public int Columns = 3; }    // was readonly

// OpenRA.Mods.YR
readonly struct WindowLayout { public readonly bool TouchLayout; }  // laid out again with the same substitution
class LoadPlayerHudLogic : ChromeLogic   // ClassicHud or TouchHud, into its widget
class ProductionBarLogic : ChromeLogic, INotifyRelayout
{
	public static int ColumnsThatFit(int width, int iconWidth, int margin);
}
class FlyoutLogic : ChromeLogic          // Button, Items, CompactOnly: opens, closes after use

// Engine patch 0136 (D-293): a placement that a subclass places, and a palette that makes it
class PlaceBuildingOrderGenerator
{
	protected virtual CPos TopLeft { get; }    // was private: the cell under the mouse pointer
	public virtual IEnumerable<Order> Order(World world, CPos cell, int2 worldPixel, MouseInput mi);
}
class ProductionPaletteWidget
{
	protected virtual IOrderGenerator CreatePlaceBuildingOrderGenerator(ProductionQueue queue, string actor);
}

// OpenRA.Mods.YR (M13f2)
class TouchPlaceBuildingOrderGenerator : PlaceBuildingOrderGenerator
{
	public IEnumerable<CPos> Footprint { get; }   // the cells the outline stands on
	public void Press(CPos cell);                 // a press, its moves and its release, from PlacingDragWidget
	public void DragTo(CPos cell);
	public void Release(CPos cell);
	public void Confirm();                        // places it as a left click at the outline would
	public void Cancel();
}
sealed class FootprintDrag                      // pure: TopLeft; Down, Move, Up in cells
class PlacingDragWidget : Widget                // PLACING_DRAG: holds a press on the map while placing
class TouchProductionPaletteWidget : ProductionPaletteWidget
static class PlacementButtonLayout
{
	public static (int2 Lowest, int2 Highest) Extremes(IReadOnlyList<int2> points);
	public static (Rectangle Cancel, Rectangle Confirm) Place(int2 lowest, int2 highest, Rectangle area,
		int size, int gap, int spacing);
}
class PlacementButtonsWidget : Widget          // PLACE_CANCEL, PLACE_CONFIRM
class MarkButtonWidget : ButtonWidget           // Mark: Check or Cross
class PreviewMenuLogic : ChromeLogic, INotifyRelayout    // after MainMenuLogic, on MAINMENU's root
[Flags] enum MenuLayouts { Classic = 1, Touch = 2 }      // the layouts that show an entry or an extras button
enum MenuIcon { None, Play, Flag, Swords, People, Folder, Replay, Gear, Power, Grid, Command }
static class MenuIcons { public static void Draw(MenuIcon icon, int2 topLeft, int size, Color color, float lineWidth); }
class MenuEntryWidget : ButtonWidget    // Icon, Kicker, Headline, Detail, Action, Clicks, Layouts, ShowsKey; flat
class FlatButtonWidget : ButtonWidget   // FillColor, HoverColor, PressedColor, DisabledColor, Clicks, Layouts
class MenuBackdropWidget : Widget       // fills the screen around Window, Radius, fades it towards its foot, borders it
static class PreviewMenuLayout
{
	public static int[] Stack(int top, int spacing, IReadOnlyList<int> heights);
	public static int2[] Flow(IReadOnlyList<int> widths, int width, int height, int gap);
	public static bool ButtonBesideText(int width, int buttonWidth, int gap, int minTextWidth);
	public static int ChosenAfterRemoval(int chosen, int removed, int count);   // as Continue leaves
}
sealed class WaitingGame { public string SavePath; public MapPreview Map; public bool IsMission; }
class ResumableGame
{
	public static WaitingGame FindWaitingGame(ModData modData);   // null where none waits, or it was forgotten
	public static WaitingGame FindWaitingGame(InterruptedGame files, Func<string, MapPreview> availableMap);   // tested
	public static void Resume(WaitingGame game);
}

// M13g2. Engine patch 0138 (D-302): a mod shows a shellmap of its own
class MapPreview { public string RequiresMod { get; } }   // map.yaml's RequiresMod, or a remote map's game_mod
class Game { static string ChooseShellmap(); }             // among the running mod's own shellmaps, where it has any

// The strip of groups, or on the closed Duo the Groups button and its pad (D-300). Logic args: Spacing, the strip's
// gap; OtherFlyouts, the buttons of flyouts that opening the pad folds and whose opening folds it
class ControlGroupStripLogic : ChromeLogic, INotifyRelayout
{
	public static bool FoldsGroups(int width, int height);          // compact and narrow: the closed Duo
	public static int GroupsInUse(IReadOnlyList<int> unitCounts);
	public static bool ShowsGroup(IReadOnlyCollection<uint> selection, IReadOnlyCollection<uint> group);   // a second tap
	public static int2 PadPlace(int group, Size key, int gap);      // rows of five from the top left
}
class GroupPad                                  // whether the pad is open, closed by a pick or a new screen class
{
	public GroupPad(bool foldsGroups);
	public bool FoldsGroups { get; }
	public bool IsOpen { get; }
	public void Toggle();                       // the Groups button
	public void Close();                        // a pick, or another flyout opening
	public void Relayout(bool foldsGroups);     // a Duo that opens or closes swaps strip and button, the pad closed
}
static class CompactScreen { public const int NarrowWidth = 700; }   // D-287's narrow screens
class ControlGroupButtonWidget : ButtonWidget   // + GetUnitCount, ShowsCount: a pad's key draws its units' count

// The HUD's flat buttons (D-301)
enum IconInk { Light, Dark, Grey, Amber }
class LineIconWidget : ImageWidget              // draws MenuIcons by its image name, in its button's state's ink
{
	public static MenuIcon IconOf(string imageName);                                 // by the name's stem
	public static IconInk InkOf(string imageName, bool highlighted, bool disabled);
}
enum MenuIcon { ..., Building, Defence, Infantry, Vehicle, Aircraft, Ship, Sell, Repair, Deploy, Stop, Guard,
	AttackMove, ForceMove, ForceAttack, Scatter, QueueOrders, AttackAnything, Defend, ReturnFire, HoldFire, Cash, Bolt,
	ChevronDown, ChevronUp }

// The menu's base (D-302): how far the middle of the preview's open part stands from the screen's, which the view
// moves the other way so that the map's focus shows there
static class PreviewMenuLayout { public static int2 ViewOffset(Rectangle open, Size screen); }

// Touch targets in the sheets (D-303). Logic args: Stack, the container whose children it stacks; StackGap
class StackLogic : ChromeLogic, INotifyRelayout
{
	public static int[] Tops(IReadOnlyList<int> heights, int top, int gap);   // each child below the one before
}
class TouchCheckboxWidget : CheckboxWidget
{
	public readonly int BoxSize = 24;
	public static Rectangle Box(Rectangle bounds, int boxSize);              // at its left, centred in its height
}
class TouchSliderWidget : ExponentialSliderWidget
{
	public readonly int ThumbSize = 24;
	public static Rectangle ThumbAt(Rectangle bounds, int middle, int thumbSize);
}
```

## Tests

- **NUnit:** the columns that a palette's width leaves room for, at each of Wenbo's screens.
- **Drawn test maps on the Mac,** with `run_test_map.py --touch-window WxH`, which plays a map in a window of a
  device's safe area with the touch layout: `touch-hud` at the iPhone 17 Pro Max's 832x419 and the closed Duo's
  594x433, `touch-hud-regular` at the iPad Pro 11-inch's 1210x814. Their interface steps require the commands
  disabled with nothing selected, open and close the "more" commands and the folded tabs, show the next row, and take
  pictures. Buttons can't be made outside the game (their fields read the chrome's metrics), so the flyout and the art
  are tested there.
- **The device tests:** `TouchTests` and `SkirmishTests` tapped the drawer's tab and the sidebar; they tap the bar's
  tabs and cards instead, and pass on Wenbo's iPhone and iPad.
- **The simulators**, once the Mac has restarted: the same tests on the iPhone, iPad and Duo simulators.

M13f2's:

- **NUnit:** the buttons' rectangles below the outline, above it where the screen ends, kept inside the screen at the
  sides, and the lowest and highest points of an outline with ties; the new interface steps' parsing; the menu's
  sums, its entries stacked and closing up, the extras' buttons flowing into rows and the button beside the text or
  below it at each screen's width; its chrome at each class and on each side of their borders, the preview as far
  from the list as from each edge and two of the closed Duo's extras to a row (`PreviewMenuChromeTest`); the waiting
  game's save that can't be read, or whose map has gone, or that the Load game panel deleted or renamed, forgotten
  with its mark, and a readable one kept with it; the outline's drag and tap by the cells that a press crosses; the
  choice that stays with its entry as Continue leaves; and a new UI scale, which has the menu place its entries
  again.
- **Interface steps** that press as a finger does, through the UI's input: `tap <widget id> [<x> <y>]`, at a point of
  a widget, its centre by default; `hold <widget id> [<x> <y>]`, a finger held there, which the touch screen gives as
  the context-menu key; `pan <widget id> <x> <y>`, two fingers moved from a widget's centre, which come as a drag of
  the right button; `tap-cell <x> <y>` and `drag-cell <x> <y> <x> <y>`, on the world at map cells. A drag's and a
  pan's moves carry no deltas, as a mouse's need not chain with where they are. `cursor-cell <x> <y> <cursor>`
  requires the cursor that a mouse over a cell shows, which the widget on top that answers one picks. The
  numbers take spaces, as a map's list of steps is split at its commas. And as a keyboard presses: `key <key>`,
  named as the engine's `Keycode` names it, such as `UP` or `RETURN`, and `key <modifier>+<key>` with modifiers
  held, named as `Modifiers` names them, such as `Meta+COMMA`.
- **A drawn test map, `touch-placing`,** at the four screens' sizes, both of the Duo's included: the cursor over the
  yard selects it, as the map's widgets choose; a tap on a ready card puts the outline at the middle; a drag moves
  it, the buttons with it; the X cancels; a tap puts the lowest cell where it touched; the check mark on taken ground
  places nothing and leaves the placing on; two fingers that pan on the X move the view and leave the placing on,
  where a button that took the right button would cancel it at their lift; on open ground a finger held on the
  check mark places the building, whose cell the map's script checks.
  The Mac's touch windows take the iOS host's input settings, the classic mouse style among them, without which a
  drag of the right button doesn't move the view.
- **A drawn test map, `preview-menu`,** in the Mac's own window and at the four screens' sizes, the open Duo's about
  951 by 648 included, which shows the menu over its map in place of the HUD: with no game waiting the menu opens on
  Campaign; a tap chooses Skirmish, and then Extras, whose buttons take the preview button's place; Load game's
  button is greyed out, with no game saved; the up arrow chooses Settings, Return opens its panel, which hides the
  menu, and the panel's Back brings the menu back; Cmd+O chooses Load game, and Cmd+comma opens the settings.
- **The menu with a game waiting,** drawn once at the three sizes by a scratch run that put a short save of a
  skirmish map, and its mark, in the run's support folder, and once with a mission's: Continue stands first and
  chosen, under the map's title, Load game's button is no longer greyed out, and the mark stays after the run.
  `LifecycleTests` tries the real thing on the devices.
- **The device tests:** `SkirmishTests` places by a tap on the ground and the check mark; `KeyboardTests` and
  `ListTests` open the lobby through the menu, Skirmish and then Set up; `LifecycleTests` continues the game
  from the menu after the app's end.

M13g2's:

- **NUnit:** the closed Duo's test of a screen, the groups in use and the second tap's test; the pad opened and
  closed by the button, a pick and the Duo opening or closing (`GroupPadTest`); each image name that the
  chrome and the engine's logic give the HUD's icons, mapped to its icon and its ink in each state of its button; the
  view's offset for the preview at each screen; the touch HUD's chrome at each touch screen (`TouchHudChromeTest`):
  the pad's keys in two rows of five, 44 square, inside the screen below the Groups button and clear of the menu and
  the commands, the strip's row on the other screens, the support powers below the credits on the closed Duo and below
  the strip elsewhere, every button 44 points or more on a compact screen, no part of a button that takes its taps,
  and no icon or frame of the HUD taking a side's art; every control that a finger uses inside the sheets 44 points high on a compact screen and apart from
  the others and from the lists (`PanelSheetChromeTest`); each row of the lobby's lists and of a dropdown's list as
  high, its controls with it, inside its height, apart, and left of its list's scroll bar, and common's on the other
  screens (`ListRowsChromeTest`); a touch checkbox's box and a touch slider's thumb where they draw them; the settings'
  tabs stacked (`StackLogicTest`).
- **pytest:** the flat chrome's new pieces in the palette's colours; the menu's map and its test twin with the same
  ground, players and actors.
- **A drawn test map, `menu-base`,** the menu's map's twin, which shows the menu over its world as `preview-menu`
  does, in the Mac's own window and at the four screens' sizes: the base above the preview's caption, the patrols that
  have left their first places and the miner that has brought ore home, which its script checks. The real menu, on the
  Mac and in the device tests' pictures, shows the map that the engine chose.
- **`preview-panels`** at the two phone sizes and **`preview-panels-regular`** at the iPad's: the sheets' controls
  at 44 points, a dropdown's rows, the settings' tabs in their column, and the iPad's dialogs as they were. The lobby
  can't be drawn there, as a skirmish's lobby would end the map's own game; its tests lay it out.
- **`touch-hud` and `touch-hud-regular`** at the three sizes, and a drawn test map of the closed Duo's groups,
  `touch-groups`: the Groups button opens the pad, as a tap on its badge of the groups in use does, a hold on a key
  puts the selection in it, a tap on the key selects it and folds the pad, a second tap on it shows the group, the
  button folds the pad without a pick, and the "more" commands fold it as it folds them.
- **The device tests** on Wenbo's iPhone and iPad, and the frame rate and memory measured again with
  `PerformanceTests`. On a closed Duo, `TouchTests` plays the groups' steps on the pad, which the Groups button opens,
  and holds the Groups button where the strip's fold button is held elsewhere. `KeyboardTests` and `ListTests` tap the lobby's first row and the faction list by the rows'
  height, 44 points on an iPhone.
