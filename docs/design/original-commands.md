# The original's commands (M11h)

Wenbo's word of 25 December asks for every feature and action of the original. An audit against the original found
commands that the engine lacks or gives other keys. This note covers them. Where the original's behaviour comes from
public references (its manual's key list as community pages give it), the note says so: Wenbo's folder holds no
keyboard settings, and the original keeps its default keys inside its program.

## What the engine already has

- **Follow** is the engine's Guard: a unit follows the friendly unit it is sent to and fights on the way.
- **Waypoint mode** is the engine's Queue Orders button: while it is on, every order is queued, as with Shift held.
- **Select by type, select all, centre on base, the last event, beacons, sell, repair, control groups** exist and only
  need the original's keys.

## What M11h builds

### The original's key layout, with the engine's as a choice

`mods/yr/hotkeys.yaml` gives the original's keys as the defaults, overriding the engine's definitions of the same
names, so the hotkeys panel's Reset returns a key to the original's. Where the original binds a key that the engine
uses for something it has no key for (the mute, the harvesters' cycle, the first four production slots), that
engine command loses its key, so that no two commands share one.

`mods/yr/hotkey-layouts.yaml` lists, for every command whose key the original's layout changes, the engine's own key.
A dropdown in the hotkeys panel, **Key layout: Original / OpenRA**, sets those keys through the engine's
`HotkeyManager.Set`, which saves only keys that differ from the default; Original sets them back to the defaults. The
dropdown shows OpenRA while every listed key has the engine's value, Original while every one has its default, and
Custom otherwise. No new setting is stored: the chosen layout is the keys themselves.

Rejected: keeping the engine's keys as the defaults and writing the original's into the settings on the first start
(Reset would undo the original's layout, and the game would write settings unasked); a scheme setting beside the
keys (two sources of truth that can disagree).

### Next and previous unit

Two hotkeys, N and M in the original's layout, select the local player's next or previous unit, alone, and centre the
view on it, as the engine's cycle of harvesters does for harvesters. A unit is an actor the player owns that is in
the world, selectable and not a building. The order is the actors' ids, so it is the same every time; the next unit
is the first with an id above the highest id selected, wrapping round, and the previous one the last below the
lowest. The choice is a pure function with unit tests; the logic around it reads the world. It runs on a key press,
never per tick.

### Guard area

The original's G has each selected unit guard the area where it stands: it attacks enemies that come near, follows one
a little beyond, and walks back to its post. A guard destination (the original's modified click) has it walk to a
place and guard that. `AreaGuard`, a trait on the player's units, resolves the order `AreaGuard`: it takes the target
cell as its post, moves there, and sets the unit to attack anything in range. Like the missions' area guard, it calls
the unit back once it follows an enemy farther than its guard range and a leash, and walks it home when it stands
idle away from its post. The guard ends with any other order, which gives the unit back the stance it had.

The missions' posture (`MissionPosture`) does the same for the computer's houses but only in a mission. The two share
the measures in a small static class, `GuardPost` (the guard range, whether the unit is attacking, whether it has
followed too far), not a trait: a mission's posture also deals with teams, slaves and hunts, which a player's guard
doesn't. A key, G in the original's layout, gives the order at each unit's own cell; the command bar gets no new
button, as the original's had none.

Rejected: the engine's Guard on a cell (it guards actors only and follows them); a stance (the original's area guard
is an order that ends with the next, and it walks home, which no stance does).

### Waypoint loops

In waypoint mode the original closes a path into a loop when the player clicks its first waypoint again, and the
units go round it until given another order. This rests on the Tiberian Sun and Red Alert 2 manuals' description as
it is commonly given; the community pages reached for M11h don't spell it out.

`WaypointLoop`, a trait on mobile units, remembers the cells of the move orders a unit is given queued after one
that isn't. Its order targeter offers `LoopWaypoints` above the engine's move, with the move's cursor, when the order is
queued, the unit has at least two such cells, and the target is the first. On that order the unit loops: whenever it
falls idle it queues the moves through its cells again. Any order that isn't queued ends the loop and forgets the
cells. The cells are a list of `CPos`, so the loop is the same on every machine.

The original's Z is held while clicking and released to start; the engine's Queue Orders button is a switch. Z in the
original's layout presses the button, and pressing it again, or Escape, ends the mode. The units set off at the first
click rather than at the release.

## Not built

- **A building's power switch.** The original Red Alert 2 has none: Tiberian Sun's was taken out, and only the Ares
  extension brought it back (its documentation says so). The plan's third item goes.
- **The original's modified clicks for attack move and guard destination** stay the engine's (A then a click, and
  Ctrl for force fire), apart from the guard destination's order, which a script or a later binding can give.

## Tests

- NUnit: the next and previous unit's choice; the waypoint loop's choice of when a click closes the path.
- `original-commands`, a test map: selected units are given each command through its key, as the original's
  layout binds it (`InterfaceSteps`' `key` steps, so it is drawn), and the script checks what they do: the next and
  previous unit selected and centred, a unit on guard that chases an enemy and comes back, a follower that follows, a
  path closed into a loop that the units go round twice.
- A headless check that the original's layout binds no key twice in one context, and that the OpenRA layout gives
  back the engine's keys.
