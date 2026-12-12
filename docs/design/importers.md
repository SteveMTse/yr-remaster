# Design: game-data importers (`make import`)

## Purpose

The remaster takes numbers (costs, HP, speeds, …) and text (names, briefings) from
Wenbo's own files at import time, never from our memory or our source
(CLAUDE.md hard rule 3). `make import` turns his INI rules and CSF string tables
into git-ignored OpenRA data that the `yr` mod loads.

## Pipeline

```
Content/yr/*.mix ──(engine utility --extract)──▶ generated/extract/{rulesmd,artmd,rules,art}.ini, ra2md.csf
generated/extract/ra2md.csf ──csf_to_fluent.py──▶ mods/yr/fluent/imported/game.ftl
generated/extract/*.ini ──rules_from_ini.py + ini_mapping.yaml──▶ mods/yr/rules/imported/values.yaml
```

`tools/import/run_imports.py` (behind `make import`) runs the steps in order and
prints each step's time. Every output path is git-ignored and blocked by the
pre-commit hook.

### Extraction goes through the engine

The INI and CSF files live inside MIX archives whose headers are Blowfish-encrypted
with an RSA-wrapped key. `extract_game_files.py` runs the engine's own utility
(`OpenRA.Utility.dll yr --extract <names>`) with `generated/extract/` as the working
directory, so the files are found exactly as the game finds them: through `yr`'s
mounts and load order, so YR's `rulesmd.ini` is the one from `expandmd01.mix` if
that archive overrides it. Rejected: a Python MIX reader, for the same reason as
in `yr-mod.md` (it could disagree with the engine).

## Strings: `csf.py` and `csf_to_fluent.py`

**Which file.** Only `ra2md.csf`. Yuri's Revenge reads that one table, and it
holds RA2's labels as well as YR's.

**CSF format** (little-endian; checked against the real file's structure, not
given to the model as bytes):

| Part | Layout |
|------|--------|
| Header, 24 bytes | `" FSC"`, u32 version (3), u32 label count, u32 string count, u32 unused, u32 language |
| Label | `" LBL"`, u32 number of strings, u32 name length, name (ASCII) |
| String | `" RTS"` or `"WRTS"`, u32 length in UTF-16 code units, the UTF-16LE bytes with every byte inverted (`~b`) |
| `WRTS` extra | u32 length, ASCII bytes (an audio file name); kept, not used |

The parser is strict: an unknown chunk tag, a truncated field, label or string
counts that disagree with the header, or bytes left over are errors that name
the byte offset. A label can carry zero or several strings; the game shows the
first, so the importer uses the first and counts the others in its summary.

**Fluent keys.** `csf-` + the label lowercased, with every character outside
`[a-z0-9_-]` replaced by `-` (`Name:E1` → `csf-name-e1`). CSF lookups ignore case,
so lowercasing loses nothing. The prefix keeps the keys apart from the engine's
and upstream's Fluent messages. Two labels that map to the same key are an error
(the real table has none). Committed YAML, chrome and Lua refer to these keys only.

**Fluent values.** Every value is written on one line, so Fluent's multi-line and
indentation rules never apply. Characters Fluent would trim or treat as syntax
are written as string-literal placeables:

- line feed → `{"\u000A"}`; any other control character → `{"\uXXXX"}`;
- `{` → `{"{"}`, `}` → `{"}"}`;
- leading and trailing spaces → `{" "}` each (Fluent trims them);
- an empty value → `{""}`.

The engine's Fluent library (Linguini) must read back exactly the original
string. `OpenRA.Mods.YR.Tests` checks that on a committed fixture made only of our
own strings that cover every rule above.

## Rules: `ini.py`, `rules_from_ini.py`

### INI semantics (`ini.py`)

The parser follows the INI reader in EA's GPL source release of Red Alert
(`REDALERT/INI.CPP`, `READLINE.CPP`, `SEARCH.H` in
electronicarts/CnC_Remastered_Collection), the code Tiberian Sun and Red Alert 2
grew from:

- Only LF ends a line; every CR is dropped. Each whole line is trimmed of ASCII
  whitespace (C `isspace`) before anything else.
- Lines before the first header are ignored. A header line starts with `[` and
  contains `]`; the name is the text between, trimmed; the rest is ignored. A `[`
  line without `]` is an ordinary line, so the entries after it stay in the
  current section.
- `;` starts a comment anywhere on a line. A line without `=` is ignored, and so
  is a line whose key or value is empty after trimming.
- A section with no entries is not stored.
- Sections and keys are found by a CRC of their name; the parser matches them
  case-insensitively.
- A key that appears twice in a section is added twice to an index that is then
  sorted with `qsort` and searched with `bsearch`, so the original doesn't define
  which one wins. Two equal values are harmless; two different values make the key
  ambiguous, and reading it is an error naming both lines. (`rulesmd.ini` has no
  such key.)
- Bytes are decoded as Windows-1252, the files' code page.

Two deliberate differences, because Red Alert 2's own files need them:

- Lines aren't cut at the original's 128 characters. One setting in `rulesmd.ini`
  is longer, so the later games' limit is evidently larger.
- A repeated section is merged into the first. The original indexes both copies
  the way it does repeated keys, so a key whose copies disagree is ambiguous here
  too. (`artmd.ini` repeats one section, and its copies don't conflict.)

### Mapping

`tools/import/ini_mapping.yaml` (committed) lists, per INI key, the OpenRA trait
field it sets and the conversion to apply. M2 covers the simple numeric keys of
units, buildings and weapons; structure (which traits an actor has) stays in the
hand-written YAML. The importer writes values only for actors and weapons that the
mod's rules already define, because a value on an actor with no traits would make a
broken actor.

### Unit conversions

| RA2 | OpenRA | Conversion | Basis |
|-----|--------|------------|-------|
| distance in cells (`Range`, `Sight`) | `WDist` | × 1024, rounded | a cell is 256 leptons in RA2 and 1024 units (`1c0`) in OpenRA |
| facing rate (`ROT`) | `WAngle` per tick | × 4 | RA2 facings run 0–255, `WAngle` 0–1023; upstream uses the same factor |
| time in frames (`ROF`) | ticks | × 1 | one RA2 frame is one OpenRA tick, as upstream ra2 balances it; game speed is set by the mod's `Timestep` |
| `Speed` | `WDist` per tick | × 15 | **calibrated, not derived**: the factor upstream ra2 uses throughout its play-tested rules. The game's own formula couldn't be confirmed from a primary source; verify it before M5's fidelity pass |
| `Strength`, `Cost`, `Damage`, `Power` | same | × 1 | same units |

The full derivation goes in `docs/DECISIONS.md` with the importer.
