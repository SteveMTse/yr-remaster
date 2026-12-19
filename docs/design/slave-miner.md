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
stock `Refinery` asks for a sprite body it never uses, which a voxel vehicle cannot have. A
dock client manager takes a host as soon as any client accepts it, and `IsDockingPossible`
is virtual. The stock dock moves a client onto its exact cell and facing before the dock
begins, which a host on the move never holds still for. `Transforms` queues the old actor's
disposal, then builds the new one, and the old actor's `Disposing` runs after that: a
parent's `Disposing` disposes every child it still tracks, even one handed to the new
actor. `Cargo` hands its passengers to the new actor in an init of their own, through
`ITransformActorInitModifier`, but nothing in it then stops its old `Disposing` from
disposing them as well.

Upstream's spawner says nothing of ore or of selling, and ModEnc adds that the
[AudioVisual] slave-miner deploy keys have no effect. Both are picked up where they bite
below.

## Behaviour

### Slaves

The miner gathers nothing itself. Its slaves go out to ore near it, gather there and bring
each load back to it. A slave that has unloaded goes out again after a delay
(`SlaveReloadRate`). A slave that dies is replaced after a delay (`SlaveRegenRate`), and
the miner holds `SlavesNumber` slaves at a time. The importer reads all three keys, plus
`Enslaves`, which names the slave.

### Seeking ore

The miner seeks ore by itself, with ranges and a delay read from [General]:
`SlaveMinerLongScan`, `SlaveMinerShortScan`, `SlaveMinerSlaveScan`,
`SlaveMinerScanCorrection` and `SlaveMinerKickFrameDelay`. An undeployed miner that has
stood idle for the kick delay looks for the nearest ore it can drive to within the long
scan where its deployed form can stand and would stay, or, where no such site lies within
that scan, where its slaves would still find ore, and deploys over it once it stands on
that cell. The deployed form would stay where its slaves would find ore outside its
footprint within their scan, and where that ore lies no farther than the correction or
beyond the short scan, so that its own stock-take, below, wouldn't move it up at once:
`SlaveMinerStockTaking` holds the rule, and `SlaveMinerDeploySite` measures the ore from
the centre the deployed form would have, as it measures its own. A site where it wouldn't
stay serves only where none would let it stay, as among sparse ore; the one search finds
both, since it passes the nearest site of the second kind on its way. The miner never
deploys where its slaves would find no ore, since two small patches, each no bigger than
its footprint, could then hold it going back and forth between them for good. The search is
the engine's path search, as a harvester's for its ore, so ore the miner can't reach never
draws it; a move that something stops short leaves it undeployed, to seek again after the
kick delay. The deployed form's `Building` allows resources under it and lists the ore's
terrain types among those it stands on: a cell with ore takes the ore's terrain type, and
the engine checks both. Its slaves look for ore within the slave scan around it. Once every
kick delay a deployed miner that stands idle takes stock: if its slaves have found no ore
over the whole delay, it calls them in and undeploys to look further off; if not, and its
nearest ore outside its own footprint lies within the short scan but farther than the
correction, it calls them in and undeploys to move up to that ore. A deployed form that its
seek brought down where its stock-take would move it up at once never moves up; the seek
brings it down there only where no site would let it stay. It stays while its slaves find
ore, since moving up would only bring it down where it would only gather again, or where it
stood when nowhere ahead lets it stand, and so back and forth while the ore lasts. One that
a player, a script or a map brought down moves up. A miner that undeploys to seek seeks
again at once, without the idle wait, and its seeking never deploys on a cell of a deployed
form it has left since its slaves last found ore: the deployed form hands those cells to
the form it undeploys into, with its own, and every other transform, whoever ordered it,
hands them on as they are. Its rule judges a cell by the ore around it, as the terrain
alone allows, while its slaves may still fail to reach that ore, as when walls shut it off
or others' slaves have claimed it: a miner that left for want of ore would otherwise deploy
where it stood again, or go back and forth between two such sites. Once a slave finds ore,
the sites left may draw the miner again. A riding miner whose seek finds no site stands
where it is: its slaves go out once if ore lies within their scan there, and stay in once
they find none, so a site left whose ore comes free later, as when its walls go, draws the
miner again only once a slave finds ore or a player's order sets it going. The bar is on
deploying alone: the riding form's slaves may still gather the ore by a site left. ModEnc
names these keys and the move toward better ore, but not the rest of the loop: the idle
wait, the drive-and-deploy, the stock-taking and reading the correction as a distance are
our reading, a DECISIONS entry. A player's order stops the seeking until the miner is idle
again, and an order queued behind a seek takes over from it, even as the miner turns to
deploy: the miner carries the order out and doesn't deploy where it ends.
`SlaveMinerSeeking` holds these rules in whole ticks and cells, apart from the world, so
that tests can pin them down.

