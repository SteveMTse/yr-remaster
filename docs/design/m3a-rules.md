# M3a — the Allied and Soviet additions that need only rules

M3a covers items 1 to 8 of `docs/design/m3-yr-allied-soviet.md`: actors the engine's and
upstream's traits already support, put together in YAML. It also extends the importers,
which every one of them needs. This note fixes the approach for both, so the YAML can be
written, and largely delegated, from specs.

## Importers

Five additions. Each writes only to git-ignored folders, as the existing ones do.

### Names from the original's string table

`UIName` names the string-table label an actor shows (`Name:GuardianGI`). A new rules row
sets `Tooltip.Name` from it, converted to the Fluent key the string import already writes
for that label (`csf-name-guardiangi`, rules in `importers.md`, "Fluent keys"). It applies
to every actor with a `Tooltip`, so upstream's names give way to the ones in Wenbo's
table. A label the table lacks would leave a name the mod's strings don't have, which the
engine's `CheckFluentReferences` lint reports in `make test`.

The original shows no descriptions, so `Buildable.Description` stays as upstream wrote
it, and new actors get one in our own words in `mods/yr/fluent/rules.ftl`.

### Support powers' charge times

A power's `RechargeTime` (minutes) lives in its own section, and the building that holds
the power names it with `SuperWeapon=`. A new `[[support_power]]` table maps it: for each
building of `BuildingTypes` whose `SuperWeapon` names a section with a `RechargeTime`, the
importer sets `ChargeInterval` on every trait of that building's actor whose type is one
the table lists (`NukePower`, `ParatroopersPower`, `ChronoshiftPower`,
`GrantExternalConditionPower`, `WeatherControlSupportPower`, `AirstrikePower`, and M3's
own). The tech airport has two paratroop traits, one per side, and both take the one
time. The conversion is minutes × 1500 ticks, rounded half up. That factor is calibrated
like the speed's: it is the one upstream used for every power whose RA2 time it kept (one
minute at the default 40 ms tick).

### The industrial plant's discount

A building with `FactoryPlant=yes` lowers the cost of a category by `UnitsCostBonus`,
`InfantryCostBonus` and the like, each a fraction. The hand-written rules give every
vehicle (`^Vehicle`, `^Ship` and the rest of the `VehicleTypes` templates) a
`ProductionCostMultiplier@industrialplant` that requires the `industrialplant`
prerequisite, which the plant provides. A new `[[cost_bonus]]` table maps each bonus key
to the type list it covers and the trait it sets, and the importer writes the percentage
into that trait's `Multiplier` on every actor of the list. A bonus of 1 writes nothing.
Two factory plants with different bonuses for one list are an error, since a single
prerequisite can't tell them apart; the original's rules have no such pair.

### Building footprints from the art rules

A building's size is its art section's `Foundation=WxH`, a number from the game's files, so
the new buildings (the industrial plant, the robot control center, the battle bunker) can't
have it typed into their YAML. The rules importer also reads `artmd.ini`: a building's art
section is the one its rules section names with `Image=`, or its own name. A building whose
rules give no size stands on one cell, which the engine and upstream's `^Building` give it
(`Footprint: x`, `Dimensions: 1,1`); the resolved rules can't tell that from a building
written as one cell. So for each building actor still at one plain cell whose art gives
another size, it writes `Dimensions: W,H` and a footprint of H rows of W occupied cells.
None of upstream's buildings is affected: every one-cell building of the mod is one cell in
the art too (checked on 13 December). Its `HitShape` becomes the
rectangle upstream's `^WxHShape` templates hold: `Type: Rectangle`, turned by `LocalYaw: -128`
to lie along the isometric cells, with corners at ±512·W and ±512·H. Upstream's `^Building`
gives every building a `HitShape`, the one-cell rectangle of `^1x1Shape`, so the new buildings
need nothing more: on a machine without the game, where the import doesn't run, they load as
one-cell buildings. A `HitShape` without a type, which the engine would load as a circle,
becomes the rectangle too; one of another kind is kept and reported, and named shapes, which
no upstream building has, stay as their rules give them. `Foundation=Custom` is kept and
reported; none of M3's buildings has one.

Rejected: writing every building's footprint, which would override upstream's hand-written
ones, some of them deliberately different from the art (bibs, passable cells); choosing a
`^WxHShape` template by hand from the art rules, which is typing their numbers; and a template
with a rectangle the import gives corners, which the engine refuses to load where the import
hasn't run, as in CI. A first draft sized only buildings whose resolved rules give no size,
and only shapes that name no type, on the belief that `^Building` gives neither; it gives
both, so that draft never sized a building at all.

### Infantry sequences from the art rules

