# Tesla troopers charging a coil (M5j)

How many Tesla troopers it takes to keep a Tesla coil working without power, and to make it fire its charged
bolt, as the original counts them (D-154).

## What the original does

Phobos replaces the original's code that counts the chargers, `BuildingClass_AI_UpdateOverpower` at 0x4400F9 and
`BuildingClass_IsPowerOnline_Overpower` at 0x4555E4 and 0x45563B (`src/Ext/Building/Hooks.cpp`), with code whose
defaults keep its behaviour (`Overpower.KeepOnline`, `Overpower.ChargeWeapon`, `ElectricAssaultLevel`;
`docs/Fixed-or-Improved-Logics.md`, "Customize overpower logic"):

- A building of an `Overpowerable` type counts as its chargers the units whose target it is and whose secondary
  weapon has an `ElectricAssault` warhead; each counts one. A unit that turns to another target stops counting.
- It stays online while its owner is short of power if two charge it.
- It fires its charged weapon if three charge it, or one while its owner's power is full and the building has
  power.

These are the engine's numbers, not values of the game's files; only which buildings are overpowerable, and which
warheads charge, come from the files.

## What upstream does

Each bolt of a trooper's charge (`AssaultBolt`) gives the coil `charged` for a time longer than the bolt's reload
(`GrantExternalCondition`), and a trooper standing within a cell and a quarter of a coil charges it as well
(`ProximityExternalCondition`). One charge, from anyone, keeps the coil online, since its low power needs
`!charged`, and makes it fire the charged bolt. A trooper's charge is an attack on an ally: it can't be forced on
another's coil (`ForceTargetRelationships: None`). Ours (D-124's drain) kept that: a charged coil works on whatever took its
power.

## Behaviour

- `ExternalCondition@CHARGED` takes one token from each trooper (`SourceCap: 1`); a trooper's next bolt renews its
  token, so the condition counts the troopers that keep charging it. One that stops falls out of the count once
  its last token runs out.
- A trooper charges only while it aims its charge at the coil. Ours drops upstream's charge by standing near,
  since the original counts no unit that isn't attacking the building.
- `lowpower` is the coil's shortage of power alone, its base's or a disc's drain, whatever charges it. The
  original asks two things where ours asks one: its owner's power is full, and the building has power of its
  own (`HasPower`). Whether a disc's drain takes the latter, no source says; ours takes D-124's reading, that a
  drained building is as one whose base is short of power. So a drained coil needs two troopers to work and three
  to fire its charged bolt.
- `tesla-online`: power is full, or two charge it. The attack pauses and the powered overlay goes out without it.
- `overpowered`: three charge it, or one with full power. The charged bolt needs it; the plain one needs it
  absent.
- `[[removal]]` row `Overpowerable` (default false) takes `ExternalCondition@CHARGED` from a type whose section
  says it isn't; the rules diff compares the flag on ours and reports a building the files let troopers charge
  that ours don't.

## Rejected

- **A C# trait counting chargers by their target,** as the original does: the count would leave a trooper the
  moment it turns away rather than when its last charge runs out. The difference is shorter than a trooper's
  reload, and the engine's own condition counts the troopers without new code.
- **Charging from any source at all,** upstream's: one trooper would do the work of two or three.

## Edge cases

- A trooper that dies, leaves or is taken stops renewing its token, which runs out (`ExternalCondition`'s timed
  tokens).
- A coil that changes hands keeps its tokens until they run out, and its old owner's troopers no longer renew them
  (`ValidRelationships: Ally`); its new owner's troopers and their allies charge it as any owner's do.
- A coil that the temporal beam holds (`chronodisable`) can't be aimed at, so no trooper renews its token, and a
  held trooper's attack pauses (frozen.yaml); tokens already given run out.
- Each trooper's token (the charge warhead's `Duration`) lasts longer than the time between its charges, or the
  count would flicker. All three of a trooper's armaments are `primary`, so the time between charges is its ammo
  pool's (`ReloadAmmoPool`'s `Delay`), both upstream's numbers. The test map's `steady-charge` case watches the
  charge every tick.
- When a trooper's next charge renews its token, the engine grants the new one before it revokes the old, so
  for that instant `charged` reads one more. Nothing the conditions drive acts on so short a change.
- Should the files ever clear `Overpowerable` on the coil, the removal would leave `charged` read but never
  granted, and the lint (`CheckConditions`) would refuse the rules: the failure is loud.

## Tests

Test map `tesla-charge`: the coil's state with none, one, two and three troopers, at full and at low power, read
from its conditions and from what it does to a target that holds its fire: struck by the plain bolt, by the
charged one, or not at all; a charge that stays steady while a trooper keeps at it, and runs out when it stops; an
ally's trooper that charges, one beside the coil that doesn't aim at it, and an enemy's that shoots it instead; a
coil and a trooper that pass to a player who isn't an ally. The disc-drain map's coil, drained, strikes on with two
troopers and not with one, which still charges it.
Importer: `tests/tools/test_rules_from_ini_building_flags.py`.

## Left out

- Any other building that the files let troopers charge: ours give only the coil a charged weapon, and the
  rules diff reports such a flag as unused.
- What a building's own power switch does to it: ours has none on the coil.
