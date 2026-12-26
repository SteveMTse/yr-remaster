# Bots

How the computer plays the skirmish for each side. M5 (PLAN.md), tasks M5e and M5f; decision D-143.

Sources: the engine's bot modules (`OpenRA.Mods.Common/Traits/BotModules`), read on 2026-12-21.

## What was there

Upstream has one bot, `test`, of the engine's modules: it builds, trains, attacks in squads, repairs and drops the
American paratroops and the nuclear missile. M3 and M4 added our units and buildings to its lists. It took no tech
building, fired no other power, left out some of its countries' own units, and knew nothing of the slave miner or the
grinder.

## Our design

One set of lists serves every side, since the engine leaves out what a player can't build.

- **Three difficulties.** `easy`, `test` and `brutal` play by the same lists. The easy bot's units and buildings take
  longer to make, by a `ProductionTimeMultiplier` that a prerequisite of the bot's own turns on. The brutal one is paid
  more for its ore, by a `ResourcePurifier` on the player, as the original gives its harder computers purifiers they
  never built. The bot between them keeps upstream's type, which maps name; players read "Normal".
- **Tech buildings.** The bot trains two engineers of its side and sends them to neutral tech buildings
  (`CaptureManagerBotModule`). It looks at neutral buildings under the shroud too, as it would else never find one, and
  at no other player's.
- **Support powers.** A decision for every power that is aimed at one cell. Weapons go where the enemy has the most to
  lose, less what the bot's own side has there, the iron curtain to a group of its own vehicles, the drops and the views to an
  enemy's base. The chronosphere, which needs two cells, and the force shield, which blacks out the base it protects,
  are left out, and the bot builds no chronosphere. A decision counts only what the bot sees or remembers, so the
  views show it more of a base it knows, never a new one. `CheckBotPowers`, a lint, reports a decision for an order that no
  power has: the engine fires nothing then, and says nothing. The engine looks for a target in two steps, first the best
  square of the map and then the best cell in it, and its second step looked at another part of an isometric map, which
  engine patch 0051 puts right (D-146).
- **Slave miners** (`SlaveMinerBotModule`). A slave miner is one actor while it drives and another once deployed, so
  the unit builder's limits can't count it (D-072). The module counts both kinds, and what is in production, and asks
  for one when it finds one missing at two looks running, since an order takes a moment to reach the queue. The base
  builder makes one too whenever the side has fewer refineries than it asks for. The engine counted only buildings
  there, so a bot whose miners all drove to new ore spent everything on more of them, and built nothing else; engine
  patch 0052 has it count both forms (D-148).
- **Grinder** (`GrinderBotModule`). Short of money, the bot sends the units that its mind controllers hold into its
  grinder, dear ones only, two at a look. Its own units it keeps.
- **Mind control** needs nothing: the squads' units attack, and the controllers' weapon takes what it is aimed at.

The modules' random numbers are the world's local ones, as the engine's modules', since a bot's decisions reach the
game only as orders.

## Rejected

- A copy of the modules for each difficulty with other squad sizes and delays: the long lists would stand three times.
- The lobby's handicap for the difficulties: it is the player's to set, and works with every one of the three.
- An engine patch for a power with two cells: only the chronosphere needs it.

## Tests

`maps/test/yuri-bot`: a Yuri bot keeps its number of slave miners, of both kinds, grinds what it holds while it is
poor and keeps it once it is rich, and one whose slave miners all drive builds a factory next. `maps/test/bots`: the
easy bot builds more slowly, the brutal one is paid more, a bot takes a tech building with an engineer, and each
side's bot fires each of its powers once it is charged. `maps/test/four-sides`: four bots of different sides fight
until one is left. `BotModuleInfosTest` and `CheckBotPowersTest` cover the rules' errors.

## Waves and the base's defence (M11j, D-421)

A playtester found the Normal AI aggressive yet defenceless: a sneak attack on its base met no one. Upstream's bot
sends any five units to attack, starts a new squad as soon as it may and rushes about every half minute, so its
base is empty most of the time; its defence, a squad of the units near its base that it forms when a building of
its `ProtectionTypes` is hit, then finds no one. Ours gathers ten before a wave goes (plus upstream's random bonus),
waits a minute between waves, rushes a fifth as often, and calls to the defence the units anywhere in its base, the
20 cells that it builds in, where upstream looked 15 around one of its yards. The three bots share these settings.
Test map `ai-defence`: eight soldiers stay home for 40 seconds, and attack tanks that come for the AI's power plant;
with upstream's settings all eight leave.
