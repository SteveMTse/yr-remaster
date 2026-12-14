# M3b — Yuri's Revenge Allied and Soviet additions, part b (spawned actors): report

**Branch:** `m3b-spawned-actors` (on `main`), opened as two stacked PRs ·
**Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-14

## Summary

M3b is the second of M3's three parts: items 10 and 11 of `docs/design/m3-yr-allied-soviet.md`,
designed in `docs/design/m3b-spawned-actors.md`. It brings in the three Soviet units whose
weapons are actors of their own:

- **the V3 launcher.** Its rocket rests on the rail, tilts up and flies an arc to where its
  target stood, and anti-air can shoot it down on the way;
- **the dreadnought.** Its missiles fly the same way, each from a place of its own on the
  deck, whichever way the ship faces;
- **Boris.** At a building, his designator calls a team of strike planes from the map's
  edge, one team per recharge.

Three pieces of C# carry them, with no engine patch:

- a missile is an actor with a small positioning trait of its own, and flies the engine's
  arc in integer arithmetic (D-043);
- a launcher trait, built on upstream ra2's spawner, launches the missiles on its armament's
  attack (D-044);
- a trait on Boris sends the team, placed with the engine's air-strike arithmetic (D-045).

Each unit has a self-checking test map, Boris two of his own and a case on M3a's `fortress`
map, and each map was shown to fail when a feature it checks is broken: 33 breaks of the rules
and of our C#, every one caught
("Verification"). One was caught only after the break itself was corrected, and one only once
its case was played under fog, on Boris's second map. A case that failed now and then led to a
fix in the strike plane's rules: it could hover, as every aircraft in upstream's rules can, and
a team that came in range of its target while still outside the map hovered there for good
(D-046).

The importer brings in from Wenbo's files:

- the rockets' flight, strength and warheads;
- the launchers' loads, rebuild times and launch cycles;
- Boris's team, plane type and recharge, rookie and elite.

A new tool floods a rectangle of a map with water, which gives the dreadnought's test map its
sea. The skirmish AI's build lists name all three units. Three 20-minute skirmishes between AIs
were played: after the second review's fixes, when this report was first written, and on the
rules as they now stand. In the first the AIs fielded up to nine V3s at once but no Boris, who
needs a battle lab and has a small share of the lists; in the second a Boris but no V3; in the
third up to two V3s and no Boris. The AI's picks are partly random. The skirmish map is all dry
land, where no AI can build the dreadnought.

**Size.** M3b is 5,969 changed lines besides this report: 5,482 of code, tests, test maps and
rules, more than half of them tests and test maps, and 487 of docs. It goes up as two stacked
PRs of 2,734 and 3,533 lines ("Pull requests"). Those add up to 298 more than the whole, since
a line that part 1 adds and part 2 changes again counts in both. With M3a's 10,400, M3 is
already past twice PLAN.md's estimate, with M3c still to come: see "Next".

## Acceptance

PLAN.md checks M3's acceptance at the end of M3c. M3b's share of it:

| Criterion | M3b |
|-----------|-----|
| Every M3 row in FEATURES.md ✅ with a test map | ✅ for M3b's six rows: `V3` and `V3ROCKET` (test map `v3`), `DRED` and `DMISL` (`dreadnought`), `BORIS` (`boris`, `boris-fog`, `fortress`) and `BPLN` (`boris`, `boris-fog`) |
| `make check` and `make test` pass | ✅ at the last commit, with the real import and with the placeholder import that CI uses ("Checks") |
| A full skirmish, AIs on both sides, runs 20 minutes without exceptions | ✅ for M3b: the AIs played twenty minutes without an exception at the last commit, as they had after the second review's fixes |

## What was built

