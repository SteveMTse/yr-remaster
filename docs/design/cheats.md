# Design: cheats

What a player can do to make a game easier: build at once, have every type, see the whole map, take no harm, promote
a unit, win a mission. Wenbo asked for cheats on 24 December. This note is for D-246 in [DECISIONS](../DECISIONS.md).

## What the engine has

OpenRA's developer mode, `DeveloperMode` on the player, is a set of cheats that orders turn on and off or use:
instant building, every type, building anywhere, unlimited power, instant charge, no visibility checks, cash, grown
resources, the map explored or dark again. The game menu's Debug tab gives each a checkbox or a button
(`DebugMenuLogic`), beside drawings for developers, and chat commands give the same. They work in a game with one human
player, and in one with more when its lobby turns them on. Each use is announced in the chat, but for the chat's
`levelup`, whose order `GainsExperience` carries out without a word.

## Ours

The tab and the lobby's checkbox are called Cheats, and three cheats join the engine's:

- **God mode**: weapons do no harm to the player's units and buildings. `GodModeCheat`, on the player, is a damage
  modifier that gives nought while it is on. The engine's `Health` takes the damage modifiers of the owner's player
  actor as well as the unit's own, and takes them again as the unit changes hands, so a unit that the player takes
  over is spared and one that it loses isn't, with no trait on any unit. Order `DevGodMode` turns it on and off. A
  chrono legionnaire's beam harms without damage, so `Erasable` asks the owner's god mode itself, as the engine's
  traits ask `DeveloperMode`: no beam holds a spared unit, and every beam lets go of one whose owner turns god mode on.
- **Promote selected**: each of the player's selected units that can rise a rank rises one. The button issues the
  engine's `DevLevelUp` to them, the order of the chat's `levelup` command, and is disabled while none of them can.
- **Win mission**: the mission ends at once, won, as its triggers would end it (`MissionGoals.End`): each required
  goal that the player has is reached, and so is each optional one that no trigger has to show reached.
  `WinMissionCheat`, on the player in missions (`campaign.yaml`), takes order `DevWinMission`. Its button shows only
  in a mission that has goals.

An order of ours does nothing unless the player's `DeveloperMode` is enabled, as with the engine's own, and its use is
announced as theirs is. Promote selected issues the engine's own `DevLevelUp`, which isn't announced.

## When the cheats show

The engine enables developer mode in a game with one human, and in one with more when the lobby's checkbox is on, but
shows its tab, and the sidebar's button that opens it, only when the checkbox is on. ra2 ticks the checkbox by default;
our `player.yaml` unticks it, as OpenRA's finished mods (ra, cnc, d2k) leave it, so a skirmish shows the cheats once
its lobby's Cheats is ticked. A mission is started from the mission browser, which turns its two dropdowns into a whole
panel of options as soon as any other option is visible, so `campaign.yaml` hides the checkbox and ticks it instead
(`CheckboxEnabled`): every mission shows the cheats, and Win mission is of use there.

`chrome/ingame-cheats.yaml` is ra2's `ingame-debug.yaml` with god mode in a fourth row of checkboxes and three buttons
to a row, so that the tab still fits the game menu. Its logic, `CheatsMenuLogic`, runs beside the engine's
`DebugMenuLogic`. The tab's name is an attribute of `menu-game-info`, which our chrome strings restate whole, since a
message of a later file replaces the earlier one's.

Lua: a player's `GodMode` reads and sets god mode, and its `WinMission` wins, through the methods that the orders
call. Test map `cheats` checks them.

## What god mode doesn't stop

- What kills without harm, as `Actor.Kill` does: a soldier that a tank crushes, a unit that a script destroys, a
  vehicle that a magnetic beam drops where it can't stand.
- A takeover: a unit that a psychic controls belongs to the controller's house, which isn't spared.
- Nothing is spared but the player's own: its allies, and the houses whose units the player commands in a mission,
  take harm as before.

## Edge cases

| Case | What happens | Checked by |
| --- | --- | --- |
| The player loses a unit | its new owner's modifiers are asked, and it takes harm | test map `cheats`, `loses-a-unit` |
| The player takes a unit | the player's god mode spares it | `cheats`, `takes-a-unit` |
| God mode turned off again | the modifier is asked at each hit | `cheats`, `harms-again` |
| A kill outright, with god mode on | the unit dies; `Actor.Kill` skips damage modifiers, so this case keeps the limit in sight rather than testing our code | `cheats`, `kills` |
| A legionnaire's beam at the player's unit | no beam holds it, though the legionnaire fires on; with god mode off, the beam erases it | `cheats`, `stops-erasing` and `erases` |
| God mode turned on while a beam holds a unit | every beam lets go of it at once, before a beam's hold could run out with it erased | `cheats`, `lets-go` |
| The player takes a unit, then a beam hits it | it asks its new owner's god mode, and no beam holds it | `cheats`, `stops-erasing`, whose soldier Bystander gives to Tester |
| A beam hits a spared unit | it isn't frozen, even for a tick | no test: the next tick would free it anyway, so only a flicker of its frozen look would show |
| A heal or a repair | damage modifiers apply only to harm | the engine's `Health` |
| Win, in a mission | the mission is won | `cheats`, `wins` |
| Win, with the mission over | nothing: the order is refused before it is announced, and `MissionGoals.End` returns at once | no test: a second `End` changes nothing a script can see, as `MissionGoalBook` reaches each goal once; the guards keep a second chat line away |
| Win in a skirmish | no `WinMissionCheat`, no button | a drawn skirmish |
| Promote, with nothing selected that can rise a rank | the button is disabled | a drawn skirmish |
| A skirmish | the lobby's Cheats starts unticked; ticked, the sidebar's button and the tab show | a drawn skirmish |
| A mission | the cheats are on, with no checkbox | a drawn mission |
| Several humans, no cheats in the lobby | the orders do nothing, and the engine hides the tab | `DeveloperMode` |

## Interfaces

- `GodModeCheatInfo` / `GodModeCheat` (player): `Enabled`, which order `DevGodMode` turns over and Lua sets.
- `WinMissionCheatInfo` / `WinMissionCheat` (player, in missions): `IsMission`, `Win()`, order `DevWinMission`.
- `CheatsMenuLogic`: widgets `GOD_MODE`, `PROMOTE_SELECTED` and `WIN_MISSION`, each optional.
- `Erasable` asks its owner's `GodModeCheat.Enabled`, which it finds when it is created and again as it changes hands.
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
- *The cheats ticked by default in a skirmish*, as ra2 and ts have them: both are still being made, and OpenRA's
  finished mods start a skirmish without them.
- *A visible Cheats checkbox in missions*: the mission browser would show every mission's options as a whole panel in
  place of its two dropdowns, a change of look that is Wenbo's to judge.
- *Chat commands of our own*: the engine's are for developers, and `levelup` exists already.
