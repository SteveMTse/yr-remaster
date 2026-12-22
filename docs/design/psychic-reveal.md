# M4e — the psychic sensor and the psychic reveal

The psychic sensor (`napsis`) is the Yuri side's radar: it gives its owner the `radar`
prerequisite, which the side's battle lab asks for, so until now no Yuri player could build
one (M4c's report), and while powered the radar map. It also shows its owner what enemy
units near it have been ordered to attack. Its power, the psychic reveal, lifts the shroud
from an area for a while. This note fixes the approach, the interfaces and the tests before
any of it is built.

Sources: ModEnc's pages on `PsychicDetectionRadius`, `SensorArray`, `SensorsSight` and
`PsychicRevealRadius`, which describe the original engine; upstream's rules and the
engine's source, read in the mod's files; Wenbo's files, through the importers, for every
number. Which buildings the sensor asks for, and whether its power needs power, are checked
against his rules before commit (D-080). No number, name or prerequisite from his files is
typed here.

## What the original does (ModEnc)

- A building with `PsychicDetectionRadius` shows its owner, as a dashed line in a house's
  colour, each enemy unit within that many cells that is about to attack, joined to what it
  attacks. An enemy nuclear missile aimed within that reach also plays a warning animation
  at its target.
- A building that is a `SensorArray` sees cloaked units within `SensorsSight` cells.
- The psychic reveal superweapon reveals the area within `[CombatDamage]
  PsychicRevealRadius` cells of its target.

## What upstream does

- **Radar.** Upstream's Soviet radar, `naradr`, grants `radar`, gives its owner the radar
  map while it has power (`ProvidesRadar: RequiresCondition: !lowpower`), and a spy who
  enters it resets its owner's map (`InfiltrateForExploration`). Our rules give it the spy
  plane, whose camera, `camera.spyplane`, is upstream's `CAMERA` for 150 ticks.
- **Sensor.** Upstream's `napsis` is a Soviet building of the Support queue that sees
  cloaked units within six cells (`DetectCloaked`, drawn by `RenderDetectionCircle`), with
  a spinning dish that stops without power.
- **Order lines.** `DrawLineToTarget` shows a unit's order lines to its owner and allies,
  solid, from each activity's `TargetLineNodes` (`DrawLineToTarget.cs:68` to `:80`,
  `Activity.cs:261`). An attack activity yields a node, in its attack trait's
  `TargetLineColor`, only for an order: one a unit takes up on its own passes no colour and
  draws no line (`Attack.cs:271` to `:275`, `AttackFollow.cs:433` to `:441`,
  `AutoTarget.cs:326`). `TargetLineRenderable` draws only solid lines.
- **Spawning an actor by power.** `SpawnActorPower` creates its actor at the target cell for
  the power's owner, removes it after `LifeTime` ticks, and lets its owner aim under the
  shroud (`SpawnActorPower.cs:28` to `:95`).

## Behaviour

### The sensor (`napsis`)

It moves to the Yuri side (D-093): it is built in the Building queue, its prerequisites
written by hand after upstream's radar's pattern and checked privately (D-080), which
replace upstream's Soviet ones. It grants `radar` and its own name, gives the radar map
while powered, and a spy who enters it resets its owner's map, all as `naradr` does; its
crew are initiates. It keeps upstream's detection of cloaked units, whose reach now comes
from the importer (a row on `SensorsSight`), and its sight, power, cost, health and armour
come from the importer as before.

`RevealsAttackOrders` (D-094): while the sensor has power, its owner, the owner's allies and
observers see a dashed line from each enemy unit within the trait's `Range` (the importer's,
from `PsychicDetectionRadius`) to the target of each attack order it is carrying out, drawn
in the colour of the unit's owner. A unit within range is one whose centre lies within the
range, wherever its target is. The trait shows orders, not targets a unit takes up on its
own: those draw no order line, and a unit that fires at what comes near has no intent to
reveal. The lines are drawn with the annotations, as the engine draws a selected unit's
order lines, in the screen's pixels and after the shroud, so a sensor shows an attack its
owner can't see.

### The psychic reveal

