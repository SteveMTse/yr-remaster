# Design: the `yr` mod skeleton

## Purpose

`yr` is the mod the remaster ships: Red Alert 2 plus Yuri's Revenge on the current
engine. M2 creates it so that it loads both games' archives, carries our own C#
assembly and test project, and is what `make`, `launch-game.sh` and the importers
target. Gameplay content (YR units, Yuri) starts in M3; until then `yr` plays like
`ra2`, but on YR's archives.

## Approach: `yr` layers on `ra2`, it doesn't copy it

`mods/yr/mod.yaml` mounts the upstream mod as a package (`$ra2: ra2`) and lists
`ra2|…` files for everything it shares, followed by its own `yr|…` files.
MiniYAML merges later files over earlier ones, so a `yr` file overrides an
upstream actor field by field and removes traits with `-Trait:`. Files that
diverge a lot later (for example a whole faction's rules) are forked into
`mods/yr/` in the commit that changes them, and the `ra2|` line is dropped.

Rejected: copying `mods/ra2` to `mods/yr`, as PLAN.md M2 step 2 first suggested.
That duplicates 183 files and 8 MB on day one, against the no-duplication rule.
Every upstream fix would then have to be ported by hand, and a review couldn't
tell our changes from the copy. Layering keeps `mods/ra2` as the untouched
upstream reference the plan asks for, and keeps upstream merges cheap.

Manifest sections that can't merge (one value per mod) are written in full in
`yr`: `Metadata`, `FileSystem`, `Assemblies`, `MapFolders`, `LoadScreen`, and
the `fluent/mod.ftl` that holds our own title. `SupportsMapsFrom: ra2`, so the
upstream maps (GPL, made for OpenRA) work as skirmish maps until M5 brings our own.

## Content: its own folder and content-installer mod

- Game mod `yr`: `FileSystem: ContentInstallerFileSystem`, content folder
  `^SupportDir|Content/yr`, `ContentInstallerMod: yr-content`.
- Content mod `mods/yr-content/` (`ModContent` with `Mod: yr`) defines the RA2
  and YR packages and one installer source, `origin` (C&C The Ultimate
  Collection, Wenbo's copy), identified by a YR archive's SHA-1 and looked for in
  the folders that the installer's prompt names ([mac-app.md](mac-app.md)). The disc
  and First Decade sources are left out until someone has those copies to verify
  them against.
- `yr` gets its own folder instead of sharing `Content/ra2`, so it needs nothing
  from the reference mod at run time, and the iOS build (M12) ships one folder.
  The cost is the RA2 archives copied twice on the Mac (about 0.5 GB).
- `tools/import/install_content.py --mod yr` installs it with no code change:
  the tool follows `ContentInstallerMod` (task 0011).

### Load order

The engine resolves a file from the **last** mounted package that contains it
(`FileSystem.OpenPackage`/`TryOpen` use `LastOrDefault`). YR's own game loads
expansion archives before base archives, and the first match wins there. So in
`ContentPackages` each YR archive comes **after** the RA2 archive it overrides,
and `expandmd*.mix` comes last. Archives nested in `ra2md.mix` (YR's
counterparts of `cache.mix`, `local.mix`, …) are listed by name after their RA2
counterparts. Their names are taken from the engine's own listing of
`ra2md.mix` (below), not from memory.

## Archive access check: `--list-package`

The utility can extract a named file but has no command that lists a package.
`OpenRA.Mods.YR` adds one: `./utility.sh --list-package <package>` mounts the
mod's file system and prints the names the engine resolved in that package, one
per line, sorted. MIX archives only store name hashes; the engine knows a name
from the archive's local mix database. Entries it can't name are only counted
in the game's `debug.log` when it mounts the archive (the utility discards that
log channel, and `IReadOnlyPackage` doesn't expose the count). This is the
proof for M2's acceptance that the engine reads inside YR's archives, and the
source of the nested archive names. Its output never goes into git.

Rejected: a Python MIX reader (`tools/import/mixls.py`). RA2 MIX headers are
Blowfish-encrypted with an RSA-wrapped key, so it would reimplement what
the engine already does, and could disagree with it.

## C# projects

- `OpenRA.Mods.YR/` references `OpenRA.Game`, `OpenRA.Mods.Common`,
  `OpenRA.Mods.Cnc` and `OpenRA.Mods.RA2` (not copied: `Private=False`, like
  `OpenRA.Mods.RA2` does with the engine). It builds into the engine's `bin/`
  with the engine's `Directory.Build.props`, so `make check` and the analyzers
  cover it. `TreatWarningsAsErrors` is on.
- `OpenRA.Mods.YR.Tests/` is NUnit, with the engine test project's package
  versions. `make test` runs it, and `make test` checks the YAML of both `ra2`
  and `yr`.
- Both join `OpenRA.Mods.RA2.sln`. The Mod SDK builds every `*.sln` in the
  repository root.

## Test maps

Gameplay fixes get a test map under `mods/yr/maps/test/<name>/`, mounted through
`MapFolders` so `./launch-game.sh Game.Mod=yr Launch.Map=<name>` starts it directly.
A test map plays itself: its Lua script sets up each case, watches the result, and
prints `TEST <name> <case>: PASS|FAIL (...)` and finally `TEST <name> done` to
`lua.log`. A crash shows as a missing verdict, so a run passes only when every case
printed PASS and the `done` line came. The map is revealed (fog off, explored map
on, both locked) and the script moves the camera to each case, so a run can also be
watched; pass `Game.ViewportEdgeScroll=False` when the window starts in the
background, or the view drifts to wherever the mouse is. They are our own work: the
terrain comes from upstream's Blank map (not a Westwood map) with whatever we add,
never from the game's maps. They use `Visibility: MissionSelector` and the category
"Test", so they stay out of the skirmish map list.

## Interfaces

- `mod.config`: `MOD_ID="yr"`, and the values that the macOS app is packaged with
  ([mac-app.md](mac-app.md)).
- `./launch-game.sh` starts `yr`; `Mod=ra2 ./utility.sh …` and
  `./launch-game.sh Game.Mod=ra2` still reach the reference mod.
- `OpenRA.Mods.YR.UtilityCommands.ListPackageCommand : IUtilityCommand`, name
  `--list-package`, one argument.
