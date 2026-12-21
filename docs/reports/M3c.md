# M3c — Yuri's Revenge Allied and Soviet additions, part c (units acting on units): report

**Branch:** `m3c-units-on-units` (on `main`), opened as three stacked PRs · **Claude Code
setting:** Opus 5.5, max · **Date:** 2026-12-14

## Summary

M3c is the last of M3's three parts: items 12 and 13 of `docs/design/m3-yr-allied-soviet.md`,
designed in `docs/design/m3c-units-on-units.md`. It brings in the two units that act on another
unit from inside it or by holding it:

- **the terror drone.** It leaps onto an enemy vehicle, rides inside it and damages it from
  there until the vehicle dies, then comes out and goes on to the next. A soldier dies of one
  bite;
- **the chrono legionnaire.** His beam freezes a unit and erases it once beams have held it for
  a time that grows with the unit's strength. A unit no beam holds any more goes free unharmed.

The C# that carries them:

- the drone rides out of the world, as a passenger does, and the vehicle's own trait hits
  itself on the drone's behalf, lets the drone out or kills it (D-047);
- a warhead of ours tells its target which beams hold it, and a trait on the target adds up how
  long they have held it, against a factor that the original game keeps in its engine rather
  than in its rules (D-048);
- an erased unit is killed out of the world, which leaves no husk or explosion and credits the
  legionnaire (D-049);
- a held unit can do nothing: it neither moves nor fires, can't leap, teleport, go into a
  vehicle, deploy, transform or erupt, and can't be sold, captured, charged, crushed or
  chronoshifted; a held miner neither jumps home nor harvests; its orders wait for the hold to
  end, except the few that D-052 lists; and a unit that changes hands goes free (D-052). A lint
  pass fails `make test` for any unit the beam can freeze whose rules would let it act while
  frozen.

Five small engine patches, all candidates for upstream, came out of the reviews. A leap's claim
on its target now ends with the leap, so that a drone called away mid-leap no longer leaves the
vehicle it leapt at closed to every other drone (D-050); a leaper standing on its target's cell
attacks it, so that a drone held by a beam as it landed goes in once let go (D-051); a
harvester whose movement is paused harvests nothing (D-053); a paused leap attack keeps its
target, so that a leaper ordered at a target while held leaps once let go (D-054); and a paused
deploy waits, so that a terrorist with a deploy queued before his hold no longer blows himself
up while held (D-055).

The drone has a self-checking test map of 21 cases and the legionnaire two, of 34 cases between
them, and a fourth map, `countries`, checks the nine countries, which M3 takes unchanged from
upstream, in 10 cases. Four new cases on M3a's maps check what a hold stops in the chrono
miner, the Chronosphere and the Guardian GI. Each map was shown to fail when a feature it
checks is broken: 68 breaks, every one caught, thirteen of them only after the case or the
break was corrected ("Verification"). The final run passed all 24 of the mod's self-checking
maps, 181 cases in all.

The importer brings in from Wenbo's files the drone's leap speed, read from its weapon, the
units that neither the drone nor the beam may touch, and the beam's erase rate. The skirmish
AI's build lists name both units. A twenty-minute skirmish between AIs ran without an exception
on the last commit's code; the AIs fielded up to six terror drones and two chrono legionnaires
at once, and every unit and building of M3's.

**Size.** M3c is 7,652 changed lines besides this report: 6,936 of code, tests, test maps and
rules, 4,611 of them tests and test maps, and 716 of docs. It goes up as three stacked PRs of
2,938, 2,617 and 2,671 lines, which add up to more since later parts change lines that earlier
ones added ("Pull requests"). With M3a's 10,400 and M3b's 5,969, M3 came to 24,021 changed
lines, past twice PLAN.md's estimate, as M3a's report foresaw; CLAUDE.md asks me to say so.

## Acceptance

PLAN.md checks M3's acceptance at the end of M3c:

| Criterion | M3 |
|-----------|----|
| Every M3 row in FEATURES.md ✅ with a test map | ✅ all 37: 28 done, each naming the test maps that show it, `DRON` (`drone`) and `CLEG` (`chrono`, `chrono-hold`) among them, and the nine countries, which upstream's rules already carry, with `countries` |
| `make check` and `make test` pass | ✅ at the last commit, with the real import and with the placeholder import that CI uses ("Checks") |
| A full skirmish, AIs on both sides, runs 20 minutes without exceptions | ✅ on the last commit's code ("Verification") |

## What was built

**The terror drone.** A Soviet robot vehicle whose rules inherit the vehicle template. It runs
at an enemy vehicle and leaps onto it with the engine's leap attack (`AttackLeap`, Mods.Cnc),
which upstream ra2's dog and drone both use: `LeapAttack` brings the drone within its
armament's range, `Leap` flies it onto its target, following the target's centre on the way and
landing it on the cell the target stood on when the leap began, then ends in the attack. A leap
needs `EdibleByLeap` on what it leaps at; upstream gives that to infantry and `^Vehicle` adds
it here, so every vehicle can be leapt at. `EdibleByLeap` lets one leaper at a time leap at its
actor, and the engine kept that claim for as long as the leaper lived, so a drone called away
mid-leap left its vehicle closed to every other drone; engine patch 0009 ends the claim with
the leap (D-050). The drone picks its armament by target: against a soldier an instant hit that
kills him outright, as the original's hard-coded rule does: it deals ten times his strength, so
that no rank or crate armour keeps him alive (`DroneBite`, which takes its rate and range from
the weapon the importer matches), and against a vehicle the infest weapon `DroneJump`.

**Going in.** The infest weapon has no projectile, so its armament fires nothing itself but
still notifies `Attacking`, as M3b's launchers' do. `InfestOnAttack` listens to that
notification, cancels the attack so the drone does not leap again and queues `Infest`, an
activity of its own, behind it. The leap cannot be cancelled and ends in a short move from
where the drone landed to the centre of the cell it aimed at, and the engine keeps an actor's
activities out of the world and resumes them when it comes back, which would drag the drone to
that cell wherever it came out; `Infest` runs once that move has finished. It takes the drone
out of the world in a frame-end task (D-047), as the engine's `RideTransport` takes a
passenger, and first checks that the vehicle is still alive, in the world and free to take a
drone: it may have died or boarded a transport since the attack, and the drone then stays where
it landed. `Infest` holds the leap's claim on the vehicle until the end of that tick, so that
no second drone leaps at a vehicle the first is about to enter. The drone keeps its owner
throughout. An order given before then cancels `Infest`, as it would any activity; one given
during the leap cancels the attack but not the leap, which attacks as it lands, so
`InfestOnAttack` queues no `Infest` for an attack already being cancelled and the drone obeys
instead. The engine's `Cargo`, a warhead that puts its firer inside its target, an `Enter`
activity and a port of Romanov's Vengeance's infection were each considered and set aside; the
design note says why.

**The host.** `Infestable`, on every vehicle, holds the drone and does what the drone, out of
the world, cannot do for itself:

- it grants an infested condition while a drone rides in the vehicle. The condition removes the
  vehicle's `Targetable@infestable`, whose target type is the only one the infest weapon may
  hit, so no second drone picks it;
- it deals the drone's damage itself: at every reload delay of the infest weapon, modified by
  the drone's own reload modifiers, it applies that weapon's warheads to the vehicle, with the
  drone as their source and the drone's firepower modifiers, so the drone's veterancy counts
  and its owner is credited with the kill. It does this only while the vehicle is in the world:
  the engine ticks an actor's traits out of the world too, so `Infestable` checks that for
  itself, and a vehicle aboard a transport takes no damage from the drone inside it. The
  countdown to the next hit resumes where it stopped once the vehicle is unloaded;
