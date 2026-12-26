-- luacheck settings for the mission and test-map scripts (CLAUDE.md §7a).
std = "lua51"

-- The engine calls these entry points by name when a script defines them, so nothing in
-- the script itself uses them.
ignore = { "131/WorldLoaded", "131/Tick" }

-- The engine's scripting API: every [ScriptGlobal] in OpenRA.Game and OpenRA.Mods.Common
-- at ENGINE_VERSION release-20250330, and our own Controls, GameSaves, Mission and Resources
-- (OpenRA.Mods.YR/Scripting).
read_globals = {
	"Actor", "Angle", "Beacon", "Controls", "CPos", "CVec", "DateTime", "GameSaves", "HSLColor", "Lighting",
	"Map", "Media", "Mission", "Player", "Radar", "Reinforcements", "Resources", "Trigger", "UserInterface",
	"WDist", "WPos", "WVec",
	-- Named one by one, for scripts expect more of it than it has, such as a Map.
	Utils = {
		fields = {
			"All", "Any", "Concat", "Do", "ExpandFootprint", "FormatTime", "Random", "RandomInteger", "Shuffle", "Skip",
			"Take", "Where",
		},
	},
	-- Scripts move the view by setting Camera.Position.
	Camera = { fields = { Position = { read_only = false } } },
}

-- A map script's own functions and tables are top-level globals by the engine's convention.
allow_defined_top = true

