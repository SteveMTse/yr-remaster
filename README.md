# YR Remaster

A personal remaster of Red Alert 2 and Yuri's Revenge for macOS (and later iOS),
built on the [OpenRA](https://www.openra.net) engine and the
[OpenRA Red Alert 2 mod](https://github.com/OpenRA/ra2). It plays with the
original game files from your own installed copy; this repository contains no
game data and never will.

EA has not endorsed and does not support this product.

## Requirements

- macOS on Apple Silicon, Xcode command-line tools, `make`
- .NET SDK 6.0 (pinned by `global.json`)
- Python 3.11+ for the tools in `tools/`
- Your own installed copy of Red Alert 2. The installer copies from the
  *C&C The Ultimate Collection* (Origin) release. It recognises the original disc
  and The First Decade too, but refuses them, because their files must be extracted
  from installer archives first.

## Build and run

```bash
make
```

```bash
./launch-game.sh Game.Mod=ra2
```

`platform/macos/dev-app.sh` builds `build/YR Remaster (dev).app`, an ad-hoc
signed launcher for this checkout that gives the game a bundle id and window
macOS tools can address.

`platform/macos/package-app.sh 1.0` packages the whole game with its .NET runtime as
`build/YR Remaster.app`, to run from `/Applications` without this checkout. The app holds the
files that `make import` writes from your copy of the game, so keep it on your own Macs. The
script downloads the .NET runtime from NuGet, and the engine's country database from GitHub
when that one is older than 30 days. It hasn't run for real yet, only in tests and in a
rehearsal with stand-ins for the downloads. The design is in
[docs/design/mac-app.md](docs/design/mac-app.md).

## Installing the game content

The game needs the original archives in OpenRA's content folder
(`~/Library/Application Support/OpenRA/Content/<mod>`).
`tools/import/install_content.py` copies them from your installed copy:

```bash
tools/import/install_content.py --source ~/Games/RA2 --dry-run
```

```bash
tools/import/install_content.py --source ~/Games/RA2
```

```bash
tools/import/install_content.py --verify
```

- The file list comes from the mod's own content definitions (`mod.yaml` and its
  installer files), not from a list in the tool.
- Before copying anything it checks that the folder is a release the mod knows,
  by the installers' SHA-1 IDs, that the release installs by copying, and that
  every required file is there.
- The source folder is only read. Each copy is hashed before it replaces
  anything, and the result is recorded in `generated/content-manifest.json`
  (git-ignored) for `--verify`.
- `--source` defaults to `$YR_ORIGINAL_DIR`; `--mod` defaults to `ra2`;
  `--verify` checks the content folder the manifest recorded.
  `--help` lists every option. The design is in
  [docs/design/install-content.md](docs/design/install-content.md).

Started without its archives, `yr` can install them itself: put your copy at
`~/Games/RA2` or `/Users/Shared/Games/RA2`, then choose "Advanced Install" and "Detect Disc
or Installation", and tick "Game Music" to install that too. Files keep their permissions
when they are copied, so open the shared copy to the Mac's other accounts:

```bash
chmod -R a+rX /Users/Shared/Games/RA2
```

## Documentation

- [docs/PLAN.md](docs/PLAN.md): milestones and acceptance criteria
- [docs/STATUS.md](docs/STATUS.md): current state
- [docs/DECISIONS.md](docs/DECISIONS.md): design decisions
- [docs/CREDITS.md](docs/CREDITS.md): sources and licences

The upstream mod's own documentation is in its
[wiki](https://github.com/OpenRA/ra2/wiki).
