# M4b — the slave miner

M4b gives the Yuri side its ore gathering. The slave miner (`SMIN`) is a vehicle that
gathers nothing itself; its slaves (`SLAV`) are infantry that go out to the ore and carry
it back; `YAREFN` is the form the miner takes when it deploys. The miner makes the slaves,
tracks them, replaces them when they die and frees them when it goes, and it seeks ore on
their behalf: it carries them while it moves, drives to a better patch of ore, and hands
them over across its transform. This note fixes the approach, the interfaces and the tests
before any code is written.

Sources: upstream's `BaseSpawnerParent` and `BaseSpawnerChild` (`OpenRA.Mods.RA2`,
GPL-3.0), which `OpenRA.Mods.YR` already references, read line by line; ModEnc's pages on
the original engine's keys, each fact taken from them marked as ModEnc's; Wenbo's rules,
read locally for which keys his units use; and the engine's source. No numbers from Wenbo's
files reach this note: where a value matters it names the key the importer reads instead.

## What upstream does

`BaseSpawnerParent` makes children, tracks them and respawns them when one dies. It picks
which child to make with the world's shared random, so the choice is reproducible. It tells
its children when the parent dies or changes owner, and `GiveChildrenToAttacker` exists for
that. The base class has no tick of its own: a subclass runs any regeneration countdown, as
upstream's carrier does.

Upstream's carrier is the model for what we need here. It keeps a state per child —
launched or contained — lets children out and takes them in again, and holds them out of
the world while they are inside. Its children come back with `EnterCarrierParent`, an
`Enter`, which suits a carrier that waits for them but not a miner on the move (below).

The engine gives the rest, with traps. `Enter` completes only when the unit stands on the
target's position after its last step, so a moving target makes the entry fail and end. The
stock `Refinery` needs a sprite body and a dock host on the same actor, which a voxel
vehicle cannot have. A dock client manager takes a host as soon as any client accepts it,
and `IsDockingPossible` is virtual. `Transforms` queues the old actor's disposal, then
builds the new one, and the old actor's `Disposing` runs after that: a parent's `Disposing`
disposes every child it still tracks, even one handed to the new actor. `Cargo` hands its
passengers to the new actor in an init of their own, through `ITransformActorInitModifier`,
but nothing in it then stops its old `Disposing` from disposing them as well.

Upstream's spawner says nothing of ore or of selling, and ModEnc adds that the
[AudioVisual] slave-miner deploy keys have no effect. Both are picked up where they bite
below.

## Behaviour

### Slaves

The miner gathers nothing itself. Its slaves go out to ore near it, gather there and bring
each load back to it. A slave that has unloaded goes out again after a delay
(`SlaveReloadRate`). A slave that dies is replaced after a delay (`SlaveRegenRate`), and
the miner holds `SlavesNumber` slaves at a time. The importer reads all three keys, plus
`Enslaves` / `Slaved`, which say which unit is whose slave, and `SlavesFreeSound`, the
sound that plays when they are freed.

### Seeking ore

The miner seeks ore by itself, with ranges and a delay read from [General]:
`SlaveMinerLongScan`, `SlaveMinerShortScan`, `SlaveMinerSlaveScan`,
`SlaveMinerScanCorrection` and `SlaveMinerKickFrameDelay`. An undeployed miner with no
orders looks for ore within the long scan, drives to it and deploys. Its slaves look for
ore within the slave scan around it. A deployed miner whose slaves have found none for the
kick delay calls them in, undeploys and looks again. One that finds a spot within the short
scan better by more than the correction moves up to it. ModEnc names these keys and the
move toward better ore, but not the rest of the loop: the drive-and-deploy and the call-in
at the kick delay are our reading. A player's order stops the seeking until the miner is
idle again.

### The AI

The AI keeps as many miners as [General] `AISlaveMinerNumber` gives for its difficulty. It
counts deployed ones too: ModEnc says the original doesn't count a deployed miner, so its
AI keeps adding miners, a quirk we don't copy (a DECISIONS entry). The engine's harvester
bot module orders every idle unit that has a `Harvester` to the ore, slaves included, so it
must leave slaves alone (Open questions), and a bot module of ours, `SlaveMinerBotModule`,
keeps the miners and deploys them by ore, which the engine's MCV module, built to deploy by
the base, can't.