| Item | What it is | Where |
|------|------------|-------|
| V3 launcher and rocket | Ordered to attack, the launcher stops, turns to face its target and launches its rocket, which rests on the rail, tilts up and flies an arc to where the target stood at launch. The launcher rebuilds its rocket and launches again while the order lasts. Anti-air can shoot the rocket down: it bursts in the air and harms nothing | `mods/yr/rules/soviet-vehicles.yaml`, `mods/yr/weapons/missiles.yaml` |
| Dreadnought and missile | The same flight for the ship's missiles, each launched from a place of its own on the deck, whatever way the ship faces | `mods/yr/rules/soviet-naval.yaml`, `mods/yr/weapons/missiles.yaml` |
| Boris and his strike planes | A hero with a rifle who, like Tanya, can't be mind-controlled, and fires out of a battle fortress or arms an IFV as she does. At a building he aims a designator instead, and a team of jets sets out from beyond the map's edge, attacks the building until their ammunition runs out and leaves the way it came. A new team waits for the recharge, and an elite Boris calls the elite team | `mods/yr/rules/soviet-infantry.yaml`, `open-topped.yaml`, `allied-vehicles.yaml`, `aircraft.yaml`, `mods/yr/weapons/` |
| Missiles as actors | A missile is an actor with a small positioning trait of its own, `BallisticMissile`: it occupies no cells but is in the world's maps, so warheads and anti-air find it, the radar shows it where it is, and its orientation carries its pitch, so its body is drawn tilted. `BallisticArc` computes the engine's arc and its slope in integers, and `BallisticFlight` rests, tilts and flies the missile to the target position, leaving the world before its warheads fire (D-043) | `OpenRA.Mods.YR/Traits/BallisticMissile.cs`, `OpenRA.Mods.YR/BallisticArc.cs`, `OpenRA.Mods.YR/Activities/BallisticFlight.cs` |
| Launchers | `MissileSpawnerParent` builds on upstream ra2's spawner. On each attack of its armament it launches a missile from that missile's own place aboard, sounding the weapon's report, and it rebuilds each place on its own timer. The armament pauses while no missile is aboard, which keeps the attack order going. Both launchers hold still while a missile rests and tilts on them, and are drawn without their missiles while none is aboard. Both launchers attack with `AttackFrontal`: the engine's `AttackOmni` drops its target once every armament is paused (D-044) | `OpenRA.Mods.YR/Traits/MissileSpawnerParent.cs` |
| Air strikes | `AirstrikeOnAttack` sends the team when the designator fires and its recharge is over, a recharge Boris's ranks share. `StrikeTeam` places the team beyond the map's edge with arithmetic copied from the engine's air strike, whose own method needs a support power (D-045). Each plane may rearm at no building, and `AirstrikeAttack` has it attack, as a forced attack would, until its ammunition runs out or its side takes the target; then it flies off the map. `ArmamentNamesCheck` refuses rules that name an armament the actor lacks, for this trait and the launcher's | `OpenRA.Mods.YR/Traits/AirstrikeOnAttack.cs`, `OpenRA.Mods.YR/Activities/AirstrikeAttack.cs`, `OpenRA.Mods.YR/StrikeTeam.cs`, `OpenRA.Mods.YR/Traits/ArmamentNamesCheck.cs` |
| Test maps' helpers | `TestMap.Poll` checks a condition at an interval until it holds or a limit runs out, and `TestMap.WaitFor` polls once a second and fails the case if the time runs out. The wait for a support power's charge now uses them | `mods/yr/scripts/test-map.lua` |
| Flooded test map | A tool that floods a rectangle of upstream's blank map with open water, so the dreadnought's test map has its sea without a map editor | `tools/testmaps/flood_map.py` |
| The AI | Its build lists name the V3, the dreadnought and Boris, its naval squads take the dreadnought, and its squads leave out the missiles and strike planes, which take no orders | `mods/yr/rules/ai.yaml` |
| Importers | The rockets' flight and strength, from keys named with each rocket's prefix in the original's general section, and their warheads; the launchers' missiles, rebuild time and launch cycle; Boris's team, plane type and recharge, rookie and elite | `tools/import/`, `tests/tools/` |

## Verification

**Test maps.** Each map plays itself and prints a verdict per case
(`tools/testmaps/run_test_map.py <map>`). The last column lists 33 breaks: 18 of the rules,
each made for one run, most as a rules file after the map's own, and 15 of our C#, each patched
into the source and built for its runs. The C# break that keeps missiles aboard alive was
played on both launchers' maps. Every break failed first the case that should catch it, and
each was undone afterwards. The breaks were played as their cases were written, and after the
reviews' fixes those of the cases the fixes added or reworked were played again: the breaks of
`one-team-per-recharge`, `forced-neutral`, `promoted-recharge`, `target-destroyed` and both of
the V3's `holds-still` were caught again. That of `target-captured` was not, which the
paragraph after the table explains. After the third review the dreadnought's `holds-still` was
reworked, and its two new breaks were caught. After the fourth review the `boris` map gained
`mind-control-immune` and the `fortress` map `boris-fires-out`, and after the fifth `boris`
gained `arms-ifv`; all three new breaks were caught. After the sixth, `arms-ifv` gained its
check of the hero's weapon, whose break was caught too.