- it releases or kills the drone as the vehicle's fate calls for:

  - killed by the drone's own damage: the drone is released on the next tick, once the vehicle
    has left the world and its husk, if any, is placed. It comes out on the vehicle's cell or,
    when a husk or another unit holds that cell, on the nearest free cell beside it, and with
    no free cell there either it dies;
  - killed by anything else: the drone is killed by the same attacker. Being out of the world,
    it leaves no explosion or wreck of its own;
  - healed by another actor, a depot's repair or a repair IFV: the healer kills the drone. A
    vehicle's own healing, such as veterancy's, comes from the vehicle itself and keeps the
    drone;
  - brought to the drone's side, so that the two are no longer enemies: the drone is released
    once the vehicle is in the world, on the nearest free cell beside it, or killed if there is
    none. This is checked each tick rather than when either changes hands: a vehicle in a
    transport changes hands with it and has no cell to let the drone out next to until it is
    unloaded;
  - disposed of without dying: the drone is disposed of too, since nothing is left for it to
    come out of;
  - entering a transport: the drone stays aboard until the vehicle is unloaded.

The drone can die inside only by being killed outright, by a script or with its owner's defeat,
and `InfestOnAttack` then tells the vehicle, which forgets it: the infested condition goes and
nothing comes out. Nothing is drawn for an infested vehicle yet; that waits for the art import.

**The chrono legionnaire.** `TemporalWarhead`, a warhead of its own, tells the target's
`Erasable` that this beam holds it, with the weapon's erase rate and a hold window set from the
firer's reload delay, so that a legionnaire slowed by anything still holds its target between
hits. When the warhead is given a point, it takes the actor from the weapon's target instead.
That target stays valid only while its actor is alive, in the world and in the same hands, so a
beam never holds an actor that has gone since it fired.

`Erasable`, on every unit that can be erased, keeps the beams that hold it, each with its rate
and the tick at which its window ends, in the order they first hit, so the sum is the same on
every machine, and adds their rates to a progress of its own on each tick. A beam whose firer
dies, leaves the world or changes hands lets go at once, a hit that lands after its firer has
died doesn't hold it, a hit the firer lands from new hands is a new beam, and the progress that
a beam added before it let go stays while another holds the target; a firer that only stops
firing holds on until its window ends, since the target learns of a beam only from the beam's
hits. Once the progress reaches `ErasureFactor` times the actor's maximum health, the actor is
erased: killed with an erase damage type and credited to the firer of the beam that has held it
longest, a kill that deals its whole health with damage modifiers ignored, so nothing that
protects it delays it. When no beam holds it any more the progress goes back to zero, so a
released target drives off unharmed as in the original, and every beam lets go of a target that
changes hands, as an attack aimed at it before the change no longer aims at it. The rate is the
warhead's alone: neither the target's armor nor the firer's firepower modifiers change it.
`ErasureFactor` is a constant of the original engine that its rules do not hold; ModEnc gives
it, the trait defaults to that value, and D-048 records both choices. Counting the progress in
the warhead's hits alone would tie the erase time to the reload rather than to how long the
beam holds, and a timed condition can't count progress at all; the design note says why. The
sum lives in `ErasureProgress`, plain arithmetic that is generic over what stands for a firer
and knows nothing of actors, so its rules are unit-tested on their own.

**Frozen.** `Erasable` grants the frozen condition while any beam holds its actor, and the
units react to it:

- `Mobile`, the attack traits, the turrets and `Cloak` pause on it, as upstream's
  `^ChronoDisable` already pauses `Mobile` on its `chronodisable` condition, whose name is
  reused. A paused `Cloak` does not cloak, so a submarine held while surfaced cannot dive. A
  frozen building's weapons pause the same way;
- a held transport's `Cargo` is disabled, so it neither loads nor unloads. `Cargo` still
  handles the transport's death, disabled or not, so its passengers die with it;
- a leaper's armaments pause too. The engine's leap moves the leaper whatever its movement's
  pause, and the leaper bites as it lands, so a paused attack trait alone left a drone or dog
  caught in the air free to bite as it landed. The drone's `InfestOnAttack` pauses as well, so
  one caught between its landing and its entry stays out, and `Infest` gives it its attack on
  the vehicle back, which waits for the hold's end. A drone held as it lands stands on its
  target until the hold ends, and its attack then goes on: the engine's `LeapAttack` treated a
  target the leaper stands on as one inside a minimum range of zero and moved away from it
  forever, and engine patch 0010 lets it attack instead (D-051);
- deploys and transforms pause, and a deployed desolator's or Yuri's eruption needs the
  condition's absence, so a held unit neither changes its form nor harms anything, and a held
  construction yard can't leave as a vehicle that no beam holds;
- a held building can't be sold, since selling it would take it out of the beam's reach and
  refund its owner, nor captured, which would free it, nor charged: a charge planted before the
  hold waits for its end, as the hold disables the charge's trait, which stops its delay. A
  held unit can't be crushed either: a crush is a kill, which no damage modifier stops. A held
  unit's orders wait and go on once the hold ends, except the few that D-052 lists; a held
  building's production, power, support powers and repairs go on (D-052);
- every `Targetable` but one requires the condition's absence. That one, `Targetable@erasable`,
  has the target type only the temporal weapon lists, so only legionnaires can keep firing at a
  frozen unit. A held unit cannot be aimed at either: in the chrono map's frozen case a GI
  ordered to attack a held tank cannot take aim;
- `DamageMultiplier@frozen` is a modifier of 0 while held. Every warhead, splash included,
  already leaves a held unit alone by its target types, so the modifier is there for radiation,
  the one harm but a crush that reaches a unit through no weapon. An erase is a kill and
  ignores damage modifiers. The chrono map's radiation-harmless case shows it: a desolator's
  radiation kills a free soldier and leaves a held one unhurt;
- `WithTranslucency`, a render trait of ours in OpenRA.Mods.YR, draws the unit see-through,
  since the engine has no trait that applies alpha alone. `Cloak` also hides the unit from
  enemies and `WithColoredOverlay` draws a tinted copy over it.

An erase takes the actor out of the world in a frame-end task and kills it there with the erase
damage type (D-049), so the legionnaire's owner is credited and gains experience, while death
effects that spawn actors or fire warheads skip an actor out of the world and leave no husk,
explosion or debris. A drone inside an erased vehicle dies with it.

In `rules/frozen.yaml`, every trait that would let a held unit act names the frozen condition,
`chronodisable`, in a shared template where one serves and in a unit's own rules where none
does. `CheckFrozenActors`, a lint pass, fails `make test` for any erasable actor with such a
trait that doesn't name it, so a new unit cannot be left able to fire, leap, teleport, deploy,
transform, erupt, cloak, be sold, captured, charged, crushed or chronoshifted, or be shot at
while frozen. It finds `Crushable` and `PortableChrono`, whose rules types the engine keeps to
itself, by their types' names. A frozen unit may keep only those target types that no weapon
but a temporal one lists: the union of every temporal weapon's valid targets less any other
weapon's. The check takes its actors and weapons as arguments, so the tests run it without
building a ruleset.

**What can be erased.** `^Erasable`, which `^Vehicle`, `^Infantry`, `^Ship` and `^Building`
inherit, carries `Erasable`, `Targetable@erasable`, `DamageMultiplier@frozen` and
`WithTranslucency@frozen`; the importer removes them from every unit that the original's rules
mark unwarpable. Aircraft do not inherit it, so none is erasable, not even landed. As
upstream's beam does, this one reaches only the ground and the water's surface:
`Targetable@erasable` requires a paratrooper's or paradropped vehicle's parachute to be gone
and a submarine to be surfaced, so a unit under its parachute and a submerged submarine cannot
be aimed at, and a rocketeer, which flies as an aircraft does, is not erasable at all. A
vehicle's infest target type also needs its parachute gone, so a drone can't leap at a vehicle
still in the air either. The legionnaire fires its rookie or elite beam as upstream's does. An
IFV with a legionnaire aboard fires the legionnaire's beam, which holds and erases as the
legionnaire's own; the chrono map's `ifv-erases` case shows it. Where upstream's has no `AutoTarget` and so
fires only when ordered, this one inherits the ground units' template, as the original picks
its own targets.