`SpawnActorPower` on the sensor (D-095): aimed at any cell, under the shroud or not, it
places `camera.psychicreveal` there for its owner. The camera inherits upstream's `CAMERA`,
reveals the area within the importer's radius, and is removed after 150 ticks, as the spy
plane's is. The power's charge time and name come from the importer; its charge goes on
whether or not the sensor has power, as the spy plane's does. Its icon is the original's
sidebar image. The ring of a move order flashes at its target, as at the target of the RA
mod's sonar pulse: the engine asks each such power for an effect.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| A Yuri player builds the sensor | It may, and then the battle lab | Prerequisites; `radar` | `sensor-unlocks-lab` |
| A Soviet player | May build it no more | Upstream's prerequisites replaced | `soviet-refused` |
| The sensor has power | Radar map, and attack orders shown | `ProvidesRadar`, `RevealsAttackOrders` | `reveals-orders`, for the orders; no script can ask whether a player has the radar map, which the screenshots show |
| It loses power | Neither, until power returns; the battle lab stays open to its owner, as with every radar of the mod | `RequiresCondition: !lowpower`; the `radar` prerequisite has no such condition | `needs-power`, for the orders |
| An enemy unit ordered to attack, in range | Its order is shown | `TargetLineNodes` | `reveals-orders` |
| One out of range, or an ally's, or the owner's own | Not shown | Range; relationship | `reveals-orders` |
| An enemy unit that takes up a target on its own | Not shown | No order line | `ignores-own-targets` |
| An enemy unit ordered to capture its target or plant a charge on it | Not shown, though its line may share an attack's colour | `Enter` activities skipped | `ignores-charges`, `ignores-captures` |
| An enemy harvester gathering ore in range, armed as the war miner is | Not shown, though its line shares an attack's colour | Its harvest skipped (`FindAndDeliverResources`) | `ignores-harvesting` |
| An enemy unit in range that the sensor's owner can't see, under the shroud or the fog, or cloaked beyond the sensor's detection | Its order is shown, its line starting where the unit stands | The lines are drawn with the annotations, after the shroud: the sensor sees past its owner's sight | `reveals-unseen`, for the shroud |
| An enemy unit dies, or leaves range | Its line goes | Gathered afresh each tick | `reveals-orders`, for a death; a unit that leaves range is one out of it at the next look |
| The game is paused, and an order it still carries out, such as a support power's, kills an attacker or its target | That line goes at once; the others stay | A paused game draws without ticking, so each line asks again whether both units live | none: a paused game runs no script; tried by hand |
| The sensor is captured | Its new owner gets the radar, the lines for its own enemies and the power | Owner read as the orders are gathered, each tick; `SupportPowerManager` | `captured-sensor` |
| A spy enters it | Its owner's map resets, and the spy's owner sees what it showed | `InfiltrateForExploration` | `spy-resets-map` |
| The reveal is used under the shroud | The area appears for its owner, then is shrouded or fogged again as the map's settings say | The camera | `reveal-lifts-shroud` |
| The sensor dies while the camera stands | The camera stays its time | It is an actor of its own | `reveal-outlives-sensor` |
| An enemy nuclear missile aimed near it | Every player hears that it was launched, sensor or not | `announcements.md` | none |

## Alternatives

- **Showing every order line of enemy units in range**, moves included. The original shows
  attacks only. Rejected.
- **Showing what each enemy unit in range aims at, ordered or not**, from its attack traits.
  The engine exposes a frontal attacker's target only through its order line, so this would
  need an engine patch, to show more than the original's intent. Rejected.
- **A new power for the reveal.** `SpawnActorPower` with a camera does all of it, as the spy
  plane's camera does. Rejected.

## Interfaces

