# M4b — the grinder

M4b gives the Yuri side its grinder (`YAGRND`), a building that its owner's infantry and
vehicles can be ordered into, each one turned into money for that owner. The unit is
removed, not killed: no death animation, no kill credited to anyone, no wreck left behind.
This note fixes the approach, the interfaces and the tests before any code is written.

Sources: the engine's `Sellable` and its cash delivery (`DeliversCash`,
`AcceptsDeliveredCash`, `DonateCash`), read in its source; ModEnc's pages on `Grinding`,
`Soylent` and `RefundPercent`, each fact taken from them marked as ModEnc's. Every number
reaches the mod through the importer: `Grinding` marks a grinder, `Soylent` sits on a unit
whose rules give it one, [General] `RefundPercent` is the share, and `EnterGrinderSound` is
the sound. The industrial plant's discount is already a `ProductionCostMultiplier` (M3), so
no number from Wenbo's files is typed here or in a rule of ours.

## What upstream does

The engine knows two ways a unit becomes money, and the grinder is neither.

Selling pays a share of what an actor is worth. Its worth is `GetSellValue()`: a custom
sell value when its rules set one, else its `Valued` cost, else nothing. The `Sell`
activity pays that times the trait's own refund percentage, scaled by the actor's health,
with `ChangeCash`, shows a cash tick, and disposes the actor.

Cash delivery is an `Enter`. A unit with `DeliversCash` carries a fixed payload for its
kind and may deliver it to an actor with `AcceptsDeliveredCash` whose relationships and
types allow it. `DonateCash`, an `Enter` activity, pays the target's owner with
`ChangeCash` on completion, gives the donor's owner experience when the owners differ,
shows a cash tick, notifies `INotifyCashTransfer` on both actors for their sounds, and
disposes the unit.

Neither fits as it stands. A fixed payload can't say what a unit is worth, and selling
scales by health, which nothing in the grinder's rules asks for. So the grinder gets an
`Enter` activity of ours, shaped like `DonateCash`, that pays what the grinder's rules say.

## Behaviour

### What a unit is worth

ModEnc: a unit whose rules give it a `Soylent` is worth exactly that, whatever its cost,
its country's cost multiplier or an industrial plant's discount. A unit with none is worth
its cost under the multipliers in force when it is ground, the plant's discount among them,
and a human player is then paid `RefundPercent` of that; ModEnc names no such share for a
computer player, which is paid the whole amount. We copy both (a DECISIONS entry). ModEnc's
`RefundPercent` page says the share applies to grinding in general, its `Soylent` page only
to a unit without one; we follow the `Soylent` page, the more specific of the two (the same
entry).

Damage doesn't lower the money: ModEnc says nothing of health, and the original doesn't
scale it.

Two consequences come with the copy. A unit whose `Soylent` is above what it cost its owner
under a discount returns more than it cost. And since the multipliers are read when a unit
is ground, not when it was built, losing the plant in between raises what a unit without
`Soylent` is worth. Both are the original's, and ModEnc records them as known.

The grinder's owner is paid with `ChangeCash`, with a cash tick at the grinder, as cash
delivery pays.

### Who may go in

ModEnc: the grinder takes its owner's units. We take its owner's infantry and vehicles that
move on the ground: not aircraft, nor the rocketeer, which flies as they do. Infantry whose
weapon heals never go in (ModEnc); none of the mod's soldiers has such a weapon, so no rule
of ours stands for it. An engineer ordered to a damaged grinder repairs it, as at any
building of its owner, and one ordered to a whole grinder goes in (ModEnc). The engine's
repair order comes before ours, and a player's click gives it for any building of its
owner's, whole or not, though it does nothing to a whole one; so the grinder can be
repaired only while it is damaged (D-069). ModEnc says units that may attack
friendly units attack the grinder instead of entering it: a quirk of the original's orders
that we don't copy, since nothing in our orders makes it happen.

A unit under mind control belongs to its controller (M4a), so the controller may grind it,
and the controller is paid. The control ends with the unit, as when it dies.

### Passengers

A transport's passengers are put out at the grinder, unharmed, before it goes in: grinding
a transport never takes units the player didn't send. ModEnc is silent on this, so it is
our call (a DECISIONS entry). A transport that can't put its passengers out where it stands
waits at the door until it can, as the engine's own unloading waits, or until it is given
another order.

### Sound and look

`EnterGrinderSound` plays at the grinder as each unit goes in. The grinder's traits hear of
each unit as those of a cash delivery's acceptor do (`INotifyCashTransfer`).

The grinding is the building's special animation, an overlay drawn over its body. While it
plays, the active animation is hidden (ModEnc: the special animation replaces the active
one) and the idle loop goes on. The engine's `WithAcceptDeliveredCashAnimation` plays a
sequence of the body instead, which would hide the building. So a render trait of ours,
`WithAcceptDeliveredCashOverlay`, plays the overlay once for each unit, unless it is still
playing, as the engine's trait does, and grants a condition while it plays, as
`WithMakeAnimation` does for a build-up. The active animation requires the condition's
absence.

### Holds, changes of hands, and the grinder lost

A chrono beam's hold on a unit walking to the grinder (`chronodisable`, D-052) stops it
where it stands, and it goes on when the hold ends. A held grinder takes no one in: units
wait at its door until the hold ends, and a unit already on its way in steps back out to
the door and waits there too.

