# Design: cheats

What a player can do to make a game easier: build at once, have every type, see the whole map, take no harm, promote
a unit, win a mission. Wenbo asked for cheats on 24 December. This note is for D-246 in [DECISIONS](../DECISIONS.md).

## What the engine has

OpenRA's developer mode, `DeveloperMode` on the player, is a set of cheats that orders turn on and off or use:
instant building, every type, building anywhere, unlimited power, instant charge, no visibility checks, cash, grown
resources, the map explored or dark again. The game menu's Debug tab gives each a checkbox or a button
(`DebugMenuLogic`), beside drawings for developers, and chat commands give the same. They work in a game with one human
player, and in one with more when its lobby turns them on. Each use is announced in the chat.

## Ours

The tab and the lobby's checkbox are called Cheats, and three cheats join the engine's:

- **God mode**: weapons do no harm to the player's units and buildings. `GodModeCheat`, on the player, is a damage
  modifier that gives nought while it is on. The engine's `Health` takes the damage modifiers of the owner's player
  actor as well as the unit's own, and takes them again as the unit changes hands, so a unit that the player takes
  over is spared and one that it loses isn't, with no trait on any unit. Order `DevGodMode` turns it on and off.
- **Promote selected**: each of the player's selected units that can rise a rank rises one. The button issues the
  engine's `DevLevelUp` to them, the order of the chat's `levelup` command, and is disabled while none of them can.
- **Win mission**: the mission ends at once, won, as its triggers would end it (`MissionGoals.End`): each required
  goal that the player has is reached, and so is each optional one that no trigger has to show reached.
  `WinMissionCheat`, on the player in missions (`campaign.yaml`), takes order `DevWinMission`. Its button shows only
  in a mission that has goals.

An order of ours does nothing unless the player's `DeveloperMode` is enabled, as with the engine's own, and its use is
announced as theirs is.

## When the cheats show

The engine enables developer mode in a game with one human, but shows its tab, and the sidebar's button that opens
it, only when the lobby's checkbox is on. So a skirmish shows the cheats once its lobby's Cheats is ticked. A mission
has no lobby, and `campaign.yaml` hides the checkbox, so it turns the cheats on instead (`CheckboxEnabled`): every
mission shows them, and Win mission would be of no use otherwise.

`chrome/ingame-cheats.yaml` is ra2's `ingame-debug.yaml` with god mode in a fourth row of checkboxes and three buttons
to a row, so that the tab still fits the game menu. Its logic, `CheatsMenuLogic`, runs beside the engine's
`DebugMenuLogic`. The tab's name is an attribute of `menu-game-info`, which our chrome strings restate whole, since a
message of a later file replaces the earlier one's.

Lua: a player's `GodMode` reads and sets god mode, and its `WinMission` wins, through the methods that the orders
call. Test map `cheats` checks them.

## What god mode doesn't stop

- What kills without harm, as `Actor.Kill` does: a soldier that a tank crushes, a unit that a script destroys.
- A takeover: a unit that a psychic controls belongs to the controller's house, which isn't spared.
- Nothing is spared but the player's own: its allies, and the houses whose units the player commands in a mission,
  take harm as before.

## Edge cases

| Case | What happens | Checked by |
| --- | --- | --- |
| The player loses a unit | its new owner's modifiers are asked, and it takes harm | test map `cheats`, `loses-a-unit` |
| The player takes a unit | the player's god mode spares it | `cheats`, `takes-a-unit` |
| God mode turned off again | the modifier is asked at each hit | `cheats`, `harms-again` |
| A kill outright, with god mode on | the unit dies | `cheats`, `kills` |
| A heal or a repair | damage modifiers apply only to harm | the engine's `Health` |
| Win, in a mission | the mission is won | `cheats`, `wins` |
| Win, with the mission over | nothing: the order is refused before it is announced, and `MissionGoals.End` returns at once | no test: each guard is one line |
| Win in a skirmish | no `WinMissionCheat`, no button | a drawn skirmish |
| A mission | the cheats are on, with no checkbox | a drawn mission |
| Several humans, no cheats in the lobby | the orders do nothing, and the engine hides the tab | `DeveloperMode` |

## Interfaces

- `GodModeCheatInfo` / `GodModeCheat` (player): `Enabled`, which order `DevGodMode` turns over and Lua sets.
- `WinMissionCheatInfo` / `WinMissionCheat` (player, in missions): `IsMission`, `Win()`, order `DevWinMission`.
- `CheatsMenuLogic`: widgets `GOD_MODE`, `PROMOTE_SELECTED` and `WIN_MISSION`, each optional.
- Lua: `GodModeProperties.GodMode`, `WinMissionProperties.WinMission`.

**Rejected**
- *Typed cheat codes*: the chat commands already are such codes, and the tab does all that a code would.
- *An actor trait on `^ExistsInWorld` that asks its owner*: the engine asks the owner already, owner changes
  included.
- *God mode as an invulnerability condition*, as the iron curtain gives one: every template would need it, and it
  would mix with a unit's own curtain.
- *God mode that also stops crushing and takeovers*: each has its own path in the engine, and stopping them would need
  traits on every unit. The cheat is about harm.
- *Winning a skirmish*: a skirmish ends with every enemy gone, and destroying them is not the same cheat.
- *Chat commands of our own*: the engine's are for developers, and `levelup` exists already.