### Sounds

The freeing sound is `SlavesFreeSound`. The deploy and undeploy sounds are the actors' own
deploy sounds: ModEnc says the [AudioVisual] slave-miner deploy keys have no effect. A
slave's selection voice while it is enslaved is `VoiceSelectEnslaved`.

### Riding in and out

A slave rides inside the miner while it moves, or while it has no ore within reach, and
comes out when it stands with ore in reach. The deployed form always lets them out. A slave
that has unloaded goes back in when the miner is on the move. This is the carrier's
launch-and-recall applied to ore instead of targets.

### Following a moving miner

A slave on its way back to a miner that moves follows it: the dock position is live, and
`MoveOnto` re-paths whenever the target's cell changes. A slave recalled to a moving miner
instead runs an activity of ours that follows the miner, as `MoveOnto` does, and is taken
in once it is within a short range of it — a field of the parent — out of the world as
upstream's carrier children are.

### Delivering ore

Each slave has the engine's `Harvester` with a dock type of its own that no refinery has,
so a slave never delivers to a refinery. The miner's dock is `SlaveDock`, a `DockHost`
subclass whose `IsDockingPossible` accepts only the slaves of that miner, so miners side by
side never share them. A second dock client on the slave would add nothing: the manager
takes a host when any client accepts it, so it could only widen the choice.

### Taking the ore

The engine's `Refinery` needs a sprite body and a dock host on the same actor, which a
voxel vehicle cannot have. So `SlaveMinerRefinery` implements `IAcceptResources` with the
refinery's arithmetic — the player's resource values, the actor's
`IResourceValueModifier`s, storage or discard — on both forms, so there is one code path
for either form to take deliveries.

### Deploying

The miner deploys into `YAREFN` and undeploys back with the engine's `Transforms`, as the
MCV does. It keeps every slave across the transform, out or in. The trap is disposal: the
engine disposes the old actor after it creates the new one, and the parent's `Disposing`
disposes every child it still tracks. So `SlaveMinerParent` implements
`ITransformActorInitModifier` and hands its slaves to the new actor in an init of their
own, as `Cargo` does with its passengers; each is marked handed over and skipped when
disposed, and the new parent links them in `Created`.

### Freed when the miner dies

When the miner is destroyed its slaves are freed (ModEnc). They join the player whose unit
killed it and become ordinary infantry that may fight, and the freeing sound plays. With no
player to blame — a death no unit caused — they go to the neutral player. Slaves inside are
put out at the wreck first. A slave carrying ore when it is freed keeps nothing: it no
longer harvests.

### Freed when the miner is sold

The miner, or its deployed form, sold frees its slaves to its owner as ordinary infantry.
ModEnc says nothing of selling; this is our call, made so that selling never loses units. A
DECISIONS entry records it.

### Change of hands

The miner, or its deployed form, changes hands by whatever means the rules allow — control,
capture — and its slaves change hands with it, and back again when a control ends. A slave
alone changes hands where the rules allow it: it leaves its miner for good as an ordinary
infantry of its new owner, the miner counts it lost and makes a new one after the
regeneration delay. A slave whose control ends goes back to its owner as ordinary infantry
and doesn't rejoin a miner, which by then may have replaced it: our call.

### The chrono hold

M3's erase (D-052) grants the miner the frozen condition, `chronodisable`. Its dock, its
refinery and its spawner name that condition, so no slave unloads, goes out or is made
while it is held. Slaves on their way wait at the dock. The lint that finds a trait not
naming the frozen condition (`CheckFrozenActors`) must know the new traits.

### Determinism and cost

No floats and no `System.Random`: the spawner picks with the world's shared random, and
nothing iterates in hash order. Countdowns run in ticks. Trait lookups are cached in
`Created`, and nothing allocates per tick.

## Edge cases

Each of these is a test-map case below, checked against a break of what it tests.

- A master dies while a slave carries ore: the freed slave keeps nothing and stops
  harvesting.
