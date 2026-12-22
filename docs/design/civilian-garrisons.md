# M5c — soldiers garrison neutral buildings

One row of `docs/FEATURES.md`, `CAWSH12`, and the many beside it: soldiers walk into a civilian
building, which becomes their player's, fire from its windows, and give it back when the last of them
leaves. The battle bunker (`NABNKR`) is the same thing built by a player, so it uses the same traits.
M7's missions wait for this. The note fixes the approach, the interfaces and the tests before it is
built.

Sources: the engine's `Cargo`, `Passenger`, `RideTransport`, `Enter`, `UnloadCargo`,
`AttackGarrisoned`, `AttackFollow` and `Armament`, read in its source; ModEnc's pages on
`CanBeOccupied`, `MaxNumberOccupants`, `Occupier`, `OccupyWeapon`, `OccupyDamageMultiplier`,
`OccupyROFMultiplier`, `OccupyWeaponRange`, `MuzzleFlash` and `OccupantAnim`; the comments and hooks
of the Ares project on garrisons (GPL-3.0, read, not copied), all on 2026-12-20.

## How the original's garrisons work

- **Who and where.** A soldier whose section sets `Occupier` goes into a building whose section sets
  `CanBeOccupied`, when it is his player's or a neutral one, until it holds `MaxNumberOccupants`. An
  ally's garrisoned building refuses him.
- **Whose.** The first soldier takes a civilian building for his player. When the last one is out, it
  is the civilians' again. A bunker that a player built stays his.
- **Red.** A civilian building whose health falls to `ConditionRed` throws its garrison out and takes
  no one in until an engineer repairs it. A player's bunker keeps its garrison, but takes no one more.
- **Fire.** The occupants fire one at a time, in turn, each with his `OccupyWeapon` (or
  `EliteOccupyWeapon`). After a shot the building waits for that weapon's reload divided by the number
  of occupants and by `OccupyROFMultiplier`. The damage is `OccupyDamageMultiplier` times the
  weapon's. The reach doesn't depend on the weapon: `OccupyWeaponRange` cells, and half the
  building's foundation, from its centre. Each occupant fires from a point of his own on the
  building's image, `MuzzleFlash0` and so on in its art, where his weapon's `OccupantAnim` plays. The
  building fires at enemies by itself as long as it is occupied.
