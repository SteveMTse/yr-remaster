# M4e — genetic mutation

The genetic mutator is the Yuri side's second superweapon. Its power, once charged, turns
the soldiers near the cell it is aimed at into brutes for the player who fired it
(`docs/design/brute.md`). This note fixes the approach, the interfaces and the tests before
any of it is built.

Sources: ModEnc's pages on `InfDeath`, `MutateExplosion`, `MutateWarhead`,
`MutateExplosionWarhead`, `InfantryMutate` and `NotHuman`, which describe the original
engine; upstream's rules and the engine's source, read in the mod's files; Wenbo's files,
through the importers, for every number; the sequences name the original's art files, as
upstream's do. Which building the mutator asks for and which side builds it are checked
against his rules before commit (D-080). No number, name or prerequisite from his files is
typed here.

## What the original does (ModEnc)

- The superweapon has two modes, chosen by `[General] MutateExplosion`. In the explosion
  mode it detonates the warhead `[SpecialWeapons] MutateExplosionWarhead` at its target
  with 10,000 damage, which the warhead's spread, falloff and Verses shape as they shape
  any explosion. In the other, each soldier in a fixed 3×3 block of cells around the target
  takes a lethal blow by `[SpecialWeapons] MutateWarhead`.
- A soldier killed by a warhead whose `InfDeath` is 9 plays the animation that
  `[General] InfantryMutate` names, owned by the player whose weapon killed it and drawn
  in that player's colours. The animation's `MakeInfantry` names a soldier of
  `[General] AnimToInfantry`, the brute, which appears for that player where the animation
  ends.
- A soldier in the air takes no damage from it.
- A type with `NotHuman=yes` always dies by its first death animation, so it never
  mutates.
- The superweapon's `Range` only sizes the ring the cursor shows while aiming.

## What upstream does

- **Blasts.** A `SpreadDamage` warhead with `Range` and `Falloff` deals at each distance the
  share that the two lists interpolate in a straight line, measured to the edge of each
  victim's hit shape (`SpreadDamageWarhead.cs:31`, `:40`). By default it hits what is
  targetable as `Ground` or `Water`, whoever owns it (`Warhead.cs:30`, `:36`), and its
  `Versus` scales the damage by the victim's armour.
- **Soldiers in the air.** A parachuting soldier of upstream's (`^Parachutable`) is
  targetable only as `Air` while it falls, and its death animations are off then, so a
  ground blast passes it by.
- **Death animations.** `WithDeathAnimation` with death-type suffixes plays nothing for a
  death type it doesn't list (`WithDeathAnimation.cs:93` to `:97`).
- **Actors spawned on death.** `SpawnActorOnDeath` creates its actor as the dying one
  leaves the world, at once, for the victim, the killer or a named player, at the victim's
  cell and position but with no sub-cell of its own (`SpawnActorOnDeath.cs:93` to `:143`).
- **Powers.** A building's support power joins its owner's `SupportPowerManager`, keyed by
  its order name; a captured building's power leaves the old owner's and joins the new
  owner's, where it charges from nothing unless the new owner already has one of its kind
  (`SupportPowerManager.cs:60` to `:94`, `:172` to `:179`). `PauseOnCondition` holds the
  charge while the condition holds.

## Behaviour

### The mutator (`yagntc`)

A Yuri building of the Support queue, written as the dominator is (`yappet`): it inherits
`^BaseBuilding`, one may stand at a time, only where the lobby allows superweapons
(`~techlevel.unrestricted`), its charge pauses while its owner lacks power, a spy who enters
it resets its charge, and its crew are initiates. Its name, cost, health, armour, sight,
power and charge time come from the importer, its prerequisites are written by hand after
upstream's pattern and checked privately (D-080), and its body, damaged states and
build-up come from the art importer. The animations the original plays on a superweapon's
building as its power charges and fires wait for M5's superweapon presentation.

### The power