**Importer.** Three new kinds of mapping row carry these rules in from the original:
`[[actor_weapon]]` reads a trait field from the weapon an actor names, which is how the drone's
leap speeds come in and are scaled from leptons to `WDist`; `[[removal]]` takes traits away
from a unit whose section clears a flag the original reads as true by default, so
`Parasiteable` keeps out the terror drone and `Warpable` the temporal beams; and
`[[warhead_field]]` sets a field of each warhead of one type, which turns a temporal beam's
damage into its erase rate.

**Scripts and test maps.** `OrderRepair` is a script function that sends a vehicle to be
repaired as a player's order does, so the drone's map can show that a depot's repair kills a
drone riding in the vehicle it repairs, and `OrderTeleport` orders a teleport with a unit's own
chrono, as a player's queued order does, so the chrono map can show that a held legionnaire
can't teleport. `TestMap.RunInTurn` runs a map's cases one after another, each starting when
the one before passes; a failed case ends the run and the cases after it fail as not run.
`drone-test.lua` holds what the drone and chrono maps share: units that hold their fire until
ordered, so that no case's units shoot at another case's, and helpers that watch a drone go
into a vehicle and hit it from inside. `chrono-test.lua` holds what the two chrono maps share:
`chrono`, and `chrono-hold`, which loads `chrono`'s rules and weapons and takes the hold's
cases that `chrono` has no room left for. The drone map, unlike the others, keeps the engine's
conquest rules, which kill a defeated side's units, including those inside vehicles, so that a
drone can die with its owner's defeat; each side owns a power plant there, so that none is
defeated for owning nothing. The chrono map's two submarines stand on water. A new map,
`countries`, checks upstream's country rules, which M3 keeps: each of the nine countries can
build its own special unit or building, and no other country of its side can, and Korea builds
its own plane in place of the harrier. The AI's build lists now name the drone and the
legionnaire.

## Verification

**Test maps.** Each map plays itself and prints a verdict per case
(`tools/testmaps/run_test_map.py <map>`). The drone's and the legionnaire's maps play their
cases one after another, each in a lane of its own; `countries` orders every country to build
its special and reports the first order that went wrong. The last column lists 68 breaks, each
made for one run: 33 of our C#, our engine patches or our change to upstream's chrono miner,
patched into the source and built for its run, and 35 of the rules, the mod's, a map's own or
upstream's. Every break failed the case that should catch it, and each was undone afterwards.

