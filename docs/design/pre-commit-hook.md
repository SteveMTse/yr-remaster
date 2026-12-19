# Design: game-data pre-commit hook

## Purpose

Hard rule 1 (CLAUDE.md) says original game data and anything derived from it never
enters git. `.gitignore` stops accidental `git add .`, but not `git add -f`, files
renamed into a tracked folder, or a pattern someone forgot. The hook is the check
that runs before anything can be pushed, and CI runs the same script over every
tracked file, so one script defines what counts as game data.

## Pieces

| File | Role |
|------|------|
| `tools/git/pre-commit` | The check itself (bash). |
| `tools/git/allowlist.txt` | Exact paths that may have blocked names: the upstream ra2 files. |
| `tools/git/hook-launcher` | A tiny POSIX `sh` script that `make hooks` **copies** into the hooks folder as `pre-commit` and `pre-merge-commit`. It runs the tracked check from the current work tree. |
| `tools/git/install-hooks.sh` | The installer behind `make hooks`. |

## Interfaces

```
tools/git/pre-commit          # check the files staged for this commit (hook mode)
tools/git/pre-commit --all    # check every path in the index (CI and audits)
tools/git/pre-commit --help
```

- Exit 0: nothing blocked. Exit 1: one or more paths blocked; each is printed on
  stderr with the reason. Exit 2: bad usage, not inside a git work tree, or git
  couldn't list the files. Every non-zero exit stops the commit.
- `--all` reads the index, so it includes staged additions as well as committed
  files.
- Reads `tools/git/allowlist.txt` from the repository root: exact repo-relative
  paths, `#` comments and blank lines ignored. A missing allowlist means an empty one.

```
make hooks    # runs tools/git/install-hooks.sh
```

- Installs the launcher as `pre-commit` and `pre-merge-commit` in
  `$(git rev-parse --path-format=absolute --git-common-dir)/hooks`, so linked
  worktrees share it. Exit 0 on success, also when it is already installed.
- **Refuses, and installs nothing**, when `core.hooksPath` is set, even to an empty
  value: git then ignores the hooks folder, and installing into the configured one
  could make the hooks run in other repositories. It also refuses when either hook already
  exists and isn't ours. A hook is ours if it contains the launcher's marker line,
  or is a symlink whose target ends in `tools/git/pre-commit` (the M0 draft
  installed one).

## Rules

The path is compared in lower case (macOS file systems ignore case, so
`GENERATED/` is `generated/`). A path is **blocked** unless it is listed in the
allowlist (compared exactly, case and all), when:

1. its extension is one of
   `mix shp vxl hva tmp pal csf aud bag idx bik wav map mpr yrm ini mmx yro`; or
2. it is, or lies under, a data folder: `engine`, `engine_temp`, `generated`,
   `build`, `.delegation`; or
3. it is, or lies under, something named exactly `imported`, at any depth: the importers
   write what they take from the game's files into folders of that name, and a backup or
   another mod may hold a copy of one; or
4. it lies under `mods/yr/maps/` but not `mods/yr/maps/test/`. This holds for a copy of
   the mod in any folder, such as a packaging script's, as long as it keeps the name
   `mods/yr`; or
5. it is, or lies under, a packaged app (`*.app`), which holds the imported values
   ([mac-app.md](mac-app.md)), or it is what such an app is packed into: an installer, a
   disk image or an archive (`dmg pkg exe appimage zip tar tar.gz tgz`). We commit no
   archive of our own, so none needs an exception.

`.gitignore` has rules 1, 3 and 5 too, so that `git add .` doesn't pick such files up in
the first place. Of rules 2 and 4 it has this checkout's own folders.

`ini`, `mmx` and `yro` go beyond the plan's list: the original rules come as INI
files and YR ships its maps as `.mmx`/`.yro` archives. Nothing upstream tracks
them, and OpenRA mods don't use INI files.

Hook mode checks every staged path except deletions
(`git diff --cached --name-only --diff-filter=d -z`), so removing a mistake is
never blocked. NUL-separated output keeps paths with spaces or newlines intact.

## Why a copied launcher, not a symlink

Git silently skips a hook it can't run, and a dangling symlink counts as missing.
A symlink to the script stops working without a word when the repository folder
is moved or renamed, or when the worktree it pointed into is removed. The
launcher is a copy that resolves the script at run time from the current work
tree, and it **refuses the commit** when the script is missing (for example after
checking out a commit from before the hook existed). Edits to the check still
apply at once; only edits to the launcher itself need `make hooks` again.

## What the hooks don't cover

`git commit --no-verify`, cherry-pick, rebase, and fast-forward merges and pulls
(which create no commit) run neither hook. Merges that create a merge commit run
`pre-merge-commit`, which is why it is installed too. CI's `--all` audit is the
backstop for the rest; it runs only after a push, so don't bypass the hook.

## Alternatives rejected

- **A Python hook.** It would need a particular Python on every machine that
  commits; bash and git are always present on macOS and in CI.
- **Ignore patterns only.** They don't stop `git add -f`, and CI can't use them
  to audit what is already tracked.
- **Allowlist by glob.** Exact paths keep the exception list as small as the 19
  upstream files it exists for; a glob such as `mods/ra2/bits/*.shp` would let new
  files through.
- **`core.hooksPath = tools/git`.** It needs no installer, but it would replace
  any other hooks Wenbo installs, and git would still skip the hook silently in a
  checkout that predates it.
