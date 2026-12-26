# The flat panels and the iPhone's sheets (M13g)

M13g makes the iOS version fit the touch screen in the ways Wenbo asked for on 24 December. On 25 December he
picked four options, each from a pair of drawn boards on the canvas "YR remaster: M13g choices". This note covers
the two that concern the panels:

- **1A, the panels' look (D-298):** every panel that the menu opens takes main menu 2's flat look: dark navy, rounded
  corners, amber for what is chosen, no red. That covers the lobby and its map chooser, the settings, the missions,
  the saved games, the replays, the server browser, the music player, the credits, the game menu and its info
  window, and the dialogs, dropdowns and tooltips on the way.
- **4A, the iPhone's panels (D-299):** on a compact screen each panel is a full-screen sheet. The way back stands at
  the top left and the panel's title at the top centre. An iPad and a Mac keep the panels as dialogs.

His other two picks, the lively base in the menu's preview (2B) and the closed Duo's folded groups (3A), are the
next part, M13g2 (`ios-layouts.md`), with the touch HUD's flat buttons and the touch targets inside the sheets.

| Part | What |
|------|------|
| M13g1 | The flat look; the sheets on a compact screen |
| M13g2 | The menu's base; the closed Duo's groups; the touch HUD's flat buttons; 44-point controls in the sheets, the lobby's rows and the dropdowns' |
| Then | The import's run, once the Mac has restarted |

## The flat look

Every panel draws its frames from a handful of the mod's chrome collections: `dialog` for a window, `button` and its
states for a button, `scrollpanel-bg` for a list, `textfield`, `checkbox`, `separator` for a settings section's
header, and so on. ra2 cuts them all from one sheet of red art, `dialog.png`. yr gives the same collections flat art
of its own drawing, so every panel changes at once and no panel's file changes for its look. The art is drawn by
`tools/art/flat_chrome.py` into one sheet at each of three densities, `flat.png`, `flat-2x.png` and `flat-3x.png`. The
engine picks the density that the screen's scale asks for (`Image2x`, `Image3x`), so a corner stays round and a border
one point wide on a Retina Mac and on an iPhone. `make` draws the sheets into `mods/yr/uibits/generated/`, which git
ignores: the repository keeps no image of its own, and the commit script refuses every new one, the surest guard
against an image of the game's. `mods/yr/chrome-flat.yaml`, loaded after ra2's and yr's chrome, cuts the sheets into
the collections; it is text, committed, and written by the same tool, so a test keeps the two in step.

The colours are main menu 2's:

| Role | Colour |
|------|--------|
| A window's ground | `#0B1220`, with a border of `#1E293B` |
| A card inside a window (`dialog2`) | `#111A2B` |
| A list, a field, an inset frame | `#0A0F1A` |
| A button: plain, hover, pressed, disabled | `#1F2937`, `#273449`, `#111827`, `#161E2C`, with a border of `#334155`, `#475569` under the pointer and `#1E293B` while disabled |
| What is chosen: a tab, a list's row | `#2A3A55`, with an amber bar at its left edge, as menu 2's chosen entry |
| A focused field, a slider's thumb, a progress bar | amber, `#F59E0B` |
| A ticked box's tick | a lighter amber, `#FBBF24` |
| Text, and disabled text | `#F8FAFC`, and `#94A3B8` |

Every text stays at least 4.5:1 against its ground: white on the chosen fill 10.9:1, the grey 6.5:1 on a disabled
button and 5.7:1 on a disabled chosen one. The amber marks are shapes, never text on amber, since a button's text has
one colour in every state.

| Collection | Its look |
|------------|----------|
| `dialog` | a window's ground, corners of 12 |
| `dialog2`, `dialog3` | a card, corners of 6; an inset frame, corners of 8 |
| `dialog4` | a tooltip's or the film player's frame, corners of 8 |
| `button` and its states; `button-highlighted` and its states | as in the colours above, corners of 8 |
| `textfield` and its states | an inset field, corners of 6; amber border while focused |
| `scrollpanel-bg`; `scrollpanel-button` and its states | an inset list, corners of 8; the scroll bar's buttons and thumb, corners of 4 |
| `scrollitem-hover`, `-pressed`, `-highlighted` | a row under the pointer, pressed, chosen; corners of 6 |
| `scrollheader`, `separator` | a quiet band, `#162033`, corners of 4 |
| `checkbox` and its states | an inset box, corners of 4 |
| `checkmark-tick`, `checkmark-cross` | an amber tick and a light cross, drawn in the sheet |
| `slider-track`, `slider-thumb`, `slider`'s tick | a slim track; an amber thumb, round on the sliders' 20 points; a grey tick |
| `progressbar-bg`, `progressbar-thumb` | an inset track; an amber bar, whose corners sit in the track's |
| `dropdown-decorations`, `scrollpanel-decorations`, `dropdown-separators` | light chevrons, a grey line |
| `observer-scrollpanel-button`, `observer-scrollheader`, `observer-scrollitem` and their states | the observer's lists, as the others |
| `newsbutton-highlighted` | as `button-highlighted`: ra2's is vivid red |

