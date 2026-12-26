# Design: game-data importers (`make import`)

## Purpose

The remaster takes numbers (costs, HP, speeds, …) and text (names, briefings) from
Wenbo's own files at import time, never from our memory or our source
(CLAUDE.md hard rule 3). `make import` turns his INI rules and CSF string tables
into git-ignored OpenRA data that the `yr` mod loads.

## Pipeline

```
Content/yr/*.mix ──(engine utility --extract)──▶ generated/extract/{rulesmd,artmd,rules,art}.ini, ra2md.csf,
                                                   {aimd,ai,soundmd,evamd}.ini for the missions (mission-player.md),
                                                   thememd.ini for the music,
                                                   the theaters' *.ini for the tilesets,
                                                   and the SHP files of the listed buildings' animations
generated/extract/ra2md.csf ──csf_to_fluent.py──▶ mods/yr/fluent/imported/game.ftl
generated/extract/rulesmd.ini ──rules_from_ini.py + ini_mapping.toml──▶ mods/yr/{rules,weapons}/imported/values.yaml
generated/extract/{rulesmd,soundmd}.ini ──sounds_from_ini.py + sounds.toml──▶
                                                   mods/yr/{audio/imported/voices,{rules,weapons}/imported/sounds}.yaml
generated/extract/{thememd.ini,ra2md.csf} ──music_from_ini.py──▶ mods/yr/audio/imported/music.yaml
Content/yr/*.mix ──tilesets.py (engine utility --extract, --tileset-import)──▶
                                                   mods/yr/tilesets/imported/*.yaml
generated/extract/{rulesmd,artmd}.ini + *.shp ──civilian_buildings.py + civilian_buildings.toml──▶
                                                   mods/yr/{rules,sequences}/imported/civilians.yaml
generated/extract/artmd.ini + *.shp ──sequences_from_art.py + art_sequences.toml──▶
                                                   mods/yr/sequences/imported/{infantry,structures,effects}.yaml
Content/yr/*.mix ──ui_art.py + ui_art.toml (engine utility --extract, --png)──▶
                                                   mods/yr/uibits/imported/{flags,radar-<suffix>}.png
```

The sequences step is described in `m3a-rules.md`, the sounds and the music steps under "Sounds" and "Music" below.