`tools/import/sequences_from_art.py` reads `artmd.ini`. An infantry type's art section
names its sequence section (`Sequence=`), whose entries are `start, count, stride` and
sometimes a facing direction. The importer converts each entry to the OpenRA sequence it
drives (`Ready` → `stand`, `Walk` → `run`, `FireUp` → `shoot`, `Deployed` → `deployed`, and
so on, a table in the importer) with `Start`, `Length`, `Facings: 8` and `Stride`, and
writes them under `mods/yr/sequences/imported/infantry.yaml` for the types a committed list
(`tools/import/art_sequences.toml`) names. Vehicles and aircraft are voxels, whose sequences
hold no frame numbers.

Each imported sequence is complete: its frames, and the playback speed (`Tick`) that the
list gives each animation, upstream's speeds from its infantry templates, since the art
rules don't say. The committed sequence files give each image its file and its icon and
inherit `^ImportedInfantry`, which is upstream's `^BasicInfantry` without the animations
the import writes. Rejected: inheriting upstream's `^ArmedInfantry` and letting the import
override its frames. The templates' frame keys would mix with the imported ones: the
template's `prone-stand` lists its frames (`Frames`), which the import's `Start` would then
index into, a template's `Facings: 8` would split a one-facing animation, and an animation
the art lacks would keep the GI's frames instead of being absent.

On a machine without the game, the placeholder for the imported file names every
animation of each listed image without frames, so the sequence lint in CI still finds the
sequences the soldiers' traits name. The renderer the rules import uses moves to
`tools/import/miniyaml.py`, which both importers share.

### Building animations from the art rules

A new building's build-up and its looping animations play frames whose numbers come from
the game's files, so they can't be typed into the committed sequences either. The art
importer also writes them for the buildings the committed list names (`[[building]]` in
`tools/import/art_sequences.toml`). Each entry gives the building's image and art
section, and for each imported sequence the art key that drives it and the file whose
frames it plays, which must be the file the committed sequence names; a test compares
the two. `tools/import/building_sequences.py` holds the rules:

- `make`, from `Buildup`: the build-up's file holds its frames, then as many shadows, so
  `Length` and `ShadowStart` are half its frame count.
- an animation, from `ActiveAnim` and its kind: the key names an art section whose
  `LoopStart` and `LoopEnd` bound the frames it loops. `LoopEnd` is the first frame after
  the loop, as the radar shows: its second animation starts at the first's `LoopEnd`, so
  `Start` is `LoopStart` and `Length` their difference. With `Shadow=yes` its shadows
  follow all of its file's frames, so `ShadowStart` is half the frame count plus
  `LoopStart`.
- an animation that plays through once rather than looping, as the tank bunker's walls
  rise: with `whole = true` in the list, its sequence holds the frames from the art
  section's `Start`, 0 where it has none, to `LoopEnd`.
- a still part, from our own keys `Body` and `DamagedBody`: frames 0 and 1 of a file
  laid out as the building's image is, as upstream's structure template has them, with
  their shadows half the frame count later. The image itself, which `idle` and
  `damaged-idle` play, is such a file, and so are a bib and a factory's doors and roof,
  which the factory's exits show rather than an art section's loop. The template
  assumes three frames and three shadows; a building whose image holds another count,
  as the battle bunker's does, lists them.
- the `Offset` in the building's `Defaults`, from its art section's `Foundation`: it
  places the original's image over the foundation. Upstream's buildings of one
  foundation share one, which follows from the cell's shape (`footprints.sprite_offset`,
  D-041), so the committed sequences tie no new building to a size.
- a part of a building that isn't drawn as one block, as the tank bunker's plate and walls
  aren't, gets an `Offset` of its own from `depth = <n>` in the list: the building's, but n
  pixels nearer the viewer than the foundation's centre instead of as near as the building
  is high.

The extract step also takes each listed file out of the game's packages, and
`tools/import/shp.py` reads its frame count from the header. An animation's `Tick` comes
from its section's `Rate`, as an effect's does (D-126); a build-up plays at the engine's
default. A `RandomRate`, for which the engine has no field, an art section without the listed
key, an animation without both loop keys, a loop that doesn't fit in its file's frames (or in
their first half, with shadows), a body frame among the shadows, an odd frame count where
shadows follow, a file that isn't an SHP, or a foundation the import can't read is an error
naming the building and sequence: the committed list and the game's files disagree. The output is
`mods/yr/sequences/imported/structures.yaml`, loaded after the committed sequences; on a
machine without the game, the placeholder names each listed sequence without frames or
offset.

Rejected: a sequence loader in C# that reads half of a file's frames at run time. It
would put one game's file layout into the engine's sequence format for three buildings,
where the importer already reads the art rules.

## Rules

