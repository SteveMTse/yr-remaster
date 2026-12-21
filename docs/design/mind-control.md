# M4a — mind control

M4a gives the Yuri side its mind control: the Mastermind (`MIND`), which holds any number
of units, at a cost to itself that its rules tie to how many it holds; the psychic tower
(`YAPSYT`), a defence whose control weapon picks its own targets; and the psychic dominator
(`YAPPET`) with its power
(`PsychicDominatorSpecial`), which gives every unit in an area to its owner for good. Yuri
(`YURI`) keeps upstream's control, and Yuri Prime (`YURIPR`) gains what his rules give him
beyond it: the control of buildings. This note fixes the approach, the interfaces and the
tests before any code is written.

Sources: upstream's `MindController` and `MindControllable` (`OpenRA.Mods.RA2`, GPL-3.0),
read line by line, with every line this note cites checked by tasks 0731 to 0735; ModEnc's
pages on the original engine's flags, read on 14 December 2026 (each fact below names its
page); and Wenbo's rules, read locally for which flags his units use. Capacities, ranges,
damages and timings reach the mod only through the importer; none is typed here or in a
rule of ours.

## What upstream does

`MindController` takes a unit when one of its named armaments attacks (its `Attacking`): it
refuses an allied target, throws if the target has no `MindControllable`, skips a target
whose trait is disabled or paused, and refuses a take at capacity unless it discards. A
take adds the unit to its list, grants its `ControllingCondition` once more and links the
unit; with `DiscardOldest`, a take past capacity then frees the oldest unit on the list.
Its capacity is unlimited at zero or below (its `Capacity`). It frees every unit it holds
when it is killed, disposed of or disabled (its `Killed`, `Disposing` and `TraitDisabled`),
but not when it is paused, and it has no handler for a change of its own owner.

`MindControllable.LinkMaster` cancels the unit's activities, records its owner as its
creator if it has no master, and gives it to its master's owner; the change, like every
change of owner, happens at the end of the tick. Freeing a unit sends it back to its
creator, or to the fallback player when the creator has lost the game
(`RevokeMindControl`). The fallback player is the one named `Creeps` unless a unit's rules
name another, and the lookup throws if the map has none. Upstream's maps define it, and so
do our test maps; a map lint of ours, `CheckFallbackOwners`, reports a map that lacks the
fallback player of any unit, so every map our importer assembles will have to define it
too. A unit that changes owner in any other way loses its master (its `OnOwnerChanged`),
and so does one that dies or is disposed of (its `Killed` and `Disposing`). Upstream's
`^MindControllable` template makes a unit a target of type `MindControl` only while it
isn't held, so no controller can take a unit that another controller holds.

## Behaviour

### Capacity, and a full controller (D-056)