`SlaveMinerOre` searches for the slaves' ore: whether they have any where the undeployed
miner comes to rest, and the deployed miner's stock-take. It walks the cells nearest first,
in the order in which the map lists them by distance, so that every game finds the same
cell, and it gives a cell's distance in whole cells rounded up, so that "within N cells" is
an integer comparison that agrees with the circle it walks. It counts only ore a slave
could walk to from the miner, the terrain alone considered, as the engine's
`PathExistsForLocomotor` answers, so that ore across water or a cliff neither draws the
slaves out nor holds the miner in place.

### The AI

The AI's miner count, [General] `AISlaveMinerNumber`, has a value per difficulty, and our
bots get their difficulties in M5, so the count waits for M5, with a bot module of ours
that keeps it (a DECISIONS entry). ModEnc says the original doesn't count a deployed miner,
so its AI keeps adding miners, a quirk that module won't copy. Until then the test bot
builds `YAREFN` as its refinery, and the miner seeks ore by itself. The engine's harvester
module orders idle harvesters, slaves among them, since they have a `Harvester`, and a
player may select a slave and order it; an order that never ends, such as a guard, would
take a slave out of `SlaveHarvest` for good. So an enslaved slave takes no order from a
player or a bot: its `enslaved` condition enables the engine's `RejectsOrders`, which the
world's check of every order asks (D-076). It stays selectable, and takes orders again once
it is freed.

### Sounds

The freeing sound, `SlavesFreeSound`, and a slave's selection voice while it is enslaved,
`VoiceSelectEnslaved`, name entries of the original's sound list, which no importer reads
yet, so they wait for M5's sound import, as the other sounds of the original's own do. The
deploy and undeploy sounds are the actors' own deploy sounds: ModEnc says the [AudioVisual]
slave-miner deploy keys have no effect.

### Riding in and out

A slave rides inside the undeployed miner while it moves, and comes out when the miner
stands idle with ore within the slave scan of it, the ore under the miner aside, which no
slave can gather (D-079); the miner checks this when it becomes idle, stops moving or makes
a slave rather than on every tick. The deployed form lets them out whenever it stands idle.
A slave comes out on the free cell nearest the miner that it could walk back from, the
terrain alone considered, and walks there from its centre, as a passenger leaves a
transport: the spawner's own let-out, made for aircraft, moves a child only to where it is
drawn, which would leave a soldier on the cell it last stood on. With no such cell, the
slave stays inside and counts as having found no ore, so that a deployed miner hemmed in
leaves to seek ore after its kick delay; the miner tries again a second later rather than
on the next tick, since each try checks a path to every cell near it; the undeployed miner
tries again when it next becomes idle, stops moving or makes a slave. The undeployed miner
puts none out on the cells its deployed form would stand on: the engine moves only idle
units out of a deploying actor's way, and a slave is never idle, so slaves standing there
would stop it deploying (D-074). Slaves let out together go for different cells, since each
claims the cell it goes to harvest, as the engine's harvesters do (D-075), and a slave that
finds no cell left stands where it came out. A slave that is out goes back in when the
undeployed miner moves off, or stands where every slave it has out found no ore: where it
stopped away from ore, or once its ore has run out. The slaves of the deployed form go back
in before it undeploys to seek ore. Each slave tells its miner whether it found ore
whenever that changes, and after its first search for ore under a miner it hasn't told yet:
when its work begins, or once a transform has handed it to the other form, so that what a
miner holds is never left over from before. This is the carrier's launch-and-recall applied
to ore instead of targets.

### Following a moving miner

A slave on its way back to a miner that moves follows it. `SlaveDock` moves it with the
engine's `MoveWithinRange`, which re-paths whenever the miner's cell changes, and lets it
unload once it is within `DockRange` of the miner, a field of the parent with a default of
ours, as no key names it. A slave recalled to a moving miner runs `ReturnToSlaveMiner`,
which follows the miner the same way and is taken in within `DockRange`, out of the world
as upstream's carrier children are.