| Map | Cases | Breaks that fail it |
|-----|-------|---------------------|
| `drone` | soldier-dies, rides-and-hits, kills-and-goes-on, host-killed, depot-repair-kills, elite-heal-keeps, changes-sides, changes-sides-aboard, aboard-no-damage, transport-destroyed, second-drone-ignores, host-moves, host-dies, order-during-leap, husk-cell, no-free-cell, never-building, owner-defeated, parachute-out-of-reach, held-keeps-order, held-before-entry | a bite that takes half a soldier's health, and one that takes all of it, which an elite soldier survives (soldier-dies); hits at half the weapon's rate (rides-and-hits); a drone that dies with the vehicle it killed (kills-and-goes-on); one that outlives a vehicle killed by something else (host-killed); one that outlives a depot's repair (depot-repair-kills); one killed by its vehicle's own healing (elite-heal-keeps); one that stays in a vehicle no longer an enemy's (changes-sides); one let out, and one that goes on hitting, while its vehicle is aboard a transport (changes-sides-aboard, aboard-no-damage); one that comes out of a vehicle killed inside a transport (transport-destroyed); an infested vehicle that a second drone ordered at it may still drive up to (second-drone-ignores); one that won't go into a vehicle that drove off as it leapt (host-moves); one that tries to go into a vehicle that died as it landed, which stopped the game with an exception (host-dies); one that ignores an order given during its leap, and a leap whose claim on the tank outlives it, without patch 0009 (order-during-leap); one let out before its vehicle's husk is placed (husk-cell); one let out onto a cell that is taken (no-free-cell); a building made infestable (never-building); a death inside that the vehicle isn't told of (owner-defeated); a vehicle under its parachute that a drone may leap at (parachute-out-of-reach); a leap attack that drops its target while paused, without patch 0012 (held-keeps-order); a drone held as it would go in that drops its attack (held-before-entry) |
| `chrono` | frozen, strength-ratio, elite-faster, released-unharmed, beams-add-up, erased-credited, drone-erased-with-host, never-aircraft, splash-harmless, building-erased, transport-frozen, slowed-reload-erases, killed-releases, drone-held, parachute-out-of-reach, submerged-out-of-reach, rocketeer-out-of-reach, held-sub-surfaced, ifv-erases, radiation-harmless, held-mid-leap, held-bite-mid-leap, held-desolator-harmless, held-yard-stays, held-not-sold, held-not-crushed, held-changes-hands, held-not-captured, held-no-teleport, held-deploy-waits | a held tank whose attack and turret don't pause, and a held vehicle that other weapons may aim at (frozen); an erase time that ignores the target's strength (strength-ratio); the rookie's beam at the top rank (elite-faster); progress kept after a release (released-unharmed); only the first beam counted (beams-add-up); the erase credited to its own target (erased-credited); a drone that comes out of an erased vehicle (drone-erased-with-host); an erasable airship (never-aircraft); a held tank that other weapons may aim at and harm (splash-harmless, drone-held); a held sentry gun whose attack and turret don't pause (building-erased); a held transport whose cargo isn't disabled (transport-frozen); a hold window that ignores the firer's reload modifiers (slowed-reload-erases); a beam that holds on after its legionnaire dies (killed-releases); a soldier under its parachute that the beam may aim at (parachute-out-of-reach); a submerged submarine it may aim at (submerged-out-of-reach); an erasable rocketeer (rocketeer-out-of-reach); a held submarine that may still dive (held-sub-surfaced); the IFV's beam without its erase warhead (ifv-erases); a held soldier without the frozen damage modifier (radiation-harmless); a leaper that won't attack the target it stands on, without patch 0010 (held-mid-leap, held-bite-mid-leap); a drone whose armaments don't pause (held-bite-mid-leap); a deployed desolator whose eruption doesn't stop (held-desolator-harmless); a construction yard whose undeploy doesn't pause (held-yard-stays); a building whose sale stays open (held-not-sold); a soldier whose crush stays open (held-not-crushed); beams kept on a unit that changes hands (held-changes-hands); a building whose capture stays open (held-not-captured); a legionnaire whose chrono doesn't pause (held-no-teleport); a deploy queued before the hold that goes ahead during it, without patch 0013 (held-deploy-waits) |
| `chrono-hold` | held-not-charged, held-charge-waits, firer-changes-hands, conditionless-hold | a held building whose charge trait isn't disabled (held-not-charged, held-charge-waits); a beam that holds on after its legionnaire changes hands (firer-changes-hands); a release that revokes a condition the hold never granted, which stops the game with an exception (conditionless-hold) |
| `chrono-miner` | held, held-harvest, besides M3a's four | a held miner's jump that doesn't wait (held); a harvest that goes on while the miner is held, without patch 0011 (held-harvest) |
| `chronosphere` | held, besides M3a's four | a held vehicle the power may move, and a held soldier it may kill (held) |
| `guardian` | held-not-crushed, besides M3a's six | a held guardian whose crush stays open (held-not-crushed); the GI's deploy pause, which the guardian inherits, taken away, so that he deploys once let go (undeployed-crushed) |
| `countries` | america, germany, england, france, korea, cuba, libya, iraq, russia, korea-no-harrier | Germany's special (`tnkd`) open to every Allied country (germany); Iraq's (`deso`) open to every Soviet country (iraq); the harrier open to Korea (korea-no-harrier) |
| `skirmish` | plays | (its one case is the runner's own check for a crash or an exception) |

**Nine breaks were caught only at the second try.** The first run of the breaks caught 27 of
36. For each of the other nine, either the case or the break was wrong:

- **frozen, building-erased.** The engine's turret won't face a target while either the turret
  or its attack is paused, so a held unit whose attack alone was left unpaused still never
  fired. Each break now unpauses both, and both cases fail with it. Either pause alone is a
  break that no map can see; `CheckFrozenActors` reports each one, and its unit tests show
  that. The frozen case gained a second check, that a soldier ordered at the held tank can't
  take aim at it, and the building case now looks for the sentry gun's shots while it is held,
  as well as for its erase.
- **splash-harmless, drone-held.** The break took the frozen damage modifier off the held tank,
  but its target types already kept every warhead and the drone's hits off it. Each break now
  also lets other weapons aim at a held vehicle, and both cases fail. What the modifier keeps
  off is radiation, which reaches a unit through no weapon, and a new case, radiation-harmless,
  shows it.
- **transport-frozen.** The engine moves a transport to its unload cell before it unloads, so a
  held transport, which can't move, never unloads whether its cargo is disabled or not. Only
  loading shows the disabled cargo: the case now orders a soldier into the held transport, and
  with the break it boards.
- **parachute-out-of-reach.** The case ordered the beam at the soldier as it left its plane,
  before it was in the world, and the engine drops an order at such a target. The order is now
  given once the soldier is in the world, and the case checks that it lands and walks off.
- **aboard-no-damage.** A vehicle out of the world can't be hit, so "no hit while aboard" held
  with the break or without it. What the break changes is that the drone's countdown to its
  next hit keeps running while it is aboard. The case now times it: the ticks from the last hit
  to boarding and from unloading to the next hit must add up to one reload, and with the break
  the next hit came early.
- **never-building.** The break gave a power plant the drone's target type, but the drone's
  weapon may hit only a target that its warhead may hit, a vehicle. The break now makes the
  plant a full host: the drone may leap at it, ride in it and hit it, and the drone's warhead
  counts it as a vehicle. The case's plant also stands within the drone's reach now, which it
  didn't before.
- **owner-defeated.** The break removed one of the drone's two ways of telling its vehicle that
  it died inside, and the other still told it. The break now removes the telling itself, which
  both share, and a second drone can't get in.

The breaks of the cases added or reworked after that run were all caught: the frozen case's
aim, ifv-erases, radiation-harmless, the countries map's three, and the nine above.

**Of the second review's seven breaks, six were caught at once.** The seventh break took away
the Guardian GI's own deploy pause, and the held guardian still didn't deploy: he inherits the
GI's pause, which held him all the same. The guardian's own pause was a duplicate and is gone;
the break now takes away the GI's, and with it the guardian deploys once let go and
`undeployed-crushed` fails. The third review's one break, patch 0013's change taken out, was
caught at once, but its case first failed with the patch in: its terrorist stood two cells past
the map's edge, where the engine lets no unit deploy, so he never went off once let go. On a
lane inside the map he waits out the hold and goes off once let go, and without the patch he
goes off held. The fourth review's four breaks were caught at once, though the drone's didn't
build at first: making a drone held as it would go in drop its entry, as the old code did, left
a field unused, which the build refuses, so the break instead gives the drone's renewed attack
no target. Of the fifth review's four breaks, three were caught at once. The fourth, the guard
taken out of `Erasable`'s release, wasn't: the case's tank cleared its frozen condition with an
empty value, which the engine's rules loader takes as keeping the value the tank inherits, so
its hold froze it as any other and its release revoked a real condition. The tank now trades
the template's `Erasable` for one whose condition is empty, the case checks that it drives on
while held, and with the break the game stops on the exception the review foresaw.

**The review's cases.** The first review ("Independent review") found that second-drone-ignores
couldn't fail for what it names. Its second drone stood within a leap of the ridden tank, where
the first drone's claim on the tank refused it whatever the tank's target type said, and its
break had been caught only because of which of two tanks in reach the engine listed first. The
case now orders the second drone at the ridden tank from beyond a leap, and with the break the
drone drives up to the tank. Each case added for the review's other findings was run with its
fix taken out, and each failed: an elite soldier survives a bite that deals just his full
health, as his rank takes part of every hit off; without patch 0009 no second drone gets into a
tank whose first drone was called away mid-leap; and each of the six held cases fails without
its hold's gate or without patch 0010, which a drone held as it lands needs to attack once let
go. One part of the hold shows on no map. With the drone's armaments and `InfestOnAttack` left
unpaused, a drone held in the air over a tank still went in only once let go: the leap ends
with a short move that turns the drone first, and a held unit's turn waits for the hold's end,
and so do the leap and the entry queued after it. So held-mid-leap passes with those pauses or
without them. The bite that the armaments' pause stops shows, and held-bite-mid-leap catches
it. A drone held in the tick between its landing and its entry, which the third review's report
said no case could time, is held-before-entry's: the fourth review showed that a script can
hold it from the end of the tick it lands in.

The final run, on the last commit's code, passed every case of all 24 self-checking maps, 181
in all: of M3c's maps, the drone's 21, the legionnaire's 30 and 4, and the countries' 10; of
the M3a maps that M3c changed, chrono-miner's 6, chronosphere's 5 and guardian's 7.

**The skirmish.** Twenty minutes between AIs passed without an exception, on the last commit's
code. The most of M3's units and buildings on the field at once were ten guardian GIs, six
terror drones, three V3 launchers, two each of the chrono legionnaire, Boris, the robot tank
and the siege chopper, and one each of the battle fortress, the industrial plant and the robot
control centre, so every one that M3 added took the field. The AI's picks are partly random, as
M3b's three skirmishes showed.

**Checks**, all at the last commit:

- `make` and `make check`: zero warnings.
- `make test`, with the real import and with the placeholder import that CI uses: the mod's 212
  NUnit tests, the Metal renderer's 125 and its 223 Swift tests pass in both, and the YAML
  check it runs reports nothing.
- luacheck: every test map and test script, no warnings.
- shellcheck, on the scripts CI checks: no warnings.
- ruff, ruff format and mypy `--strict`, on `tools/`: clean.
- pytest: 1,417 passed, 1 skipped, which needs a case-sensitive file system.
- Line coverage: `tools/` 99.6% (18 of 4,210 statements missed), `tools/import/` 99.7% (7 of
  2,646). C# coverage isn't measured, as in M3a and M3b: the SDK has no collector.

Every commit of all three parts was built and tested on its own in a scratch copy, as CI does.
That found three commits of part 2 that failed luacheck: they added the drone helpers that the
drone's and the legionnaire's maps share before either map used them. The helpers now come with
the drone's map, and every commit passes.

**Screenshots** are the game's own frames, saved by `CaptureFrames` from a replay of each map
played back under Metal. They hold the original game's art, so they stay in
`build/screens/m3c/` and are never committed:

  - `drone/tick-125.png`: a drone closing on a tank; `drone/tick-200.png`: the drone inside it,
    and the tank alone on the field with nothing drawn over it, a known gap;
  - `drone/tick-850.png`: the first tank gone, destroyed from inside, and the drone, out
    unharmed, closing on the second;
  - `chrono-beam/tick-26.png`: a legionnaire and a tank before the first shot;
    `chrono-beam/tick-33.png`: the beam on the tank, which is drawn see-through from the first
    tick it is held. The beam shows only briefly each shot, so these frames were taken every
    tick; the ones taken every 25 ticks, in `chrono/`, don't catch it;
  - `chrono/tick-525.png`: two tanks, each held by a legionnaire; `chrono/tick-550.png`: the
    weaker one erased, the other, of twice its strength, still held.

## Independent review

The `code-reviewer` subagent reviewed the branch's whole diff six times, each time with a
fresh context.

**The first review**, at `42b49d8`, required changes: six blocking findings and eleven further
ones. All are fixed or answered in part 3, each, where a test can show it, with a test-map case
or a unit test.

Blocking:

1. **A held drone or dog still leapt, bit and went in.** Pausing `AttackLeap` stops no leap:
   the engine's `Leap` moves the leaper whether or not its movement is paused, and attacks as
   it lands. A leaper's armaments now pause with the hold, and so does the drone's
   `InfestOnAttack`, which `Infest` checks; engine patch 0010 lets a drone held as it landed
   attack once let go (D-051). New cases `held-mid-leap` and `held-bite-mid-leap`.
2. **A leap's claim outlived it.** `EdibleByLeap` kept a vehicle for the first drone that leapt
   at it for as long as that drone lived, so a drone called away mid-leap left the vehicle
   closed to every other. Engine patch 0009 ends the claim with the leap (D-050), and `Infest`
   holds it for the tick the drone needs to get in. `order-during-leap` now checks that a
   second drone gets in.
3. **Held units could still act or escape** through traits the lint didn't check: a deployed
   desolator's eruption, Yuri's psychic wave, a construction yard packing up into an MCV, and
   an MCV deploying. They pause or are disabled now, the lint checks deploys, transforms and
   eruptions, and new cases `held-desolator-harmless` and `held-yard-stays` show it (D-052).
4. **The bite spared a promoted soldier.** It dealt as much damage as his full health, and a
   rank's or a crate's armour cuts that below a kill; it now deals ten times as much.
   `soldier-dies` adds an elite soldier.
5. **`second-drone-ignores` couldn't fail for the behaviour its name describes.** Its second
   drone is now ordered at the ridden tank from farther away than a leap reaches
   ("Verification").
6. **Three commits failed luacheck.** That was already fixed: the review saw the hashes from
   before part 2 was rebuilt, and every commit now passes.

Further findings:

- **A held unit could be crushed**, a kill that no damage modifier stops, and **a held building
  sold**, refunding its owner. `Crushable` now waits for the hold's end in the templates and
  `Sellable` pauses; new cases `held-not-crushed` and `held-not-sold`.
- **A vehicle under its parachute could be leapt at.** Its infest target type now needs the
  parachute gone, as the beam's does; new drone case `parachute-out-of-reach`.
- **The condition check assumed a condition is either set or not**, though conditions are
  counts. It now never takes a counted condition to hold or fail, with unit tests.
- **`aboard-no-damage`'s timing guard had blind spots** next to whole numbers of hit gaps; it
  now refuses any time within three ticks of a whole number of gaps.
- **D-049 said an erased transport lets its passengers out**; it never does, and D-049 now says
  so. Three comments that named something that doesn't exist or contradicted the code, and a
  stale luacheck entry, are corrected.
- **An infested MCV that deploys loses its drone**: a known gap, until the original is checked.
  **The design note named an effect that isn't built**; the note no longer describes the
  original's effects.

**The second review**, at `49eb4ae`, required changes: three blocking findings and six further
ones. All are fixed or answered in part 3, with a new case for each fix that a map can show,
and each case was shown to fail without its fix ("Verification").

Blocking:

1. **A held Guardian GI could be crushed.** His own rules gave his crush a condition of their
   own, which dropped the template's gate, and the lint didn't look at `Crushable`. His rules
   gate it now, and the lint finds `Crushable` and `PortableChrono`, whose rules types the
   engine keeps to itself, by their types' names. New guardian case `held-not-crushed`.
2. **A held chrono legionnaire, commando or Ivan could teleport away**, since nothing paused
   its own chrono. It pauses now, as the lint checks, and the fourth review's case
   `held-no-teleport` shows it.
3. **A held chrono miner jumped home, and a held miner harvested.** The jump now waits while
   the miner can't move, and engine patch 0011 has the harvest wait while its movement is
   paused (D-053). New chrono miner cases `held` and `held-harvest`.

Further findings:

- **A held drone or dog dropped an order given while it was held**, since the engine's leap
  attack counted its paused armaments as no valid weapon. Engine patch 0012 keeps the target
  (D-054); new drone case `held-keeps-order`.
- **The Chronosphere moved a held vehicle and killed a held soldier.** `Chronoshiftable` is now
  disabled while the unit is held, as the lint checks; new chronosphere case `held`.
- **held-mid-leap passes without the drone's pauses**, as "Verification" said, and the review
  found why: the leap ends with a short move that turns the drone first, and a held unit's turn
  waits, so the leap doesn't end until the hold does, nor does the entry queued after it. The
  case's comment says so now.
- **The design note's list of which map runs which case was out of date**, and the drone's
  parachute case had no number. The note numbers the new cases, 36 to 40, and gives each case's
  map.
- **A sale ordered just before the hold still refunds**, since the engine's sale can't be
  stopped once begun; D-052 says so.
- **The deploy pauses had no map case.** `held-not-crushed` also orders the held guardian to
  deploy, which the hold refuses, and `undeployed-crushed`, after it, shows that he never
  deployed. Breaking the deploy pause showed that the Guardian GI's own duplicated the one he
  inherits from the GI; the duplicate is gone.

**The third review**, at `9fc6d6a`, required changes: one blocking finding and four further
ones. It found the second review's fixes sound. All are fixed or answered in part 3.

Blocking:

1. **A held chrono miner could still jump home**, if the jump was decided in the tick its hold
   began. The delivery decides in its own tick, before a beam's hit in the same tick, and the
   jump started once the miner's last move had wound down, while the hold was on. The jump now
   does nothing while the miner can't move, and the dock order after it lets the delivery
   decide again once the hold ends. No map case can time that tick.

Further findings:

- **A deploy queued before a hold went ahead during it**, since the engine checks the pause
  only when the order is given. A terrorist with a deploy queued behind an order that ended
  during his hold blew himself up while held. Engine patch 0013 has the deploy wait (D-055);
  new chrono case `held-deploy-waits`. The review also noted that Yuri's deploy, from
  upstream's ra2 code, keeps an order given while he is held and deploys him once let go, as
  D-052 now says; his psychic wave stays off while he is held, as the design note says.
- **Four maps' rules gave five units a copy of the hold's condition**, saying a script needs
  one to grant it, though upstream's templates already give every soldier, vehicle and ship
  one. The copies are gone.
- **The design note had three stale passages**: the leap's claim on its target, which patch
  0009 ends when the leap does; the bite's damage; and the line it cited in the engine's repair
  code. They're corrected.
- **Two of the hold's gates have no failing case.** No map can time a hold in the tick between
  a drone's landing and its entry, which `Infest`'s refusal of a paused drone covers, and no
  case tries a held unit's teleport: the engine gives scripts no teleport order, and one of
  ours would need `PortableChrono`'s types, which the engine keeps to its own assembly. The
  lint checks both pauses, the engine's `Teleport` checks the pause again as it jumps, and the
  design note said so. The fourth review showed that a script can do both, and that the first
  gate was wrong; both now have cases (below).

Fixing these, I found two more. The guardian map left its undeployed guardian one chance in a
hundred to step aside from the tank, since the engine lets a soldier step aside when a roll
from 0 to 99 comes up no higher than the map's setting, which was 0; -1 rules it out. And a
comment on the chrono map said no script can order a deploy, though `OrderDeploy` does.

**The fourth review**, at `c28cebe`, required changes: two blocking findings and six further
ones. All are fixed or answered in part 3, with a new case for each fix that a map can show,
and each case was shown to fail without its fix ("Verification").

Blocking:

1. **The two gates the third review's report called untestable could be tested, and one was
   wrong.** A script can hold a drone from the end of the tick it lands in, and order a
   teleport by the order's name, through the actor's public `ResolveOrder`. Holding the drone
   there showed that `Infest` dropped the attack of a drone held as it would go in, so one that
   holds its fire stayed beside its vehicle for good, against D-051. `Infest` now hands such a
   drone its attack back, which waits for the hold's end; new drone case `held-before-entry`,
   whose drone, once let go, leaps after a tank that drove off meanwhile and goes in.
   `OrderTeleport`, a script function of ours, orders a teleport as a player's queued order
   does; new chrono case `held-no-teleport`.
2. **A hold outlived a change of hands.** A building captured while held went on being erased,
   even by the beams of the side that captured it. Every beam now lets go of a unit that
   changes hands, and the unit's progress goes back to zero, and a held building can't be
   captured at all, as the lint checks (D-052). New chrono cases `held-changes-hands` and
   `held-not-captured`.

Further findings:

- **Patch 0013's header and D-055 said a turn held a queued deploy back only if the unit had to
  turn.** The turn held back any deploy with a facing, since it waits while movement is paused
  even when the unit already faces that way. D-055 also claimed more than the patch does: a
  transform waits only in a vehicle, behind its turn, while a construction yard's queued
  undeploy is dropped when it comes up during the hold. Both now say so.
- **This report said more than was so in three places**: that the review ran twice; that a held
  unit's orders wait, though D-052 lists exceptions; and that D-052 covers Yuri's psychic wave,
  which only the design note does. They're corrected.
- **A hit could hold for a legionnaire that had died after firing it**, as the warhead doesn't
  check its firer. `ErasureProgress.Hold` now asks whether the firer can still hold, with unit
  tests.
- **The window's lag was undocumented.** A legionnaire that only stops firing holds its target
  until the window of its last hit ends, up to two reloads later, since the target learns of a
  beam only from the beam's hits. The design note and `Erasable`'s comment say so.
- **A vehicle could step aside from a crush one time in a hundred**: the vehicles' template set
  the chance to 0, which the engine reads as one in a hundred, as I had found for the guardian
  map's soldier while fixing the third review's findings. It is -1 now. The setting came with
  M3a.
- **The dolphin and the giant squid aren't erasable**, as upstream builds them apart from
  `^Ship`. The design note says so, and M5's faithfulness pass checks whether the original's
  beam holds them.

Fixing these, I found that a construction yard whose undeploy began before the hold leaves as a
vehicle that no beam holds, as a sale begun then still refunds; D-052 says so. And one comment
line of part 3's rules ran past 120 columns.

**The fifth review**, at `8ac2c49`, required changes: one blocking finding and five further
ones. It found the fourth review's fixes sound. All are fixed or answered in part 3, with a new
case for each fix that a map can show, and each case was shown to fail without its fix
("Verification").

Blocking:

1. **A charge on a held building went off once the hold ended**, though the design note said it
   fizzled and this report said it needed no gate. The engine's charge does kill only a
   building that damage can reach, but it keeps a charge whose delay ran out while damage
   couldn't reach the building, unless the charge's trait grants a condition, which ours
   doesn't, and sets it off on the first tick after the hold. The hold now disables a
   building's charge trait, which stops a charge's delay with it: a charge planted before the
   hold waits for its end, and none can be planted during it, as the lint checks (D-052). The
   chrono map has no room left for another lane, so a new map, `chrono-hold`, loads its rules
   and weapons, and its cases `held-not-charged` and `held-charge-waits` show both.

Further findings:

- **A beam whose legionnaire changed hands held on** until its window ended, up to two reloads
  later, and could go on erasing its target for the legionnaire's new side. Each beam now
  records its firer as a target, which turns invalid once the firer changes hands, and a hit
  the firer lands for its new owner is a new beam (D-052); new case `firer-changes-hands`, and
  unit tests.
- **A unit whose rules leave the frozen condition empty would have stopped the game once let
  go**: `Erasable` revoked a condition it had never granted, which the engine refuses with an
  exception. It now revokes only a condition it granted. No rules of ours leave the condition
  empty; the new case `conditionless-hold` gives a tank an `Erasable` whose condition is empty,
  sees it drive on while held, lets it go unharmed and then erases it.
- **A comment on the drone's entry** left out that the entry drops the orders queued behind the
  attack; it says so now.
- **Some of this report's numbers were stale**: the cases the map runs passed, the NUnit tests
  and the count of reviews. They're corrected, and the delegation counts are recomputed with
  them.
- **The importer's `Warpable` row.** The review suggested saying which units the row affects in
  Wenbo's rules. The report says what the importer does and leaves out what his files hold, and
  the row's unit tests show what it removes.

**The sixth review**, of the fifth review's fixes, approved: it found every fix sound and
nothing blocking, checked each new case against the engine, and made four further points, taken
up in the last commits:

- **The comment of `conditionless-hold` claimed more than the case shows.** It said the second
  beam kept the case from passing without a hold, but the second beam shows only that a beam
  can hold a tank of this kind. A hold that grants nothing leaves nothing to see, so the case
  catches its regression through the engine's exception at the release, as its break showed;
  the comment says so now.
- **The map runs' pass counts were older than the maps.** The report now names each map with
  its count at the last commit.
- **The size and delegation counts were ten lines behind the last commit**; they're recounted.
- **C# line coverage is still not measured** ("Known gaps"): a collector is a package to
  download, which is Wenbo's call.

## Delegation

185 runs went to the three Macs' local models for M3c, from reading the engine for its design
to proofreading this report:

- Qwen4 35B-A3B with a 131K context on this MacBook Pro: 35;
- Qwen4 35B-A3B with 8K on the second MacBook Pro: 82;
- Gemma 4 26B with 8K on the Mac mini: 68.

The first 37, which read the engine for the design while M3b was under way, ran on the old
runner; the other 148 on the new one (`tools/llm/continuation.py`, in a PR of its own), at the
highest effort each model offers.

What they did:

- **Research, 51.** Summaries of the engine's code and of upstream's units, two of them of
  upstream's mind control for M4's plan (0671, 0672). Every fact the design uses was checked
  against the source first; besides the three wrong summaries M3b's report names, Gemma's
  summary of the leap attack (0553) missed that the leaper lands on the cell its target stood
  on when the leap began.
- **Critiques of the design, 3.** They added nine cases to the design note's draft (0584 to
  0586).
