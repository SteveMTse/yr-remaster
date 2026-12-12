# Design: game-data pre-commit hook

## Purpose

Hard rule 1 (CLAUDE.md) says original game data and anything derived from it never
enters git. `.gitignore` stops accidental `git add .`, but not `git add -f`, files
renamed into a tracked folder, or a pattern someone forgot. The hook is the
enforcing check, and CI runs the same script over every tracked file, so one
script is the single source of truth for what counts as game data.

## Interface

```
tools/git/pre-commit          # check the files staged for this commit (hook mode)
tools/git/pre-commit --all    # check every tracked file (CI and manual audits)
tools/git/pre-commit --help
```

- Exit 0: nothing blocked. Exit 1: one or more paths blocked; each is printed on
  stderr with the reason. Exit 2: bad usage or not inside a git work tree.
- Installed by `make hooks` as a symlink at `$(git rev-parse --git-path
  hooks)/pre-commit`, so edits to the script take effect without reinstalling.
- Reads `tools/git/allowlist.txt` from the repository root: exact repo-relative
  paths, `#` comments and blank lines ignored.

## Rules

A path is **blocked** unless it is listed in the allowlist, when either:

1. its extension, compared case-insensitively, is one of
   `mix shp vxl hva tmp pal csf aud bag idx bik wav map mpr yrm`; or
2. it lies under a data folder: `engine/`, `engine_temp/`, `generated/`, `build/`,
   `.delegation/`, any `imported/` folder below `mods/yr/`, or `mods/yr/maps/`
   except `mods/yr/maps/test/`.

Hook mode checks added, copied, modified and renamed paths
(`git diff --cached --name-only --diff-filter=ACMR -z`). Deletions always pass, so
removing a mistake is never blocked. NUL-separated output keeps paths with
spaces or newlines intact.

## Alternatives rejected

- **A Python hook.** It would need a particular Python on every machine that
  commits; bash and git are always present on macOS and in CI.
- **Ignore patterns only.** They don't stop `git add -f`, and CI can't use them
  to audit what is already tracked.
- **Allowlist by glob.** Exact paths keep the exception list as small as the 19
  upstream files it exists for; a glob such as `mods/ra2/bits/*.shp` would let new
  files through.