Both measure range as the engine's move within range does, against the miner's targetable
positions, so that a slave that such a move has brought in range is in range. Measured from
the centre, a slave that the move had left at a building's edge would be sent off on moves
that end at once, for good.

### Delivering ore

Each slave has the engine's `Harvester` with a dock type of its own that no refinery has,
so a slave never delivers to a refinery. The miner's dock is `SlaveDock`, a `DockHost`
subclass whose `IsDockingPossible` accepts only the slaves of that miner, so miners side by
side never share them, and as many at once as it has. A second dock client on the slave
would add nothing: the manager takes a host when any client accepts it, so it could only
widen the choice. The slave's `Harvester` searches for ore out to `SearchFromProcRadius`,
which the importer sets from the slave scan: from its miner once it has unloaded there, and
from where it stands before that. While it gathers, it searches from the cell it last
harvested, out to `SearchFromHarvesterRadius`, as the engine's harvesters do. The dock
itself is the engine's dock sequence, followed by a wait of `ReloadDelay` before the slave
goes out again. A slave holds `EnslavedCondition` while it has a miner, which enables its
`Harvester` and its dock client.

The engine's harvest search takes a start cell as its target without entering it: the cell
a slave last harvested or, once no ore is left near that cell, the cell of its dock, which
lies under its miner. Engine patch 0016 (D-078) has the search skip a cell the harvester
can't enter even by nudging allies aside, so the search never takes a cell under the
deployed miner as a slave's target, nor as any other harvester's, and its slaves report
finding no ore once the ore they can reach is gone.

An allied unit that can be nudged aside doesn't block a cell, so the undeployed miner's
cell would still be a target: a slave that went for the ore there would nudge the miner
aside, which sets it moving, and a moving miner calls every slave in. The undeployed miner
has `ClaimsResourcesUnder`, which claims the cell it stands on in the engine's
`ResourceClaimLayer` when the cell holds resources, and keeps the claim until it leaves the
cell; a claim keeps the harvesters of its owner and of their allies off the cell (D-079).
An enemy harvester can't nudge the miner, so the patch keeps that one's search off the
cell.

### Taking the ore

Both forms take the ore with the engine's `Refinery`: the player's resource values, the
actor's `IResourceValueModifier`s, storage or discard, as at any refinery. `RefineryInfo`
asked for a sprite body it never used, which kept it off the vehicle; engine patch 0014
drops that requirement (D-070).

### Deploying

The miner deploys into `YAREFN` and undeploys back with the engine's `Transforms`, as the
MCV does. It keeps every slave across the transform, out or in. The trap is disposal: the
engine disposes the old actor after it creates the new one, and the parent's `Disposing`
disposes every child it still tracks. So `SlaveMinerParent` implements
`ITransformActorInitModifier` and hands its slaves to the new actor in an init of their
own, `SlavesInit`, as `Cargo` does with its passengers; it empties their places, so that
its `Disposing` leaves them be, and the new parent links them in `Created`. A slave that is
out of the world then rides inside the new form. A slave taken in on the tick of the
transform is still in the world when the new form links it, which counts it out, so the
take-in, which removes it at the end of the tick, leaves alone a slave that has gone over
to another miner: it stays out and goes back to work for that form.

### Freed when the miner dies

When the miner is destroyed its slaves are freed (ModEnc). They join the player whose unit
killed it and become ordinary infantry that may fight. With no player to blame, a death
that no unit or only a non-combatant caused, they go to the neutral player. Slaves inside
are put out at the wreck first. A slave carrying ore when it is freed keeps nothing: it no
longer harvests. The freeing sound waits for M5 (Sounds).

### Freed when the miner is sold

A miner sold, in either form, frees its slaves to its owner as ordinary infantry. ModEnc
says nothing of selling; this is our call, made so that selling never loses units. A
DECISIONS entry records it. A miner put into a grinder frees them the same way: the grinder
pays for it through the engine's cash-transfer notice and then disposes of it, which would
otherwise dispose of its slaves with it.

### Change of hands

The miner, or its deployed form, changes hands by whatever means the rules allow — control,
capture — and its slaves change hands with it, and back again when a control ends. A slave
alone changes hands where the rules allow it: it leaves its miner for good as an ordinary
infantry of its new owner, dropping any load it carries, and the miner counts it lost and
makes a new one after the regeneration delay. A slave whose control ends goes back to its
owner as ordinary infantry and doesn't rejoin a miner, which by then may have replaced it:
our call.