A controller holds as many units as its primary control weapon's `Damage`; the elite
weapon's never counts ([MindControl](https://modenc.renegadeprojects.com/MindControl)).
ModEnc's pages disagree on what a full controller does with a new target: the MindControl
page says it can take no other unit until one of its own dies and that a capacity above one
keeps its links, and the [OverloadCount](https://modenc.renegadeprojects.com/OverloadCount)
page says a value of one makes the unit switch targets. We take both: a controller that
holds one unit lets it go to take another, as upstream's Yuri does, and one that holds more
takes no other while full.

The importer gives each controller its `MindController.Capacity` from its weapon and sets
`DiscardOldest` only for a capacity of one. A controller that refuses a new target when
full stops firing its control weapon then: its armament requires its controlling condition
to number fewer than its capacity, a number the importer writes, and the importer names the
condition too if the controller's rules don't, since only what it writes counts by it
(D-060). Yuri keeps upstream's rule that he seeks no new victim of his own while he holds
one; the player can still order him to take another.

### The Mastermind's overload (D-057)

The Mastermind's control weapon has `InfiniteMindControl`: it holds any number of units,
and its capacity does not limit it
([InfiniteMindControl](https://modenc.renegadeprojects.com/InfiniteMindControl)). Instead
`OverloadCount`, `OverloadDamage` and `OverloadFrames` in `[CombatDamage]`, three lists
read by position, give levels: the number of units it holds picks a level, and at that
level it takes the level's damage once every level's interval
([OverloadDamage](https://modenc.renegadeprojects.com/OverloadDamage),
[OverloadFrames](https://modenc.renegadeprojects.com/OverloadFrames)). A number at or below
a level's count, and above the level before it, or above none for the first level, is that
level, so a Mastermind that holds no unit is in none; a number above the last level's count
stays at the last level. A level whose damage is zero does no harm. Since a level begins
above the count before it, the importer stops with an error if a count isn't above the one
before it, or if the three lists differ in length; and if a damage is negative or an
interval below one, which would heal the Mastermind or hit it every tick.

This needs no trait of ours. The engine's `ChangesHealth` takes a fixed step off its actor
once every interval when its step is negative, while the actor's health is below a share
its rules set, and it is conditional; the importer sets that share above full health, so
that the overload harms a Mastermind at any health. The importer writes one `ChangesHealth`
per level that does harm, each requiring the Mastermind's controlling condition to number
more than the count of the level before it, or more than none for the first, and no more
than its own; the last level's has no upper bound. The Mastermind's `MindController` has an
unlimited capacity and never discards. Its overload damage goes through its damage
modifiers, as any damage does, so a Mastermind that a chrono beam holds takes none (D-052),
and its overload can kill it like any other damage, which frees every unit it holds
(`MindController`'s `Killed`). Its death type is the overload's own, so that it can have
the original's `MasterMindOverloadDeathSound`.

### The psychic tower

The tower is a defence: its control weapon picks its own targets among the enemies in its
range, up to its capacity. It fires only while it can take another unit, as the first
section says, and gives up what it holds when it is killed or sold. Without power it fires
at nothing and keeps what it holds (open question 7).

### Yuri Prime and buildings

Yuri Prime's control warhead (`ControllerBuilding`) is his own, not Yuri's (`Controller`).
The original makes a building immune to control unless its rules say otherwise
([ImmuneToPsionics](https://modenc.renegadeprojects.com/ImmuneToPsionics)), and Yuri Prime
can take the buildings left open. A building that the importer finds open inherits a
template of ours, `^MindControllableBuilding`: upstream's `MindControllable` and its arc,
and a target type, `MindControlBuilding`, that the building has only while it is not held.
Yuri Prime's weapon targets both types and Yuri's only `MindControl`.

A building taken this way changes owner as a captured one does, passing its production, its
power and the right to sell it to its new owner, and goes back to its creator when freed;
the engine moves a building's owner on capture already, and the same change serves here.

### Immunity

A unit the original marks immune to psionics can't be controlled at all, by a controller or
by the dominator
([ImmuneToPsionics](https://modenc.renegadeprojects.com/ImmuneToPsionics)). The importer
takes `MindControllable`, its target type and its overlay off every unit marked so, and the
dominator's mark, a condition and its overlay, as M3c's rows take traits off. It leaves the
arc (`WithMindControlArc`), which a controller draws its own arcs with; on a unit that
neither controls nor can be controlled, it draws nothing. With no `MindControllable` a unit
is no control weapon's target, and the dominator doesn't take it. Upstream's throw for a
target without the trait (in `MindController`'s `Attacking`) stays: only a rules mistake
can reach it, and a lint of ours, `CheckMindControl`, finds that mistake before a game
starts. Immunity to psychic damage (`ImmuneToPsionicWeapons`) belongs to the psychic wave,
not to control, and comes with the wave.

### A held unit is not taken again

Upstream makes a held unit no controller's target, so neither another enemy nor the player
who owned it can take it while it is held; it goes free only when its controller lets it
go. ModEnc doesn't say whether the original lets a second controller take it, and we keep
upstream's rule (open question 3).

### A controller that changes hands frees its units (D-058)

A controller that changes owner, as one riding in a transport that another side takes does,
frees every unit it holds, each back to its creator. Upstream's `MindController` has no
handler for its own change of owner, so a controller that changed hands would keep units
that belong to its old side while their master fights for the new one. The handler, a few
lines that free the units as the controller's death does, goes into upstream's
`MindController`, with a check that its freeing passes over a unit that left it earlier in
the tick: such a unit stays on its list until the frame's end, and freeing it again would
send it from whoever has it now back to its creator. Both are upstream candidates. It
matches M3c's rule that a unit that changes hands goes free of the beams that held it
(D-052).

### A unit's coming owner (D-063)

A controller's take of a unit, and its release of one, change the unit's master at once but
its owner only at the frame's end, as the engine queues every change of owner; until then
the unit has the owner it had. Judged by that owner, the dominator, which takes later in
the tick than any controller, took or spared the wrong units. A controller's check for
allies read it too, so on the tick a unit was freed, a controller allied with the side the
unit went back to could take it, and one allied with its last holder could not.
`LinkMaster`, which records the owner of a unit with no master as its creator, made a unit
that was freed and taken by another side's controller on one tick record the side that
freed it, and go back there when its new controller freed it. Upstream's `MindControllable`
gains `PendingOwner`, the owner that a change of control under way gives the unit at the
frame's end, which a take or a release sets and which clears when the last change under way
ends. `LinkMaster` records it as the creator of a unit freed earlier in the tick, and the
dominator and the check for allies judge a unit by it.

The case of a unit freed and taken on one tick, `freed-retaken`, also found a slip of
upstream's. `OnOwnerChanged` keeps the unit's link through a change of owner that control
makes and ends it otherwise, so that a held unit that changes hands by other means goes
free. Upstream told the two apart by a flag that each change of control set and a task at
the frame's end cleared, so of two changes of control in one tick, the first one's task
cleared the flag before the second change of owner, which then ended the link and left the
unit its new controller's side's for good, with no master. A count of the changes of
control under way, each ended by that task, replaces the flag. Both changes are upstream
candidates.

A mission's trigger or script that gives a held unit to somebody else leaves it held, by
`MindControllable.ChangeOwner`, a change of owner that counts among those under way: freed, the
unit goes back to its creator and not to whom it was given (D-215).

### The psychic dominator (D-059)

The power is aimed at a cell. There it plays its first effect, `DominatorFirstAnim`; once
the effect has played the share of its length that `DominatorFireAtPercentage` gives, it
detonates `DominatorWarhead` with `DominatorDamage` over the area the warhead reaches, and
then gives every unit left within `DominatorCaptureRange` cells to the power's owner for
good, and plays `DominatorSecondAnim`
([DominatorFireAtPercentage](https://modenc.renegadeprojects.com/DominatorFireAtPercentage),
[DominatorDamage](https://modenc.renegadeprojects.com/DominatorDamage),
[DominatorCaptureRange](https://modenc.renegadeprojects.com/DominatorCaptureRange)). It
takes no building, since the original never does; no unit in the air, which the original's
range doesn't reach; and no unit immune to control
([ImmuneToPsionics](https://modenc.renegadeprojects.com/ImmuneToPsionics)). ModEnc doesn't
give the order of the blast and the take; we blast first, so that a unit the blast kills
isn't taken. Nor does it say whether allies are taken; we take only units of players the
power's owner is not allied with. A unit that one of the owner's own controllers holds is
the owner's only until the controller lets it go, and we take it for good too, as a player
would expect of the power (open question 5). The effect takes an actor in range only if it
has an enabled `MindControllable`, is no building, stands on the ground, and is on the side
of a player the power's owner isn't allied with, or on the owner's while one of the owner's
controllers holds it; and it takes the units on the tick after the blast, when the units
the blast killed are gone. A unit is on the side that a change of control under way gives
it, if one is (D-063): a controller's take or release changes the unit's owner only at the
frame's end, so on the tick of the change its owner is still the old one. Judged by its
owner, a unit of the owner's that an enemy controller takes on the tick of the power's take
would be passed over as the owner's own, then become the enemy's for good at the frame's
end; an enemy's unit that one of the owner's controllers frees on that tick would be passed
over too, then go back to the enemy; and an ally's unit that an enemy controller frees on
that tick would be taken for good.

Taking a unit for good is a plain change of owner. A unit on the owner's side needs none,
and any other whose control changed on the same tick gets it after the change that queued,
at the frame's end. The effect unlinks a held unit from its master at once, as a change of
owner would only at the frame's end (`MindControllable`'s `OnOwnerChanged`). Its
controller's slot frees at the frame's end, as `UnlinkMaster` queues it, but a controller
that frees its units later in the tick already passes over the unit, whose master it no
longer is: a controller taken this way frees its own units (D-058), but not one taken with
it. Nothing can send the unit back: it has no master to free it, and a controller that
takes it later records, as its creator, the owner the unit has then, since `LinkMaster`
records the creator of a unit with no master, so freeing it then returns it to the power's
owner. The power grants each unit it takes a condition through the unit's
`ExternalCondition`, for the original's mark over a unit held for good
(`PermaControlledAnimationType`).

The power is ours, `PsychicDominatorPower`, a support power whose activation starts a world
effect that plays the two effects, detonates the blast at its fire tick and takes the
units. The engine's area power, `GrantExternalConditionPower`, can't serve: its area is a
rectangle of cells and it acts at once (task 0740).

### Transports, deploys, the drone and the hold

- **A taken transport** takes its passengers with it and gives them back with it, since the
  engine's `Cargo` changes every passenger's owner with its transport's (`Cargo.cs:473` to
  `:480`). Units that the controller's side loads into the transport meanwhile go with it
  too when it is freed (open question 6). The dominator takes the passengers with their
  transport for good, even those no controller could take, and marks none of them, since it
  marks only the units it finds in the field (open question 8).
- **A held unit inside a transport** of its controller's side stays held. If its controller
  dies meanwhile, the unit changes back to its creator inside the transport and comes out
  as its creator's when unloaded.
- **A held unit that deploys** into another actor, as an MCV deploys into a construction
  yard, becomes an actor of the controller's side with no master: the link lives on the old
  actor, whose disposal frees its controller's slot (its `Disposing`). The new actor stays
  with the controller's side for good, as the engine's transform makes it.
- **A vehicle that a terror drone rides** (M3c) is taken with the drone inside it. Taken
  for the drone's own side or an ally, the drone comes out, as it does from any vehicle no
  longer an enemy's (D-047); taken for a third side, the drone stays in and goes on
  hitting.
- **A unit under a chrono beam** (M3c) is no control weapon's target, since the frozen
  condition leaves it only the temporal weapons' target types (D-052), and the dominator
  doesn't take it: its `MindControllable` pauses with the hold, and the dominator passes
  over a paused one, as a controller does (in `MindController`'s `Attacking`). A controller
  under the beam keeps its units and takes none: its armaments pause, and so does its
  `MindController`, which `CheckFrozenActors` now checks. A unit a beam holds that its
  controller frees changes hands, so the beams let it go (D-052).

## Edge cases

| Case | What happens | Why | Test-map case |
|---|---|---|---|
| A controller of a capacity of one, holding a unit, is ordered to take another | The first goes back to its creator, and the second becomes the controller's side's | a capacity of one discards (D-056) | `one-switches` |
| A controller of a capacity above one, full, has an enemy in range | It doesn't fire, and takes nothing | its armament fires only while it holds fewer units than its capacity (D-056) | `full-holds-fire` |
| A unit of that full controller dies | Its slot frees at the end of the tick, and the controller fires again | `MindControllable`'s `Killed`, `MindController.UnlinkSlave` | `full-takes-again` |
| The Mastermind holds no unit, or its count is in a level whose damage is zero | It takes no damage | no `ChangesHealth` applies (D-057) | `overload-none` |
| Its count is in a level that does harm | It takes that level's damage once every interval of that level | one `ChangesHealth` per level (D-057) | `overload-damages` |
| Its units die until its count is in no level that does harm | The damage stops | no harmful level's condition holds | `overload-stops` |
| It dies of its overload | Every unit it holds goes back to its creator | `MindController`'s `Killed` | `overload-dies-frees` |
| A chrono beam holds the overloaded Mastermind | It takes no overload damage while held, and keeps its units | the hold's damage modifiers and pause (D-052) | `overload-held` |
| A chrono beam holds a controller that holds a unit | It keeps the unit, and takes no other until let go | its armaments and `MindController` pause with the hold (D-052) | `controller-frozen` |
| A controller is killed | Its units go back to their creators | `MindController`'s `Killed` | `controller-killed` |
| A tower is sold while it holds a unit | The unit goes back to its creator | the sale disposes of the tower (`MindController`'s `Disposing`) | `tower-sold` |
| A controller is erased by a chrono beam | Its units go back to their creators | an erase is a kill (D-049) | `controller-erased` |
| A tower loses its power while it holds a unit | It doesn't fire, and keeps it | its armament pauses (open question 7) | `tower-unpowered` |
| A controller boards a transport, which another side then takes | It keeps its units aboard, and frees them as the transport changes hands | D-058 | `controller-carried-off` |
| A beam erases a held unit | Its controller's slot frees | an erase is a kill (D-049), `MindControllable`'s `Killed` | `held-erased` |
| A beam holds a held unit whose controller then dies | It goes back to its creator, and the beams let it go | D-052 | `held-frozen-freed` |
| A held unit is targeted by another enemy controller | It can't be: no control weapon may aim at it | upstream's target type needs `!controlled` | `held-not-retaken` |
| A held unit changes hands by other means than control, such as an engineer's capture | It goes free, and stays with its new side when its controller dies | a change of owner once the take has ended ends the link (`MindControllable`'s `OnOwnerChanged`; D-063) | `held-given-away` |
| A mission's trigger or script gives a held unit away | It stays held, and goes back to its creator once it is freed | `MindControllable.ChangeOwner` (D-215) | the maps `mission-triggers` and `mission-second-house` |
| A controller frees a unit, and another side's controller takes it, on one tick | The second controller holds it, and its creator is still its own side, so it goes back there when the second controller frees it | `LinkMaster` records the side a freed unit goes back to, and the second change of owner keeps the link (D-063) | `freed-retaken` |
| A controller frees a unit on the tick that a controller allied with the unit's side fires at it | The ally takes nothing, and the unit goes back to its side | a controller's check for allies judges a unit by the side it goes back to (`MindController`; D-063) | `freed-spared-by-ally` |
| A held unit's creator has lost | Freed, it goes to the fallback player | `MindControllable`'s `RevokeMindControl` | `creator-lost` |
| An immune unit | No controller may aim at it, and the dominator doesn't take it | it has no `MindControllable` | `immune-untouched` |
| Yuri aims at an open building | He can't; Yuri Prime can, and takes it | `MindControlBuilding` is only Yuri Prime's | `prime-takes-building` |
| A taken building is freed | It goes back with its production and power | an owner change, as capture | `building-freed` |
| A taken MCV deploys | The yard stays with the controller's side, free | the link stays on the old actor | `mcv-deploys` |
| A taken transport is freed | Its passengers go back with it, including the ones its controller's side loaded | `Cargo.cs:473` | `transport-passengers` |
| A held transport unloads a passenger, then is freed | The passenger stays with the controller's side for good | it changed hands with the transport, by no link of its own (`Cargo.cs:473`) | `transport-unloaded` |
| A held unit rides a transport of its controller's side when its controller dies | It is its creator's again, and comes out so when unloaded | `MindControllable`'s `RevokeMindControl` | `freed-aboard` |
| A vehicle a terror drone rides is taken for the drone's side | The drone comes out | D-047 | `drone-host-taken` |
| A vehicle a terror drone rides is taken for a third side | The drone stays in and goes on hitting | the vehicle is still an enemy's (D-047) | `drone-host-third-side` |
| The dominator fires on mixed units | The blast first, then every enemy ground unit left in range is the owner's for good and bears its mark; buildings, immune units, aircraft, an ally's units and the owner's own free units are not taken | D-059 | `dominator-takes` |
| The dominator fires on a unit a beam holds | It isn't taken, and the hold goes on | its `MindControllable` pauses with the hold | `dominator-skips-frozen` |
| The dominator takes a unit that is doing something for its old owner, as a vehicle under repair at that owner's depot | It stops, as a unit that a controller takes does; the old owner pays for no more of it | a change of owner leaves what a unit does as it is, so the take stops it first | `dominator-ends-repair` |
| The dominator fires on a high bridge | It takes the units on the deck, as those on the ground | it takes whatever is at ground level, and for that the engine asks the layer a unit stands on (D-136) | `dominator-takes-on-bridge` |
| The dominator takes a held unit | Its controller's slot frees, and nothing frees it back | `MindControllable`'s `OnOwnerChanged` and `LinkMaster` | `dominator-takes-held` |
| A controller takes a unit the dominator took, then lets it go | It goes back to the dominator's owner | `MindControllable`'s `LinkMaster` | `dominator-then-freed` |
| The dominator takes a controller and the unit it holds | Both are the owner's for good, and the unit is free | D-058, D-059 | `dominator-takes-pair` |
| The dominator fires on a unit the owner's own controller holds | It is the owner's for good: its link goes, which frees the controller's slot, and it stays the owner's when the controller dies | D-059 | `dominator-takes-own-held` |
| A controller takes one of the owner's units on the tick the dominator takes | The unit is the owner's for good and bears the mark, since the take judges it by the side that the controller's take gives it | a take changes a unit's owner only at the frame's end (D-059, D-063) | `dominator-takes-newly-held` |
| The dominator takes a loaded transport | Its passengers are the owner's for good with it, even those no controller could take, and only the transport bears the mark | `Cargo.cs:473` to `:480`; the take marks the units it finds in the field | `dominator-takes-transport` |
| One of the owner's controllers frees an enemy's unit, and an enemy controller an ally's, on the tick the dominator takes | The enemy's unit is the owner's for good and bears the mark; the ally's goes back to the ally, unmarked | a release changes a unit's owner only at the frame's end, so the take judges each by the side it goes back to (D-063) | `dominator-takes-newly-freed` |
| The dominator fires on a submarine under water that can be controlled | It takes it, as it takes every unit in reach at the ground's or the water's level, seen or not | `IsAtGroundLevel` holds there; open question 8 | none yet: no map that carries the power has water |

## Alternatives

- **An overload trait of our own** that counts the units and hurts its actor. Rejected: the
  controlling condition already counts the units, kept in step by `MindController`, and the
  engine's `ChangesHealth` already hurts an actor on an interval under a condition; a trait
  would repeat both.
- **A master behind permanent control**, an actor of the power's that holds the units.
  Rejected: `MindController` frees its units when it dies or is disposed of (its `Killed`
  and `Disposing`), so that actor would have to be unkillable and never removed for the
  rest of the game.
- **A method of `MindControllable` for a link with no master.** Rejected as unneeded: a
  plain change of owner already frees the unit from its master and leaves the next
  controller to record its new creator.
- **Freeing a controller's units from a trait of ours** that walks its `Slaves` when its
  owner changes. Rejected: it would repeat `MindController`'s own freeing; the handler
  belongs beside it, and upstream can take it as it is.
- **Taking at the frame's end**, by a task the effect queues, so that the take sees every
  change of owner made earlier in the tick. Rejected: it would miss the changes queued
  after it, by effects that tick after the dominator's, such as a projectile that kills a
  controller, or by frame-end tasks, such as the disposal of a sold controller, so the same
  mistake would come back in another order (D-063).
- **Judging a held unit by its master's owner.** Rejected: a unit freed earlier in the tick
  has no master left, yet still the owner of the side that freed it (D-063).
- **Letting another controller take a held unit.** Not taken: upstream forbids it, and
  nothing we have read says the original allows it.

## Interfaces

- **`MindController`** (upstream's, changed): implements `INotifyOwnerChanged`, freeing
  every unit it holds when its own owner changes, and frees only units whose master it
  still is (D-058); its check for allies judges a unit by the owner that a change of
  control under way gives it (D-063); its `ControllingCondition` is optional, as its code
  already allows (D-060).
- **`MindControllable`** (upstream's, changed): `PendingOwner`, the owner that a change of
  control under way gives the unit at the frame's end, set by `LinkMaster` and
  `RevokeMindControl` and cleared when the last change under way ends; `LinkMaster` records
  it as the creator of a unit freed earlier in the tick. A count of the changes of control
  under way replaces upstream's flag (D-063).
- **`PsychicDominatorPowerInfo` / `PsychicDominatorPower`** (ours, a `SupportPower`):
  `Weapon`, the blast; `CaptureRange`, a `WDist`; `FirePercentage`, the share of the first
  effect's length after which it fires; `EffectImage`, `FirstEffectSequence`,
  `SecondEffectSequence` and `EffectPalette`; `TakenCondition`, the external condition each
  unit taken is granted. `Activate` starts a `PsychicDominatorEffect`, which ticks through
  the two effects, detonates the blast at its fire tick and takes the units on the next
  tick. `public static int FireTick(int effectLength, int firePercentage)` and the effect's
  `public static int PlayTicks(int sequenceLength, int sequenceTick)` are pure and
  unit-tested.
- **`CheckMindControl`** (ours, a lint): every actor that a control weapon could aim at, by
  any one of its `Targetable` traits whatever conditions that trait requires, has
  `MindControllable`; every `MindController` names armaments its actor has; a controller
  that refuses when full names a controlling condition and gates its armaments on it. Its
  checks take their inputs as arguments, as `CheckFrozenActors`'s do, so the tests run them
  without a ruleset.
- **`CheckFallbackOwners`** (ours, a map lint): every player that a `MindControllable`
  names as its `FallbackOwner` is one of the map's, since the game looks that player up as
  it frees a unit whose creator has lost, and throws where the map has none.
- **`WithMindControllerPipsDecoration`** (upstream's, changed): a controller without a
  limit, and with no `PipCount`, shows a full pip for each unit it holds (D-062).
- **`CheckFrozenActors`** (ours, M3c): `MindController` and `MindControllable` join the
  traits a held unit's rules must pause, so a held controller takes no unit and the
  dominator passes over a held unit.
- **Rules**: `^MindControllableBuilding`; the Mastermind, the tower, the dominator and its
  power; Yuri Prime's weapon's targets.
- **Importer rows**: each controller's capacity, discard and armament gate; the
  Mastermind's overload levels; the immunity removals; the open buildings; the dominator's
  blast weapon, range and percentage. What each takes from the rules is a pure function in
  `tools/import/mind_control.py`, tested with `pytest`.

## Test maps

Two maps play the cases of the table above one after another, each in a lane of its own, as
M3c's maps do: `mind-control` the controllers' cases, and `psychic-dominator` the
dominator's. The maps' rules fix every number a case checks: the controllers whose capacity
or overload a case checks are the maps' own, built on the Mastermind's template, to which
the import writes nothing, and every control weapon's reach and reload are the maps'. Every
unit holds its fire whoever owns it, since a change of owner resets a unit's stance to its
new owner's and would set a lane's units on each other. The Mastermind's and the tower's
control weapons also nick what they hit by a point, so that a case can see that a full
controller, or a tower without power, didn't fire. The dominator's mark over a unit it took
is checked by screenshot.

Each case was shown to fail when what it checks is broken, by a break of the rules, of our
C# or upstream's, or of the engine, made for one run and undone after it; M4a's report
lists them. The cases that need a controller to fire on the tick a unit is freed check that
it did, and fail when a break of their own script makes it fire later. Two checks have no
break: that a yard deployed from a taken MCV, and a GI that a held transport unloaded, stay
with the controller's side. Nothing links either to the controller for a break to undo.

M4c's Yuri side makes the Mastermind, the tower and the dominator buildable and names them
in the AI's lists.

## Left for later

- The overload's death sound (`MasterMindOverloadDeathSound`), the controllers' voices and
  the sounds of a take and a release: M5, with the faithfulness pass.
- The dominator's warnings, EVA notifications and sounds: M5, with the other
  superweapons'.
- Units that upstream leaves without `MindControllable`: the importer takes the trait off a
  unit its rules make immune, but never adds it to one upstream's rules leave without it.
  M5's faithfulness pass compares every unit's immunity with its rules.

## Open questions

What ModEnc doesn't settle, we decided as above; M5's faithfulness pass compares each with
the original:

1. Whether a full controller of more than one unit refuses a new one, or lets its oldest
   go.
2. The overload's level at a count equal to a level's: this note puts it in that level.
3. Whether another controller can take a held unit.
4. Whether a controller that changes hands frees its units.
5. Whether the dominator blasts before it takes, whether it takes allies' units, and
   whether it keeps for good a unit that its owner's own controller holds.
6. Whether a freed transport takes back the units its controller's side loaded into it.
7. Whether a psychic tower without power keeps what it holds.
8. Whether the dominator takes a transport's passengers with it, those immune to control
   too, and whether it takes a submarine under water.
