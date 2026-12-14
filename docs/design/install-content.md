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

Each rule below follows the engine code named in brackets, so the tool and the
game agree on what a mod needs.

0. **What the engine would merge is refused.** The engine's `Manifest` expands
   `Include:` nodes and runs `MiniYaml.Merge` before it reads `ModContent`, so
   repeated sections are combined, not "first wins". Rather than port `Merge`, the
   tool refuses (exit 2, naming file and line) everything `Merge` would change:
   - a top-level `Include`, a second top-level `ModContent`, or any top-level
     `Inherits*` or `-`-prefixed key (`Merge` resolves those at the top level too);
   - a repeated, `Inherits*` or `-`-prefixed key directly under `ModContent`,
     under `Packages`, or inside one package (`FieldLoader` builds a dictionary
     there, so the engine refuses repeats too);
   - a release key repeated across installer files (`MiniYaml.Load` merges them
     all), or a repeated key directly under a release.

   `TestFiles` is split on commas, empty parts are dropped and the rest are
   trimmed with .NET's whitespace set, as `FieldLoader` does. A whitespace-only
   part, which the engine would keep as a file named `""`, is an error.

   Repeats deeper down are not merged by the engine (origin.yaml repeats
   `ContentPackage` under `Install`) and are accepted.
1. `mods/<mod-id>/mod.yaml` → `ModContent` → `Packages` → **every** child,
   whatever its key [`ModContent.LoadPackages`]: its
   `Identifier`, `TestFiles` (comma-separated) and `Required` (`true`/`false`, any
   case; absent means false; anything else is an error, as in `FieldLoader`).
   `Sources` lists installer files as child keys `<mod>|<path>` (for example
   `ra2|installer/origin.yaml`), resolved as `mods/<mod>/<path>`; a value on the
   `Sources` line lists nothing [`ModContent.LoadSources`]. A reference whose path
   is absolute or has a `..` segment is an error.
2. In every installer file, any node anywhere whose key starts with
   `^SupportDir|Content/<mod-id>/` names a destination file. That covers `Copy`,
   `ExtractMscab` and `extract-iscab`/`Extract` actions alike; scanning the whole
   file finds a superset of what the engine would run, which is the safe side for
   an installer. If such a node lies below a node keyed exactly `ContentPackage`,
   that node's `Name` child is the package [`InstallFromSourceLogic` matches the
   exact key, so `ContentPackage@x` names nothing].
3. A destination's **name** is the text after `^SupportDir|Content/<mod-id>/`.
   TestFiles entries use the same prefix. A name with an empty, `.` or `..`
   segment, a leading or trailing `/`, or a backslash is an error, and so are two
   names that differ only in letter case (one file on APFS).
4. The result is one entry per distinct name, sorted by name. Its package is the
   mod.yaml package whose TestFiles list the name; otherwise the installer's
   `ContentPackage` `Name`; otherwise none. It is **required** when that package
   (looked up by Identifier in mod.yaml) has `Required: true`. A mod whose list
   comes out empty is an error: that is far likelier a parsing fault than real.

For `ra2` this yields `language.mix` (base, required), `ra2.mix` (base,
required) and `theme.mix` (music, optional).

### MiniYAML (a literal port of `MiniYaml.FromLines`)

`parse_miniyaml` ports the engine's parser branch for branch, quirks included,
because a "close enough" parser silently disagrees with the game on odd files:

- Lines split on `\n`; a `\r` is dropped only before a `\n`. When a file is
  read, a UTF-8 BOM is dropped and bytes that aren't UTF-8 become U+FFFD, as
  the engine's `StreamReader` does.
- Keys and values are trimmed with .NET's whitespace set, which unlike Python's
  `str.strip` keeps `\x1c`–`\x1f`.
- Indentation level: each tab is one level; four spaces are one level.
- Every non-empty line sets the level, **including whitespace-only and
  comment-only lines**: they close deeper levels and can raise "Bad indent in
  miniyaml at <file>:<line>" exactly as in the engine.
- Comment: from the first `#` not preceded by `\`; key and value split at the
  first `:`, both trimmed; the engine's mixed absolute/relative index comparison
  is kept. A value's `\ ` / ` \` whitespace guards are removed and `\#` becomes
  `#`. A line with an empty key makes no node.

