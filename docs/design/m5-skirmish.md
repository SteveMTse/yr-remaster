# Design: M5, skirmish complete and the faithfulness harness

PLAN.md's M5: the skirmish plays like the original, with every country, the tech buildings, the
superweapons' warnings, bots for every side, and a harness that shows the numbers match. M5 runs
beside M4e, M4f and M4g (D-087), so it is split into parts that land in an order that waits on M4
only at the end.

## Parts

Each part is a PR of at most about 3,000 changed lines of hand-written code, stacked on the one
before it, on `m4d-yuri-infantry` until M4d merges and on `main` after.

| Part | Branch | What | Waits on |
|---|---|---|---|
| M5a | `m5-skirmish-fidelity` | The rules diff: the engine's effective rules as JSON, the comparison with the import, the committed report without values ([fidelity-harness.md](fidelity-harness.md)) | — |
| M5b | `m5b-combat-checks` | The combat checks: a Lua duel framework, one map of at least forty duels, the expected times computed privately, verdicts in the report | M5a |
| M5c | `m5c-values`, then `m5c-countries-tech` | Two PRs. The first takes up what the rules diff leaves: what each type is and can do, the armaments, the numbers no row reads, the values kept where a section leaves the key out. The second checks every country's units and powers against its rules, diffs the prerequisites (D-080), and adds the tech buildings: oil derrick, hospital, machine shop, airport, outpost, power plant, secret lab | M5a |
| M5d | `m5d-superweapon-warnings` | The superweapons' timers, warnings and EVA notifications by string ID; the sound import the earlier parts left (mind control, the dominator, the slaves) | — |
| M5e | `m5e-bots` | Bots for the Allied and Soviet sides: difficulties, the support powers they fire, their tech buildings and country units | M5c |
| M5f | `m5f-yuri-bot-ffa` | The Yuri side's bot (the grinder, mind-control targets, the slave miners' count of D-072), the four-player game with every side, Wenbo's two skirmishes | M4e–M4g on `main` |

The order of work follows the table except that M5d's specs and drafts run on the local models
while M5a and M5b are reviewed, since nothing in it depends on them.

## What earlier milestones left to M5

Searched in `docs/` for "M5". Each item lands in the part named.

- The rules diff (M5a) compares every type's effective values with the import's, and with what the
  original reads where a section leaves a key out (D-135). So it finds a key a Yuri type keeps from
  its counterpart and a removal that reaches through the inheritance (D-083), for the keys the
  mapping's rows read. Fixes to what it finds land in the part that owns the type: M5a for the
  importer's own bugs, M5c for the values. Each value that ours keeps where the section leaves the key
  out has a private reason: M5c changes the value or confirms the reason.
- What a type is and can do: whether it can be captured, crushed, bombed or promoted, how it moves,
  what its hits do beside their damage. No row reads those keys and nothing compares them, as their
  families in `tools/fidelity/explained.toml` say. M5c pairs each key with the trait or warhead it
  stands for, and the harness compares the pairs type by type; promotion, for which upstream has one
  template, is among them.
- The rows for which the diff doesn't read a missing key: a spawner's, a controller's, a support
  power's, a factory plant's, the reactor's, a leap's, the immunity flags and a warhead's `Verses`
  ([fidelity-harness.md](fidelity-harness.md), "What it doesn't cover"). M5c gives each its default.
- The crews' pattern (D-086) has no row to compare: how many soldiers a building leaves, sold or
  destroyed, M5c works out for the three sides from the game's rules, and imports. Upstream's
  buildings free theirs only where an explosion or a bullet destroyed them, so a brute's blow, an
  initiate's fire and a mutation free none; ModEnc names no such limit, so M5c settles which blows
  do. A crew may hold a civilian technician too (ModEnc, `[General]`'s `Technician`), whom neither
  mod has.
- The prerequisites and owners of every buildable type (D-080): compared privately in M5c, and put
  right (`tech-buildings.md`, "Countries"). How the hover transport moves and where it is built is open.
- How long each type takes to build: the original works it out from the cost, `[General]`'s
  `BuildSpeed` and a type's `BuildTimeMultiplier` (M2's report, "Known gaps"). Done in
  M5c (D-144); walls, which have a factor of their own, and the shortage's size, by which the original
  slows production down step by step, are left out.
- The speed factor, ×15, is calibrated against upstream rather than derived (D-017). M5b's duels don't
  move, so M5c times drives over a known distance against the original's. Derived in M5i from the
  original's source instead (D-153).
- The land types' speeds, which the hovering units wait for: they move at upstream's hovercraft's
  (`m3a-rules.md`). Done in M5c (D-145). The robot tank's marker while it is offline is still to be made.
- The ports through which the battle bunker's garrison fires, and whether its occupants die with it
  (`m3a-rules.md`): done in M5c, with the civilian garrisons (`civilian-garrisons.md`, D-139).
- `MindControllable` on the units upstream leaves without it, and the eight open questions of
  `mind-control.md`: M5c's prerequisites pass reads the immunity flags with the rest; the open
  questions on how the game behaves are answered by play, in M5f.
- Sounds: mind control's, the dominator's warnings, the slave freed and the slave's voice
  (D-072): M5d.
- The slave miners' count for the AI (D-072), whether the AI grinds, the dominator fired by the
  bot, the stolen technology of the Yuri tech centre: M5f.
- Which transports take the slave miner (D-077), the battle fortress beside the original's
  (`m3a-rules.md`), the flights side by side (`m3b-spawned-actors.md`): play in M5f, each answer
  recorded as a decision.