### The chrono hold

M3's erase (D-052) grants the miner the frozen condition, `chronodisable`, which disables
its spawner and its dock and pauses its transform: while it is held it makes, lets out and
takes in no slaves, seeks no ore, takes no loads and neither deploys nor undeploys. Its
slaves ask it whether it calls them in, and it answers no while it is held, so slaves that
come to find no ore meanwhile stay out until it is let go. The engine's dock sequence goes
on unloading into a host that has been disabled, so when the hold begins the dock stops the
slaves bound for it, a slave halfway through its unload too. Like every slave that fills up
meanwhile, they wait where they stand and dock once the miner is let go. The lint that
finds a trait not naming the frozen condition (`CheckFrozenActors`) knows the new traits.

### Transports

No transport takes the miner for now: its `Passenger` has a cargo type of its own, which no
transport takes. Which transports take it in the original, and what then becomes of its
slaves out at work, wait for M5's checks against the game (D-077).

### Determinism and cost

No floats and no `System.Random`: the spawner picks with the world's shared random, and
nothing iterates in hash order. Countdowns run in ticks. Trait lookups are cached in
`Created`, and nothing allocates per tick, save the engine's claim layer, a little, each
time the undeployed miner claims a cell, and on each tick that an ally's earlier claim
keeps it off the cell under it. It claims only cells that hold resources, as a harvester
does, since the layer keeps an entry for every cell ever claimed. A riding miner seeks at
most once per kick delay, in at most two searches, the second, for a site where its slaves
would only gather, only when the first finds none where its deployed form would stay; each
judges a deploy site only at ore cells where the deployed form can stand, nearest first,
until one passes; the site's own search stops at the nearest ore that settles the site's
use, and its path checks are the engine's terrain-only lookups in its hierarchical path
finder, not searches.

## Edge cases

Each of these is a test-map case below, checked against a break of what it tests.

- A master dies while a slave carries ore: the freed slave keeps nothing and stops
  harvesting.
- The miner killed with slaves inside: they are put out at the wreck before disposal.
- The miner killed by nothing a player owns: its slaves go to the neutral player.
- The miner dropped out at sea by a tractor beam, with no shore beside it: its slaves are lost
  with it (`tractor-beam.md`).
- A transform with slaves out, in, or on their way back: each state must survive it.
- Miners side by side: each slave delivers only to its own, never to the other's dock.
- The miner moving away while a slave walks back: the entry must not fail and strand it.
- The undeployed miner standing where its slaves find no ore: they come back in.
- The undeployed miner standing on ore when the ore its slaves gather runs out: they come
  back in, and none nudges it aside to reach the ore under it.
- The undeployed miner alone on a cell of ore, with no other ore within its slaves' reach:
  no slave comes out.
- The undeployed miner driven off a cell of ore onto one that holds none: its claim on the
  cell goes, and its slaves gather that ore.
- Ore turning up under the undeployed miner while its slaves gather ore beside it: the
  miner claims it, and none nudges the miner aside to reach it once the other ore runs out.
- A transform handing over slaves that found no ore: the other form learns it at once.
- Slaves that found no ore standing by the undeployed miner when it is ordered to deploy:
  they don't stop it.
- The miner taken over and released: its slaves follow it and return with it.
- The deployed form taken over: its slaves change hands with it.
- A slave taken over alone: it leaves for good; the miner replaces it after the delay.
- A chrono beam's hold on the miner: no unload, no sortie and no new slave while held, and
  a slave unloading when the hold begins stops.
- The miner or `YAREFN` sold: its slaves are freed to its owner instead of lost with it.
- The undeployed miner held while its slaves come to find no ore: it takes none in.
- Ore left only under the deployed miner, or shut off by walls: it moves on rather than
  deploying where it stood again, since no slave goes for ore it can't reach.
- Lone cells of ore too far apart for the slaves of a miner deployed over one to reach the
  other: it deploys by neither.
- Only sparse ore, by none of which the deployed miner would stay: it deploys where its
  slaves would still gather, and stays there while they find ore.
- A site where the deployed miner would stay, and a nearer one where its slaves would only
  gather: it goes to the first.
- Ore the deployed miner would move up to, by which no deployed miner can stand: it comes
  down where it stood and stays.
- A player's deploy short of the ore: the deployed miner moves up to it; only one that its
  own seek brought down there stays.