The files of ours that the steps read (the mapping, the art list, the engine's index) are UTF-8, and
one that isn't is named with the first byte at fault (`text_files.py`).

The theaters' tilesets and the missions' civilian buildings are described in
`mission-maps.md`.

`tools/import/run_imports.py` (behind `make import`) runs the steps in order and
prints each step's time. Every output path is git-ignored and blocked by the
pre-commit hook.

Its last step imports nothing. It asks our utility command `--list-blank-sequences` which of
the mod's own sequences show nothing in any frame, in any tileset, and fails with their names.
A building whose art shows it only through its animations, with nothing in its main picture,
would otherwise stand on the map unseen while every test passes. Where we want no sequence of
what the art rules list for a soldier, its row in `art_sequences.toml` says so (`unused`), and
none is written. It can't be a lint, since the lint runs without the game's files. Upstream's
own blank sequences don't count, nor do shadows, and voxels aren't looked at. In an image that
upstream has too, ours are the sequences that our files name, or all of them once our files
give the image `Defaults`.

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
and upstream's Fluent messages. Two labels that map to the same key are an error.
Committed YAML, chrome and Lua refer to these keys only.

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
  whitespace (C `isspace`) before anything else. At the end of the file
  `Read_Line` clears its buffer, so a last line that no LF ends is never read.
- Lines before the first header are ignored. A header line starts with `[` and
  contains `]`; the name is the text between, trimmed; the rest is ignored. A `[`
  line without `]` is an ordinary line, so the entries after it stay in the
  current section.
- `;` starts a comment anywhere on a line. A line without `=` is ignored, and so
  is a line whose key or value is empty after trimming.
- A section with no entries is not stored.
- A key that appears twice in a section is added twice to an index that is then
  sorted with `qsort` and searched with `bsearch`, so the original doesn't define
  which one wins. Two equal values are harmless; two different values make the key
  ambiguous, and reading it is an error naming both lines.
- Bytes are decoded as Windows-1252, the files' code page.

Three deliberate differences, as Red Alert 2 may not read as Red Alert does:

- Lines aren't cut at the original's 128 characters. What limit the later games have
  isn't known, and a setting that loses its end would read as another.
- A repeated section is merged into the first. The original indexes both copies
  the way it does repeated keys, so a key whose copies disagree is ambiguous here
  too.
- Names are looked up by their exact spelling first, then by the one stored name
  that matches ignoring case. Red Alert's `Find_Section` and `Find_Entry` look up
  a CRC of the exact bytes, but the later games' rules may refer to a section in
  another letter case than its header, and the game uses such a reference. Names
  that differ only in case stay separate sections. Looking up a name that matches
  two stored spellings only by case is an error. Our rules know no letter case, so
  of two weapons that only their case tells apart the first fills ours, and the
  import reports that it doesn't read the other.

### What the importer may write

OpenRA merges every rules file into one tree, so writing `Mobile: Speed:` for an
actor that has no `Mobile` trait would quietly *add* that trait with defaults and
break the actor. The importer therefore writes a field only where the mod's own
rules, resolved by the engine, already have that trait or warhead:

1. `./utility.sh yr --rules-json --with-imported` (our command in `OpenRA.Mods.YR`)
   prints the merged, inheritance-resolved rules and weapons as JSON, without the
   abstract `^` templates, and beside them each rules node's own keys (`own`),
   templates included. It is told to leave out the files that hold the last import's
   values, or a value, and with it a trait, would outlive the hand-written rule that
   it was for. The buildings that `civilian_buildings.py` makes whole stay in, and so
   get their values as the hand-written ones do. It runs once per import; the engine's
   own `--resolved-rules` takes one actor per run, which would cost minutes.
2. `rules_from_ini.py` matches INI sections to those actors and weapons by name,
   ignoring case (upstream names them after the INI IDs), and writes only fields
   of traits and warheads the index lists.
3. It writes `mods/yr/rules/imported/values.yaml` and
   `mods/yr/weapons/imported/values.yaml`, each loaded last in its list. Values the
   importer can't convert stay as the hand-written rules have them, and the
   summary counts them.

The importer writes only the keys an INI section names, so an actor or weapon that
inherits another in OpenRA but has a section of its own in the INI takes its parent's
imported value for any mapped key its own section leaves out, where the original would use
the key's default. The Guardian GI inherits the GI, and each side's dog and engineer inherit
upstream's. Ten new weapons inherit too: the robot tank's and the siege chopper's guns, the
dogs' jaws and the garrison weapons inherit upstream's, and the Guardian GI's missiles
inherit upstream's and each other. Where a section leaves out a key that its parent's sets, our own rules
name the value, by hand (D-083), as those of two of the Yuri side's vehicles name their build time.

The importer reads YR's `rulesmd.ini` only. It is a complete rule set that
replaces RA2's `rules.ini` when the game runs in YR mode, and no M2 field comes
from the art files. `rules.ini`, `art.ini` and `artmd.ini` are still extracted for
the importers that need them later.

### Mapping

`tools/import/ini_mapping.toml` (committed) lists, per INI key, the OpenRA field
it sets and the conversion to apply. It is TOML rather than the YAML the plan
named, because Python's standard library reads TOML (`tomllib`) and has no YAML
parser, and our tools stay dependency-free.

- **Actors** (sections in `InfantryTypes`, `VehicleTypes`, `AircraftTypes`,
  `BuildingTypes`): `Strength` → `Health.HP`, `Cost` → `Valued.Cost`, `Sight` →
  `RevealsShroud.Range`, `Speed` → `Mobile.Speed` and `Aircraft.Speed`, `ROT` →
  `Mobile.TurnSpeed`, `Turreted.TurnSpeed` and `Aircraft.TurnSpeed`, `Armor` →
  `Armor.Type`, `Power` → `Power.Amount`, `Storage` → `StoresResources.Capacity`,
  `Adjacent` → `RequiresBuildableArea.Adjacent`, `BuildLimit` → `Buildable.BuildLimit`. A
  build limit converts only when positive: the original reads a negative one as how many
  may ever be built, which `Buildable` can't express, and `Buildable` reads 0 as no limit,
  so both are reported and kept.
- **What a missing key means**: a row may give a `default`, what the original reads where a
  section leaves the key out, as the format's public documentation (ModEnc) has it. The
  import writes nothing for such a section; the faithfulness harness compares the default
  with what our rules say there (D-135).
- **Names**: `UIName` → `Tooltip.Name` and, on an actor that can disguise, the
  `DisguiseTooltip.Name` its owner sees. `UIName` names a label of the string table, and
  the row writes the Fluent key the string import gives that label (`csf_key`), so
  upstream's names give way to the ones in the player's own table. The rules import reads
  the table too, and a label it has no message for keeps the hand-written name, since the
  engine would show the bare key; the import reports each one.
- **Cargo and crushing**: `Occupier` → `Passenger.CargoType`, `Passengers` →
  `Cargo.MaxWeight`, `Size` → `Passenger.Weight`,
  `OmniCrushResistant` → `Crushable.CrushClasses`. A passenger has one cargo type, so the
  infantry the original lets occupy buildings board with `Occupier`, which garrisons take
  alone, and every other infantry with `Infantry`; transports take both. Capacities and
  sizes count seats, as the original counts them. A garrison's capacity counts soldiers,
  but the engine's counts its passengers' weights, so the import reports any occupier
  that weighs more than one: a garrison would hold fewer of it than the original does.
  Every vehicle is in the crush class `vehicle`, and those an omni-crusher may crush also
  in `omnicrushable`, which only its locomotor crushes; a resistant vehicle keeps
  `vehicle` because the engine reads an empty value as a missing one, which a crush class
  list refuses. A soldier is in `omnicrushable` too, by a trait of its own (D-092).
- A row may name the type lists it applies to (`lists`). `Aircraft.Speed` and
  `Aircraft.TurnSpeed` (D-134) are limited to `AircraftTypes`: jumpjet infantry and
  vehicles have an `Aircraft` trait too, but their flight speed and turn rate are INI keys
  of their own, and `Speed` and `ROT` are how they move on the ground, so how they fly
  stays hand-written until those keys are mapped. A row may also name the actors of ours
  it is for (`actors`): `Image` → `RenderVoxels.Image` is for the missions' cargo plane
  alone, which the original draws as the type its section names; every other type keeps
  the art that our sequences give it (docs/design/mission-pieces.md). The import and the
  fidelity tools ask a row both in one place (`Row.is_for`).
- **Weapons** (sections with a `Warhead` key): `ROF` → `ReloadDelay`, `Range` →
  `Range`, `Burst` → `Burst`, `Damage` → the `Damage` of the weapon's one damage warhead
  (`SpreadDamage` or `TargetDamage`), and the INI warhead's `Verses` → that
  warhead's `Versus`. A weapon with no damage warhead, or more than one, keeps its
  hand-written values. `MinimumRange` → `MinRange` for every weapon with the key, so the
  weapons that have one, the landed siege chopper's shell among them, gain the original's.
- **Blasts** (D-149, `design/blasts.md`): `CellSpread` and `PercentAtMax` → the `Range` and
  `Falloff` of a damage warhead of a type that `spread_warheads` lists, and `ProneDamage` → its
  `Prone<N>Percent` damage type. They go wherever the Verses go: into the weapons with a section
  of their own, a missile's, the engine's and those of `[[general_weapon]]` rows. A missing key
  has the original's default: no spread, and the whole damage.
- **Shrapnel** (`[[shrapnel]]`, D-150): the projectile that a `weapon`'s section names gives in
  `ShrapnelWeapon` the weapon whose values ours, `thrown`, takes, and in `ShrapnelCount` the
  `Count` of the thrower's `Shrapnel` warhead. An earlier row may fill the thrower. A count
  below one, for which the original has rules of its own, is kept and reported.
- **Promotion** (`[[promotion]]`, `[[rank_bonus]]`, D-151, `design/promotion.md`): `Cost`
  times `VeteranRatio`, rounded up → `GainsExperience.ExperienceModifier`, with the ranks at 100
  and 200.
  `VeteranAbilities` and `EliteAbilities` choose, for each rank, which of the `[General]`
  bonuses its multipliers take, the elite's adding the veteran's; sight is capped at ten
  cells; a share that leaves nothing is refused. The rank that `SELF_HEAL` names heals, every `RepairRate` minutes. `Trainable=no` →
  no experience gained. A missing `[General]` key keeps the template and is reported.
- **Ammunition**: `Ammo` → `AmmoPool.Ammo`, for every actor with the key: Boris's strike
  plane, and the aircraft whose `AmmoPool` upstream wrote by hand, which give way to the
  original's.
- **Boris's air strike**: `AirstrikeTeam`, `AirstrikeTeamType` and `AirstrikeRechargeTime`
  → `AirstrikeOnAttack`'s `SquadSize`, `UnitType` and `RechargeTicks`, and the same keys
  with `Elite` in front → the same fields of `AirstrikeOnAttack@elite`.
- **Spawned missiles** (`[[spawner]]`, `[[missile]]`, `[[missile_flight]]`): a launcher's
  `Spawns` and `SpawnsNumber` → `MissileSpawnerParent.Actors`, the missile named once
  for each place aboard, and its `SpawnRegenRate` → `RespawnTicks`; a carrier's the same
  fields of `CarrierParent`, for the aircraft it carries. A missile has no
  section for its flight: `[General]` names its actor with `<prefix>Type` and gives its
  flight under the same prefix (`PauseFrames`, `TiltFrames`, `PitchInitial`,
  `PitchFinal`, `Acceleration` → `BallisticMissile`'s `RestTicks`, `TiltTicks`,
  `InitialPitch`, `LaunchPitch`, `Acceleration`); its own section gives what any actor's
  does, its `Strength` and the top `Speed` its flight accelerates to among them.
  The launcher's two weapons, a rookie's and an elite one, take their range and reload
  from the launcher's INI weapon, which sets the pace of its launches, their damage from
  `<prefix>Damage` and `<prefix>EliteDamage`, and their `Versus` from the warheads
  `[CombatDamage]` names for each rank, under a prefix that needn't be the flight's.
  Where one of these keys is missing, our value stays, and the import says so.
- **Armor names**: the 11 `Verses` entries are, in order, none, flak, plate,
  light, medium, heavy, wood, steel, concrete, special_1 and special_2. Upstream
  calls them `None` … `Concrete`, `Drone` and `Rocket`; both the order and the two
  special names were checked against upstream's weapons, and they agree on every
  one. Upstream spells 14 actors' armor in lower case, which its versus tables
  never match; the import writes the capitalized names.
- **What a weapon can't harm** (D-140): each armor at 0 % in the `Verses` above goes to the
  weapon's `InvalidTargets` too, as `Armor.<name>`, after the types our rules refuse by
  hand. The weapons that `[[missile]]` and `[[general_weapon]]` rows fill take no such refusals: a missile, a bomb and
  a superweapon harm whatever stands where they go off. A weapon that harms every armor gets `Armor.Unnamed`, which no actor bears, so
  that it doesn't inherit another's refusals: the engine reads an empty value as none.

- **Support powers** (`[[support_power]]`): a power's `RechargeTime` lives in a section of
  its own, which the building that holds the power names with `SuperWeapon`. For each
  building of the row's list, the time goes to `ChargeInterval` on every trait of the
  building's actor whose type, before any `@`, the row lists: the tech airport's two
  `ParatroopersPower` traits, one per side, take its one time. A building with a second
  power (`SuperWeapon2`) can't tell its two times apart and keeps them hand-written, as
  does one whose power names a missing section; each is reported once. A bad time is
  reported once per power section, however many buildings share it, and the summary counts
  the buildings whose powers got a value. A second row gives each power the name of its
  section's `UIName`, a label of the string table, as an actor's name is given; a label the
  table has no message for keeps the hand-written name and is reported once.
- **The factory plant's discount** (`[[cost_bonus]]`, D-152, `design/discounts.md`): a building
  with `FactoryPlant=yes` discounts each kind it builds by a fraction of its own (`UnitsCostBonus` and the
  others); a row with `combat_tab` discounts only the buildings whose `BuildCat` is, or isn't, `Combat`. The hand-written rules
  give those actors a `ProductionCostMultiplier@industrialplant` that needs the plant's
  prerequisite, and the row writes the percentage into its `Multiplier`. A plant without
  the key, or with a bonus of 1, discounts nothing, and nothing is written. Two plants
  whose bonuses for one list differ are an error, since one prerequisite can't tell
  them apart.
- **Building sizes** (`--art`, `--art-list`): a building of `BuildingTypes` takes its size
  from the art rules in two cases. One whose rules give no size stands on one cell, which
  the engine and upstream's `^Building` give it, and which the resolved rules can't tell
  from a building written as one cell. Upstream's buildings give their sizes; ours leave
  them to the art rules. So a building still at one plain cell (`Footprint: x`,
  `Dimensions: 1,1`) takes the art's size where that is bigger: the `Foundation=WxH` of the
  art section its rules name with `Image=`, or else of the one named like the building. And
  a building whose images the sequence import draws from its art, which the list
  `--art-list` names (`tools/import/art_sequences.toml` by default), takes the size of the
  art section the list names, whatever size it inherits, so that it stands on the cells its
  images cover (D-088). One whose rules give it that size already keeps the footprint they
  give, with any cell it leaves passable, such as a factory's door. Either way a building
  keeps its rules' size, and says so, when the new one would cover the cell of one of its
  exits, where the units it makes would be shut in; one without `Building` is no building
  to size, since an override would add the trait. A listed image that no building of
  `BuildingTypes` matches, or whose actor is no building, is reported and left alone. The
  stage writes `Footprint` (H rows of W `x`s) and `Dimensions`, and makes the building's
  `HitShape`, the one-cell rectangle upstream's `^Building` gives every building,
  upstream's rectangle for that size (`LocalYaw: 896`, which is upstream's -128 as the
  engine stores an angle, corners at ±512·W and ±512·H); a `HitShape` without a type
  becomes it too. A `HitShape` of another kind is reported and kept, and named shapes stay
  as they are. An unlisted building that gives a size of its own keeps it and its shapes,
  as does a listed one whose rules give its art's size already. `Foundation=Custom`, a size
  it can't read, or a missing art section or `Foundation` is reported, and the building
  keeps what its rules give. The rubble that a building leaves (`<building>.rubble`) takes the size its
  building gets from the art, with cells that units may cross, so that its image lies where the building's stood.