- **Drafts, 48.** The C# behind the stubs and its unit tests, both units' rules, the importer's
  rows, test-map cases and the countries map, and for the reviews' fixes the lint's new checks
  and their tests, ten drafts of held cases, two of the drone's cases and the condition check's
  counts.
- **Bug hunts and checks, 51.** In the traits, the warhead, the lint, the engine patches, the
  chrono miner's changes, the script functions and the test maps' cases.
- **Proofreading, 16.** Of the design note, the decision records, new comments, this report's
  review sections and the first two PRs' descriptions.
- **This report, 16.** Two rounds of "What was built", one of the M4 plan, and thirteen
  proofreads of its parts.

**In commits: 85 tasks**, named by `Delegated-To` trailers; a task that fed more than one
commit counts once, with the outcome of its newest commit. Their outcomes: 5 accepted as
drafted (bug hunts and checks that found nothing), 57 edited, 14 rewritten and 9 rejected.
Three took two rounds, the rest one. By machine:

- the 131K slot's 20: 1 accepted, 14 edited, 2 rewritten and 3 rejected;
- the second MacBook Pro's 45: 38 edited, 3 rewritten and 4 rejected;
- the Mac mini's 20: 4 accepted, 5 edited, 9 rewritten and 2 rejected.

Every line kept from a draft was reviewed, built and tested first.