- The miner killed with slaves inside: they are put out at the wreck before disposal.
- The miner killed by nothing a player owns: its slaves go to the neutral player.
- A transform with slaves out, in, or on their way back: each state must survive it.
- Miners side by side: each slave delivers only to its own, never to the other's dock.
- The miner moving away while a slave walks back: the entry must not fail and strand it.
- The miner taken over and released: its slaves follow it and return with it.
- The deployed form taken over: its slaves change hands with it.
- A slave taken over alone: it leaves for good; the miner replaces it after the delay.
- A chrono beam's hold on the miner: no unload, no sortie and no new slave while held.
- The miner or `YAREFN` sold: its slaves are freed to its owner instead of lost with it.

## Alternatives

- `Enter` for the way back in: rejected, since it fails when the miner moves on.
- The stock `Refinery` on the miner: rejected, since it needs a sprite body and dock host.
- The stock dock type for the slaves: rejected, since they would deliver to any refinery.
- A second dock client on the slave: rejected, since it can only widen the choice.
- `Cargo` to carry the slaves: rejected — unload orders and the disposal trap it shares.
- A spawner of our own: rejected — upstream's already makes, tracks, respawns and frees.

## Interfaces

New classes, each with what it extends and the interfaces it implements:

- `SlaveMinerParent`: extends `BaseSpawnerParent`; implements
  `ITransformActorInitModifier`.
- `SlaveChild`: extends `BaseSpawnerChild`; the condition it holds enables its harvesting.
- `SlaveDock`: a `DockHost` subclass; `IsDockingPossible` takes only the miner's own
  slaves.
- `SlaveMinerRefinery`: implements `IAcceptResources`; the stock refinery's arithmetic.
- `SlaveMinerBotModule`: a bot module; keeps `AISlaveMinerNumber` miners and deploys them
  by ore.

Set in our YAML: each new trait on both forms names the frozen condition, `chronodisable`,
and `SLAV` has the engine's `Harvester` with a dock type of its own that no refinery has.

Filled in by the importer from Wenbo's rules, on the actors whose rules set the key named:

- `SlavesNumber`: how many slaves a miner holds at a time.
- `SlaveReloadRate`: the delay before a slave goes out again.
- `SlaveRegenRate`: the delay before a dead slave is replaced.
- `Enslaves` / `Slaved`: which unit is whose slave.
- `SlavesFreeSound`: the sound that plays when a miner's slaves are freed.
- `VoiceSelectEnslaved`: a slave's selection voice while it is enslaved.

Read by the importer from [General], not set on an actor:

- `[General]` `SlaveMinerLongScan`: the range an idle, undeployed miner scans for ore.
- `[General]` `SlaveMinerShortScan`: the range within which a better spot makes it move up.
- `[General]` `SlaveMinerSlaveScan`: the range its slaves scan around it for ore.
- `[General]` `SlaveMinerScanCorrection`: how much better a spot must be before the move.
- `[General]` `SlaveMinerKickFrameDelay`: how long it waits before calling its slaves in.
- `[General]` `AISlaveMinerNumber`: the miners the AI keeps, a value per difficulty.

## Test maps

One case per line; each names what it checks.

- Freed with ore — a slave carrying ore when its miner dies no longer harvests.
- Killed inside — the slaves are put out at the wreck before the parent disposes them.
- Killed by no player's unit — its slaves go to the neutral player.
- Transform with slaves out — every slave is handed over and still works after it.
- Transform with slaves in — the contained ones are handed over, not disposed.
- Transform with a slave on its way back — it is taken in when it reaches the miner.
- Miners side by side — each slave delivers only to its own miner's dock.
- Miner moving away — a slave walking back follows it and is taken in.
- Miner taken over — its slaves change hands with it.
- Miner released — its slaves change hands back with it.
- Deployed form taken over — its slaves change hands with it.
- Slave taken over alone — it leaves for good; the miner replaces it after the delay.
- Chrono hold — no slave unloads, goes out or is made while the miner is held.
- Miner sold — its slaves are freed to its owner as ordinary infantry.
- `YAREFN` sold — its slaves are freed to its owner as ordinary infantry.

## Open questions

- The condition a slave holds while enslaved is unnamed, as is the key that sets it.
- The parent's short recall range has no key named; what to call it is open.
- How the engine's harvester bot module is kept off the slaves: a slave harvester it
  doesn't index, or a small upstream-able check that lets an actor opt out of it.