- Two sites left in turn for want of ore: the miner deploys at neither again until its
  slaves find ore, whoever deploys or undeploys it meanwhile.
- A deployed miner hemmed in, with nowhere for a slave to come out: it leaves to seek ore.
- The miner put into a grinder: its slaves are freed to its owner, as a sold one's are.
- The deployed miner stopped as it begins to undeploy to seek ore: a later undeploy of a
  player's doesn't seek at once.
- An order queued behind the seek: the miner carries it out, and doesn't deploy where it
  ends.
- The same order with the miner coming to the site already facing the way it deploys: the
  deploy, which has no turn to make, doesn't begin.
- An order queued behind the seek as the miner turns to deploy: the deploy is called off,
  and the miner carries the order out.
- A deploy at the end of the seek called off as the miner turns to deploy, and the miner
  deployed later by a player or a script: the later deploy isn't the seek's, so the
  deployed form moves up.
- The nearest ore across water: no slave goes out for it, and the miner drives to ore it
  can reach.
- A miner hemmed in by water: no slave comes out across it.
- A slave with a miner: neither a player nor a bot may order it; freed, it takes orders.
- A slave with a miner, and its owner's grinder under the cursor: the click gives no order
  to go in.
- A transport that takes vehicles: it doesn't take the miner.

Three more have no case of their own. A slave taken in on the tick its miner deploys would
need a script to time a slave's walk back to the very tick. A seek's move stopped short
would need the way to the ore cut off for good, which a unit standing in it doesn't do: the
engine's own move goes round it. A harvester whose last harvested cell a deployed miner
comes to stand over would need a script to time a deploy to that harvester's walk; the
patch keeps it off by the check that keeps a slave off the cell of its dock, which Ore
underneath tests. The code handles all three as above.

## Alternatives

- `Enter` for the way back in: rejected, since it fails when the miner moves on.
- A refinery of our own on the miner: rejected, since engine patch 0014 lets the stock one
  stand on a voxel vehicle (D-070), and a copy would drift from it.
- The stock dock move: rejected, since it waits for an exact cell and facing that a moving
  host never holds still for.
- The stock dock type for the slaves: rejected, since they would deliver to any refinery.
- A second dock client on the slave: rejected, since it can only widen the choice.
- The dock claiming the cell under the deployed miner: rejected, since an actor holds one
  claim, which covers the dock's cell but no other cell under the miner, and claims don't
  hold enemy harvesters back (D-078).
- `Cargo` to carry the slaves: rejected — unload orders and the disposal trap it shares.
- A spawner of our own: rejected — upstream's already makes, tracks, respawns and frees.

## Interfaces

New classes, each with what it extends and the interfaces it implements:

- `SlaveMinerParent`: extends `BaseSpawnerParent`; implements `ITick`, `INotifyMoving`,
  `INotifySold`, `INotifyCashTransfer` and `ITransformActorInitModifier`. It lets slaves
  out, takes them in, frees them when it is sold or ground, seeks ore and hands its slaves
  over in `SlavesInit`, with `LeftSitesInit`, which holds the cells of the deployed forms
  it left since its slaves last found ore, and, when it undeploys to seek, `SeekOreInit`,
  or, when it deploys at the site its seek chose, `SeekSiteInit`. `IsWithinDockRange` is
  the one range rule of the dock and the way back.
- `SlaveChild`: extends `BaseSpawnerChild`; implements `INotifyIdle` and
  `INotifyOwnerChanged`. It holds `EnslavedCondition` while it has a miner, keeps
  `SlaveHarvest` running and leaves its miner when it changes hands alone.
- `SlaveDock`: a `DockHost` subclass; `IsDockingPossible` takes only the miner's own
  slaves; `QueueMoveActivity` follows the miner to `DockRange`; `QueueDockActivity` adds
  the `ReloadDelay` wait.
- `ClaimsResourcesUnder`: implements `ITick`, `INotifyAddedToWorld` and
  `INotifyRemovedFromWorld`. It claims the cell the actor stands on in the engine's
  `ResourceClaimLayer` when the cell holds resources, and keeps the claim until the actor
  leaves the cell, which keeps the harvesters of its owner and of their allies off it. The
  undeployed miner has it.
- `SlaveHarvest`: a slave's top-level activity; harvests with the engine's
  `FindAndDeliverResources`, or rides back in when its miner calls it.