**Share.** 37% of M3c's counted code lines (1,529 of 4,109) and 42% of its test lines (356 of
852) started as a local model's draft, as measured by `tools/llm/delegation_share.py`, which
blames each line on the commit that last changed it. Both are below the 70% target, for these
reasons:

- **The test maps' scripts**, 2,152 of the code lines, came out at 38%. Gemma's drafts of whole
  cases misused the test helpers and were rewritten, and the cases that the breaks and the
  reviews led to are mostly mine.
- **`rules/frozen.yaml`**, at 10%, was written trait by trait as the lint reported each one,
  and the maps' own rules and `map.yaml` files, at 1% or less but for the countries map's, were
  written with their cases.
- **The core tests are mine**, as CLAUDE.md asks: `ErasureProgress`'s, at 4%.
- **The fixes** that the breaks and the reviews led to are mostly mine, in part 2's C# and its
  tests; part 3, the independent reviews' fixes, came to 21% (290 of 1,350 code lines), and the
  fifth review's fixes alone to 26% (76 of 295), all of it in the new map's cases.

Where the drafts held, the share was high: `ConditionImplication` 96%, `WithTranslucency` 86%,
the importer 72%, `ErasureProgress` 59%, `CheckFrozenActors` 55%.

**Failure patterns**, most frequent first:

