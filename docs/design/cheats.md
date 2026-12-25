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
shows its tab, and the sidebar's button that opens it, only when the checkbox is on. Our `player.yaml` ticks the
checkbox, locks it and hides it, so every game shows the cheats, and Win mission is of use in a mission (D-246,
amended). Ticked by default isn't enough: a skirmish lobby brings back each unlocked option as the account's last
lobby left it (`SkirmishLogic`), so an account that once played without the cheats would go on without them. A
visible checkbox would also cost the mission browser its two dropdowns, which it turns into a whole panel of options
as soon as any other option is visible. The checkbox was first visible and unticked in a skirmish, as OpenRA's
finished mods (ra, cnc, d2k) leave it, and hidden and ticked in a mission, until Wenbo asked for the cheats in every
game.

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
| Win, in a mission | the mission is won | `cheats`, `wins`; by the tab's button, `cheats-tab`, `wins` |
| Win, with the mission over | nothing: the order is refused before it is announced, and `MissionGoals.End` returns at once | no test: a second `End` changes nothing a script can see, as `MissionGoalBook` reaches each goal once; the guards keep a second chat line away |
| Win in a skirmish | no `WinMissionCheat`, no button | `cheats-tab-skirmish`, its step `hidden WIN_MISSION` |
| Promote, with nothing selected that can rise a rank | the button is disabled | `cheats-tab-skirmish`, its step `disabled PROMOTE_SELECTED` |
| A skirmish | the sidebar's button and the tab show from the start, whatever the account's last lobby held | `cheats-tab-skirmish`, which leaves the checkbox to the rules, so its first step, a click on the sidebar's button, fails without them; the saved lobby: no test, as a test map opens no lobby, and the engine brings back no locked option |
| A mission | the cheats are on, with no checkbox | the cheats: `cheats-tab`, `god-mode-on`; the missing checkbox: no test, as a test map opens no lobby |
| Several humans | the cheats are on, as in every game, since the checkbox is locked | `player.yaml`; no test, as a test map has one human |
| A drawn map's step meets a window that isn't drawn, or no window | the game stops with an error that names the step | `cheats-tab` run without a window, which stops at its first step |
| A `hidden` step names an id that no widget has | the game stops with an error that names the step | a planted typo in `cheats-tab-skirmish`'s steps |
| The game ends before the steps do | the next step stops the game with an error | no test: both maps take their last step long before a game over, and the check is a single comparison |

## The drawn run

Two test maps click as a player would: `cheats-tab` in a mission and `cheats-tab-skirmish` in a skirmish. Their world
trait `InterfaceSteps` takes steps from a world tick on. It clicks a button or a checkbox by its widget id, requires a
widget to be hidden or a button to be greyed out, waits, and saves a picture of the frame the game last drew. The steps
run on the clock, not on the world's ticks, because the game menu stands the game still while it is open, and
unsynced, as a player's clicks do: the engine runs its delayed actions as synced code, which may not open a menu. A
step that can't be taken stops the game with an error, which fails the run. The map's script then checks what the
clicks did, as `cheats` does, through a script that the mission's two maps share (`yr|scripts/cheats-test.lua`); the
skirmish's script reads the player's cash. An error names the step that couldn't be taken. A `hidden` step requires
a widget of its id to exist, so that a mistyped or renamed id fails, and a click refuses a dropdown, which opens as
the mouse is pressed. A `picture` step waits until its file appears, which the engine fills in the same call,
milliseconds later: each map's last verdict needs the world to go on after the last step, and the runner looks for
it once a second, so the run ends after its last picture is whole. The steps need a window that is drawn, and stop
the game without one: the engine draws no frame while the window is hidden, minimised or covered, nor without a
window, where the waits, on the clock, would also outlast the cases, timed in the world's ticks.

**Rejected**
- *Clicks from outside the game*, by the desktop app's computer use or by posted mouse events: either needs the owner
  at the Mac, to grant it or to give a program Accessibility access, and a locked screen stops both.
- *A Lua global that clicks*: a script runs inside the world, whose ticks stop while the menu is open, and a global
  would reach every mission.
- *Pictures of the window*: a locked screen gives none, while the engine's own screenshot reads the frame it drew.

## Interfaces

- `GodModeCheatInfo` / `GodModeCheat` (player): `Enabled`, which order `DevGodMode` turns over and Lua sets.
- `WinMissionCheatInfo` / `WinMissionCheat` (player, in missions): `IsMission`, `Win()`, order `DevWinMission`.
- `CheatsMenuLogic`: widgets `GOD_MODE`, `PROMOTE_SELECTED` and `WIN_MISSION`, each optional.
- `Erasable` asks its owner's `GodModeCheat.Enabled`, which it finds when it is created and again as it changes hands.
- Lua: `GodModeProperties.GodMode`, `WinMissionProperties.WinMission`.
- `InterfaceStepsInfo` (world, test maps only): `StartTick` and `Steps`, each `click`, `hidden`, `disabled`, `wait` or
  `picture`.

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
  finished mods start a skirmish without them. Reversed in M11d, at Wenbo's word: every game has the cheats (D-246,
  amended).
- *A visible Cheats checkbox in missions*: the mission browser would show every mission's options as a whole panel in
  place of its two dropdowns, a change of look that is Wenbo's to judge.
- *Chat commands of our own*: the engine's are for developers, and `levelup` exists already.