| Map | Cases | Breaks that fail it |
|-----|-------|---------------------|
| `v3` | faces, launches, reloads, elite, holds-still, killed-aboard, killed-after-launch, captured-aboard, in-flight-owner, target-gone, target-moved | a firing arc of the whole circle (faces); no rebuild (reloads); the rookie weapon at the top rank (elite); no pause while the rocket stands on the launcher, and a launcher freed in the tick its rocket leaves (holds-still); a rocket aboard that survives its launcher (killed-aboard); a rocket lost with its launcher after the launch (killed-after-launch); a rocket aboard that keeps its owner (captured-aboard); a rocket in flight that follows its launcher's owner (in-flight-owner); a rocket lost with its dead target (target-gone); a rocket that chases its target (target-moved) |
| `dreadnought` | two-places, omni, reloads, holds-still, sunk-aboard, shot-down | both missiles at one place (two-places); no firing arc (omni); no rebuild (reloads); no pause while the missiles stand on the deck, a ship freed in the tick its last missile leaves, and one freed when its first missile leaves (holds-still); missiles aboard that survive the ship (sunk-aboard); a missile that can't be targeted (shot-down) |
| `boris` | mind-control-immune, arms-ifv, calls-team, one-team-per-recharge, boris-killed, boris-handed-over, plane-shot-down, target-destroyed, target-captured, forced-neutral, promoted-recharge, elite-team, near-edge | a Boris mind control can take (mind-control-immune); an IFV that takes nothing from Boris and fires its own missiles, and one that takes the sniper's weapon from him (arms-ifv); no air strike (calls-team); no recharge (one-team-per-recharge); a team that dies with Boris (boris-killed); a team that follows Boris's owner (boris-handed-over); a team that turns back when it loses a plane (plane-shot-down); a team that circles its destroyed target (target-destroyed); planes held to their own rules (forced-neutral); a recharge per rank (promoted-recharge); the rookie's team at the top rank (elite-team); strike planes that hover (near-edge). target-captured's break is caught only under fog, on `boris-fog` |
| `boris-fog` | struck-under-fog, captured-under-fog | planes that strike a building their side captured (captured-under-fog); struck-under-fog is the control, with no break of its own |
| `fortress` | boris-fires-out, M3b's one case on M3a's map | a Boris with no weapon to fire out of a transport (boris-fires-out) |
| `skirmish` | plays | (its one case is the runner's own check for a crash or an exception) |

**One case couldn't fail in the open.** Replayed after the second review's fix, the break of
`target-captured`, planes that strike a building their side captured, passed the case: planes
attacking a building in view drop it when it changes hands, whatever our rule says. Under fog
they hold the building as last seen and fly on to it, and only the rule spares it, so the case
is played again under fog on a map of its own, `boris-fog`. A spotter of Tester's shows him the
power plant and is removed, then Boris, too far off to see it himself, is ordered to mark it
with force, the only way a unit fires at a building it can't see. Its first runs passed with
the break too: Boris saw the building from where he stood, so it was never under fog. With his
sight narrowed by the map's rules, `captured-under-fog` failed with the break and passed
without it. Each case also shows that the building is under fog when it matters: once the team
has set out, Boris is ordered to attack it again without force, an order he can carry
out only on a building in view: he must have dropped it by the time the case lets Tester see
the building, or the case fails. `struck-under-fog` is the control. It is played alike, except
that where the other case hands Tester the building, a second spotter shows it to him. Either
way the planes' target becomes the building as it now is, and here they strike it: so the
sparing in `captured-under-fog` is the strike's rule at work, and not planes that give up a
building once it comes into view. `target-captured` stays on the `boris` map as a check of what
the player sees, and its header now says it can't catch the rule's break. The helpers both maps
share moved to a script of their own, and the `boris` map's cases passed again.

**A case that failed now and then.** The `boris` map failed now and then, with a team that
never left. Upstream ra2's aircraft template lets every aircraft hover, and the strike plane
inherited that. A hovering attack stops once its target is in range, and an aircraft won't fire
from outside the map, so a team in range of a building near the edge it came in from stopped
outside the map and stayed there, its missiles unfired. The team's heading was picked at
random, so only some runs sent a team that way. The strike plane no longer hovers: its attack
runs fly over the target and fire from inside the map (D-046). The strike maps' rules now pin
the team's heading, so each case's team comes in from the same side every run, and the `boris`
map's new `near-edge` case marks a building on the map's last rows on that side. With the plane
hovering again, `near-edge` failed in the first run; with the fix, the `boris` map passed all
11 of its cases in three runs out of three, and `boris-fog` passed both of its own.

One break needed a second try. The first break of plane-shot-down turned the team back when it
lost a plane by sending the planes off the map with no destination, which flies them straight
on. In its one run the case passed, most likely because that run's heading, random in each
game, carried them over the building and they fired on it in passing; a diagnostic run of the
same break failed the case. Sent back the way they came instead, the team failed
plane-shot-down in all three runs. The test was right; the break was too weak.

The rules breaks of the dreadnought's and Boris's maps were played again after the maps' last
values were set, and all seven were caught again. One of those runs crashed in Apple's OpenGL
driver while the mod loaded, before any case ran, and was played again. Boris's four were
played once more after his strike plane became a jet (D-046), and all four were caught.

**Checks**, all at the last commit:

- `make` and `make check`: zero warnings.
- `make test`, with the real import and with the placeholder import that CI uses: the
  mod's 111 NUnit tests, the Metal renderer's 125 and its 223 Swift tests
  pass in both, and the YAML check it runs reports nothing.
- luacheck: every test map and test script, no warnings.
- shellcheck, on the scripts CI checks: no warnings.
- ruff, ruff format and mypy `--strict` on `tools/`.
- pytest: 1,397 passed, 1 skipped.
- Line coverage: `tools/` 99% (18 of 4,128 statements missed), `tools/import/` 99.7% (7 of
  2,564). C# coverage isn't measured,
  as in M3a: the SDK has no collector.

**Screenshots** are the game's own frames, saved by `CaptureFrames` from a replay of each map
played back under Metal. They hold the original game's art, so they stay in
`build/screens/m3b/` and are never committed:

  - `v3/tick-90.png`: the launcher at a halt, its rocket raised on the rail; `v3/tick-110.png`:
    the rocket climbing on its arc, the launcher drawn without one;
  - `dreadnought/tick-100.png`: the ship on the flooded strip with a missile on its deck and
    the other launched;
  - `boris/tick-250.png`: Boris's strike team, three planes, over the building he marked as it
    explodes.

## Independent review

The `code-reviewer` subagent reviewed the branch's whole diff at 60bd2ac, with a fresh
context. Its verdict was **changes required**: three blocking defects, all in the new traits
and their rules, and eight further findings. All are fixed in the seven commits from
`5284d47` to `00b4596`, each with a test map case or a unit test where one could fail.

Blocking:

1. **A forced mark trapped the planes.** Boris may be forced to mark a building that isn't an
   enemy's, but his planes attacked it under their own rules, so they could never fire and
   circled it forever. They now attack as a forced attack would: the designator fires only at
   what its owner may attack. New case `forced-neutral`.
2. **A promotion brought a second team at once.** Boris has an air strike per rank, and each
   kept its own recharge. A team now starts the recharge of all of them. New case
   `promoted-recharge`.
3. **Every launch was silent.** The engine's armament sounds a weapon's report only as it
   fires the weapon's projectile, and the launch weapon has none. The launcher now sounds the
   report at each launch.

Further findings:

- **Two cases checked less than they claimed.** `killed-aboard` and `sunk-aboard` promised to
  catch an air burst, but a missile aboard is out of the world, where the burst never fires.
  The design note now says what they check: no missile enters the world.
  `target-destroyed` caught the planes leaving with empty guns, since they had spent their
  missiles by the time the building fell. The building now falls as the team sets out, and the
  case fails if any plane fired first.
- **The dreadnought sailed off from under its missiles.** It moved while they rested and
  tilted on the deck, leaving them over the water. It now holds still as the V3 does. New case
  `holds-still` on both launchers' maps, which also catches a launcher that turns.
- **Missiles weren't on the radar**, though the design note and D-043 said they were. They now
  are, as the original's are, shown where they are.
- **The importers' note lacked M3b's rows.** Added, with the reach of two of them: the
  importer's minimum range and ammunition rows apply to every weapon and actor with those keys,
  not to M3b's alone ("Known gaps").
- **Rules checks.** Both traits that act on named armaments now refuse a name that is no
  armament of the actor, and an empty list of launch places is shown to be refused, by the
  engine's field loader. Each has a unit test.
- **Sync.** The launcher's rebuild and launching timers decide when it reloads and may move
  again, so they are now in the sync hash.
- **Wording.** `BallisticMissile`'s speeds now say they are over the ground.
- **Size.** "Pull requests" states what the line counts include.

A second review, of the branch with those fixes, approved it and raised six smaller points.
All are answered:

1. **A strike fell on a building its own side had captured.** The planes attack as a forced
   attack would (fix 1 above), and a forced attack goes on whoever the target comes to belong
   to. `AirstrikeAttack`, a new activity, now ends a plane's attack once the target leaves the
   relationships the mark was made under, so an enemy's building that Boris's side captures
   before the team arrives is spared. New case `target-captured`, and a unit test of the rule.
   The new case moved the later cases by a minute, and `promoted-recharge` failed: two earlier
   cases left their Boris on a forced order, so each called a new team whenever his recharge
   ran out, and one came during the watch. Every strike case now stops its Boris once his team
   has set out.
2. **The launcher was freed a tick before its missile left the rail.** Its countdown ran from
   the launch, whichever phase of the tick the launch came in. It is now freed by world tick,
   in the tick the missile first moves; `holds-still` looks every tick and fails if the
   launcher stirs in that same tick.
3. **The importer took a launch pitch of straight up**, which the trait refuses at load. It
   now refuses it at import, naming the value.
4. **`target-destroyed`'s comment counted the planes' missiles**, a number the importer sets.
   It now says only that their missiles are spent.
5. **The launch's sound has no automatic check:** a test map can't hear. "Known gaps" says how
   it was checked.
6. **Nits.** The launcher named `ISync`, which its base gives it already; a test helper's
   parameter was never passed; paragraphs of the design note ran past its width; and
   the launch's sound was said to play as the missile leaves, when it plays at the launch. All
   fixed. `TimersHash` stays public: the engine's own sync members are, and a private one
   would be reported as unused (IDE0051).

The fixes for 1 and 2 were checked against breaks that undo them ("Verification").

A third review, of the branch at `1775ac9` with both reviews' fixes, would merge the code and
required one change, to how the PRs describe themselves, with nine smaller points:

- **Blocking: the parts' descriptions didn't match their commits.** Part 1 holds the design
  note, both mechanics' C# as first written and the importer's rows, and no rules or test maps;
  part 2 holds the units' rules, art, AI lists and test maps, and the reviews' fixes. The
  descriptions were rewritten, and the fourth review found that they still said more than the
  commits do (below).
- **D-043 promised that M4's Boomer reuses both missile traits**, which is M4's to decide.
  D-043 and M3's design note now leave it to M4. Four other places in the notes said more or
  less than the code: the importer's pitch row now says that a launch pitch of straight up is
  refused too, and the M3b note says that the report sounds at the launch, gives Boris his
  three armaments and lists the missile's `INotifyCreated`.
- **`holds-still` watched the dreadnought too briefly.** It looked for a fixed time once both
  missiles were on the deck, well inside their rest and tilt, so the case passed a ship freed
  by its first missile. It now records when each missile leaves the deck, as the V3's map
  does, and fails if the ship stirs before the later one has left. Two breaks of the spawner
  fail it, each with its own message.
- **The rules accepted a strike plane without `AttackAircraft`**, and the game crashed at its
  first strike. The rules check now refuses it, with a unit test.
- **The air strike's Desc didn't say when the planes spare their target**, which a player sees;
  only a comment in another file did. Now it does.
- **A disabled launcher keeps its loaded condition.** The review asked for it to be revoked, so
  that an armament paused only on it stops firing shots that launch nothing. But the rules draw
  the missile under that condition, and a disabled spawner keeps its missiles aboard: revoked,
  it would draw a loaded launcher empty. Its Desc and the design note now say that rules which
  disable the spawner must also pause the armament on whatever disables it. No rules disable it
  today.
- **The launch pitch's default was unexplained.** Its Desc now says why it is half a right
  angle: midway between level and straight up. The pitch's conversion test now takes a less
  round example.
- **The flare's reload and range** are now marked as placeholders, which the import replaces.
- **The strike maps said a team enters the map** when it is called, but it joins the world
  beyond the map's edge. Their headers and the shared helpers' comments now say that it sets
  out, and two of `boris-fog`'s comments that read two ways were reworded. The fourth review
  found the comments and names this missed (below).
- **`killed-aboard` and `sunk-aboard` show only that no missile enters the world.** "Known
  gaps" says so.

It also asked for STATUS.md and this report before the PRs. It found the simulation code
deterministic and free of allocations per tick, a test-map case for every edge case in the
design note, and no original game data or numbers committed.

A fourth review, of the branch at `cb3058a` with the third review's fixes and this report,
found those fixes sound and their tests able to fail, and the report's figures right. It
required three changes:

1. **Boris could be mind-controlled.** The original makes him immune, as it makes Tanya, whom
   upstream's rules already spare, but his rules gave him the target type that mind control
   fires at. They no longer do. The `boris` map's new first case, `mind-control-immune`, orders
   an enemy Yuri to take Boris while a second takes a GI placed as Boris is, and fails if Boris
   changes hands. `boris-controlled`, which handed Boris to Enemy as a mind controller would,
   is now `boris-handed-over`: a mission's script may still hand him over, and his team must
   keep its owner.
2. **A count from Wenbo's files.** This report and the message of the first review's fix to the
   strike said how many missiles a strike plane carries, a number the importer reads from his
   files, which the third review had missed. Both now say only that the planes had spent their
   missiles. The branch was not yet pushed, so that message was rewritten, which gave every
   later commit a new hash; this report uses the new ones.
3. **The parts' descriptions still said more than their commits.** Part 2 adds C# of its own,
   the strike's sparing rule and the armament names' check, each with tests, and two of its
   fixes are shown by unit tests rather than by test maps. "Pull requests" and "What was built"
   now say so.

Its other points:

- **Boris as a passenger.** In the original he fires out of the battle fortress and arms the
  IFV with the hero's weapon, as Tanya does, and his rules gave him neither. They now do. The
  `fortress` map's new `boris-fires-out` has him board beside the psi commando, holding his
  fire on the way in, and fails unless the enemy engineer dies while he is aboard. No map
  checks the weapon an IFV takes from any passenger ("Known gaps").
- **The launch's report** was said here to sound as each missile leaves; it sounds at each
  launch.
- **The strike maps still said "enters" and "arrived"** in nine comments and in the helper that
  waits for a team, with its time limit and failure message. All now say that the team sets
  out.
- **"Every commit was built and tested on its own"** wasn't yet true while the third review's
  runs went on. They all passed, and so did those of the commits added since.
- **The launch pitch's default** was said to sit midway between the two ends of what the field
  allows, but the field refuses straight up. The sentence now says only that it is midway
  between level and straight up.
- **D-044 and D-045 lagged behind the code:** the launching condition holds the dreadnought
  too, and the planes fly `AirstrikeAttack`. Both now say so, and D-043's last line, which ran
  past the file's width, is wrapped.
- **The delegation tallies** count a task that fed several commits once, with the outcome of
  its newest commit. "Delegation" now says so.

Beyond its points, the unit tests that load a trait's fields from rules text now share one
helper, `TraitYaml`, in place of the copies two of them had.

A fifth review, of the five commits after `cb3058a` and this report's edits since, found the
code sound. Boris no longer inherits the one template that gave him mind control's target type,
as upstream's Tanya doesn't. His open-topped armaments fire his own rifle's weapons and count
as his shots, so the air strike, which answers only its designator, can't be called from inside
a transport. D-043 to D-045 now match the code, and `TraitYaml` replaces every hand-built
loader in the tests. Both new cases failed on their breaks and passed at the last commit, as
did `boris-fog` and a twenty-minute AI skirmish, and luacheck was clean. The commit and line
counts in "Pull requests" matched `git diff --numstat`, and the delegation tallies matched the
commits' trailers. It required two changes, both to this report's text:

1. **The size figures** in "Summary" predated the five commits and contradicted "Pull
   requests". They are now counted at the last commit.
2. **"Failure patterns"** still counted 20 runs on the new runner and two diagnostics, where
   "Delegation" gives 23 runs and a third diagnostic (0618). It now gives 23 and three, and
   lists 0618's two false defects among the reviews that were wrong.

Its other points:

- **The count was still in the history.** This report's first commit was made before the
  fourth review's fix to its text, so it still said how many missiles a strike plane
  carries. That commit was rewritten too, before any push, and the five after it with it;
  this report gives their new hashes.
- **Six test lines past 120 columns**, which the shared helper's calls had made too long, now
  give one trait per line, and the `fortress` map's three long verdicts build their text
  first.
- **The design note** gave Boris three armaments. He has five, the two that fire out of
  open-topped transports included.
- **No case for the IFV, and no word on a transport that is mind-controlled.** The `boris`
  map's new `arms-ifv` puts Boris aboard an IFV beside an enemy tank, which the IFV's own
  missiles would hit and the hero's weapon can't, then brings in an enemy engineer. The case
  fails if the tank is hurt or the engineer lives, and it failed with Boris taken out of the
  IFV's modes. A transport that is mind-controlled hands its passengers to the controller,
  Boris too, as the engine does for every passenger; the design note and "Known gaps" now say
  so.
- **STATUS.md** was written before PRs #3 to #18 merged. It now starts from `main`.
- **Task 0599's drafts** were kept only in a scratch folder, so the share's command gave 54%
  for the code where this report said 57%. They are saved with the others now, and the
  share below is measured at the last commit.
- **Wording:** "Acceptance" now lists `fortress` among Boris's maps, the strike cases stop
  Boris once his team "has set out", the Summary names the third skirmish, and `TraitYaml`'s
  summary no longer sets armaments apart from trait infos.

The review asked about a skirmish that stopped logging at 01:20 with no verdict. It was one of
mine, started without the longer time limit a twenty-minute game needs, so the runner stopped
it at its default ten minutes, with no exception logged. Started again at 01:25 with that
limit, it is the third skirmish.

A sixth review, of the whole branch with this report, required two changes, both to the
history rather than the code:

1. **The count was still in an early commit.** A comment on the `boris` map, in the commit that
   strikes what Boris was forced to mark (`659f6d8`), still said how many missiles a strike
   plane fires. That commit and the 33 after it were rewritten before any push. The comment now
   speaks of a plane's missiles without a number. That commit and the six after it, up to the
   importer's pitch check (`fbc5d10`), differ from their old versions by that one line, and
   every tree from the next commit on is the same as before. This report gives the new hashes.
2. **M3c's branch still held the old commits**, since it was started on part 2 before the
   rewrite: the count is in the `boris` map's comment in seven of them, and in the old report
   that every tree from that report's commit to the branch's head holds. None of it is ever
   pushed: once both of M3b's parts are merged, only M3c's own 22 commits are replayed onto
   `main`, and the result is searched for the count before any push. "Next" and STATUS.md said
   it was stacked on M3b's last part; they now say this.

Its other points:

- **Task 0604**, the proofreading pass over the fourth review's changes, was named in this
  report but in no commit's trailer. The same rewrite gave the commit it fed its
  `Delegated-To` trailer.
- **The sizes** in "Summary" added up to more than M3b's whole, since a line that part 1 adds
  and part 2 changes again counts in both. "Summary" now says so, and gives the figures
  unrounded.
- **The share** was said to reach the target for the tests "when rounded". "Delegation" now
  says plainly that M3b fell short of it.
- **`arms-ifv` couldn't tell the hero's weapon from the sniper's**, since both spare vehicles
  and hit infantry. The `boris` map's weapons now give the two different damage against an
  engineer, and the case fails unless the IFV's first hit on the engineer is the hero's. It
  failed with Boris given the sniper's mode, as it did with Boris taken out of the IFV's
  modes. The subject of the commit that added the case no longer says it shows the hero's
  weapon.
- **What becomes of a controlled transport's passengers** was handed to M4 only in the design
  note. PLAN.md's M4 now lists it, and the design note's row points there.
- **Wording:** "Summary" now names M3a's `fortress` map among the maps with a case for Boris.

A seventh review, of the branch with the sixth review's changes, approved it with nothing
blocking. Its summary: the rewrite is exact, and the count is gone from everything that will be
pushed; the new `arms-ifv` check is correct and robust; every figure in this report matches
git; and the risk left lies outside these PRs, in M3c's local branch, which must be replayed
onto `main` with only its own commits before any push. Its six points, all on accuracy and
wording, are taken:

- **A message no longer matched its commit.** The commit that spares a building its own side
  captured (`60ceaef`) said its comment stopped counting on the number of missiles a plane
  carries. Since the sixth review's rewrite, no version of the comment counts on it, and the
  commit only rewords it; its message now says so. That commit and the 29 after it were
  replayed before any push, each with its tree unchanged but for this report's copies, which
  give the new hashes.
- **The first review's fixes** were said to be nine commits on top of `60bd2ac`. They are the
  seven from `5284d47` to `00b4596`; the two before them answer no finding.
- **M3c's branch** holds the count in more than one commit. The sixth review's item 2 now says
  where, and how the branch goes up.
- **STATUS.md's tasks for M3c** were all unticked, though M3c's branch has the design, the
  importer, the traits and both test maps. They now tick those, and add two tasks M3c's work
  has since turned up: the AI's lists and a test map for the countries.
- **The share of test lines** read 70% in its bullet. It reads 69.7% there too.
- **Wording:** `arms-ifv`'s comment on the damage it tells apart, and the `boris` map's weapons
  file.

## Delegation

242 runs went to the three Macs' local models for M3 during M3b, besides those that built the
new runner, which its own PR counts. 107 of them were for other work: 28 for M3a, whose fixes
and report went on meanwhile, and 79 for M3c, which read the engine for its design, critiqued
and proofread the design, and drafted and checked its first code. M3c's report counts those,
and its runs since the fourth review. M3b's own 135 ran on:

- Qwen4 35B-A3B with a 131K context on this MacBook Pro: 32;
- Qwen4 35B-A3B with 8K on the second MacBook Pro: 72;
- Gemma 4 26B with 8K on the Mac mini: 31.

The first 111 ran on the old runner, at high reasoning effort, and the last 24 on the new one
(`tools/llm/continuation.py`, in a PR of its own), at the highest effort each model offers
("Failure patterns").

Where they went:

- **In commits: 75 tasks**, named by 87 `Delegated-To` trailers, since nine tasks fed more
  than one commit. Such a task counts once, with the outcome of its newest commit: 0576, for
  one, was rejected in one commit, accepted in the next and edited in the last, and counts as
  edited. Their outcomes: 7 accepted as drafted, 41 edited, 2 rewritten and 25
  rejected. 55 took one round, 17 two and 3 three. By machine:
  - the 131K slot's 20: 17 edited, 2 rewritten and 1 rejected;
  - the second MacBook Pro's 37: 6 accepted, 23 edited and 8 rejected;
  - the Mac mini's 18: 1 accepted, 1 edited and 16 rejected, 14 of those for running out of
    tokens and two for findings that misread the code.

  Every accepted line was reviewed, built and tested first, and the test maps' cases were
  checked against breaks of what they test ("Verification").
- **In this report: 19 runs**, named in its own commits. The 131K slot drafted two of its
  sections, "What was built" and "Next", and 17 proofreading passes read it: 13 on the second
  MacBook Pro; 3 on the Mac mini, of which one ran out of tokens (0443) and one ended with a
  diagnostic (0511); and one on the 131K slot, over the fourth review's changes, which found a
  sentence that contradicted two others (0604). The second MacBook Pro's last pass, over the
  fifth review's changes (0631), made six points, and each led to a change: a sentence on the
  skirmishes that was hard to follow, size figures that didn't add up, parts that added up to
  more than the whole, a pronoun with no clear subject, shares that didn't say of what, and a
  trait named only by what it does. Its rewordings of two of them were wrong, so I wrote every
  change myself.
- **In no commit: 41 runs.**
  - 22 summarised the engine's and upstream's code for the design note; 2 of them ran out
    of tokens (0357, 0376).
  - 3 were the first rounds of tasks whose later rounds are named (0342, 0372, 0398).
  - 8 reviewed code. Six gave no verdict: four ran out of tokens on 8K (0382, 0425, 0482,
    0485), and two on the 131K slot stopped with reasoning but no answer, after 17,679 and
    64,516 tokens (0352, 0411). The seventh (0487) named two defects in the fixes for the first
    review. One was a break of ours, left in the copy it was sent while the breaks played, and
    it was right to call it a defect. The other, an empty list of launch places, the engine's
    field loader already refuses, which a unit test now shows. The eighth (0618), on the Mac
    mini, hunted for bugs in the two cases the fourth review added for Boris. Its answer quoted
    the code in a form the runner's check of it didn't expect, so the run ended with a
    diagnostic, and the two defects it named were both false: one held that units a failed case
    leaves behind matter, though a failed case ends the run, and the other that a passenger is
    in the world.
  - 7 proofreading passes on the second MacBook Pro, over the commit messages, the test
    maps' headers and comments and part 1's description, found no error.
  - One on the Mac mini, over the third review's commit messages, ended with a diagnostic
    (0587): its answer went over the same few lines until the window was full. Three of the
    phrases it questioned did read badly, and those messages were reworded; its other points
    misread the text.

**Share.** `tools/llm/delegation_share.py a4e6f58` measures it from `git blame` and the saved
drafts:

- **55%** of the counted code lines started as a local-model draft (1,757 of 3,187);
- **69.7%** of the test lines did (572 of 821);
- together, 58%.

M3a reached 45% of its code lines and 41% of its test lines. M3b fell short of CLAUDE.md's
target of 70%: 55% of the code lines, 69.7% of the test lines (572 of 821), which only rounds
to the target, and 58% together. The design note had kept three pieces for me: the missile's
positioning trait, the spawner's launch and the strike's placement trait. In the end the
positioning trait and the flight went to the 131K slot too, from a spec that fixed their
interfaces and arithmetic, and were reviewed line by line. I wrote most of the spawner's launch
and the strike trait, the AI's lists and the reviews' fixes, and most of the Mac mini's drafts
ran out before they were done.

**Failure patterns**, most frequent first:

1. **Out of tokens on 8K, Gemma most of all.** On the old runner, 18 of the Mac mini's 24 runs
   ran out, against 12 of the second MacBook Pro's 60 and none of the 131K slot's 27, two of
   which stopped with reasoning but no answer. Gemma ran out on every proofreading pass. It
   kept going back over its own doubts until the tokens were gone, even with three lines to
   check, an instruction not to go back, and a lower temperature. It finished most of its
   summaries of code, so summaries became its work, and proofreading went to the second MacBook
   Pro. The new runner turns these failures into a checked answer or a diagnostic: a run that
   reaches its token limit before its answer is continued, its reasoning is compacted into
   notes when the window fills, and its answer is checked before it is accepted. Of M3b's 24
   runs on it, 21 gave a checked answer and three ended with a diagnostic, all Gemma's: two
   proofreading passes, 0511, and 0587, whose answer went over the same few lines until it
   filled the window, and a bug hunt, 0618, whose answer quoted the code in a form the check
   didn't expect. Of its two passes over code comments on the new runner, one found a real
   error (0559) and one misread the code (0579), so proofreading stays off the Mac mini.
2. **Reviews that were wrong.**
   - The 131K slot's review of the missile (0386) named five defects, and none held.
   - Its review of the spawner and the strike (0381) named six, and four were real.
   - A proofreading pass (0439) named a grammar mistake that wasn't one.
   - Gemma's bug hunt in the third review's fixes (0583) named two defects, and both misread
     the code: a rules check it called missing is there, and an angle it called wrong is
     right.
   - Its bug hunt in the fourth review's cases (0618) named two, and both were false: units a
     failed case leaves behind can't disturb a later case, since a failed case ends the run,
     and a passenger is out of the world, not in it.

   A review that ran out of tokens (0375) still named a real defect first: the spawner
   never restarted a place's rebuild when the place emptied other than by a launch.
3. **Summaries that misread the code.** Gemma's summaries of the engine for M3c's design
   were wrong three times: twice on how the engine's `Enter` activity ends (0533, 0536), and
   once on the conditions the legionnaire's beam grants, which it gave another unit's rules
   and the opposite effect (0539). Each was checked against the source and set aside; M3c's
   design uses only what was checked.
4. **Tests that couldn't fail, or failed for the wrong reason.** In the importer's tests
   (0394), one case lacked the trait its row needs, so it failed on the wrong error, and
   another couldn't fail at all. Both were rewritten.
5. **Prose.** Comments with a garbled clause, overlong lines or a wrong reason were
   rewritten in review (0426b, 0427b).

## Known gaps

- **Firing places.** The rocket's place on the V3 and the missiles' places on the
  dreadnought's deck are placeholders until M5 reads the original's firing positions. Of the
  dreadnought's two, the near one is mostly hidden by the hull while it rests; the far one
  shows on the bow rack.
- **Trails.** The original's art times a trail for both missiles; ours leave none yet.
- **The dreadnought in the skirmish.** The skirmish map is dry land, so no AI there can
  build the dreadnought, and its naval squads go untested until a map with water joins
  the skirmish test.
- **The AI** names the three units in its build lists, but picks them, and their targets, as it
  does any unit: of three skirmishes, the first fielded V3s but no Boris, the second a Boris
  but no V3, and the third two V3s and no Boris. Choosing them on purpose, and aiming the V3
  and Boris at buildings, is M5's.
- **A missile over the fog** can't be shot down until its owner's enemy sees it, as in
  the original (the design note's "Risks").
- **Test maps run on OpenGL**, the fallback, as M3a's do. The screenshots are Metal's.
- **The importer's minimum range and ammunition reach beyond M3b's units.** Both rows apply
  to every weapon and actor with those keys in the original's rules. Besides M3b's own, the
  minimum range now reaches upstream's destroyer, IFV, tech outpost and Grand Cannon, the
  siege chopper's landed cannon and the guardian GI's missiles; the ammunition reaches
  upstream's Osprey, Black Eagle, Harrier and the carrier's Hornets. That is the original's
  behaviour. The chopper, guardian, fortress and bunker maps passed again with the real
  import; no test map checks the upstream units with it yet.
- **The launch's sound** was checked only for errors in the game's sound log, which would
  name a missing file; nobody listened to it.
- **Missiles aboard a launcher that dies.** `killed-aboard` and `sunk-aboard` show only that no
  missile enters the world. A missile left undisposed outside the world, whose traits would
  still tick, would pass them too. Their disposal is upstream ra2's spawner's, which the third
  review read and found right.
- **The IFV's modes.** `arms-ifv` checks that an IFV takes the hero's weapon from Boris, as it
  takes Tanya's in upstream's rules, and not the sniper's. No test map checks the weapon it
  takes from any other passenger.
- **Boris in a controlled transport.** A transport that is mind-controlled hands its passengers
  to the controller, Boris too, and one unloaded while it is controlled stays the controller's
  when the control ends. That is the engine's handling of every passenger, Tanya included;
  M4 decides it for all of them along with Yuri's mind control.
- **The missiles on the radar** were checked by eye, in a replay of the V3's map: in flight,
  the rocket shows on the radar as a dot that moves toward its target, which a replay from
  before the fix lacks. No test map checks it: a script can't read the radar.

## Pull requests

M3b goes up as two stacked PRs. The counts are changed lines, added plus removed, from
`git diff --numstat`; the test maps' generated `map.bin` files are left out.

| PR | Branch → base | Commits | Code, tests, test maps and rules | Docs |
|----|---------------|---------|----------------------------------|-------------|
| Part 1 | `m3b-1-missiles` → `main` | 7, `faad7fb` to `28ac20b` | 2,442: C# 874, C# tests 514, Python 460, Python tests 419, TOML 125, Lua 50 | 292 |
| Part 2 | `m3b-spawned-actors` → `m3b-1-missiles` | 48, from `2e1ac20` to this report | 3,200: Lua 1,647, YAML and strings 803, C# 230, C# tests 203, Python tests 168, Python 131, `.luacheckrc` 12, TOML 6 | 333, and this report |

Part 1 holds the design note, the C# of both the missiles and the air strike as first written,
and the importer's new rows, each piece with its unit tests; no unit uses them yet. Part 2 adds
the units' rules, art and AI lists, their test maps, the flood tool and D-046, then the
reviews' fixes. Those also change part 1's traits and importer, and add C# of their own: the
strike's sparing rule, `AirstrikeAttack`, and the armament names' check, `ArmamentNamesCheck`,
each with its unit tests. Each fix is a commit of its own after the units, which is why the
fixes are not moved into part 1: most are shown to work by a test-map case that needs the
units, and the two that unit tests show, the importer's pitch check (`fbc5d10`) and the strike
plane's rules check (`3ffc465`), stay with the other fixes of their reviews, so that each
review's fixes read as one run of commits. So part 1's code is final only with part 2, and the
two are meant to be merged together. Every commit of both parts was built and tested on its own
in a scratch copy, as CI does.

## Next: M3c plan

M3c is items 12 and 13 of M3's design note, the units acting on units, on a branch named
`m3c-units-on-units`, which goes up on `main` once both of M3b's parts are merged. Its design
note is written, three local-model critiques of the draft added nine cases to it, and its
stubs, first tests and first drafts were under way while this part was reviewed.

- **The terror drone (`DRON`)** keeps upstream's leap at its target. A soldier dies at once; a
  vehicle takes the drone in, and the drone damages it from inside at its weapon's rate until
  the vehicle dies, a repair kills the drone, or the drone is killed. Two traits of ours,
  `InfestOnAttack` on the drone and `Infestable` on the vehicle, keep the drone out of the
  world and let it out, or kill it, as the vehicle's state calls for, each event with a
  test-map case. Romanov's Vengeance's infection (`InfectRV`, `InfectableRV`, `AttackInfectRV`)
  was read and is not ported: it drives the drone into the vehicle with the engine's `Enter`
  instead of upstream's leap, imports another mod's shared library and implements Romanov's
  Vengeance's own teleport interface, and neither lets the drone out of a vehicle that changes
  owner nor handles one that is disposed of without dying.
- **The chrono legionnaire (`CLEG`)** freezes its target and erases it once the beams that hold
  it have added up to a fixed multiple of its maximum strength; a target no beam holds any more
  is released unharmed. Romanov's Vengeance's `AffectedByTemporal` and `TemporalDamageWarhead`,
  about 170 lines, were read and are not ported: they count by hit where the original counts by
  frame, scale each hit by the warhead's versus, which ModEnc says the original ignores, and
  credit the last beam to hit. Our warhead tells a trait on its target instead, which counts
  per tick.

The part is made as M3b was: the design note, `docs/design/m3c-units-on-units.md`, with each
item's edge cases; the interfaces as compiling stubs; the core tests before the
implementation; and the implementation delegated in tasks of one to three files. Each item
gets a test map with a case per edge case, and each case is checked against a break of what it
tests.

M3's acceptance is checked at the end of M3c: every M3 row of FEATURES.md ✅ with a test map,
`make check` and `make test` clean, and a full skirmish between AIs on both sides that runs
twenty minutes without exceptions. FEATURES.md also gives M3 the countries, which upstream
already has; that check says which test covers each. Each part runs the skirmish too, so a
regression shows up in the part that caused it.

M3c goes up as stacked PRs of about 3,000 changed lines of code or fewer each, as M3a's did;
M3b's second part came to about 3,200.