- **A leap's speed** (`[[actor_weapon]]`): a dog or a terror drone leaps as its own
  weapon's projectile, so its `AttackLeap` takes `Speed` from the section of the weapon it
  names with `Primary`. As with an `[[actor]]` row, only an actor whose resolved rules have
  exactly the trait key takes it; one that names no weapon, or whose weapon has no section
  or no such key, keeps its hand-written speed.
- **What a flag takes away** (`[[removal]]`): the original reads `Parasiteable` and
  `Warpable` as true unless a section clears them, and a unit that clears one keeps out the
  terror drone or the temporal beams. Our templates give every vehicle the drone's traits
  and every erasable unit the beams', so a cleared flag writes a removal (`-Trait:`) of
  each of its row's traits the actor has. A value the original can't read keeps the
  default, true. A removal row names the `lists` whose types have the ability unless the
  flag takes it away, which the faithfulness harness checks our actors for (D-135); the
  import writes the removal for a type of any list.
- **The erase rate** (`[[warhead_field]]`): a temporal beam's `Damage` is what it adds
  towards erasing its target each tick (D-048), so it sets `ErasePerTick` of each
  `Temporal` warhead the weapon carries. Such a weapon has no damage warhead, so the damage
  rows and the verses pass it by, and it isn't reported as lacking one.