Checked against the engine itself: a throwaway .NET program calling
`MiniYaml.FromString` on 30,000 random inputs (spaces, tabs, `:`, `#`, `\`,
`\r`, `\n`, letters, and the edge whitespace `\x1c` `\x1f` `\v` NEL NBSP and
U+3000) plus every `.yaml` under `mods/` gave the same tree, or the same error at
the same line, in every case. The unit tests pin the quirks.

## Finding the source file

When the source is an identified release, each file comes from that release's own
`Copy` entries, as the engine's `CopySourceAction` reads them:
`<source>/<Copy folder>/<entry value>`, resolved case-insensitively segment by
segment (Wenbo's copy has `THEME.MIX`; Origin's entry says `theme.mix`). So a
renamed copy (cnc's Covert Ops installs `scores-covertops.mix` from `SCORES.MIX`)
or one from a subfolder (d2k's `Copy: Dune 2000/data`) is found where the engine
finds it.
- Only the first entry for a destination counts, because the engine skips a
  target that already exists.
- A destination that release doesn't copy is `missing` for it, even if a file of
  that name sits in the source folder.
- A source path that is absolute or has a `..` segment is a content-definition
  error (exit 2). A source that is a symlink counts as missing. A path that
  leaves the source folder through a symlinked folder is refused (exit 2).

When the mod's installers define no `IDFiles`, no release can be identified. The
source file is then the regular file in the top level of the source folder whose
name matches the destination's base name, ignoring case. If two files match in
different cases, that's an error: we won't guess.

## Interfaces

```
tools/import/content_spec.py      parse_miniyaml(), read_content_spec(), read_releases()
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

Exit codes:
- 0: success.
- 1: a required file is missing, the source is not a known release, the identified
  release doesn't install by copying, or a verified file doesn't match.
- 2: usage or configuration errors (bad options, unreadable content definitions,
  unsafe folders, ambiguous source names).

## Identifying the release

The installer files say how to recognise each release they support: a source
node's `IDFiles` lists files of the release with the SHA-1 of the whole file or
of an `Offset`/`Length` byte range. As in `InstallerUtils.IsValidSourcePath`, a
release matches when every listed file exists (each path segment matched
ignoring case, as `FileSystem.ResolveCaseInsensitivePath` does) and its hash
matches; a file too short for its range does not match. The first matching
release, in Sources order, is the one. Releases without `IDFiles` identify
nothing and are skipped. If some release has `IDFiles` and none matches, the run
stops with exit 1 before anything is copied.

The tool only copies, so the identified release must install by copying: every
action it would run must be `Copy`. Its actions are the children of `Actions`
under the release's `Install` → `ContentPackage`, `BeforeInstall` and
`AfterInstall`, the only ones `InstallFromSourceLogic` runs. A release that
extracts (the disc's `ExtractMscab`) or runs no actions at all (The First
Decade's top-level `extract-iscab`, which this engine version never runs) is
refused with exit 1 and a message naming its actions. ID files that are
symlinks don't count, matching how source files are found. Wenbo's copy is
recognised as `origin` (C&C The Ultimate Collection) by its `theme.mix`, and
it installs by copying.

## Safety checks (all before anything is written)

Folders are compared by **identity** (`samefile` on the folder and each existing
parent), never as strings: APFS ignores letter case by default and symlinks give
one folder many names, so `~/games/ra2` *is* `~/Games/RA2`. Refused (exit 2):

- the content folder is the source folder, lies inside it, or contains it;
- the source folder lies inside the repository;
- the content folder lies inside the repository, unless it is under `build/` or
  `generated/` (git-ignored), because copied archives anywhere else are one
  `git add` from a commit;
- a destination whose parent folder resolves outside the content folder (a
  symlinked sub-folder);
- a manifest that is not valid JSON, has the wrong shape, or has a version other
  than 1. It is read before any copy, so a bad manifest can't strand copied files;
- a manifest path inside the source folder;
- a `--mod` that is not a plain name (it becomes a folder name).

## Install

1. Read the spec, identify the release, and find every source file. If a
   **required** file is missing, print every file's status (`missing`,
   `missing (optional)` or `found`) and exit 1 **before copying anything**.
2. For each found file: if the destination exists with the same size and SHA-256,
   it is `up-to-date`; otherwise copy it to a temporary file in the destination
   folder, hash the temporary file and compare it with the source hash, give it
   the normal file mode (the temporary file starts as 0600), and only then rename
   it over the destination. An interrupted or bad copy never replaces a good
   archive, and the temporary file is removed on any failure. The source is only
   ever opened for reading.
3. Write the manifest (below) and print one line per file: `copied`,
   `up-to-date` or `missing (optional)`, with the name and size. Running the
   installer twice gives `up-to-date` for everything the second time.

`--dry-run`: the same checks and report, but each would-be copy is reported as
`would copy`, and nothing is written: no folders, files or manifest.

## Manifest (`generated/content-manifest.json`, git-ignored)

```json
{
  "version": 1,
  "mods": {
    "ra2": {
      "release": "origin",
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

Paths are recorded resolved. `release` is null when no release has `IDFiles`.
Writing one mod's entry keeps the other mods' entries. Only files that were
installed or found up to date are listed. Keys are sorted, two-space indented,
and the file ends with a newline, so reruns produce identical files.

## Verify (`--verify`)

Without `--content-dir` it checks the content folder the manifest recorded. It
reads the manifest entry for the mod (exit 2 if there is none: "run the installer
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
- **SHA-1 for the copied archives too.** The installer YAML's SHA-1 values
  identify a release; they say nothing about the archives we copy, which the
  manifest pins with SHA-256 as the plan asks.
- **A Python parser "like" MiniYAML.** The first version was one; review found
  inputs where it and the engine disagreed. A literal port plus a differential
  check against the engine closes that class of bug.