- **Sides.** The original forbids some types to whole sides (`ForbiddenHouses`): the
  Allied dog to the Soviets and the Soviet engineer to the Allies, whatever buildings they
  capture. Upstream's prerequisites come from buildings and keep the faction a building
  was made by after it is captured (`ProvidesPrerequisite.Factions`), so they can't
  express this. The player actor provides `player.allies` or `player.soviets` from the
  player's own faction, as the engine's D2K mod does for its houses, and the side-only
  types require it. Since M8 a country's own types ask for their country the same way
  (D-219; docs/design/tech-buildings.md, "Countries").
- **Allied dog, Soviet engineer.** `adog` inherits upstream's `dog` with its own image,
  weapon (`GoodTeeth`) and name; `dog` becomes the Soviet one, with `BadTeeth`.
  `sengineer` inherits `engineer` with its own voices and name, and `engineer` becomes the
  Allied one. Both weapons inherit upstream's `DogJaw`, since in the original they differ
  only in their projectile's art. The starting units of each side switch to its own dog
  and engineer.
- **Guardian GI.** `ggi` inherits `e1`'s deploy structure: deployed, it stops, turns its
  turret, and fires its secondary weapon (`MissileLauncher`, elite `MissileLauncherE`) at
  ground and air targets.
- **Industrial plant.** `naindp` provides `industrialplant`, with power or without, as the original's does (D-158).
- **Robot tank.** `garobo` provides `robotcontrol` while its owner's power is normal. `robo`
  has a `GrantConditionOnPrerequisite` for it, and without the condition its movement,
  turret, attack and weapon pause. It doesn't inherit `^MindControllable`. Whether it gains
  experience comes from the import (D-151), which replaced the hand-written template
  that took its ranks away. It hovers and crushes
  infantry, which needs a locomotor of its own (`hover`), whose speeds on each kind of land
  come from the import (D-145). Upstream has no way to switch a building
  off and no offline marker, so neither is in M3; both belong with M5's fidelity work.
- **Battle fortress.** `bfrt` has `Cargo` for infantry and `AttackGarrisoned` with ports on
  its hull. Each infantry type that may ride in it gets an `Armament@opentopped`, written
  by hand in `open-topped.yaml`, with the weapon the original fires from transports (its
  primary, or its secondary where `OpenTransportWeapon` says so); it has no gun of its own
  in M3 (D-034). It crushes
  vehicles and soldiers through a locomotor of its own (`omnicrusher`) that crushes the class
  `omnicrushable`, which every vehicle and every soldier has (D-092) and which the rules import
  takes from those the original makes resistant (`OmniCrushResistant`).
- **Battle bunker.** `nabnkr` is a garrison like upstream's civilian buildings, with
  `Armament@garrison` on the infantry for the weapons the original uses in garrisons.
  It fires through upstream's ports for its civilian garrison until M5 reads the
  original's, and as upstream's garrisons do, its occupants die with it; M5 checks that
  against the original. Its test map orders soldiers in as a player does (D-033).
- **Siege chopper.** `schp` is one actor, as the original's simple deployer is (D-035):
  it fights from the air with `BlackHawkCannon`, and its deploy pauses its flight, which
  lands it, and swaps in the landed model and a turret firing the 160 mm cannon. Engine
  patches land a paused aircraft where it is (D-036), let an actor have two following
  attacks (D-037), keep cancelled orders from stranding it on the ground or in the air
  (D-039) and let a script's hunt use either attack (D-040). Deployed, it refuses the
  orders that would move it. Its flight speed is the Night Hawk's, as upstream sets its
  rocketeer's by hand: the import leaves `JumpjetSpeed` out (D-153). The original counts it among
  its vehicles, so the industrial plant discounts it.
- **Spy plane.** `naradr` gets an `AirstrikePower` that flies `spyp` over the target with a
  camera, as the RA mod's spy plane does; the plane itself sees nothing, as the
  original's doesn't.
- **Force shield.** Both battle labs get a `GrantExternalConditionPower` that only
  buildings take, plus a trait of ours that blacks out the owner's power when it is used
  (D-038).

## Tests

- **Importers:** pytest for each new table and conversion, from fixtures of our own
  making; the factory plant's ambiguity is a tested error, and so is each malformed art
  entry and list row.
- **Test maps,** one per item, each a self-checking Lua script run by
  `tools/testmaps/run_test_map.py`: the dog and engineer each side builds; the Guardian GI
  deployed hitting a tank and an aircraft; a vehicle's price with and without the plant;
  a robot tank stopping when its center loses power and resuming when it returns; infantry
  firing from a moving battle fortress; the bunker garrisoned; the chopper landing,
  firing deployed and taking off; each support power fired, the spy plane revealing its
  target.
- A 20-minute skirmish of AIs on both sides without an exception, test map `skirmish`.
  The AI's build lists name the new units and buildings it can use, and the verdict
  records the most of each that the AIs had on the field at once. Upstream's AI neither
  captures nor garrisons, so it builds no engineers or bunkers; M5 decides whether it
  should.