- **How a controller holds units** (`[[controller]]`, D-056): a controller's section names
  its control weapon with `Primary`, and that weapon's `Damage` is how many units it holds,
  or any number if the weapon has `InfiniteMindControl`. The row's trait takes the number
  as `Capacity`, zero for any number, and lets its oldest unit go (`DiscardOldest`) only
  for a capacity of one. A controller that refuses a new unit when full has each armament
  its `MindController` names gated on its controlling condition numbering fewer than its
  capacity, inside any condition the armament already requires. A controller whose rules
  name no controlling condition takes the row's `condition` wherever the import writes
  something that counts with it, so that rules without the import grant no condition that
  nothing counts with. A missing or unreadable `Damage` keeps the hand-written capacity,
  reported. Since that `Damage` is no harm, a weapon whose INI warhead sets a flag of
  `harmless_warhead_flags`, `MindControl` for a control weapon, takes its reload and range
  but neither `Damage` nor `Versus`: upstream's control weapons do no damage, and keep it
  so.
- **The Mastermind's overload** (`[[overload]]`, D-057): `[CombatDamage]`'s
  `OverloadCount`, `OverloadDamage` and `OverloadFrames` give levels by position. Every
  controller that holds any number of units takes one `ChangesHealth` for each level that
  does harm, named after the row's trait and the level's number: the level's damage as a
  negative `Step`, its interval as `Delay`, a share above full health as `StartIfBelow`,
  the row's damage type, and a condition that its controlling condition numbers more than
  the count before the level and no more than the level's own, with no upper bound for the
  last level. Lists of different lengths, a count not above the one before it, a negative
  damage or an interval below one stop the import; a missing list or section is reported,
  and no controller takes an overload.
- **A carrier's power for each soldier aboard** (`[[occupant_power]]`, D-084): a building of
  `BuildingTypes` whose section gives `Passengers` and `ExtraPower`, and whose rules give it a
  `Cargo` that counts its passengers with a `LoadedCondition` and a `Power` of its own, takes
  `Passengers` as its `Cargo.MaxWeight` and one `Power@occupant` and K for each place K, with
  `ExtraPower` as its amount, enabled while at least K soldiers are aboard and the building's
  own power is on (`design/yuri-infantry.md`). A section without both keys gets nothing; a
  key that isn't a whole number, a room below one or a power that isn't positive is reported
  and leaves both.