`DetonateWeaponPower` (D-090): aimed at a cell, it detonates its weapon there at once, fired
by the owner's player actor, as the dominator's blast is (D-059). The weapon is
`MutateExplosion`, a `SpreadDamage` warhead whose damage is the original engine's 10,000
and whose death type is `MutationDeath`. The importer gives it the spread, falloff and
Verses of the warhead `[SpecialWeapons]` names: `Range: 0, <spread>` and
`Falloff: 100, <percent at the edge>`. Until it runs, the spread and falloff are
placeholders and the Versus is the default, as the dominator's blast's are.

Only the explosion mode is built. The cell mode needs a warhead of its own for a square of
cells, which no engine warhead has, for a mode the ModEnc pages describe only loosely; the
importer reports a set of files that selects the cell mode, or that chooses no mode, and
keeps the hand-written blast rather than playing it wrong or guessing (D-090).

### Mutation (`MutatesOnDeath`)

A soldier that can mutate has `MutatesOnDeath` (D-091). When it dies by one of the trait's
death types, the trait plays the mutation animation where it died, in the killer's owner's
player palette, and when the animation ends creates the trait's actor, the brute, for that
owner:

- in the victim's cell, on the victim's sub-cell if that is free, else on another free
  sub-cell of the cell;
- if the cell has none, because a vehicle or a building has come onto it while the
  animation played, on the nearest cell within two cells where the brute's locomotor may
  stand and a sub-cell is free, looked at in the engine's order of tiles by distance;
- facing as the victim faced;
- nowhere, if no such cell exists, or if the killer's owner has lost the game by then, or
  if the death had no killer.

The animation stands nearer the viewer than its cell, by more than its specks fall below
that (`Offset`), as upstream's explosions do: at the cell's depth, the terrain in front
would hide them. That is more than an explosion of upstream's takes, so behind a low building
or a cliff somewhat more of a mutation shows than of an explosion.

The victim plays no death animation of its own. Its other death traits work as for any
death: its controller's slot is freed, its experience counts for the killer.