- **Out.** Whatever ends a garrison (an order, a sale, the red, the building's destruction) puts the
  occupants on free cells round the building, alive; one for whom there is no room dies.
- **Damage** goes to the building alone.
- **Repairs.** A civilian building's section keeps its holder from repairing it; an engineer can.

## Approach

- **`Garrisonable`**, on the building, takes soldiers in: it checks who may go in, changes the
  building's owner before the soldier is aboard, gives the building back when it is empty, closes at
  a damage state, and turns the garrison out. Its room is the engine's `Cargo`, so that pips, the
  unload order and M7's scripts work as with any transport.
- **`Garrisoner`**, on every soldier, gives him the order `Garrison`, grants him `garrisoned` inside,
  which his bonuses ask for, and makes his garrison weapon reach as far as the building lets it.
  Which soldiers may go in is their passenger's cargo type, `Occupier`, which the import has given
  them since M4e.
- **`EnterGarrison`** is the activity that walks him there and in.
- **`AttackFromGarrison`**, on the building, fires the occupants in turn. `GarrisonTurns` counts the
  turns and `GarrisonReach` the reach, both without the engine, so that unit tests check them.
- **`soldier.Garrison(building)`** gives the order from a script. Missions must use it rather than
  the engine's `EnterTransport`, which would put the soldier into the building without taking it, and
  gives up when a comrade takes it first.
- **The import** makes every building that `CanBeOccupied` inherit `^Garrisonable`
  (`[[flag_inherit]]`), sets its room and its ports (`[[garrison]]`), reads the two bonuses and the
  reach from `[CombatDamage]` (`[[general]]`), and takes a building's repairs away where
  `ClickRepairable` says so (`[[removal]]`). Our rules name no civilian building.

### Why not the engine's own

- **`EnterTransport` and `RideTransport`.** The order's targeter takes allied transports only, so a
  neutral building can't be clicked. The activity holds the building as a target, which the engine
  calls invalid once its owner has changed: of three soldiers sent in together, only the first would
  arrive. An ally's soldier would be let in. So `Garrisonable` names the types it takes itself, and
  refuses a `Cargo` that names any, which keeps the passenger's order away from it.
- **Changing the owner afterwards.** `Cargo` gives all its passengers to a new owner. A soldier under
  mind control would lose his controller by going into a building. So the building changes hands
  first, in the same frame.
- **`Cargo`'s `EjectOnDeath` and `EjectOnSell`** put every passenger on one cell, where five fit and
  the rest die. The building turns them out itself, before `Cargo` hears of its end.
- **`AttackGarrisoned`** fires every passenger at once, from a random port, each with his own
  weapon's range. It keeps the battle fortress, whose passengers do fire so. Its ports and lists are
  private, so ours is a trait beside it on the same base, `AttackFollow`.
- **The muzzle flash at its port's own depth.** A building's image has one depth, that of its
  footprint's front corner, so it hid every flash on its walls; a few have up to a cell more.
  `AttackFromGarrison` draws the flash a cell nearer the viewer than that corner, moved up by as much,
  which leaves its place on the screen as it was. It moves the picture's position, since the engine
  ignores the depth of an offset. The shot itself starts at the port.
- **A percentage of the weapon's range in the rules**, as the tank bunker's bonus is, can't say a
  reach that depends on the building. `Garrisoner` works it out from the weapon he has at the time,
  as a promotion inside gives him another.

## Behaviour

- **The order.** With a soldier who may occupy buildings selected, a neutral building that takes
  soldiers, or his own player's, shows the enter cursor, or the blocked one when it is full or red.
  A building under the fog is as it was last seen.
- **On the way** he goes on while the building can still take him, as far as he can see. A comrade
  who took it first changes nothing; an enemy who did ends the order once he sees it.
- **Inside**, the building is a target of the type `Defense`, which units on their default stance
  fire at by themselves, as at anything armed; an empty one isn't. Its holder orders it to attack,
  stop, and unload with the deploy key, and sees through it.
- **The announcer** says that a building is garrisoned when the first soldier goes in, and that it is
  abandoned when the last leaves.
- **Bots** garrison nothing, as the original's stock scripts don't.

## Edge cases

| Edge | What happens | Case |
|------|--------------|------|
| Comrades sent in together | All go in | `takes` |
| The last one leaves | The building is neutral again | `gives-back` |
| No room left | He stops beside it | `full` |
| An enemy took it unseen | He walks up, sees it, and stays outside | `beaten`, `refuses-enemy` |
| An enemy takes it in his player's sight | He gives up where he is | `beaten-in-sight` |
| An ally's garrison | He can't go in | `refuses-ally` |
| A dog, an engineer, a deployed GI | No such order | `refuses-others`; `bunker` |
| Told to stop on the way or in the doorway | He stays outside | `stopped`, `stopped-inside` |
| It turns red | The garrison comes out unhurt; no one goes in until it is repaired | `evicts`, `closed`, `reopens` |
| A player's bunker turns red | It keeps its garrison and takes no more | `post-keeps` |
| Destroyed or sold | The garrison comes out unhurt | `hut-destroyed`, `post-destroyed`, `sold` |
| A bunker is being built or sold | No one goes in | `bunker`: `closes-for-sale` |
| No free cell round it | Whoever has no room dies, by the hand of whoever caused it | `no-room` |
| A soldier under control goes in | The building is his controller's | `freed` |
| His controller dies | He leaves, his own player's again | `freed` |
| The building is captured or taken under control | Its garrison goes with it, as `Cargo` has it; empty, a building taken from the civilians goes back to them | `captured` |
| Its holder is defeated | His soldiers die, inside too, and the building is neutral again | `defeated` |
| Held by a temporal beam | It neither fires nor takes anyone in, and no order lets anyone out. One whose controller dies still leaves | `CheckFrozenActors`; the code |
| Erased by it | Its garrison goes with it | `erased` |
| A soldier's port is on the side away from the target | He reaches as far as the building does, whose centre decides | `far-port` |
| A soldier is promoted inside, and his elite weapon has another range | He reaches as far as before | `promoted` |
| A garrison of one who is slower to reload than the rest | Passed over until he is ready | `GarrisonTurnsTests` |
| A target that some can't hurt | The next one who can fires | `passes-over` |

## What it leaves

- The sound of soldiers going in (`BuildingGarrisonedSound`) comes with the audio pass.
- Buildings the original's missions place and our rules lack came with M7's map importer (D-133,
  D-199); the import gives them their garrisons as it finds them.
- What the original does when an engineer enters an occupied building is open.

## Tests

- `garrison`, the test map, plays the cases above. `bunker` plays the battle bunker's.
- NUnit: the turns, the reach, the checks of the rules.
- pytest: the import's rows, on small rules of ours.