- **Immunity to psionics** (`[[removal]]` with `removes_if = true`): a unit whose section
  sets `ImmuneToPsionics` loses `MindControllable`, its control target type and its control
  overlay, and the dominator's mark, a condition and its overlay, so no controller can aim
  at it and the dominator passes over it. It keeps the arc, with which a controller draws
  its own arcs. A missing or unreadable flag reads as false, as the original reads it. A
  second row for the same flag takes what the chaos drone's gas needs of a unit, its
  `Berserkable`, the condition, the order refusal and the tint that go with it and the target
  type the drone aims at (`design/berserk-gas.md`).
- **Build area** (`[[removal]]`): the original lets a building count as part of its owner's
  base, where other buildings may be placed near it, unless its section clears `BaseNormal`
  (ModEnc). A building that clears it loses `GivesBuildableArea`; a missing or unreadable
  flag keeps it. Upstream's naval yards have no build area already, and the row writes no
  removal for a trait an actor lacks (M4c, `design/yuri-side.md`). A removal written for a
  type reaches the types that inherit it, as each Yuri type inherits its counterpart; D-083
  says what that leaves to M5. The engine refuses to remove a trait that such a removal has
  already taken away, so the import follows each actor's own keys in the order in which the
  engine merged them, which its index gives (`own`), and writes a removal only where the actor
  still has the trait (D-103). Where a removal of our own rules is left without its trait that
  way, be it in a template that no list names, the import stops and names both, as the rules
  wouldn't load.
- **What kind of building one is** (`[[removal]]` with a `default`, `[[flag_inherit]]`,
  `[[crew]]`, D-214): four flags that the original reads as false where a section leaves them
  out, which is what a removal's `default` says. A building that sets `Capturable` inherits
  `^CapturableBuilding`, and one of ours that doesn't loses `Capturable`; `Immune` brings
  `^ImmuneBuilding`. Without `Crewed` nobody comes out of a building, sold or destroyed, and
  without `RevealToAll` a superweapon's building keeps to its owner what it sees, which
  otherwise reaches as far as its `Sight`. How many come out of a building is `BuildingCrew`'s
  count (D-155): the import gives it the refund's share from `[General]`'s `RefundPercent`, the
  chance of an engineer from `Factory`, and each side's divisor to the player's `SideCrew`.
  Where `[General]` names another type for a side's soldier, its engineer or its technician than
  the ones that the `[[crew]]` rows list, the player's side crews name that one instead; one we
  don't have is reported and leaves ours. A mission's map may change each of these for its
  buildings, but for three things that the import reports: what is immune stays so; only a
  building of ours with `RevealsShroud@all` can be shown to everybody; and a building of ours
  that inherits another may go by that one's flag instead of its own. The report names each
  trait that is gained or lost that way, though not a field that a trait of the building's own
  had from the other. Vehicles and planes have `Crewed` as well, which nothing reads: nobody
  climbs out of one of ours.
- **Whom Tesla troopers charge** (`[[removal]]` with a `default`, D-154): a building whose
  section doesn't say `Overpowerable` loses `ExternalCondition@CHARGED`, so no trooper's charge
  takes. How many troopers it takes to keep it online or to charge its bolt are the engine's
  numbers, in our rules (`docs/design/tesla-charge.md`).
- **Buildings open to control** (`[[flag_inherit]]`): the original makes a building immune
  to psionics unless its section says otherwise, so a building of `BuildingTypes` whose
  section clears `ImmuneToPsionics` inherits `^MindControllableBuilding` under
  `Inherits@MC`, which lets Yuri Prime's weapon take it. A missing or unreadable flag reads
  as true. A template that such a row gives an actor reaches whatever inherits that actor, so one
  that reaches an actor whose own flag asks for none is reported (D-129).
- **Immunity to poison** (`[[flag_inherit]]`, `design/virus-cloud.md`): a soldier or a vehicle whose
  section sets `ImmuneToPoison` inherits `^PoisonImmune`, whose target type the virus's cloud doesn't
  hit. A missing or unreadable flag reads as false.
- **A gattling** (`[[gattling]]`, D-101, `design/gattling.md`): a unit whose section sets `IsGattling`
  and whose rules give it a `Gattling` trait takes the trait's rates and stage ends, and a copy of
  each stand-in armament of ours for each stage, which fires the weapon that the section names for
  the stage (`Weapon1` at the ground, `Weapon2` at the air, and so on; `EliteWeapon1` once it is
  elite) while the trait's condition counts that stage. The stand-ins go. A stage's weapon that our
  rules lack is written as one that inherits its stand-in's weapon, and the `[[weapon]]` rows fill it
  as they fill one of ours. A count, a stage's end or a weapon that is missing or can't be read keeps
  the stand-ins, whole, since half a gattling would be worse; a rate, or an elite unit's stage ends,
  keeps our hand-written value alone. Each is reported. A gattling of ours that inherits another one is
  refused: it would keep the other's later stages, and the stand-ins can't go twice.
- **The psychic dominator** (`[[general]]`, `[[general_weapon]]`, D-059): its keys live in
  `[General]`, which no actor's section names. `DominatorCaptureRange` and
  `DominatorFireAtPercentage` go to the `CaptureRange` and `FirePercentage` of every
  actor's `PsychicDominatorPower`. Its blast has no section of its own, so our
  `DominatorBlast` takes its damage from `DominatorDamage` and its `Versus` from the
  warhead `DominatorWarhead` names, as a missile's weapons do. Its charge time and its name
  come from its power's section, as any support power's do.
- **Crazy Ivan's bomb** (`[[general_weapon]]`): his weapon only places it. What it does as it goes off is
  `[CombatDamage]`'s, so our `IvanBomber` and `IvanBomberE` take `IvanDamage` and the Verses of the warhead
  `IvanWarhead` names. A section with the name of a `[[general_weapon]]` row's weapon fills its reload and range,
  not that warhead. The damage in the section of his weapon is his death's, so a `[[unit_weapon]]` row gives it to
  our `IvanDeath`, which would else inherit the bomb's.
