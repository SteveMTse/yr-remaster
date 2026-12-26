# The interface in Chinese (M11k)

A playtester who reads Chinese asked for the game in Chinese, and Wenbo asked for a Chinese version. This note covers
our own interface: menus, the lobby, settings, the in-game buttons, the score table and messages. The game's own
text (unit names, briefings, EVA lines) comes from Wenbo's string table, which is English, and stays so (hard rule 3:
we never type the original's text, translated or not). If he ever has a Chinese edition's string table, the importer
could read it as it reads the English one.

## What the engine lacks

- **A language.** The manifest names one culture and one list of Fluent files; there is no setting for the player.
- **Characters.** The interface fonts (FreeSans) have no Chinese characters, and FreeType draws a missing character as
  an empty box.
- **Line breaks.** `WidgetUtils.WrapText` breaks lines only at spaces, which Chinese text doesn't have, so a long
  Chinese line never wraps.

## Approach

One engine patch, `0144-interface-languages.patch`, written to upstream standard:

- `Settings.Player.Language`: the language the player picked, or none for the mod's own.
- The manifest's `FluentLanguages` names, for each language, the Fluent files that load after the mod's
  `FluentMessages`. The bundle already lets a later file override an earlier one's messages
  (`AddResourceOverriding`), so a translation gives only the messages it translates and every other message stays
  English. The language's code is also the bundle's culture, for its plural rules.
- A font may name `Fallbacks`: fonts that draw a character the font lacks. `IFont.HasGlyph` tells whether a font has
  one; a character that no font has is drawn by the first font, as before. Latin text keeps its look.
- `WrapText` may break a line before or after a CJK character as well as at a space.

The mod:

- mounts macOS's own fonts folder read-only and names Hiragino Sans GB, the Simplified Chinese interface font that
  macOS ships as a file, as the fallback of every interface font. No font is downloaded or committed.
- adds a language choice to the settings' display panel; it takes effect on the next start, as the engine's own
  window settings do. The engine reads the language once a game, so a map loaded before the restart keeps the
  interface in one language.
- keeps its translations in `mods/yr/fluent/zh/`, one file for each of the interface's Fluent files: upstream's
  common files, the ra2 mod's interface files, and ours. Rules' names come from his string table and aren't
  translated.

## Rejected

- **Switching fonts by language** (a Chinese font for everything when Chinese is chosen): Latin text in the Chinese
  font looks off, and a player's name in Chinese would still show boxes in English.
- **Downloading a free CJK font** (Noto Sans CJK): tens of megabytes in the repo, where macOS has its own.
- **Translating rules' names and descriptions**: they are the original's text.
- **Changing the language without a restart**: every widget caches its text and fonts; a restart is what the engine
  asks for other settings of its kind.

## Interfaces

- `Settings.Player.Language` (string, default none), the `FluentLanguages` mod module (language → its name and
  files), read through `Manifest.Get` like any other module.
- `FontData.Fallbacks` (font paths; one the machine lacks is left out), `IFont.HasGlyph(char)`.
- `WidgetUtils.WrapText` breaks at CJK characters; `WidgetUtils.FindLineBreak` is the pure break search and
  `WidgetUtils.CanBreakBetween` the rule between two characters, both unit-tested (`LineBreakTest`).
- `FluentLanguages.Interface(language, ownCulture, ownFiles)` picks the culture and files, unit-tested
  (`TranslationsTest`, which also parses every Chinese file as the game does).

## Tests

- NUnit: where a line may break (spaces, before and after CJK characters, never before CJK closing punctuation).
- pytest: every message of a translation file exists in the English file it translates, with the same variables,
  once; a translated message keeps every attribute and the value of its English one; mod.yaml names every
  translation file.
- Test map `chinese-interface`: its `launch.settings` starts the game with `Player.Language=zh` (the test-map runner
  passes a map's own settings to the game); messages of ours and of upstream's come out Chinese, values filled in.
  The headless platform's fonts have no width, so wrapping is checked by the unit tests and a drawn picture.

## Known limits

- The game's own text stays English.
- Hotkey names (the settings' hotkeys panel) and the map editor stay English; nobody plays in the editor.
- iOS reads fonts from a different system folder; the iOS port names its own fallback when it builds the language.