- `ReturnToSlaveMiner`: follows the miner and is taken in within `DockRange`.
- `DeployAtSeekSite`: the activity a seek ends with. It deploys the miner only where the
  seek's move took it, and gives way to an order queued behind it, before the deploy or as
  the miner turns to deploy: it ticks the transform itself, so that it can call the
  transform off before the transform replaces the miner. It marks the deploy as the seek's
  only while it runs the transform.
- `SlaveMinerSeeking`: the seeking rules in whole ticks and cells: when an idle miner seeks
  ore, and when a deployed one leaves or, unless it never does, moves up.
- `SlaveMinerStockTaking`: the distances a deployed miner moves up by, and from them
  whether a miner would gather or stay where it stood.
- `SlaveMinerOre`: the one search for the slaves' ore, nearest first, in whole cells, and
  only ore a slave could walk to.
- `SlaveMinerDeploySite`: what the deployed form would do on a cell, a `DeploySiteUse`:
  stay, only gather or neither, by the ore its own slaves would find there, measured as it
  measures its own once deployed.
- `WithSlaveBody`: extends `WithInfantryBody`; implements `INotifyHarvestAction`. It plays
  a harvest sequence while the slave harvests and a carry sequence in place of the move
  while it holds ore; the importer's art rows fill both from Wenbo's art.
- `SlaveMinerProperties` and `SlaveProperties`: Lua's `Slaves` on a miner, its slaves in
  or out, and `SlaveMiner` on a slave, its miner or nil once it is free.
- `ClickOrderProperties`: Lua's `AcceptsOrder` on any actor, whether it takes an order of
  that name from a player or a bot.
- `CheckFrozenActors` knows the new traits, so a held miner and its dock stop working.
- Engine patch 0014: the stock `Refinery` without its sprite-body requirement (D-070).

Set in our YAML: each new trait on both forms names the frozen condition, `chronodisable`;
`SLAV` has the engine's `Harvester` with a dock type of its own that no refinery has, and
the engine's `RejectsOrders` while it is enslaved; and `SMIN`'s `Passenger` has a cargo
type that no transport takes.

Filled in by the importer from Wenbo's rules, on the actors whose rules set the key named:

- `SlavesNumber`: how many slaves a miner holds at a time.
- `SlaveReloadRate`: the delay before a slave goes out again.
- `SlaveRegenRate`: the delay before a dead slave is replaced.
- `Enslaves`: which unit is the miner's slave.
- `Storage`: how much ore a harvester carries, as its `StoresResources` capacity.

Left for M5: `SlavesFreeSound` and `VoiceSelectEnslaved`, which need the sound import, and
`AISlaveMinerNumber`, which needs the bots' difficulties.

Read by the importer from [General], not set on an actor:

- `[General]` `SlaveMinerLongScan`: how far an idle, undeployed miner looks for ore.
- `[General]` `SlaveMinerShortScan`: how far a deployed miner looks for ore to move up to.
- `[General]` `SlaveMinerSlaveScan`: how far its slaves look for ore around it; only a
  slave's `Harvester` takes it, through a `[[general]]` row's `with_trait`.
- `[General]` `SlaveMinerScanCorrection`: how far that ore must lie before the move.
- `[General]` `SlaveMinerKickFrameDelay`: how long an undeployed miner idles before it
  seeks, and how often a deployed one takes stock.

## Test maps

One case per line; each names what it checks. The cases are spread over three maps:
`slave-miner` for work, deaths and transforms, `slave-miner-hands` for changes of hands,
the chrono hold and sales, and `slave-miner-seek` for seeking ore, with ranges of its own.
Each map lays its ore with `tools/testmaps/ore_map.py`, on cells of a blank map, and the
seek map its water with `flood_map.py`. The checks on slaves that stay their miner's, and
on slaves freed, also ask whether each takes an order: none while enslaved, all once freed.

- Freed with ore — a slave carrying ore when its miner dies no longer harvests.
- Killed inside — the slaves are put out at the wreck before the parent disposes them.
- Killed by no player's unit — its slaves go to the neutral player.
- Transform with slaves out — every slave is handed over and still works after it.
- Transform with slaves in — the contained ones are handed over, not disposed.
- Transform with a slave on its way back — it unloads at the deployed form.
- Miners side by side — each slave delivers only to its own miner's dock, though the ore
  lies nearer the other miner, whose dock is the nearer when a slave fills up.