The engine tiles a panel's middle and its edges along a widget at every frame, one quad for each tile and a new
sprite for each tile that the widget's edge cuts (`WidgetUtils.FillRectWithSprite`). So each piece's middle is as
large as the widgets that draw it need: 64 points for a window, a card, an inset and a tooltip, whose frames fill
much of a screen, the touch HUD's among them; 32 for a button, a field, a row, a band, a track and a bar; 16 for a
scroll bar's button, a check box and a slider's thumb. A 900 by 600 dialog takes 176 quads, where middles of 4 points
took 32,266 and ra2's art takes 26; a test holds each piece under 200 at the largest widget that draws it. The pieces
lie in the sheet the tallest first, so the sheets are 512, 1,024 and 1,024 pixels square, of which the engine loads
the one that the screen's scale asks for: 4 MiB on an iPhone.

The sheet's ground and the game menu's veil are one colour each, so they aren't art: `ColorBackground`, a widget of
yr's own, fills its bounds with one colour in one quad and takes the mouse as a background does. The veil, the
windows' ground at 60 per cent, dims the world in place of common's metal frame, `mainmenu-border`.

What keeps ra2's art: the Mac's sidebar and its buttons, which are each side's own; the touch HUD's buttons took
them too until M13g2, which draws them flat with line icons (D-301, `ios-layouts.md`); the lobby's flags and bits,
the music player's symbols and the logo, which aren't red; `dialog5`, the film player's black; `mainmenu-border`,
which main menu 2's backdrop covers. `mods/yr/metrics.yaml` gives text, buttons and fields menu 2's text colours and
greys. The notices' colours, the players' stances and an error's red keep the engine's meaning.

The content installer (`yr-content`) is a mod of its own with OpenRA's grey chrome, which has no red: it keeps it.

## The sheets

On a compact screen (`adaptive-ui.md`) a panel becomes a sheet that fills the screen, as an iOS app's screen does:

```
+-------------------------------------------------------------------+
| < Back                     Settings                         Reset |
| [Display ]  PROFILE                                               |
| [Audio   ]  [ player name ..........]  [colour]                   |
| [Input   ]  DISPLAY                                               |
| [Hotkeys ]  ...                                                   |
|                                                                   |
+-------------------------------------------------------------------+
```

- **The ground** reaches past the safe area to the screen's edges, flat and without a border: a child
  `ColorBackground@SHEET` of the windows' ground, `#0B1220`, first among the panel's children, which takes the whole
  window on a compact screen and no room elsewhere. On a compact screen it covers the panel's own rounded `dialog`.
- **The bar** runs along the top, 10 points below it and 44 high, as the lobby's tabs since M13c2. **The way back**
  stands at its left: the panel's own back or cancel button, so its logic and its hotkey stay, as a
  `SheetBarButton` with its chevron. On a compact screen it draws a chevron and its text in amber on no ground;
  elsewhere it is the button it was, where it was. A text button of the bar's, as the settings' reset, is a
  `SheetBarButton` without the chevron; a button with a frame there, as the replays' filters or the server browser's
  direct connection and new game, stays a button.
- **The title** stands at the bar's centre. **The panel's other buttons** stand in a row at its foot, 44 points high
  and 10 above the foot, its main action at the right.
- **The content** takes the rest, inside the safe area: from 62 points below the top to 64 above the foot.

| Panel | yr's file | On a compact screen |
|-------|-----------|---------------------|
| The settings | `settings.yaml` (since M13c2) | back at the top left, reset at the top right; the tabs and panels as now |
| The lobby | `lobby.yaml` (M13c2) | back at the top left, the tabs beside it; the map's button, the slots or the options' reset, and start in the bottom row |
| The map chooser | `map-chooser.yaml` (M13c2) | cancel as back at the top left, the tabs beside it in place of the title; random, delete and OK in the bottom row |
| The missions | `missionbrowser.yaml` (new) | the list at the left, the preview and the briefing at the right, the difficulty and the speed under it, one above the other on the closed Duo; the films' buttons and play in the bottom row |
| The saved games | `gamesave-browser.yaml` (new) | the list fills the sheet; the save's name in a row of 44 points under it while saving; delete, rename and load or save in the bottom row |
| The replays | `replaybrowser.yaml` (new) | the list at the left, the preview and the details at the right; a button at the top right opens the filters and the replay's management as a card over the list and folds them again (`FlyoutLogic`, as the build bar's tabs) |
| The server browser | `multiplayer-browser.yaml` (new) | the list at the left, the filters, the reload and the players online below it; the direct connection and the new game at the top right; the chosen server at the right, the sheet's height, with join at its foot, below the players of a game that has some; its dialogs stay dialogs |
| The chosen game's players | `multiplayer-browserpanels.yaml` (new) | they fill the room above join, which the server browser's logic moves to their foot |
| The music | `musicplayer.yaml` (new) | the list at the left, the controls at the right, under a title of the sheet's own, which common's panel hasn't |
| The credits | `credits.yaml` (new) | the text fills the sheet, under the tabs where there are two |