-- One list of the names in all the lists given.
local function join(...)
	local names = { }
	for _, list in ipairs({ ... }) do
		for _, name in ipairs(list) do
			names[#names + 1] = name
		end
	end

	return names
end

-- The test maps' shared helper defines TestMap; the test-map scripts only read it.
files["mods/yr/maps/test"] = { read_globals = { "TestMap" } }

-- The menu's base's copy plays the menu map's script, which names the two players on the base.
files["mods/yr/maps/test/menu-base"] = { read_globals = { "Base", "Convoy" } }

-- The Boris maps' shared helper reads TestMap and defines what those maps read besides. luacheck counts a global
-- as used when any file checked with it reads it, so the helper is checked with the maps, as CI checks it: alone,
-- each global it defines for them is reported unused.
files["mods/yr/scripts/airstrike-test.lua"] = { read_globals = { "TestMap" } }
local airstrike = {
	"Tester", "Enemy", "Neutral", "TeamSize", "SettleDelay", "StrikeTimeout", "CreateBoris", "CreateBuilding",
	"Planes", "Struck", "ReportSpared", "RecordStrikes", "ForeignPlane", "WhenTeamSetsOut", "WhenSkyClear",
	"AfterSkyClears",
}
files["mods/yr/maps/test/boris"] = { read_globals = airstrike }
files["mods/yr/maps/test/boris-fog"] = { read_globals = airstrike }

-- The same for the helper written for the terror drone's map, which the maps named below share.
files["mods/yr/scripts/drone-test.lua"] = { read_globals = { "TestMap" } }
local drone = { "LeapTimeout", "CreateHoldingFire", "Remove", "IsInside", "RecordHits", "WhenInside", "WhenLeaping" }
files["mods/yr/maps/test/drone"] = { read_globals = drone }
files["mods/yr/maps/test/gattling"] = { read_globals = drone }
files["mods/yr/maps/test/tank-bunker"] = { read_globals = drone }
files["mods/yr/maps/test/tractor-beam"] = { read_globals = drone }
files["mods/yr/maps/test/disc-drain"] = { read_globals = drone }
-- And for the one the cheats' two maps share; the first map also reads the drone's helper.
files["mods/yr/scripts/cheats-test.lua"] = { read_globals = { "TestMap", "Spared", "Plant", "ShooterA" } }
local cheats = { "FireTime", "Hits", "CountHits", "SetOn", "SetOnTank", "Spares" }
files["mods/yr/maps/test/cheats"] = { read_globals = join(drone, cheats) }
files["mods/yr/maps/test/cheats-tab"] = { read_globals = cheats }

-- And for the one the maps with a high bridge share, which uses the drone's helper.
files["mods/yr/scripts/bridge-test.lua"] = { read_globals = { "CreateHoldingFire" } }
local bridge = { "DeckLayer", "OnDeck", "CreateOnDeck" }
files["mods/yr/maps/test/high-bridge"] = { read_globals = join(drone, bridge) }
files["mods/yr/maps/test/high-bridge-repair"] = { read_globals = join(drone, bridge) }
files["mods/yr/maps/test/berserk-gas"] = { read_globals = join(drone, bridge) }
files["mods/yr/maps/test/virus-cloud"] = { read_globals = join(drone, bridge) }

-- And for the one the legionnaire's two maps share, which uses the drone's helper.
files["mods/yr/scripts/chrono-test.lua"] = { read_globals = { "TestMap", "CreateHoldingFire" } }
local chrono = join(drone, { "Tester", "Enemy", "Neutral", "TargetOffset", "EraseTicks", "HoldWindow", "SettleDelay",
	"HoldDelay", "OrderDelay", "CreateLegionnaire", "WhenMoved", "WhenReleased" })
files["mods/yr/maps/test/chrono"] = { read_globals = chrono }
files["mods/yr/maps/test/chrono-hold"] = { read_globals = chrono }

-- And for the one the mind-control maps share; the maps also read the legionnaire's helper and the drone's.
files["mods/yr/scripts/mind-control-test.lua"] = { read_globals = { "TestMap" } }
local mindControl = { "TakeTimeout", "RefuseDelay", "Whereabouts", "WhenOwnedBy", "WhileOwnedBy", "TakeThen" }
files["mods/yr/maps/test/mind-control"] = { read_globals = join(mindControl, chrono) }
files["mods/yr/maps/test/psychic-dominator"] = { read_globals = join(mindControl, chrono, bridge) }

-- And for the one the grinder's two maps share, which uses the mind-control helper's Whereabouts; the maps also
-- read that helper's waits for a unit to change hands.
files["mods/yr/scripts/grinder-test.lua"] = { read_globals = { "TestMap", "Whereabouts" } }
local grinder = { "RefundPercent", "ReadyTimeout", "GrindTimeout", "OrderDelay", "HumanShare", "WhenReady", "GrindThen",
	"Whereabouts", "TakeThen" }
files["mods/yr/maps/test/grinder"] = { read_globals = grinder }
files["mods/yr/maps/test/grinder-orders"] = { read_globals = grinder }

-- And for the one the slave miner's maps share.
files["mods/yr/scripts/slave-miner-test.lua"] = { read_globals = { "TestMap" } }
local slaveMiner = { "Tester", "Enemy", "Neutral", "SettleDelay", "WorkTimeout", "RespawnTimeout", "PollInterval",
	"AreaHoldsOre", "CreateMiner", "IsInside", "IsOut", "Contains", "SameActors", "CellsApart", "WhenSetOff", "WhenSlave",
	"WhenCarrying", "WhenFull", "WhenAll", "WatchUnloads", "WhenTransformed", "FreedProblem", "LinkProblem", "Clear" }
files["mods/yr/maps/test/slave-miner"] = { read_globals = slaveMiner }
files["mods/yr/maps/test/slave-miner-seek"] = { read_globals = slaveMiner }

-- The hands map also sends a miner into a grinder with the grinder maps' helper, and waits as long as they do.
files["mods/yr/maps/test/slave-miner-hands"] = { read_globals = join(slaveMiner, { "GrindThen", "ReadyTimeout" }) }

-- The genetic mutator's map reads the mind-control helper's waits and the drone's helper, but not the legionnaire's,
-- and so names its players and delays itself.
local mutation = join(mindControl, drone)
-- Its mutator, an actor the map places, changes hands in one case.
mutation.Mutator = { fields = { Owner = { read_only = false } } }
files["mods/yr/maps/test/genetic-mutation"] = { read_globals = mutation }

-- The brute's map and the psychic sensor's read the drone's helper alone.
files["mods/yr/maps/test/brute"] = { read_globals = drone }
files["mods/yr/maps/test/psychic-reveal"] = { read_globals = drone }

-- And for the one the maps for a mission's triggers share.
files["mods/yr/scripts/trigger-test.lua"] = { read_globals = { "TestMap" } }
local triggers = { "SceneTimeout", "Springs", "Watch", "IsSpringing", "PlaySteps" }
files["mods/yr/maps/test/mission-triggers"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-later-triggers"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-later-steps"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-second-house"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-later-events"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-discovery"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-later-houses"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-later-storms"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-crates"] = { read_globals = triggers }
files["mods/yr/maps/test/mission-particles"] = { read_globals = triggers }

-- And for the one that lays ore, which those of the mission maps read that need ore as they play.
local oreDrop = { "LayOre" }
files["mods/yr/maps/test/mission-later-errands"] = { read_globals = join(triggers, oreDrop) }
files["mods/yr/maps/test/mission-guarding-miners"] = { read_globals = join(triggers, oreDrop) }

-- The driver that plays a mission of the campaign to its end, and the plan that play_mission.py writes for it.
files["mods/yr/scripts/mission-driver.lua"] = { read_globals = { "TestMap", "Plan" } }
