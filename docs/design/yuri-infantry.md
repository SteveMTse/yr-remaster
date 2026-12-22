# M4d — the Yuri side's infantry

M4d gives the Yuri side its power plant, the bio reactor, which soldiers board for more
power; its basic soldier, the initiate; the cloning vats; and the two dogs that a Yuri
player trains in a captured barracks. It also gives the side's buildings their crews, sold
or destroyed, the dominator's among them, which M4a left. This note fixes the approach, the
interfaces and the tests before any of it is built.

Sources: upstream's rules, read in the mod's files; the engine's traits, read in its source;
Wenbo's files, through the importers, for every number. Which building each type asks for,
which side builds it, and which weapons and crews a type names are checked against his rules
before commit (D-080). No number, name or prerequisite from his files is typed here.

## What upstream does

- **Power.** A building's `Power` gives its `Amount`, or drains it when the amount is
  negative. The player's `PowerManager` adds up the enabled `Power` traits of every actor
  the player owns, each scaled by its actor's power modifiers. Upstream's Soviet power
  plant, `napowr`, has one `Power`, off while a spy's sabotage holds (`!power-outage`), and
  `ScalePowerWithHealth`, a modifier that lowers every `Power` of its actor as the actor is
  damaged.
- **Carriers.** `Cargo` takes soldiers whose `Passenger` cargo type is one of its `Types`,
  up to its `MaxWeight`, which is none unless the rules give one. A sale puts them out alive
  (`EjectOnSell`, on unless the rules turn it off); a death kills them with the carrier, by
  the carrier's killer, unless `EjectOnDeath` is set (`Cargo.cs:408` to `:439`). A new owner
  of the carrier gets every passenger with it (`Cargo.cs:473`). `LoadedCondition` grants a
  token as each passenger boards and revokes one as each leaves, but an actor created with
  passengers aboard gets one token for all of them (`Cargo.cs:167`). A soldier boards its
  own side's carriers and its allies' (`Passenger.cs:85`), and keeps its owner while aboard.
  Upstream's civilian garrisons take any soldier; the mod's take only the soldiers the
  original lets occupy buildings, and its transports take every soldier (`cargo.yaml`, M3).
- **Engineers.** Upstream's engineer repairs a damaged building of its side or an ally's at
  once (`InstantlyRepairs`) and captures an enemy's (`Captures`). Its repair order outranks
  its order to board, 6 to 5, and takes every building of its side or an ally's that it can
  repair, as `^Building`'s `InstantlyRepairable` makes every building, showing a blocked
  cursor on an undamaged one (`InstantlyRepairs.cs:136` to `:152`); so no click puts an
  engineer into a building of its side that carries soldiers.
- **Cloning.** Upstream's Soviet cloning vats, `naclon`, have `ClonesProducedUnits`
  (`CloneableTypes: infantry`, `ProductionType: Cloning`), a `Production` of `Cloning` and
  exits all round it. When a producer of the vats' owner that isn't a vats produces a unit
  whose `Cloneable` types meet the vats', each vats of that owner produces one more at a
  free exit; a vats with every exit blocked makes none and doesn't try again
  (`ClonesProducedUnits.cs`). The trait has no condition, so the vats copy at low power.
  Every soldier is `Cloneable` as `infantry` (`^Infantry`).
- **Dogs.** Upstream has one dog, which changes its image by faction; M3 gave each side its
  own, the Soviet `dog` and the Allied `adog`.
- **Crews.** `^Building` has a `SpawnActorsOnSell` block for the Allied countries and one
  for the Soviet ones. The block that serves is fixed when the building is made, by its
  owner's country then; it spends a share of the building's cost, scaled by its health and
  nothing below `MinHpPercent`, on soldiers of its `ActorTypes` at their own costs, one to
  a cell of the footprint, each drawn at random from the entries the rest of the share can
  still pay for (`SpawnActorsOnSell.cs`). A destroyed building gives the soldiers of its
  `SpawnSurvivors` list to its owner, whoever that is, if the damage is of the kinds the
  list names, or of any kind if it names none (`OpenRA.Mods.RA2/Traits/SpawnSurvivors.cs`).
  M3 put a Soviet engineer among the crews that the Soviet and Allied yards give a Soviet
  seller; M4c took the survivors away from the four Yuri buildings that inherited Soviet
  ones, until this part.

## Behaviour

### The bio reactor (`yapowr`)

The reactor inherits the Soviet power plant (D-083) and adds a `Cargo` that takes both of
the soldiers' cargo types, `Infantry` and `Occupier`, as a transport does. Its capacity, its
own power and the power each occupant adds are the original's, through the importer, and so
is its size: the foundation that its images, drawn from the art rules, are placed over
(D-088).

