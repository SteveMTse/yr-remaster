-- luacheck settings for the mission and test-map scripts (CLAUDE.md §7a).
std = "lua51"

-- The engine calls these entry points by name when a script defines them, so nothing in
-- the script itself uses them.
ignore = { "131/WorldLoaded", "131/Tick" }

-- The engine's scripting API: every [ScriptGlobal] in OpenRA.Game and OpenRA.Mods.Common
-- at ENGINE_VERSION release-20250330.
read_globals = {
	"Actor", "Angle", "Beacon", "CPos", "CVec", "DateTime", "HSLColor", "Lighting",
	"Map", "Media", "Player", "Radar", "Reinforcements", "Trigger", "UserInterface", "Utils",
	"WDist", "WPos", "WVec",
	-- Scripts move the view by setting Camera.Position.
	Camera = { fields = { Position = { read_only = false } } },
}

-- A map script's own functions and tables are top-level globals by the engine's convention.
allow_defined_top = true

-- The test maps' shared helper defines TestMap; the test-map scripts only read it.
files["mods/yr/maps/test"] = { read_globals = { "TestMap" } }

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

-- The same for the helper the maps of the drone, the legionnaire, the gattlings, the tank bunker and the tractor
-- beam share.
files["mods/yr/scripts/drone-test.lua"] = { read_globals = { "TestMap" } }
local drone = { "LeapTimeout", "CreateHoldingFire", "Remove", "IsInside", "RecordHits", "WhenInside", "WhenLeaping" }
files["mods/yr/maps/test/drone"] = { read_globals = drone }
files["mods/yr/maps/test/gattling"] = { read_globals = drone }
files["mods/yr/maps/test/tank-bunker"] = { read_globals = drone }
files["mods/yr/maps/test/tractor-beam"] = { read_globals = drone }
files["mods/yr/maps/test/berserk-gas"] = { read_globals = drone }
files["mods/yr/maps/test/virus-cloud"] = { read_globals = drone }
files["mods/yr/maps/test/disc-drain"] = { read_globals = drone }

-- And for the one the legionnaire's two maps share, which uses the drone's helper.
files["mods/yr/scripts/chrono-test.lua"] = { read_globals = { "TestMap", "CreateHoldingFire" } }
local chrono = { "Tester", "Enemy", "Neutral", "TargetOffset", "EraseTicks", "HoldWindow", "SettleDelay", "HoldDelay",
	"OrderDelay", "CreateLegionnaire", "WhenMoved", "WhenReleased" }
for _, name in ipairs(drone) do
	chrono[#chrono + 1] = name
end
files["mods/yr/maps/test/chrono"] = { read_globals = chrono }
files["mods/yr/maps/test/chrono-hold"] = { read_globals = chrono }

-- And for the one the mind-control maps share; the maps also read the legionnaire's helper and the drone's.
files["mods/yr/scripts/mind-control-test.lua"] = { read_globals = { "TestMap" } }
local mindControl = { "TakeTimeout", "RefuseDelay", "Whereabouts", "WhenOwnedBy", "WhileOwnedBy", "TakeThen" }
local control = { }
for _, list in ipairs({ mindControl, chrono }) do
	for _, name in ipairs(list) do
		control[#control + 1] = name
	end
end
files["mods/yr/maps/test/mind-control"] = { read_globals = control }
files["mods/yr/maps/test/psychic-dominator"] = { read_globals = control }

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
local slaveMinerHands = { "GrindThen", "ReadyTimeout" }
for _, name in ipairs(slaveMiner) do
	slaveMinerHands[#slaveMinerHands + 1] = name
end
files["mods/yr/maps/test/slave-miner-hands"] = { read_globals = slaveMinerHands }

-- The genetic mutator's map reads the mind-control helper's waits and the drone's helper, but not the legionnaire's,
-- and so names its players and delays itself.
local mutation = { }
for _, list in ipairs({ mindControl, drone }) do
	for _, name in ipairs(list) do
		mutation[#mutation + 1] = name
	end
end
-- Its mutator, an actor the map places, changes hands in one case.
mutation.Mutator = { fields = { Owner = { read_only = false } } }
files["mods/yr/maps/test/genetic-mutation"] = { read_globals = mutation }

-- The brute's map and the psychic sensor's read the drone's helper alone.
files["mods/yr/maps/test/brute"] = { read_globals = drone }
files["mods/yr/maps/test/psychic-reveal"] = { read_globals = drone }
