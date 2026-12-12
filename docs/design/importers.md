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

## Rules: `rules_from_ini.py`

Designed in its own section once the strings importer lands (M2 step 4):
the INI parser, the mapping table `ini_mapping.yaml`, unit conversions and their
derivation (`docs/DECISIONS.md`).