```csharp
// OpenRA.Mods.YR/Traits/RevealsAttackOrders.cs
[Desc("Shows the owner and its allies the attack orders of enemy units within range, as dashed lines from each unit to",
	"its target in its owner's colour (D-094).")]
public sealed class RevealsAttackOrdersInfo : ConditionalTraitInfo
{
	[Desc("How far from the actor a unit may stand to have its attack orders shown.")]
	public readonly WDist Range = WDist.FromCells(10);

	[Desc("The width of the lines, in pixels.")]
	public readonly int LineWidth = 1;

	[Desc("The width of the mark at each line's target end, in pixels.")]
	public readonly int MarkerWidth = 2;

	[Desc("The length of each dash, and of each gap between two, in pixels.")]
	public readonly int DashLength = 6;
}

public sealed class RevealsAttackOrders : ConditionalTrait<RevealsAttackOrdersInfo>, IRenderAnnotations
{
	// Adds the enemy units within range carrying out attack orders, each with an order's target, while enabled:
	// what the lines show, and what the scripting property reads.
	public void CollectOrders(Actor self, List<(Actor Attacker, Target Target)> orders);
}

// OpenRA.Mods.YR/Graphics/DashedLineRenderable.cs
// A class, as the engine's TargetLineRenderable is; one buffer of dashes serves every line, since only the main
// thread renders.
public sealed class DashedLineRenderable : IRenderable, IFinalizedRenderable
{
	public DashedLineRenderable(WPos from, WPos to, Color color, int width, int markerWidth, int dashLength);
}

// OpenRA.Mods.YR/Graphics/Dashes.cs: pure logic, unit-tested.
// The dashes along a line from one point to another: start and end of each, the last cut at the end. A dash of
// no length, or a gap shorter than none, is refused. With bounds, only the dashes that touch the rectangle, each whole.
public static class Dashes
{
	public static void Along(float2 from, float2 to, float dash, float gap, List<(float2 Start, float2 End)> dashes,
		Rectangle? bounds = null);
}

// OpenRA.Mods.YR/Scripting/RevealsAttackOrdersProperties.cs
// RevealedAttackers: the enemy units whose attack orders the sensor shows its owner, for the test map.

// OpenRA.Mods.YR/Scripting/ClickOrderProperties.cs
// ClickOn(target): gives the actor the order of a player's click on the target, with its order line (D-097).

// OpenRA.Mods.YR/Scripting/ExplorationProperties.cs
// HasExplored(cell): whether the player has explored the cell, for the test map.
```

Rules: `napsis` and `camera.psychicreveal` in `rules/yuri-structures.yaml`, the first out
of `rules/soviet-structures.yaml`; the reveal's icon in `sequences/misc.yaml`.

Importer rows, in blocks of M4e's: `[[actor]]` rows from `PsychicDetectionRadius` to
`RevealsAttackOrders.Range` and, for buildings only, from `SensorsSight` to
`DetectCloaked.Range`, as a unit's sensors need a flag of their own that no row reads yet; a
`[[general]]` row from `[CombatDamage] PsychicRevealRadius` to the camera's sight, with the
two keys D-096 adds to the kind: `section` and `actor`; `SpawnActorPower` in the
`[[support_power]]` rows' lists.

## Test maps

`psychic-reveal`: keeps the fog and the shroud, as the spy plane's map does, so the script
can tell what Tester sees. Tester, a Yuri player, builds and places a sensor as a player
does; the units, gunners of the map's own whose guns reach two cells, hold their fire and
take their orders as a player's clicks give them, through the new scripting method `ClickOn`
(D-097), since a script's `Attack` draws no order line, while the map's hunter, a gunner
too, fires at will, an enemy war miner harvests a patch of ore the map lays within the
sensor's reach, an enemy SEAL sets out to plant a charge on Tester's yard, and an enemy
raider, a gunner to which the map gives the traits that capture, sets out to capture it. For
`reveals-unseen` a second sensor stands far from Tester's base, and an enemy gunner within
the sensor's reach but beyond its sight attacks a neutral one: the
script checks that the sensor shows the attack and that Tester never discovers the gunner.
Its rules pin the sensor's range, sight and power, the reveal's charge and radius, and the
plants' power, values that differ from the import's, and keep the slaves of Tester's
refinery to gems, which the map has none of, so that they leave the miner's ore alone. A
case per row of the table above that has one, each shown to fail under a break of its rule,
or of the trait's code where no rule decides, as for a charge, a capture and a harvester's
rounds; M4e's report lists them, with the few that only the engine's code decides. The
reveal's two cases come after the sensor's own, the one that needs the reveal's camera only
to stand before the one that needs the camera to see, so that a break of either fails its own
case first, and the spy's comes last, since it needs ground the reveal has shown.

## Open questions

- Whose colour the original's lines take: the attacking unit's owner's, or the sensor's
  owner's. Ours take the attacker's, which tells the viewer whose attack it is.
- Whether the original shows the attack of a unit whose target, not the unit, is within
  range: ours goes by where the unit stands.
