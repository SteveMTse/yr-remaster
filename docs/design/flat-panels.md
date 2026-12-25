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
next part, M13g2 (`ios-layouts.md`).

| Part | What |
|------|------|
| M13g1 | The flat look; the sheets on a compact screen |
| M13g2 | The menu's base; the closed Duo's groups; the import's runs, once the Mac has restarted |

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
| A button: plain, hover, pressed, disabled | `#1F2937`, `#273449`, `#111827`, `#161E2C`, with a border of `#334155` |
| What is chosen: a tab, a list's row | `#2A3A55`, with an amber bar at its left edge, as menu 2's chosen entry |
| A focused field, a ticked box's tick, a slider's thumb, a progress bar | amber, `#F59E0B` |
| Text, and disabled text | `#F8FAFC`, and `#94A3B8` |

Every text stays at least 4.5:1 against its ground: white on the chosen fill 10.9:1, the grey 6.5:1 on a disabled
button and 5.7:1 on a disabled chosen one. The amber marks are shapes, never text on amber, since a button's text has
one colour in every state.

| Collection | Its look |
|------------|----------|
| `dialog` | a window's ground, corners of 12 |
| `dialog2`, `dialog3` | a card, corners of 10; an inset frame, corners of 8 |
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
| `sheet`, yr's own | a compact screen's sheet: the window's ground, square and without a border |
| `veil`, yr's own | the game menu dims the world with it, in place of common's metal frame, `mainmenu-border` |

What keeps ra2's art: the Mac's sidebar and its buttons, which are each side's own; the touch HUD, which draws its
own dark frames (`ios-layouts.md`); the lobby's flags and bits, the music player's symbols and the logo, which aren't
red; `dialog5`, the film player's black; `mainmenu-border`, which main menu 2's backdrop covers.
`mods/yr/metrics.yaml` gives text, buttons and fields menu 2's text colours and greys. The notices' colours, the
players' stances and an error's red keep the engine's meaning.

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
  `Background@SHEET`, `sheet` art, first among the panel's children, which takes the whole window on a compact
  screen and no room elsewhere. On a compact screen it covers the panel's own rounded `dialog`.
- **The way back** stands at the top left, 44 points high: the panel's own back or cancel button, so its logic and
  its Escape key stay, as a `SheetBackButton`. On a compact screen it draws a chevron and its text in amber on no
  ground; elsewhere it is the button it was, where it was.
- **The title** stands at the top centre, in the bar's height. **The panel's other buttons** stand at the bottom
  right, 44 points high, and a panel's own extra button may stand at the top right, as the settings' reset.
- **The content** takes the rest, inside the safe area: from 52 points below the top to above the bottom row.

| Panel | yr's file | On a compact screen |
|-------|-----------|---------------------|
| The settings | `settings.yaml` (since M13c2) | back at the top left, reset at the top right; the tabs and panels as now |
| The lobby | `lobby.yaml` (M13c2) | back at the top left; start at the bottom right; the rest as now |
| The map chooser | `map-chooser.yaml` (M13c2) | cancel as back at the top left; its buttons at the bottom right |
| The missions | `missionbrowser.yaml` (new) | the list at the left, the preview and the briefing at the right; the difficulty, the speed and play in the bottom row |
| The saved games | `gamesave-browser.yaml` (new) | the list fills the sheet; delete, rename and load or save in the bottom row |
| The replays | `replaybrowser.yaml` (new) | the list at the left, the preview and the details at the right; the filters fold behind a button, as the build bar's tabs |
| The server browser | `multiplayer-browser.yaml` (new) | the list at the left, the chosen server at the right; its dialogs stay dialogs |
| The music | `musicplayer.yaml` (new) | the list at the left, the controls at the right |
| The credits | `credits.yaml` (new) | the text fills the sheet |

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
class SheetBackButtonWidget : ButtonWidget   // the way back: a chevron and its text on a compact screen, a button elsewhere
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
every density, that its edges repeat without a seam, and that its corners fit the smallest widget that draws it.

## Tests

| What | How |
|------|-----|
| The sheets and the collections agree | `test_flat_chrome.py`: the regions, the drawn pixels, `--check` against the committed file |
| The flat look on the Mac and the iPhone, each panel | A drawn test map, `preview-panels`, opens every panel from main menu 2 and the game menu and takes its pictures in the Mac's window and at the iPhone's, the closed Duo's and the iPad's sizes, which I look at |
| The sheets' layout on every compact size | `PanelSheetChromeTest`: each panel's widgets lie inside the safe area, its back button at the top left, none overlapping, at the iPhones' and the closed Duo's sizes |
| The way back | `SheetBackButtonTest`: its look follows the screen's class, and a tap on it does what the back button did |
| The panels on the devices | `ListTests` and `SkirmishTests` pass through the lobby, the map chooser and the settings on the iPhone and the iPad, with pictures |