- The dominator against a submarine under water: M5f's skirmish maps have water.
- FEATURES.md's other M5 rows: civilian garrisons, done in M5c (`civilian-garrisons.md`), and the
  ten types marked `check`, whose
  use by maps or missions is to be found: M5c. Its civilian structures, vehicles and people stay
  for M7 (D-133), their status naming it.
- What M5a's rules diff leaves to the parts that own the types: values the import can't apply
  because our actor lacks the trait they go to, each an entry of the private explanations that
  turns stale once fixed. M5c gives each actor the trait or records why it has none; the private
  listing names them (D-130).
- The weapons our types fire under upstream's names where the game's rules use others: the import
  matches weapons by name (`importers.md`), so such a weapon keeps upstream's values. M5c checks
  each armament against the game's, points it at a weapon of the game's name, and lists privately the
  actors and weapons of ours that no section describes.
- Numbers no mapping row reads yet that a trait, projectile or warhead of ours has a
  field for: a jumpjet's flight values (left out by D-134); those our abilities take by
  hand (deploy and cloak times, detection and gap radii, harvest and cash rates, the
  largest passenger a transport takes); a factory plant's other discounts; how fast a
  shot flies; how far a blast reaches and how it falls off (M5g,
  [blasts.md](blasts.md)); the harm a shot does on its way or leaves behind. M5c maps
  each, or gives its family in `tools/fidelity/explained.toml` the reason it stays
  hand-written.
- Which weapon a type uses against what. The original never uses a weapon against an armour that the
  weapon's warhead can't hurt, and takes the type's second weapon there (ModEnc, `Verses`,
  `Secondary`); ours fired at whatever its weapon's target types allow. Done in M5c for every type at
  once, with the brute's second blow (`weapons-by-armor.md`, D-140). Every type's armaments were compared
  with the game's: the elite weapons that nine units lacked, the chrono commando's gun, the freed
  slave's shovel, the deployed slave miner's gun, and those that three soldiers of Yuri's Revenge give an IFV are in, with the test map `armaments`; what each fires
  from inside a carrier already agreed. Left out: the waves that Yuri and his Prime give an IFV, a
  terrorist's own blast in one, the charges a hero sets on a ship, the squid's grip, and the weapon
  that a psi commando has once elite.
- Where a turret and its muzzles sit. Ours are set by eye; the game's files say it (`TurretAnimX` and
  its like, the `FLH` keys). M5c imports them.
- What the pull requests' reviews of M4 found open, for M5c: how far a type without a `GuardRange` looks
  when its weapon reaches past the original's 16 cells; deployed soldiers that vehicles don't crush
  (`DeployedCrushable`); whether a cloaked ship surfaces before it fires (`DecloakToFire`); ships'
  sensors (`Sensors`); a vehicle that a drone is in, which our tank bunker takes; a robot tank without
  its centre in the factory's exit, and a vehicle on a high bridge, which a Magnetron can't lift; a
  helicopter on the ground, the dolphin and the squid, which the chaos gas doesn't reach.
- A vehicle on ground too high to drive down from beside a building counts as next to it, as the engine
  looks at cells and not at their heights, for our tank bunker as for the engine's own `Enter`: it then
  drives down the cliff into the building. M5c has both ask for the step, as a vehicle does that leaves
  a bunker.
- A unit asked to make way can be pushed up a cliff, and doesn't come down again: the engine's `Nudge`
  and the path finder's answer for a cell beside the unit look at no heights. A vehicle that leaves a
  bunker asks the units around it, which makes it likelier. For M5c.
- What else goes wrong on a high bridge, for M5c, as the engine and upstream's layer of radiation look
  for neighbours and cells on the ground alone (D-136): a unit leaves the bridge to board a transport on
  it, and a transport does to let its passengers out; a desolator's radiation lies on the ground beneath
  and hurts nobody on the deck; and a unit's shadow falls on that ground.
- A tinted vehicle's shadow has the tint's color, the berserk red as upstream's iron curtain, since the
  engine draws a voxel's shadow with the same tint as the voxel (`ModelRenderable`). It shows most under
  a unit on a high bridge. M5c decides whether that is worth an engine patch.

## Decisions

- D-130: the committed fidelity report states no value from Wenbo's files (fidelity-harness.md).
- D-131: the effective values come from the rules as the engine loads them.
- D-132: the combat checks run on the imported rules and pin nothing; their expectations are
  computed privately.
- D-133: the skirmishes use upstream's maps; importing the original's multiplayer maps waits for
  the map importer M7 builds for the campaign.
- D-134: aircraft take their turn rate from the game's rules.
- D-135: the importer records the keys it uses, and the mapping says what a missing one means.
- D-139: a garrisoned building lets its soldiers in itself, with traits of ours on the engine's `Cargo`.
- D-140: a weapon refuses the armors that it can't harm.
- D-141: tech buildings mend from afar, and a secret lab lifts one item's requirements.
- D-142: voices and sounds come from an import of their own.
- D-143: one bot in three difficulties, with two modules of ours for the Yuri side.
- D-144: build times come from the game's rules.
- D-145: the speeds over each kind of land come from the game's rules.
- D-146: a bot aims its support powers where it has found something (engine patch 0051).
- D-147: sounds without a header in the game's archives play.
- D-148: a bot counts the slave miners that drive as refineries (engine patch 0052).

## Acceptance (PLAN.md)

- The rules diff has no unexplained mismatches: every mismatch is fixed or has a reason, a
  family of keys in `tools/fidelity/explained.toml` or a private one (D-130).
- At least forty combat checks pass within ±10 %.
- A four-player free-for-all with every side runs to its end.
- Wenbo plays two skirmishes; his notes become issues before the last PR merges.