Which soldiers mutate is the game's files' to say. Every soldier is human, as in the
original unless its section says otherwise: `^Infantry` grants the condition `human`, which
the same template's `MutatesOnDeath` requires, and a `[[flag_inherit]]` row gives each
soldier whose section sets `NotHuman` the template `^NotHuman`, which switches the grant
off. A new `WithDeathAnimation@nothuman` on `^Infantry` plays the first death animation for
`MutationDeath` (and for the brute's `BruteDeath`) unless `human` holds, so a soldier that
can't mutate dies as the original's not-human types do, and one that mutates plays only the
mutation. As with every key the importer writes (D-083), a soldier that inherits another in
our rules takes that soldier's template, as the brute takes the conscript's, whatever its
own section says; M5's rules diff finds any soldier whose own section says otherwise.

A soldier in the water dies by upstream's swim death and doesn't mutate (D-099): upstream's
`^WithSwimSuit` turns a swimmer's land death animations off and plays its swim death for the
death types upstream names, and our rules add `!swimming` to `MutatesOnDeath` and to the
brute's and the not-human death animations there, and the mutation's death type to the swim
death. No brute rises from a swimmer: one on the nearest land would hand the firer a brute
where none of its victims stood.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| An enemy soldier in the blast | It dies, and a brute of the firer's stands in its cell once the animation ends | `MutatesOnDeath` | `mutates-enemy` |
| The brute's place | It stands on its soldier's own place of the cell and faces as the soldier did | The effect keeps both | `rises-in-place` |
| The firer's own soldier, an ally's, a neutral's | Each mutates into the firer's brute | The warhead hits every relationship, as the original's does | `mutates-any-owner` |
| A soldier that can't mutate | It dies by its first death animation, and no brute appears | `^NotHuman` | `not-human-dies` |
| A vehicle or a building in the blast | Only the Versus the importer gives harms it | `SpreadDamage`'s Versus | `versus-spares-vehicle` |
| A soldier beyond the spread | Untouched | `Range`'s last step | `outside-spread` |
| A soldier in a transport or a garrison | Untouched; the carrier takes the blast by its own Versus | Passengers aren't in the world | `passenger-spared` |
| A soldier parachuting down | Untouched | Targetable only as `Air` while falling | `parachutist-spared` |
| A rocketeer | Untouched in the air; one the blast catches on the ground, as it leaves its barracks or a hospital heals it, leaves its husk and doesn't mutate | Targetable only as `Air` once airborne; the rocketeer drops `MutatesOnDeath` | none: its rules hold nothing that could mutate it |
| A soldier under someone's mind control | Mutates into a free brute of the firer's; the controller's slot frees | A new actor; `MindControllable` frees on death | `controlled-mutates-free` |
| An enemy brute in the blast | It mutates into the firer's brute | The brute can mutate | `brute-mutates` |
| The brute's moment | It appears only after the animation, not as the soldier dies | The animation's end creates it | `brute-after-animation` |
| The victim's sub-cell taken | The brute takes another sub-cell of the cell | `FreeSubCell` | `sub-cell-taken` |
| A vehicle comes onto the cell during the animation | The brute stands on the nearest free cell | The search | `cell-taken` |
| Every cell within the search's reach is taken by then | No brute | The search | `no-room` |
| A soldier swimming in the blast | It dies by its swim death, and no brute appears | `^WithSwimSuit`'s `!swimming` (D-099) | `swimmer-unmutated` |
| The firer loses during the animation | No brute | Defeated players get no new units | `firer-lost` |
| The mutator has low power | Its charge holds until power returns | `PauseOnCondition: lowpower` | `paused-without-power` |
| A spy enters the mutator | Its charge is gone and builds up again | `InfiltrateForSupportPowerReset` | `spy-resets-charge` |
| The mutator is captured or changes owner | Its power leaves the old owner and charges anew for the new one | `SupportPowerManager` | `captured-power-moves` |
| The mutator dies while its blast is in flight | Nothing is in flight: the blast lands as the power is used | The power detonates at once | none |
| A soldier killed by another weapon | Its own death, no mutation | `DeathTypes` | `other-death-stays` |

## Alternatives

- **`SpawnActorOnDeath` for the brute.** It creates the brute as the soldier dies, over its
  animation rather than after it, with no sub-cell of its own, so two soldiers could stand
  on one. Rejected for the order of events and for the overlap.
- **A temporary actor that plays the animation and turns into the brute**, as upstream's
  burning soldier (`FLAMEGUY`) plays its run. Its life would have to be typed in ticks to
  match the art's length, which the art importer decides. Rejected.
- **`WithDeathAnimation` for the animation.** It draws in the victim's owner's palette, and
  the original draws the mutation in the killer's. Rejected.
- **Upstream's `IonCannonPower` for the power.** It needs an effect at the target, and the
  original shows none there but the soldiers' own animations. Rejected.
- **Both modes.** See the power, above: the cell mode would be code no file of ours selects
  today.

## Interfaces

```csharp
// OpenRA.Mods.YR/Traits/SupportPowers/DetonateWeaponPower.cs
[Desc("Detonates a weapon at the target as the power is used, fired by the owner's player (D-090).")]
public sealed class DetonateWeaponPowerInfo : SupportPowerInfo
{
	[WeaponReference]
	[FieldLoader.Require]
	[Desc("The weapon to detonate.")]
	public readonly string Weapon = null;

	public WeaponInfo WeaponInfo { get; private set; }
}

public sealed class DetonateWeaponPower : SupportPower { }

// OpenRA.Mods.YR/Traits/MutatesOnDeath.cs
[Desc("Turns the actor, killed by one of the death types, into another actor for its killer's owner once an animation",
	"has played where it died (D-091).")]
public sealed class MutatesOnDeathInfo : ConditionalTraitInfo
{
	[ActorReference]
	[FieldLoader.Require]
	[Desc("The actor that the mutation makes.")]
	public readonly string Actor = null;

	[FieldLoader.Require]
	[Desc("The death types that mutate the actor.")]
	public readonly BitSet<DamageType> DeathTypes = default;

	[FieldLoader.Require]
	[Desc("The image of the mutation's animation.")]
	public readonly string Image = null;

	[SequenceReference(nameof(Image))]
	[Desc("The mutation's animation.")]
	public readonly string Sequence = "idle";

	[PaletteReference(nameof(IsPlayerPalette))]
	[Desc("The animation's palette, for the killer's owner when IsPlayerPalette is set.")]
	public readonly string Palette = "player";

	public readonly bool IsPlayerPalette = true;

	[Desc("How far from the victim's cell, in cells, the new actor may stand when the cell is full.")]
	public readonly int SearchRange = 2;
}

public sealed class MutatesOnDeath : ConditionalTrait<MutatesOnDeathInfo>, INotifyKilled { }

// OpenRA.Mods.YR/Effects/MutationEffect.cs
// Plays the animation at the victim's position, then creates the actor in a frame-end task.
public sealed class MutationEffect : IEffect, ISpatiallyPartitionable
{
	public MutationEffect(World world, MutatesOnDeathInfo info, Player owner, WPos position, CPos cell,
		SubCell subCell, WAngle facing);
}
```

The place needs no logic of its own: the engine's `ActorMap.FreeSubCell(cell, preferred)`
already returns the preferred sub-cell if it is free, else the first free one, else none,
and the brute's `Locomotor` says whether a cell's terrain lets the brute stand there
(`MovementCostForCell`, `CanStayInCell`). `MutatesOnDeathInfo` refuses, as the rules load,
an actor that isn't mobile or doesn't share cells, and a negative search range. A search
past the map grid's limit would load and then throw in the middle of a game, when a soldier
mutates, and the rules can't see the grid as they load: a lint of the rules,
`OpenRA.Mods.YR/Lint/CheckMutationSearchRange.cs`, run by `--check-yaml`, refuses a
`SearchRange` past the grid's `MaximumTileSearchRange`.

Rules: `^Infantry`'s `MutatesOnDeath` in `rules/defaults.yaml` (`Actor: brute,
DeathTypes: MutationDeath, Image: mutation, RequiresCondition: human`), its
`GrantCondition@human` and its `WithDeathAnimation@nothuman`, the template `^NotHuman`, and
our additions to upstream's `^WithSwimSuit`; `yagntc` in `rules/yuri-structures.yaml`;
`MutateExplosion` in `weapons/psychic.yaml`; the `mutation` image and the mutator's icon in
`sequences/misc.yaml`; `yagntc`'s sequences in `sequences/yuri-structures.yaml`.

Importer rows, each in a block of M4e's: the `[[flag_inherit]]` row on `NotHuman`; a
`[[general_weapon]]` row for `MutateExplosion`, with the new keys D-096 adds:
`section`, the INI section that names the warhead; `fixed_damage`, since the original's
engine fixes the blast's damage; `spread`, which imports the warhead's spread and falloff;
and `requires_flag`, which reports files that choose the cell mode or no mode;
`DetonateWeaponPower` in the `[[support_power]]` rows' lists; `yagntc`'s
`[[building]]` art row.

## Test maps

`genetic-mutation`: Tester owns a mutator, charged in seconds by the map's rules, with a
blast of the map's own: the blast's spread, falloff and Versus are pinned, values that
differ from the import's. The map's soldiers are human by its rules, whatever the import
makes them, but for one of its own that inherits `^NotHuman`. A patch of open water, which
`tools/testmaps/flood_map.py` floods into upstream's blank map, holds the swimmer. Each case
aims the power at a cell of its own, or kills its soldiers there by the mutation's death
type, and checks what it finds when the animation has played, with a case per row of the
table above. Each case was shown to fail under a break of the rule it guards, or of the code
where no rule decides, which M4e's report lists, but `sub-cell-taken`, which only the
engine's code decides. Under a break, every case before the break's own must still pass, so
the brute's moment runs first: its break, a brute that rises at once, upsets other cases
too.

## Open questions

- Whether the original's brute faces as its victim did: ours does.
- Whether a soldier killed in the explosion mode's outer ring, where the falloff leaves
  less damage than its health, survives: ours does, as the falloff says.