- **Power for each occupant** (D-084). The cargo's `LoadedCondition` is `reactor-occupants`.
  The importer gives the reactor one `Power@occupantK` for each of its places, K from one to
  its capacity, each giving one occupant's power while at least K soldiers are aboard and
  the plant's own power is on: `!power-outage && reactor-occupants >= K`. The player's power
  follows the occupants as they board and leave; a spy's sabotage stops theirs with the
  plant's; the inherited `ScalePowerWithHealth` lowers theirs with the plant's as it is
  damaged. Our rules give the first place's trait its condition and no amount, so that
  the condition has a reader where the import hasn't run, as in CI.
- **Leaving** (D-085). The owner's deploy order puts the occupants out, through `Cargo`'s
  unload order; a sale puts them out alive; they die with the reactor when it is destroyed.
  A new owner gets them with the reactor, and their power with them.
- **Who boards.** Any soldier of the owner's or an ally's. An ally's stays the ally's aboard
  and powers the reactor's owner, as OpenRA's carriers all allow. The engine's room counts
  the passengers' weights while the power counts soldiers, so a soldier that the import
  makes heavier than one takes more than one place; the import's report of heavy soldiers
  names only those that occupy buildings. An engineer boards only
  by a script's order, since every click on a building of its side is a repair order. A
  soldier that a Yuri controller holds boards like any other; if its controller dies, it
  goes back to its creator inside the reactor and comes out as its creator's when unloaded
  (M4a's rule for transports), and its power stays the reactor owner's meanwhile.
- **Starting empty.** The reactor has no `InitialUnits` and never transforms, so the one
  token that the engine grants for passengers aboard at creation can't arise.
- **Holding fire.** It has no `AttackGarrisoned`, so its occupants' weapons stay silent.

### The cloning vats (`naclon`)

Upstream's actor and trait stay as they are; the vats become a Yuri building, asking for the
Yuri side's building prerequisite as its other buildings do, with the rest of their
prerequisites written after D-080's pattern. What a player of another side who captures
those buildings may build is M5's, with the side's stolen technology (M4c). Their survivors
are the Yuri side's crew ("Crews"). Upstream's vats also take the soldiers that walk into
them for cash (`AcceptsDeliveredCash`), much as the grinder takes units; they keep that
until M5 compares the vats with his rules.

### The initiate (`init`)

The initiate inherits the conscript (D-083) and keeps its two garrison armaments, which name
the initiate's own weapons, as its main armament does: the psychic weapon it fires in the
open and the one it fires from a building. Our weapons' rules give each its projectile and
warheads, and the importer's weapon rows fill in their numbers from his files (M3). The
initiate joins the Yuri side's starting units where the Soviet side starts with its
conscripts, in the same number.

It inherits the conscript's open-topped armaments too, which a battle fortress fires
through its ports; ours name the initiate's psychic weapon, as `rules/open-topped.yaml`
gives every soldier its primary. Aboard an IFV it leaves the IFV its own weapon, as does
every soldier whom the IFV's passenger conditions don't name; M5 compares the IFV's weapon
for each soldier with his rules.

### The dogs (`ydog`, `yadog`)

The two dogs inherit `dog` and `adog`. Only a Yuri player who has captured a Soviet or
Allied barracks trains them, at any of the player's barracks, as the infantry queue serves
them all; their prerequisites are written by hand, as D-080 has every Yuri type's. Their
voices come from the sound import (`announcements.md`).

### Crews (D-086)

The Yuri side's crews follow upstream's two mechanisms, as the other sides' do:

- **Sold.** `^Building` gets a third block, `SpawnActorsOnSell@yuri`, for the Yuri country,
  whose `ActorTypes` is the initiate and which budgets as the other two do. The two yards'
  Yuri blocks, which the Yuri yard inherits, add a Yuri engineer to their `ActorTypes`, as
  M3's Soviet blocks add a Soviet one. The Allied and Soviet naval yards drop the Yuri
  block, as upstream's drop every side's, and the Yuri naval yard inherits the Soviet one's,
  so no naval yard leaves a crew; nor does the wall, whose kind, upstream's `^Wall`, has no
  block.
- **Destroyed.** Each Yuri building gets as many initiates as the Soviet building of its
  role leaves, the yard's engineer a Yuri engineer: the yard, the barracks, the factory, the
  tech centre, the reactor and the vats their counterparts' numbers; the slave miner's
  deployed form the refinery's; the grinder, which units drive into as they drive into a
  service depot, the depot's; the dominator the two superweapons'. A list that a Yuri
  building inherits keeps its counterpart's kinds of damage, and a new one names the same
  kinds. The naval yard, the psychic tower and the wall leave none, as upstream's naval
  yard, defences and walls don't. The import takes all of them from a building that has no
  crew in the original (D-214).

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| Soldiers board the reactor | Power rises by one occupant's power for each | `Power@occupantK` follows the tokens | `power-follows-occupants` |
| The reactor is full | The next soldier stays outside | `Cargo`'s room | `full-refuses-one-more` |
| A vehicle is ordered into the reactor | It stays outside | The order checks its cargo type against the reactor's; a script's boarding checks only room (`Passenger.cs:180`) | none: a script can't give an order |
| The owner orders the occupants out | They come out; the power falls back to the plant's | `Cargo`'s unload order | `unload-order` |
| The reactor is sold with occupants | They come out alive | `EjectOnSell` (D-085) | `sale-ejects-alive` |
| It is destroyed with occupants | They die, killed by its killer | `EjectOnDeath` off (D-085); who the killer is comes from the engine's `Cargo`, and no case asks | `death-kills-occupants` |
| It changes owner with occupants, captured or taken by control | The new owner gets them and their power | `Cargo.cs:473` | `capture-moves-occupants` |
| An ally's soldier boards | It stays the ally's; the reactor's owner gets its power | `Passenger.cs:85` | `ally-soldier-enters` |
| A spy sabotages the reactor | The occupants' power stops with the plant's | Their condition includes the plant's | `outage-stops-occupants` |
| The reactor is damaged | The occupants' power falls with the plant's | `ScalePowerWithHealth` scales the actor | `damage-scales-occupants` |
| An enemy comes within the occupants' reach | No one fires from the reactor | It has no `AttackGarrisoned` | `occupants-hold-fire` |
| A held occupant's controller dies | It goes back to its creator inside; the power stays | M4a's rule for transports | `held-occupant-freed` |
| A temporal beam holds the reactor | No soldier boards or leaves; its power stays | Its `Cargo` needs `!chronodisable`; its power traits don't | none: the freeze lint (D-052) |
| An engineer is clicked onto the reactor | It repairs, or shows a blocked cursor; it never boards | The repair order outranks boarding | none: a script can't click |
| A reactor is created with occupants | Can't happen | No `InitialUnits`, no transform | none |
| A barracks of the vats' owner trains a soldier | Each vats makes one more | `ClonesProducedUnits` | `barracks-soldier-copied` |
| The owner has two vats | Two copies, and no copy of a copy | Each vats copies; vats skip vats | `two-vats-two-copies` |
| A vehicle is built | No copy | Vehicles aren't `Cloneable` | `vehicle-not-copied` |
| Every exit of the vats is blocked | No copy, then or once the exits are clear; the next soldier is copied | `Production` finds no exit | `blocked-exits-copy-nothing` |
| Another player's barracks trains a soldier | No copy | The owners differ | `other-owner-barracks` |
| The owner's power is low | The vats still copy | The trait has no condition | `low-power-still-copies` |
| The vats are captured | They copy for the captor | The owner check reads the new owner | `captured-vats-copies-for-captor`, whose map lets an engineer take them whatever the rules come to say (D-214) |
| The initiate meets an enemy in the open, in a building, or aboard a battle fortress | It fires its psychic weapon, or its garrison weapon from the building, and their elite forms once it is elite | Its armaments, the open-topped ones among them; each case's target is harmed by its weapon alone | `initiate-fires-in-open`, `initiate-fires-from-garrison`, `initiate-fires-from-fortress`, and the three `elite-` cases |
| An initiate rides in an IFV | The IFV keeps its own weapon | The IFV's passenger conditions don't name the initiate | none: M5 compares the IFV's weapons with his rules |
| A soldier walks into the vats | It is turned into cash | Upstream's `AcceptsDeliveredCash` | none: upstream's, until M5 compares the vats with his rules |
| A Yuri player captures a Soviet or Allied barracks | It trains that side's dog for the Yuri side | The dogs' prerequisites | `dogs-from-captured-barracks` |
| A Yuri building is sold | Initiates come out, as many as its share pays for; a yard's list adds a Yuri engineer, so any engineer it leaves is a Yuri one | D-086 | `crew-on-sale` |
| A Yuri player sells an Allied or a Soviet yard made for it | Any engineer it leaves is a Yuri one | The yards' Yuri blocks (D-086) | `crew-on-sale` |
| A Yuri player sells a naval yard of any side, or a wall | No one comes out | The naval yards drop the Yuri block, as upstream's drop every side's, and the wall's kind, upstream's `^Wall`, has none (D-086) | `crew-on-sale` |
| A Yuri building is destroyed, the dominator among them | Its initiates come out, and a yard's Yuri engineer; the naval yard, the psychic tower and the wall leave none | D-086 | `crew-on-death`, every Yuri building in turn |
| A building a Yuri player captured is sold | Its builder's crew comes out | The block is fixed when the building is made | `captured-building-crew` |

## Alternatives

- **An engine patch** that makes a `Power`'s amount follow its actor's passengers: an engine
  change for what conditions already do.
- **A power modifier**, which scales the plant's own power by a percentage: each occupant's
  power would have to become a share of the plant's, rounded.
- **A trait of our own** that adds power: the `PowerManager` counts only `Power` traits.
- **`Power@occupantK` traits written by hand:** how many there are would state the reactor's
  capacity, a number from his files.
- **Occupants that survive the reactor** (`EjectOnDeath`): the wiki says nothing of their
  fate, so upstream's default stands until M5 compares the original (D-085).
- **Crews counted from his files** by the importer: the faithful end state, but the row
  would change the other sides' crews too, which belongs with M5's rules diff (D-086, as
  D-080 says of prerequisites).

## Interfaces

- **`yapowr`** (`rules/yuri-structures.yaml`): inherits `napowr`; `Cargo` with
  `Types: Infantry, Occupier` and `LoadedCondition: reactor-occupants`, and no `MaxWeight`
  of ours, so without the import no one boards it; `Power@occupant1`, the first place's
  power trait with its condition and no amount, which reads the cargo's condition where the
  import hasn't run (D-084); `^CargoPips`, the template of the carriers' passenger pips;
  three animations of its own from the art rules (`tools/import/art_sequences.toml`) in
  place of the plant's lights, and the size of the foundation they are placed over, which
  the importer writes (D-088); and, in `rules/frozen.yaml`, a `Cargo` that a temporal
  beam's hold disables, as the freeze lint asks (D-052).
- **`[[occupant_power]]` rows** (`tools/import/ini_mapping.toml`, read by
  `tools/import/rules_from_ini.py`): for each section of the row's `lists` whose `amount`
  key is positive, whose actor's resolved rules have `Cargo` with a `LoadedCondition` and a
  `Power`, set `Cargo.MaxWeight` from the `count` key and write `Power@occupant1` to
  `Power@occupantN`, N the count, each with the amount as its `Amount` and, as its
  `RequiresCondition`, the actor's `Power` condition, if any, and `<LoadedCondition> >= K`.
  A count or amount that is missing or below one writes nothing. The row's `trait` must
  name an instance, `Trait@name`, as the overload row's must. Tests in
  `tests/tools/test_rules_from_ini_occupant_power.py`.
- **`naclon`**: its `Buildable` for the Yuri side (D-080) and its survivors.
- **`init`** (`rules/yuri-infantry.yaml`, its weapons in `weapons/psychic.yaml`): inherits
  `e2`, its armaments naming its weapons, the open-topped ones in `rules/open-topped.yaml`;
  its body from the art rules, and the fire its weapons leave, the image its art names, in
  `sequences/misc.yaml`.
- **`ydog`, `yadog`** (`rules/yuri-infantry.yaml`): inherit `dog` and `adog`, each with a
  `Buildable` for the Yuri player (D-080).
- **Crews:** `^Building`'s `SpawnActorsOnSell@yuri`, the yards' Yuri blocks, and the Yuri
  buildings' `SpawnSurvivors`.
- **The starting units:** the Yuri side's classes in `rules/world.yaml`, which M4c's lint of
  the starting units checks.
- **Test maps** `yuri-reactor`, `yuri-vats` and `yuri-infantry`, with their cases above.
  Each map gives the numbers its cases count on values of its own, so that no case depends
  on a number from the import: the reactor's power, room and health, the room each soldier
  aboard it takes, the vats' size, the costs that a sale's crew is paid from, and the
  initiate's weapons, which reach and hurt the conscripts' armor of the map's own while the
  conscript's carbine does no harm, so a conscript loses health only to a weapon of the
  initiate's. The reactor's map still needs the conditions that the import writes for its
  second and third place. A building a script creates plays its build-up first, whose length
  comes from the import and during which it can't be sold, so the buildings the infantry map
  sells are the map's own, and the reactor map offers its reactor's sale every second until
  it takes.

## Test maps

Each case is shown to fail under a break, a change to the map's rules that breaks what the
case checks and nothing an earlier case checks, so the cases run in an order where each
break's own case fails first. Where only the engine's code decides a case, as the vats'
owner check does, no change to the rules can break it; the report names those cases.

## Open questions

1. Do the original's reactor occupants die with it, or come out? The wiki is silent (D-085).
2. Does the original's occupant power fall as the reactor is damaged? Ours does, with the
   plant's own.
3. Does the original let an ally's soldier or an engineer board the reactor? Ours lets an
   ally's, and an engineer only by script.
4. Does the original copy every soldier in the vats, its heroes among them? Ours copies
   every soldier.
5. The crews' numbers and who gets them: ours are upstream's, for every side (D-086).