- **A weapon of the engine's own** (`[[engine_weapon]]`, D-192, `design/mission-player.md`): the files
  say nothing of the blast with which a mission's trigger hurts what is at a place, but have the
  warhead that the engine fires it with. A row names our weapon and that warhead, whose Verses
  and blast our weapon takes; its damage is the engine's and hand-written.
- **A vehicle's bonuses in a tank bunker** (`[[general]]`, `[[range_bonus]]`, `[[removal]]`, D-104,
  `design/tank-bunker.md`): `[CombatDamage]` gives every vehicle the same three. A `[[general]]` row
  may name such a `section` (D-096): `BunkerDamageMultiplier` goes to the `Modifier` of each
  vehicle's `FirepowerMultiplier@bunkered` as a percentage, and `BunkerROFMultiplier` to that of its
  `ReloadDelayMultiplier@bunkered` as the percentage of the delay that fires so much faster. The
  original adds `BunkerWeaponRangeBonus`, in cells, to a weapon's reach, where the engine only
  multiplies it, so the `[[range_bonus]]` row gives each vehicle the percentage that does the same
  for its first weapon, the one that `Primary` or else `Weapon1` names. A vehicle whose section
  clears `Bunkerable` loses the trait and the three bonuses, and neither it nor a vehicle that
  inherits its rules takes a value for them, which would give them back, always on. A row whose
  section or key is missing, or whose trait no actor of ours has, is reported.
- **A weapon under a name of ours** (`[[unit_weapon]]`): where one weapon of ours stands for another
  of the original's, named for what it does, the row names the `actor` and the key (`ini`) with which
  its section names the original's, and the `[[weapon]]` and `[[damage_warhead]]` rows fill ours from
  that section, as they fill one of the same name. A missing unit, key or weapon is reported, as is
  a weapon of ours that shares its name with one of the game's, which fills it by name instead.
- **How a tractor beam lifts a vehicle** (`[[actor]]` rows of `VehicleTypes`, D-109,
  `design/tractor-beam.md`): a vehicle's own `JumpjetHeight`, `JumpjetClimb`, `JumpjetCrash` and
  `JumpjetSpeed` go to its `Tractable`'s `LiftHeight`, `ClimbSpeed`, `CrashSpeed` and `DragSpeed`. A
  height under the least that ModEnc doesn't call void, or a climb too slow to rise at all, is
  refused and reported. Each row's `default` is ModEnc's built-in value, which the trait has too.
- **Units that berserk ones spare** (`[[flag_inherit]]`): an infantry, vehicle or aircraft
  type whose section sets `BerserkFriendly` inherits `^BerserkFriendly`, a target type no
  berserk unit picks. A missing or unreadable flag reads as false.
- **Gas** (`[[gas]]`, D-126, D-128): the virus's poison cloud is named nowhere as a weapon.
  `[General] InfantryVirus` names the animation its kill plays, whose art section names the
  gas particle it spawns and how many, and that particle's section the one it leaves behind
  (`particles.py`). A row names the rules key, never the animation, whose name is a fact of
  the game's files. The particle's `MaxEC` is a puff's `Lifetime`, its `MaxDC` the
  `PulseInterval`, the run of its frames the `MaxLifetime` of one that ends with them, and
  `WindDirection` with its `WindEffect` the step it drifts on each tick; its `Damage` and
  its warhead's `Verses` go to the weapon its puffs pulse. A life or an interval below a
  tick is left out and reported; a chain that can't be followed stops the import.
- **The disc's drain** (`[[drain]]`, `[[flag_inherit]]`, D-124, D-125): a building of
  `BuildingTypes` whose section sets `Drainable` inherits `^Drainable`, and the row then
  writes what the drain does: from a refinery's owner it takes `[CombatDamage]`'s
  `DrainMoneyAmount` every `DrainMoneyFrameDelay`, and from the owner of a building whose
  `Power` isn't negative its power; a building that is neither has the row's `condition`,
  low power of its own, while it is drained. A pair the trait refuses, an amount below 0 or
  one without an interval of a tick or more, is left out and reported, and the refinery pays
  nothing.
- **Garrisons** (`[[flag_inherit]]`, `[[garrison]]`, `[[general]]`, `[[removal]]`, D-139,
  `design/civilian-garrisons.md`): a building of `BuildingTypes` whose section sets
  `CanBeOccupied` inherits `^Garrisonable`, and the garrison row then writes how many soldiers
  it takes in, `MaxNumberOccupants`, none where the section leaves it out. Its art's
  `MuzzleFlash0` and on are where they fire from, one for each place it has, as far as the art
  gives them without a gap; the import says nothing of places left without one. The art counts
  their pixels from the top corner of the foundation. The row puts each on the front wall, as
  high up as it is drawn, in an offset from the building's centre (`footprints.py`), so that a
  shot leaves from the wall itself. `[CombatDamage]`'s
  `OccupyDamageMultiplier`, `OccupyROFMultiplier` and `OccupyWeaponRange` go to every
  soldier's bonuses and reach. A building whose section clears `ClickRepairable` loses its
  repairs.
- **Tech buildings** (`[[general]]`, `[[general_types]]`, D-141, `design/tech-buildings.md`): a
  `[[general]]` row reads how much a mended actor gets back and how often. A `[[general_types]]` row
  turns `[General]`'s lists of types into a trait's list of our actors: whom a paradrop drops, each as
  often as a second key counts, and what a secret lab may hold. A type we have no actor for is left
  out and reported. A row may name another `section` and the one `actor` that takes the list, as
  `[CrateRules] UnitCrateType` is what a mission's `crate.unit` gives (D-213). Where that says `none`,
  the original draws a unit, and ours gives the one of our own rules.
