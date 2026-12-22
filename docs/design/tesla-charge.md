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
- A trooper charges only while it aims its charge at the coil: ours takes upstream's charge by standing near
  away, since the original counts no unit that isn't attacking the building.
- `lowpower` is the coil's shortage of power alone, its base's or a disc's drain, whatever charges it.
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
- A coil that changes hands keeps its tokens until they run out; only its new owner's troopers and their allies
  renew them (`ValidRelationships: Ally`).
- A coil held by the chronosphere's beam pauses whatever charges it (frozen.yaml).
- Each trooper's token lasts longer than its charge's reload, or the count would flicker; the test map's
  `steady-charge` case watches it every tick.

## Tests

Test map `tesla-charge`: the coil's state with none, one, two and three troopers, at full and at low power; a
charge that stays steady while a trooper keeps at it, and runs out when it stops; an enemy's trooper that
doesn't charge. The disc-drain map's charged coil is charged by two troopers. Importer: the removal row in
`tests/tools/test_rules_from_ini.py`'s removals.

## Left out

- Any other building that the files let troopers charge: ours give only the coil a charged weapon, and the
  rules diff reports such a flag as unused.
- What a building's own power switch does to it: ours has none on the coil.