The panels opened from the game, its menu and its info window, keep M13c2's layouts and take the flat look; so do
the dialogs, which are small enough for any screen.

*Rejected:*
- **ra2's art re-tinted from red to steel (1B):** Wenbo picked the flat look.
- **Panels drawn in code by widgets of yr's own,** as main menu 2's entries are: every widget type that the panels use
  would need a subclass, and every panel a copy that names them, for the look that the art gives every panel at once.
- **A logic that lays common's panels out again for a phone without copies:** each panel's rows and columns need their
  own layout, which the YAML says plainly; D-279 keeps copies.
- **One sheet of art at the largest density, scaled down:** the corners blur at 1x, and a border of one point becomes
  a grey smear.
- **Larger dialogs over the dimmed menu on a phone (4B):** Wenbo picked the sheets.

## Interfaces

```csharp
// OpenRA.Mods.YR
class SheetBarButtonWidget : ButtonWidget    // a bar's button: on a compact screen its text in amber, after a chevron
                                              // where Chevron is set; the button it was elsewhere
class ColorBackgroundWidget : Widget         // a ground of one colour, Color, in one quad: the sheet's, the veil
enum MenuIcon { ..., Back }                   // the chevron, drawn by MenuIcons as the menu's other line icons
```

```
tools/art/flat_chrome.py [--sheets] [--check | --dry-run] [--out DIR]
                         # draws the sheets and writes the collections; --sheets, the build's call, only the sheets
mods/yr/chrome-flat.yaml # the collections, cut from the sheets at their 1x places
mods/yr/metrics.yaml     # menu 2's text colours
```

`flat_chrome.py` holds the sheet's plan, each piece's place and look. `tests/tools/test_flat_chrome.py` checks that
`chrome-flat.yaml` is what the tool writes, that each collection's images are the ones ra2's widgets ask for, that the
pieces lie apart in the sheet, that each piece's fills, borders and corners have the colours of the tables above at
every density, that its edges repeat without a seam, that its corners fit the smallest widget that draws it, that
the largest widget that draws it takes few quads, and that the 3x sheet stays 1,024 pixels square.

## Tests

| What | How |
|------|-----|
| The sheets and the collections agree | `test_flat_chrome.py`: the regions, the drawn pixels, `--check` against the committed file |
| The panels' cost | `test_flat_chrome.py`: each piece at the largest widget that draws it takes under 200 quads, and the 3x sheet stays 1,024 pixels square |
| The flat look and the sheets, each panel | Drawn test maps, whose pictures I look at: `preview-panels` opens main menu 2's replays (with their filters, which stay open while a filter's list opens), server browser, music, credits and missions as sheets at the iPhone's size and the closed Duo's; `preview-panels-regular` opens them as dialogs at the iPad's; `preview-game-menu` opens the game menu over its veil and its saved games, at all three |
| The lobby and the map chooser | A test map can't draw them: the lobby ends the test's world, and with it the steps and the script that gives the verdict. `PanelSheetChromeTest` lays them out with the rest, and the device tests play the lobby and keep its pictures |
| The sheets' layout on every size | `PanelSheetChromeTest` lays each panel out as `Widget.Initialize` does, at five compact sizes (the iPhones', the closed Duo's, two Mac windows) and five regular ones (the iPad's, the open Duo's, three Mac windows, one of them narrow): the sheet fills the safe area and its ground the screen; the way back stands at the top left with its chevron and keeps common's hotkey; the bar's and the foot's buttons are 44 points high, 10 from the edge, apart but for the alternates that a logic shows one at a time; every widget drawn lies inside the safe area; on a regular screen every widget stands where common has it, and what the sheet adds is hidden. It also holds what the panels' logics do to them: join stays inside the server browser below a game's players, and on a compact screen doesn't move; the saved games' list makes room for the save's name; the credits' text starts under its tabs; the replays' filters open below the bar, in a card that holds them all and ends above the foot. And it holds what the review found: the note of no music stands over the list, and a server's columns stand apart |
| The way back's drawing | A `ButtonWidget` can't be made without a mod's rules, so no unit test draws it: the drawn maps show it at each class of screen |
| The lobby on the devices | `KeyboardTests` and `ListTests` play the skirmish lobby by touch on the iPhone and the iPad, at its points (its players' list 84 below the top on an iPhone, where the bar leaves it), with pictures |