1. **Bug hunts that were wrong.** Of 51 hunts and checks, two findings were used: the 131K slot
   saw that the lint let a frozen unit keep a target type that some temporal weapon aims at
   though another weapon aims at it too (0629), and MBP2 listed the ways the engine drops a
   repair order, which went into the script function's description (0673). A third, wrong, led
   to a check worth having: MBP2 thought the tank might shoot held-not-crushed's soldier, which
   it can't while it holds fire, and the case now checks that the tank and nothing else killed
   him (0686). Of the review's other hunts, the 131K slot's took a disposed leaper for a live
   one (0683) and a granted condition for one that returns nothing (0687); later, it misread
   the release helper, an idle unit's queued order and the token that revoking a condition
   returns (0725), and MBP2 missed that a drone's renewed attack queues a new entry (0726). The
   others found nothing, or made claims that didn't hold up against the code or a run of the
   map. MBP2's hunt in the drone's traits (0650b) named seven defects, giving its answer twice
   with a stray "none" between, and none held; Gemma's last hunt in the test maps took the
   cases' deliberate orders for dropped ones (0662). Its check of the remade conditionless case
   saw, as the sixth review did, that the case would pass if the first beam never held (0757),
   but also claimed that the second beam could fall out of range, which an attack order rules
   out.
2. **Test-map drafts that were rewritten.** Five of Gemma's drafts of whole cases were
   rewritten (0621, 0622, 0623, 0626, 0628). Three misused the test helpers, one of them
   passing a function for a case's name and calling a transport order my spec misnamed. MBP2's
   countries script raced the build queues in both of its rounds (0653). Tasks of one case each
   came back usable and were edited (0655, 0656), and so did MBP2's cases for the fifth
   review's map, two to a task, though one stopped the tank where its case needed the
   legionnaire stopped, and one checked the charge too soon after the hold for the delay it
   then had (0748, 0749). The first review's held cases came back unusable too: MBP2's put the
   drone beyond a leap from its tank or too close to catch in the air (0676, 0677), and two of
   Gemma's three waited out a hold window that killing the legionnaire had already ended, while
   the third set itself up outside its case and left its soldier and tank free to fire (0678 to
   0680). The 131K slot's chrono miner cases held the miner again the tick after letting it go,
   so that held-harvest could never pass (0700).
3. **Runs that ended with a diagnostic.** Eighteen ended with the new runner's diagnostic
   instead of an answer, and none passed off an empty or cut answer as finished. Thirteen
   answers didn't take the form the check asked for: eight bug hunts' and five proofreads'. The
   five proofreads' findings were used all the same, from their last pass (0657, 0667, 0669,
   0707, 0759), and so were the 131K slot's five answers on the hold's tokens, which found
   nothing wrong (0752); those two missed the form only by capitals where it asked for lower
   case, and by blank lines between an answer's lines. The 131K slot's answers once began by
   restating the task and once set a space before the colon the form asks for (0683, 0687).
   Five outgrew an 8K window: two test-map drafts, each made again on the 131K slot (0624b,
   0701), and three bug hunts (0641, 0660, 0684).
4. **Drafts against the wrong interface.** Two traits implemented only the generic
   `IRulesetLoaded`, which the engine never calls (0594, 0597), one looked up a trait's info as
   a trait (0594), and a test passed strings for tuples and didn't compile (0603). Each was
   fixed in review.
5. **Runs refused for memory.** The second MacBook Pro's memory guard refused a bug hunt while
   a second model, not ours, was loaded beside its own (0663); the runner took it for a full
   window and gave up at once. The hunt ran on the Mac mini instead, and the runner's PR now
   waits for the memory to come back. It did so for the last proofread (0688), which waited
   twenty minutes while another model, loaded on demand beside ours, kept the guard shut, and
   then ran.

## Known gaps

- **Effects.** Nothing is drawn over an infested vehicle, and an erased unit leaves without an
  effect of its own; both wait for the art import. An erased building still shakes the screen
  as a destroyed one does.
- **Veterancy and the beam.** A veteran legionnaire's firepower doesn't speed an erase; only
  the elite beam does, as the original's rules give it (D-048).
- **The drone's first tick.** A drone that has landed stands on its cell for one tick before it
  is inside the vehicle (D-047); one a beam holds in that tick stays out and goes in once let
  go (D-051). No map can time a hold that begins in the tick a chrono miner's jump is decided;
  the jump drops itself when it comes up during the hold.
- **A held building's work goes on.** Its production, power, support powers and repairs carry
  on while a beam holds it; nothing we have read says the original stops them, and M5's
  fidelity pass compares (D-052).
- **A charge planted before a hold** waits for the hold's end and goes off after it, and none
  can be planted during it; whether the original's charge waits too is unchecked (D-052).
- **Orders around a hold.** A deploy ordered while a unit is held is dropped rather than kept,
  a teleport ordered with Alt while the unit is held becomes a walk once the hold ends, and a
  sale begun just before the hold still refunds, as a construction yard whose undeploy began
  then still leaves as a vehicle (D-052); one whose undeploy comes up during the hold drops it
  (D-055). Yuri's deploy, from upstream's code, keeps an order given while he is held and
  deploys him once let go.
- **The window's lag.** A legionnaire that only stops firing, as one ordered to move does,
  holds its target until the window of its last hit ends, up to two reloads later; whether the
  original lets go at once is unchecked.
- **The dolphin and the giant squid** aren't erasable, as upstream builds them apart from
  `^Ship`; M5's faithfulness pass checks whether the original's beam holds them.
- **An infested MCV that deploys** disposes of its drone with it, as the engine disposes of a
  vehicle that transforms; whether the original lets the drone out is unchecked.
- **Single pauses.** Rules that leave only one of a held unit's attack and turret unpaused are
  caught by the lint, not by a map: either pause alone still stops the unit firing
  ("Verification").
- **The countries' breaks** cover Germany's and Iraq's specials and Korea's plane. The other
  seven specials are checked only by their passing cases.
- **The skirmish** is dry land, so the legionnaire never meets a submarine there; the AI's
  picks are partly random, so a skirmish may field neither unit.
- **Test maps run on OpenGL**, the fallback, as M3a's and M3b's do. The screenshots are
  Metal's.
- **C# coverage** isn't measured: the SDK has no collector, and adding one needs a download.

## Pull requests

M3c goes up as three stacked PRs, since its review's fixes would have taken part 2 past
CLAUDE.md's 3,000 lines. The counts are changed lines, added plus removed, from
`git diff --numstat`; the test maps' generated `map.bin` files are left out.

| PR | Branch → base | Commits | Code, tests, test maps and rules | Docs |
|----|---------------|---------|----------------------------------|------|
| Part 1 | `m3c-1-traits-and-rules` → `main` | 12, `ec63288` to `17634d2` | 2,526: C# 956, C# tests 693, YAML and strings 431, Python 248, Python tests 168, TOML 30 | 412 |
| Part 2 | `m3c-2-test-maps` → `m3c-1-traits-and-rules` | 25, `158be4a` to `567c3d0` | 2,548: Lua 1,928, YAML and strings 358, C# tests 206, C# 50, `.luacheckrc` 6 | 69 |
| Part 3 | `m3c-units-on-units` → `m3c-2-test-maps` | 38, `a2b5c10` to this report's | 2,298: Lua 1,202, C# tests 360, C# 344, YAML and strings 219, engine patches 155, `.luacheckrc` 13, their README 5 | 373, and this report |