- **The skirmish crate** (`[[general]]`, `[[flagged_types]]`, D-413, `design/original-mechanics.md`):
  each `[Powerups]` entry gives its share to the crate's action for it, `Money`'s its sum as well, and
  `[CrateRules]` the reach of the gifts around the crate and the crate spawner's least and most crates
  and how soon one comes back. A `[[flagged_types]]` row gives a trait the list of our actors for the
  types of a list whose sections set a flag, in the list's order: the vehicles a crate may give are those
  marked `CrateGoodie`. A flagged type we have no actor for is left out and reported.
- **Speeds over land** (`[[land_speed]]`, D-145): each land type's section gives a percentage for every
  kind of movement, and a row gives one kind's to our locomotors, for the terrain types they list. One
  that the original closes, with 0, keeps our speed.
- **Effect animations** (`[[effect]]` of `art_sequences.toml`, D-126): an effect's image
  takes the animation that a rules key names, or a particle of that animation's chain, as
  its one sequence (`effect_sequences.py`). The virus's death, its two puffs and the drain
  come so, each written as `[Section] Key`. A row with an image alone is for what a mission's trigger shows,
  which names the animation itself. An animation that counts its loops gives its frames that many times.

Prerequisites, tech levels and owners are relations between names, not numbers.
They need the faction and prerequisite naming that M4 designs, so they come
then.

### Unit conversions

| RA2 | OpenRA | Conversion | Basis |
|-----|--------|------------|-------|
| distance in cells (`Range`) | `WDist` | to leptons as the original does, × 4 | the original reads cells as 16.16 fixed point (the fraction's digits truncated to 1/65536) and rounds the product with 256 half up to whole leptons (EA's `CCINI.CPP` `Get_Lepton`, `FIXED.CPP`). A cell is 256 leptons there and 1024 units (`1c0`) in OpenRA |
| `Sight` | `WDist` | as `Range`, but no more than ten cells | [D-204](../DECISIONS.md) |
| facing rate (`ROT`) | `WAngle` per tick | × 4 | RA2 facings run 0–255, `WAngle` 0–1023; upstream uses the same factor for 21 of 25 ground units and 5 of 8 turrets |
| time in frames (`ROF`) | ticks | × 1 | one RA2 frame is one OpenRA tick, as upstream balances it; game speed is the mod's `Timestep` |
| `Speed` | `WDist` per tick | × 256 / 100 whole leptons a frame, cut below 256, then × 4; a decimal or a negative is refused and reported | as the original reads it (D-153): EA's Red Alert source (`TECHNO.CPP` `_Scale_To_256`, `DRIVE.CPP` `While_Moving`) and Phobos's documented read of Yuri's Revenge's; a frame is a tick (D-017) |
| projectile `Speed` (`AttackLeap.Speed`) | `WDist` per tick | × 4; a negative one is refused | a projectile's speed is in leptons per frame (ModEnc), a lepton is 4 `WDist` as above, and a frame is a tick |
| percentages (`Verses`) | integer percent | `N%` → N; a plain decimal is a fraction, × 100 and rounded half up to a whole percent | `FIXED.CPP` `Set_ASCII` |
| announcer's event (`CaptureEvaEvent`) | notification | `EVA_Name` → `Name` | our notifications carry the event's name without its prefix |
| whole percentage (`DominatorFireAtPercentage`) | integer percent | `N` or `N%` → N, from 0 to 100; a fraction is refused | the key is written as a whole number, which reading it as a fraction would make a hundred times too large |
| `Strength`, `Cost`, `Damage`, `Power` | same | × 1 | same units; negative damage heals in both |
| time in minutes (`RechargeTime`) | ticks | × 1500, rounded half up | **calibrated, not derived**: the factor upstream uses for every power whose RA2 time it kept, one minute at the default 40 ms tick |
| build speed (`BuildSpeed`) | percentage of the engine's build time | × 150, rounded half up | minutes for 1000 credits (ModEnc), of the 900 frames that the original's animations count a minute by; a frame is a tick, and the engine takes 60 ticks for 100 credits |
| multiple of the build time (`BuildTimeMultiplier`) | percentage of the cost | × 60, rounded half up | the engine's 60 is a factor of one |
| build time of further factories (`MultipleFactory`) | percentages | its powers, for one to seven factories | the share compounds (ModEnc), and the engine's queue takes a list |
| low power's penalty and pace bounds (`LowPowerPenaltyModifier`, `Min…`/`MaxLowPowerProductionSpeed`) | integer percent | as percentages above | one player trait applies the original's rule to every queue (D-411) |
| crate entry (`[Powerups] Money`) | share, and a sum | the first of its comma-separated fields, and the fourth, each a whole number of 0 or more; three or four fields, else refused | the entry lists share, animation, water and an optional value (ModEnc) |
| yes or no (`[General] TiberiumGrows`) | `true` or `false` | the first letter, as the original reads it; text it can't read is refused, since its default there isn't known | ModEnc's boolean |
| fraction (`UnitsCostBonus`) | integer percent | as percentages above | a plain decimal is a fraction |
| string-table label (`UIName`) | Fluent key | the string import's key for the label | "Fluent keys" above |
| boolean (`Occupier`) | cargo type | true → `Occupier`, else `Infantry` | a passenger has one cargo type; garrisons take only `Occupier` |
| boolean (`OmniCrushResistant`) | crush classes | true → `vehicle`, else `vehicle, omnicrushable` | the engine reads an empty value as missing, which a crush class list refuses |
| boolean (`OmniCrushResistant` of a soldier) | template | true → inherits `^OmniCrushResistant` | the battle fortress crushes every other soldier, also one whom no other vehicle can (D-092) |
| `Passengers`, `MaxNumberOccupants`, `Size`, `Burst` | same | × 1 | seats and shots in both |
| cells to look for a target in (`GuardRange`) | same | × 1, never more than 16 | the original's own limit (ModEnc, GuardRange) |
| missile pitch (`PitchInitial`, `PitchFinal`) | `WAngle` | × 256, rounded half up; past straight up is refused, and so is a launch pitch (`PitchFinal`) of straight up, from which no arc reaches a target | the original gives a pitch as a fraction of a right angle, 1.0 straight up; a right angle is 256 `WAngle` steps |
| missile `Acceleration` | `WDist` per tick per tick | × 256 / 100 × 4, uncut, rounded half up; one that rounds to 0 is refused | **assumed, not derived**: a speed's share gained each frame, so a missile reaches its top speed in as many ticks as frames (D-153) |
| type name (`AirstrikeTeamType`) | actor name | lower case; a list or other characters than letters, digits, `_` and `-` are refused | the rules load actor names in lower case |