- Miner moving away — a slave walking back follows it and is taken in.
- Ran dry — the undeployed miner whose ore has run out takes its slaves back in.
- Standing on ore — an undeployed miner driven onto a lone cell of ore, with more ore a few
  cells off, takes its slaves in once that other ore runs out, still on its cell, whose ore
  no slave has taken.
- Alone on ore — an undeployed miner driven onto a lone cell of ore, with no other ore
  within its slaves' reach, lets no slave out.
- Left ore — an undeployed miner driven off a lone cell of ore, onto a cell that holds
  none, lets its slaves gather the ore it left.
- Ore turns up — an undeployed miner stands beside a patch its slaves gather, on a cell
  that holds no ore until the case lays some there while they work; it takes them in once
  the patch runs out, still on its cell, whose ore no slave has taken.
- Undeployed with slaves that found no ore — the undeployed miner takes them in.
- No transport — a transport that takes vehicles doesn't take the miner.
- Miner taken over — its slaves change hands with it.
- Miner released — its slaves change hands back with it.
- Deployed form taken over — its slaves change hands with it.
- Slave taken over alone — it leaves for good; the miner replaces it after the delay.
- Chrono hold — held from the start, the miner lets no slave out; held while they work,
  none unloads and none is made.
- Held while a slave unloads — the miner takes no more of that load until it is let go. The
  slave then unloads the rest and goes back to its miner's work.
- Berserk until it unloads — a slave that comes to its senses with a part of its load still
  on its back goes back to its miner's work.
- Held where its slaves find no ore — the undeployed miner takes none of them in.
- Miner sold — its slaves are freed to its owner as ordinary infantry.
- `YAREFN` sold — its slaves are freed to its owner as ordinary infantry.
- Miner ground — its slaves are freed to its owner, as a sold one's are.
- Slave not ground — a click on its owner's grinder gives a slave at work no order to go
  in, though it gives that order to a slave of no miner's.
- Seeking ore — an idle miner drives to ore beyond its slaves' reach and deploys over it.
- Queued order — a miner given a move queued behind its seek carries it out, and doesn't
  deploy where it ends.
- Queued facing — a miner given such a move, which comes to the site already facing the way
  it deploys, carries the move out and doesn't deploy where it ends until told to, and then
  deploys at once.
- Called off — a miner whose deploy at the end of its seek a script calls off as it turns,
  then deploys short of ore, moves up to the ore.
- Queued as it turns — a miner given a move queued behind its seek as it turns to deploy
  calls the deploy off, carries the move out and stays undeployed where it ends.
- Ore gone — the deployed miner whose ore has run out moves on to the next ore.
- Moving up — the deployed miner moves up to ore that its slaves must walk to.
- Deployed short — a miner that a player deploys short of its ore moves up to it.
- Deployed with slaves that found no ore standing by — they don't stop it, and the deployed
  miner moves on once none finds ore.
- Moving on — the deployed miner whose slaves can't reach the ore by it, as walls shut it
  off, moves on to the next ore rather than deploying where it stood again.
- Stopped undeploy — a deployed miner stopped as it begins to undeploy to seek ore, then
  ordered to undeploy, seeks only after the idle wait.
- Ore across water — no slave goes out for it, and the miner drives to ore it can reach.
- Hemmed in — a miner alone on ore with water all around lets no slave out across it.
- Lone cells — an idle miner doesn't deploy by lone cells of ore too far apart for its
  slaves to work both, from either of which its deployed form's slaves would find no ore.
- No way out — a deployed miner with nowhere for its slaves to come out leaves to seek ore.
- Sparse ore — an idle miner by two lone cells of ore, by neither of which its deployed
  form would stay, deploys by the nearer, where its slaves gather the other.
- Stay first — an idle miner by a lone cell, where its deployed form would only gather, and
  a field a little farther off, where it would stay, deploys in the field.
- No return — a miner that leaves two sites in turn, each by ore shut off by walls, deploys
  at neither again, nor once a player has deployed it by the second and undeployed it; once
  its slaves find ore at the second, it goes back to the first when that ore runs out.
- No site ahead — a deployed miner whose ore lies where it would move up to it, by which no
  deployed miner can stand, undeploys, comes down where it stood once its slaves find that
  ore, and stays there.
- Ore underneath — a miner deployed in the middle of a small field, with more ore a few
  cells off, undeploys to seek more once its slaves have gathered the ore they can reach.