Part 1 holds the design note, the C# of both units with its unit tests, their rules, the
importer's new rows and the script function that sends a vehicle to be repaired; no test map
uses them yet. Part 2 adds the test maps and what they, the breaks and the reviews before the
first independent review led to: the drone obeying an order given during its leap and coming
out a tick after its vehicle dies, the warhead holding the actor it was aimed at, a frozen unit
keeping only the target types that no other weapon hits, and the legionnaire picking its own
targets; then the AI's lists. Part 3 holds the fixes for the independent reviews' findings: the
leap's claim and engine patch 0009, what a hold stops and engine patches 0010 to 0013, the
lint's new checks, the bite, the parachute, the condition check's counts, the drone held as it
would go in, the unit that changes hands while held, the charge on a held building, the beam
whose firer changes hands, the script function `OrderTeleport`, their cases on the drone's, the
legionnaire's two and M3a's maps, and the docs. The fixes in parts 2 and 3 change part 1's
traits and rules, so the three parts are meant to be merged together, in order.

## Next: M4 plan

M4 is the Yuri side: forty rows of FEATURES.md and the mechanics PLAN.md lists for them. The
bullets below group those rows by the mechanic each needs, so that rows sharing a mechanic
share a bullet; they are in the order the groups wait on one another, except the last, which
adds no mechanic and so waits on nothing.

- **Mind control** (`MIND`, `YAPSYT`, `YAPPET`, `PsychicDominatorSpecial`): controllers take
  units from their owner, up to a capacity their rules set, and the Mastermind's rules harm it
  by how many units it holds; the tower is a defence that controls from where it stands; the
  power takes the units in an area at once, and the special is that same effect.

- **Slave miner** (`SMIN`, `SLAV`, `YAREFN`): a harvester that deploys into a refinery, owns
  slaves that gather ore for it and respawns them when they die, frees them when the miner
  itself dies, and whose deployed form is the refinery row.

- **The grinder** (`YAGRND`): units go in and credits come out of it.

- **Cloning vats** (`NACLON`): a copy of each trained infantry comes out of it; upstream
  already has an actor with this ID, so the row is a check rather than new work.

- **Bio reactor** (`YAPOWR`): a power plant that takes infantry into it and gives extra power
  for them.

- **Psychic reveal** (`NAPSIS`, `PsychicRevealSpecial`): a psychic sensor reveals attack
  orders, and the special does an area reveal as a power; upstream already has an actor with
  the sensor's ID.

- **Genetic mutation** (`YAGNTC`, `GeneticConverterSpecial`): infantry in an area are turned
  into melee units, and the special is the same conversion over an area.

- **Brute melee** (`BRUTE`): an infantry that fights by closing and hitting. Its own note says
  genetic mutation makes it too, so it waits on the group above.

- **Virus cloud** (`VIRUS`): a sniper whose kills leave a poison cloud behind them.

- **Gattling spin-up** (`YTNK`, `YAGGUN`): the weapon's rate of fire rises while it fires; the
  tank and the defence share this one mechanic, so they are designed together.

- **Magnetron lift and drag** (`TELE`): a tractor beam lifts vehicles and drags them.

- **Berserk gas** (`CAOS`): deploys a gas that makes units attack anything.

- **Floating Disc drain** (`DISK`): a hover craft that drains power and money.

- **Submarine cruise missile** (`BSUB`, `CMISL`): a cloaked submarine launches cruise missile
  actors, and the missile actor is its own row because only the submarine launches it.

- **Dog from a captured barracks** (`YDOG`, `YADOG`): a dog that comes out of a captured enemy
  barracks, one row for a Soviet barracks and one for an Allied one.

- **Tank bunker** (`NATBNK`): a vehicle enters it, gains armour inside it and fires out of it.

- **The initiate's weapons** (`INIT`): a short-range psychic weapon, and the same row also
  carries a garrison weapon.

- **No new mechanic** (`YURI`, `YURIPR`, `YuriCountry`, `YENGINEER`, `LTNK`, `PCV`, `YACNST`,
  `YAWEAP`, `YAYARD`, `YATECH`, `YABRCK`, `GAFWLL`, `YHVR`): the side and its country entry, an
  engineer as the Soviet one, a light tank that needs nothing new, an MCV that deploys into the
  construction yard, the construction yard, factory, naval yard, barracks, tech centre (which
  its note says carries the shield power) and wall, an amphibious hover transport, and two rows
  whose notes name only the side move and what already exists upstream.

What waits on what. Mind control waits on nothing and comes first, as PLAN.md says, which
orders the mechanics by how many units depend on them; of these rows only `YURI` and `YURIPR`
wait on it, since their notes check that mind control exists upstream, and the transport case
is settled once there for every passenger rather than again with `YHVR`. The economy waits on
nothing either but comes second for the reason PLAN.md gives; nothing outside its own group
names slaves, because `SMIN` deploys into `YAREFN`, which is in it, so no later group waits on
the slave miner. Berserk gas does not wait on mind control: its note says the gas makes units
attack anything rather than obeying a controller, though its design note reads mind control's
for what a controlled unit already does. The three powers sit in three different groups, and
the screenshots M4's acceptance asks for, of each superweapon and of mind control at work, are
taken together at the end.

M4 goes up in seven parts, each a branch and a PR of about 3,000 changed lines of code or
fewer, stacked on the one before; `m4a-mind-control` stands on M3c's last part until M3c is
merged.

- **M4a: mind control** (large). The mind control group alone, four rows and one mechanic, with
  the transport case PLAN.md says it settles: what becomes of a controlled transport's
  passengers, which the engine hands over with the transport and which M3b left as it is for
  every passenger. It stands alone because the parts after it lean on it wherever their test
  maps control a unit.

- **M4b: the economy** (medium). Slave miner and grinder, four rows in two groups. PLAN.md puts
  the economy second; the grinder is one row that waits on nothing, so it rides along and keeps
  the part under the cap.

- **M4c: the Yuri side** (small). The thirteen rows with no new mechanic: the side entry and
  its country, the buildings, the wall, the engineer, the light tank, the MCV and the hover
  transport, with the sidebar and chrome boilerplate. It is mostly YAML but goes up third,
  because the rows after it are built from its buildings and played as its side.

- **M4d: infantry** (medium). Cloning vats, bio reactor, the dogs of a captured barracks and
  the initiate's two weapons, five rows in four groups. All wait on M4c's barracks and none
  waits on another mechanic; the vats copy what the barracks trains, so they are designed
  beside it.

- **M4e: mutation, brute and reveal** (medium). Genetic mutation, brute melee and psychic
  reveal, five rows in three groups. The mutator and the reveal power both act over an area
  rather than on one target; the brute comes with the mutator that makes it; the two rows of
  the reveal group are one mechanic between them.

- **M4f: vehicles and ships** (large). Gattling spin-up on the tank and the defence, the
  tractor beam, the tank bunker, and the submarine with its missile actor, six rows in four
  groups. Each is about a vehicle or a ship: what it does while firing, what it lifts, what
  enters it and what it launches; none waits on mind control or the slaves.

- **M4g: effects left behind** (medium). Berserk gas, virus cloud and disc drain, three rows in
  three groups. Each leaves something that changes what happens around it rather than only
  hitting its target, and none of them waits on another group.

Every part is made as M3c was. A design note comes first for each mechanic in
`docs/design/<mechanic>.md`, drafted from the bullets above, with its behaviour and edge cases
and its interactions with existing traits such as Capturable and Mobile; then the interfaces as
compiling stubs; then the core tests; then the implementation delegated in tasks of one to
three files. A unit's YAML comes once its traits exist, and the sidebar and chrome boilerplate
is written with M4c. Each mechanic gets a test map with a case per edge case, and each case is
checked against a break of what it tests; each part runs the checks that exist by then, so a
regression shows up in the part that caused it.

M4's acceptance is checked at the end of M4g: every Yuri row of FEATURES.md ✅ with a test map;
a skirmish of Yuri against Allied and Yuri against Soviet with AI on all sides that runs thirty
minutes without exceptions; and screenshots of each superweapon and of mind control at work.