Negative distances are special values in the original (four support weapons
use `Range=-2`), so the importer leaves them alone.

## Sounds: `sounds_from_ini.py`

What it gives is in `announcements.md`; these are its rules.

- A type's section names a sound, and the section of that name in `soundmd.ini` lists files. A
  leading `$`, which marks a file of the sound list's own bank, is dropped, and `.wav` added. The
  sound plays one of them each time, as the engine does with a list.
- A sound whose `Control` names an attack or a decay sets its first or last files apart, as many as
  the key of that name says, one without it. Only the files between play.
- A `[[voice]]` row of `sounds.toml` gives a phrase, and the keys that may name its sound, of which
  the first with files counts. A type that lacks a phrase not marked `optional` keeps our voice, as
  the engine stops a game over a phrase that a set lacks.
- Only a type with an actor of ours that is `Voiced` gets a set, `Imported.<actor>`.
- A weapon of the game's fills ours by name, or by the rows of the rules import's mapping that give
  one of ours another's numbers, so both imports agree on which is which.
- A `[[shared]]` row gives every actor with a trait the sound that one key of the rules names.

What the game's files lack is reported and stays as we wrote it; a count or a table it can't read
stops the import.

## Music: `music_from_ini.py`

Upstream's list of music holds the first game's tracks. The expansion lists its own in `thememd.ini`, whose
`[Themes]` names a section for each, and the engine finds their files in the archives of the game. So the import only
writes entries for our list, which the music player and the missions' triggers go by:

- An entry's key is the track's `Sound`, its file, in lower case. The two lists share no key now. Where they did, the
  engine would merge the two entries: ours would give its title and, where it is hidden, take upstream's song out of
  the music player, while upstream's `Filename`, if it had one, would still say which file plays.
- Its title is the text of the string table's label that `Name` gives. One without a text has its key for a title.
- One whose `Normal` is no, or that has no title of its own, is `Hidden`: the music player doesn't show it and never
  picks it, but a mission can still play it.
- Two tracks with one file are one entry, of the first that isn't hidden.
- The entries keep the order of the game's list, since the music player shows them in it.

A track without a section or a `Sound` is left out. The tool names it, and each that is hidden only for want of a
title. Nothing needs the rest of what the list says: how long a track is (`Length`) the engine sees in the file. That a
track starts over (`Repeat`), and from which mission on and for which side it is played (`Scenario`, `Side`), it has
nothing for.

## UI art: `ui_art.py`

Upstream's chrome draws each side's sidebar from images of its own. The Yuri side has no
sidebar art of its own but its radar's insignia, and its country needs a flag
(`yuri-side.md`). `ui_art.py` makes both from Wenbo's files into
`mods/yr/uibits/imported/`, which `mods/yr/chrome.yaml` names:

- `flags.png`: upstream's `buttons.png` with each flag that `ui_art.toml` lists in a row
  below it, in list order. A flag is the original's icon with its key colour made
  transparent, centre-cropped to upstream's flag size, its layout kept (D-082).
- `radar-<suffix>.png`: each listed insignia, a frame of the side's radar sprite cut to the
  radar's shape at its centre and scaled to its size, as upstream's Soviet insignia is.

Each image is padded with transparency to sides that are powers of two, its picture at the
top left, since both renderers, the engine's OpenGL and our Metal, refuse a chrome image of
any other size.

The engine utility extracts the files (`--extract`, through `extract_game_files.py`) and
turns the sprite's frames into PNG files (`--png`), so the sprite is read as the game reads
it. They are staged in a folder of their own under `generated/`, removed once the images are
made, so that an import cut short leaves the game's files where git ignores them rather than
in the system's temporary folder. The tool reads PCX and PNG and writes PNG with code of its
own, since no image library is installed and the formats it meets are few: 8-bit PCX in one
plane, and PNG of 8 bits per channel in RGBA or a palette. It checks the CRC only of the PNG
chunks it reads, as decoders may: upstream's `chrome.png` carries a colour profile that
fails its CRC. The sizes come from upstream's chrome (`flags`'s `Random` region and
`radar-soviets`'s `insignia`), and `tests/tools/test_chrome_yuri.py` checks the committed
regions against them.

The flags image replaces upstream's for every country, so without it the lobby stops at the
first flag it draws. `make` therefore requires both images, as it requires the text
outputs. On a machine without the game's files, `run_imports.py --placeholders` writes each
image as an import would, of its size and layout, with every listed flag and insignia
transparent; a PNG text chunk carries the placeholder note, which `make` finds there as it
finds a text output's header.
