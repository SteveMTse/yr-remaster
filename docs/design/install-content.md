# Design: content installer (`tools/import/install_content.py`)

## Purpose

OpenRA reads a mod's original game archives from its content folder
(`~/Library/Application Support/OpenRA/Content/<mod-id>/` on macOS, from
`Platform.cs`). The installer copies the archives the mod needs out of Wenbo's own
installed copy (`$YR_ORIGINAL_DIR`, default `~/Games/RA2`), records what it copied,
and can later verify the content folder. It never modifies or moves the source,
and it never downloads anything (CLAUDE.md hard rule 2).

## Where the file list comes from

Never from a list in our code. The mod's own content definitions are the truth, so
the same tool serves `ra2` now and `yr` once M2 gives it content definitions:

1. `mods/<mod-id>/mod.yaml` → top-level `ModContent` → `Packages` → every
   `ContentPackage@*` child: its `Identifier`, `TestFiles` (comma-separated) and
   `Required` (`true`/`false`, any case; absent means false). `ModContent` →
   `Sources` lists installer files as child keys `<mod>|<path>` (for example
   `ra2|installer/origin.yaml`), resolved as `mods/<mod>/<path>`. As in the
   engine's `ModContent.LoadSources`, only child keys count; a value on the
   `Sources` line is ignored.
2. In every installer file, any node anywhere whose key starts with
   `^SupportDir|Content/<mod-id>/` names a destination file. That covers `Copy`,
   `ExtractMscab` and `extract-iscab`/`Extract` actions alike. If such a node lies
   below a `ContentPackage` node, that node's `Name` child is the package.
3. A destination's **name** is the text after `^SupportDir|Content/<mod-id>/`.
   TestFiles entries use the same prefix. Names with `..` segments, a leading `/`,
   or nothing after the prefix are errors.
4. The result is one entry per distinct name, sorted by name. Its package is the
   `ContentPackage` from mod.yaml whose TestFiles list the name; otherwise the
   installer's `ContentPackage` `Name`; otherwise none. It is **required** when
   that package (looked up by Identifier in mod.yaml) has `Required: true`.

For `ra2` this yields `language.mix` (base, required), `ra2.mix` (base,
required) and `theme.mix` (music, optional).

### MiniYAML subset (from `engine/OpenRA.Game/MiniYaml.cs`)

- Indentation level: each tab is one level; four spaces are one level.
- Comment: from the first `#` not preceded by `\` to the end of the line.
- Key and value: split at the first `:`; both trimmed; an empty value is none.
  `\#` in a value becomes `#`. Lines whose key is empty after that are skipped.
- A line's parent is the closest earlier line one level lower. A line more than
  one level deeper than the previous line is an error ("bad indent", with the
  file name and line number).

## Finding the source file

The source file has the destination's base name, matched case-insensitively in
the top level of the source folder (Wenbo's copy has `THEME.MIX`; the mod wants
`theme.mix`). Only regular files count. If two files match a name in different
cases, that's an error: we won't guess.

## Interfaces

```
tools/import/content_spec.py      parse_miniyaml(), read_content_spec()
tools/import/install_content.py   the CLI and its install/verify logic
```

```
install_content.py [--mod ID] [--source DIR] [--content-dir DIR] [--mods-dir DIR]
                   [--manifest FILE] [--verify] [--dry-run]
```

| Option | Default |
|--------|---------|
| `--mod` | `ra2` |
| `--source` | `$YR_ORIGINAL_DIR`; error (exit 2) if neither is given, except with `--verify` |
| `--content-dir` | `~/Library/Application Support/OpenRA/Content/<mod>` |
| `--mods-dir` | `<repo>/mods` |
| `--manifest` | `<repo>/generated/content-manifest.json` |

Exit codes: 0 success; 1 a required file is missing or a verified file doesn't
match; 2 usage or configuration errors (bad options, unreadable content
definitions, unsafe folders, ambiguous source names).

## Install

1. Read the spec; find every source file. If a **required** file is missing, print
   every missing required file and exit 1 **before copying anything**. A missing
   optional file is reported and skipped.
2. Refuse (exit 2) when the content folder is the source folder, lies inside it,
   or contains it; and when the source folder lies inside the repository (the game
   folder must never be in the repo).
3. For each found file: if the destination exists with the same size and SHA-256,
   it is `up-to-date`; otherwise copy it to a temporary file in the destination
   folder, hash the temporary file and compare it with the source hash, and only
   then rename it over the destination. An interrupted or bad copy never replaces
   a good archive, and the temporary file is removed on any failure. The source is
   only ever opened for reading.
4. Write the manifest (below) and print one line per file:
   `copied`, `up-to-date` or `missing (optional)`, with the name and size.
   Running the installer twice gives `up-to-date` for everything the second time.

`--dry-run`: the same checks and report, but each would-be copy is reported as
`would copy`, and nothing is written: no folders, files or manifest.

## Manifest (`generated/content-manifest.json`, git-ignored)

```json
{
  "version": 1,
  "mods": {
    "ra2": {
      "source": "/Users/wenboxie/Games/RA2",
      "content_dir": "/Users/wenboxie/Library/Application Support/OpenRA/Content/ra2",
      "files": [
        {"name": "language.mix", "source_name": "language.mix", "package": "base",
         "required": true, "size": 53116040, "sha256": "…"}
      ]
    }
  }
}
```

Writing one mod's entry keeps the other mods' entries. Only files that were
installed or found up to date are listed. Keys are sorted, two-space indented,
and the file ends with a newline, so reruns produce identical files.

## Verify (`--verify`)

Reads the manifest entry for the mod (exit 2 if there is none: "run the installer
first"). It re-reads the spec and, for each spec file, checks the content folder:
- `ok`: size and SHA-256 equal the manifest's;
- `mismatch`: different (exit 1);
- `missing`: a required file is absent (exit 1);
- `absent (optional)`: an optional file is absent and not in the manifest (fine).

A spec file absent from the manifest but present in the folder is a `mismatch`
(the manifest is stale). Verify writes nothing.

## Alternatives rejected

- **A hard-coded file list.** The plan warns against it, and the yr mod would
  need its own copy. Reading the mod's content definitions keeps one truth.
- **Letting OpenRA's in-game installer do it.** It expects a disc or a Windows
  registry entry, neither of which exists on this Mac.
- **Symlinking the archives instead of copying.** Cheaper, but then the content
  folder depends on the game folder staying in place, and the iOS port (M13) needs
  real copies anyway.
- **SHA-1 to match the installer YAML's ID hashes.** The plan asks for SHA-256.
  The ID hashes identify an install source, not the archives we copy.