The walk ends, and the unit stays where it is, unharmed, when the grinder changes hands by
whatever means the rules allow, when the unit itself changes hands on its way, or when the
grinder is sold or destroyed. The activity waits at a held grinder in `TryStartEnter`. The
engine checks the target only there, before the unit goes in, so `OnEnterComplete` checks
the hold again: a unit that finds the grinder held then steps back out and starts a walk in
of its own, which waits at the door. The activity gives up once `Accepts` fails, as it does
for a unit that has changed hands, or once its target is no longer valid: the engine counts
an actor that changes hands as a new one, so a grinder that changes hands ends the walk as
a destroyed one does.

### Determinism and cost

All of it is integers: the multipliers go through `Util.ApplyPercentageModifiers`, as
production applies them, and nothing iterates in hash order. Nothing of the grinder's runs
per tick; a unit on its way checks its target and the grinder each tick, as the engine's
enter activities do. The overlay's condition begins and ends with its animation, which
advances a fixed step each world tick, as `WithMakeAnimation`'s does, and only render
traits use it.

## Edge cases

Each is a case of the grinder's test map, checked against a break of what it tests.

- A unit with `Soylent`: it pays exactly that, under an industrial plant too.
- A unit without: it pays its cost under the multipliers in force, times `RefundPercent`
  for a human player.
- A computer player's unit without `Soylent`: it pays the whole cost.
- A damaged unit and an undamaged one of the same kind: both pay the same.
- A loaded transport: its passengers come out at the grinder, and only the transport is
  ground.
- A unit under mind control, ground by its controller: the controller is paid, and its
  control of the unit ends.
- The grinder changing hands while a unit walks to it: the unit stops, unharmed.
- The unit changing hands on its way: it stops.
- The grinder sold or destroyed while a unit walks to it: the walk ends.
- A unit held on its way: it goes in once the hold ends.
- A held grinder: units wait at its door until the hold ends.
- A grinder held while a unit goes in: the unit steps back out to the door and goes in once
  the hold ends.
- An aircraft or the rocketeer: it can't be ordered in.
- An engineer ordered to a damaged grinder: it repairs it. Ordered to a whole one: it goes
  in.

## Alternatives

- `DeliversCash` and `DonateCash`, reused: they pay a fixed payload for each kind of unit,
  and the grinder pays what each unit is worth.
- Killing the unit instead of removing it: a kill would credit a killer, play death effects
  and leave a wreck. `Sell` disposes after paying, and so does `Grind`.
- Scaling the money by health, as `Sell` does: the original doesn't, and nothing in the
  rules asks for it.
- A timed condition for the grinding overlay: its length would have to be kept equal to the
  sequence's by hand, and the overlay's own end already says when it is over.
- The arithmetic inside the activity: it is one pure static method instead, so that unit
  tests check the money with made-up numbers, without a map.

## Interfaces

- `Grindable`, on units that move on the ground (it requires `Mobile`): issues and resolves
  the order to go into a grinder (`IIssueOrder`, `IResolveOrder`, `IOrderVoice`), as
  `DeliversCash` does, with the engine's enter cursor. Its `Value` holds the unit's
  `Soylent` when its rules give one.
- `Grinder`, on the building: a pausable trait, paused while the building is held, that
  holds `RefundPercent` and the sounds of a unit going in, and says whether it takes a unit
  in now: its owner's, while the trait is enabled. The rules disable it while the
  building's make animation plays, as it is built or sold, by the animation's condition.
- `Grind`, an `Enter` activity: puts a transport's passengers out, waits at a paused
  grinder, steps back out of one held while the unit went in, gives up when either owner
  changes or the grinder is being sold, and on completion pays the grinder's owner, tells
  both actors' `INotifyCashTransfer` traits, and disposes the unit.
- The money: `GrinderPayment.Value`, a pure static method, taking the unit's value, its
  cost, the cost multipliers, `RefundPercent` and whether the owner is a bot.
- `WithAcceptDeliveredCashOverlay`, a render trait on the building: plays an overlay
  sequence once for each unit taken in, unless it is still playing, and grants a condition
  while it plays.
- `GrindableProperties` and `ClickOrderProperties`: Lua's `OrderGrind` on a unit, which
  orders it into a grinder as a player does, and `ClickOrderFor`, the order that a player's
  plain click on an actor would give the unit. A script's orders bypass the priorities by
  which a click picks one of the orders that could apply, so the maps check that pick
  through it.

The YAML puts `Grindable` on the infantry and vehicle templates, and `Grinder` and
`WithAcceptDeliveredCashOverlay` on the grinder, the one building whose rules set
`Grinding`, with its idle loop and its active animation as overlays. The importer fills in
`Value` and `RefundPercent`, and the frames of the grinder's build-up and overlays, as it
does the psychic tower's (D-041). It doesn't read the sound rules yet, so the YAML names
the file that `EnterGrinderSound`'s entry there plays, as the sequences name the art's
files. The frozen-actor lint learns `Grinder`, which a held building must pause.

## Test maps

Two test maps have a case for each edge case above, each checked against a break of what it
tests. `grinder` checks what the grinder pays: the `Soylent` paid as it stands, the share
for a human player, the whole cost for a bot, the plant's discount, damage, passengers and
mind control. `grinder-orders` checks who can be ordered in and how an order ends: an
aircraft, the rocketeer, the engineer, the three holds, either side changing hands, and the
grinder sold or destroyed. A screenshot shows the grinding overlay in place of the active
animation.

## Open questions

- Whether the AI grinds: M4b leaves it out, and nothing describes what the original's AI
  does.
