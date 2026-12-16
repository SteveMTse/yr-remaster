--[[
   Regression test for the Yuri side's units (yuri-vehicles.yaml and yuri-infantry.yaml): each trains at the side's
   own production building, the Yuri engineer takes a building as the other sides' engineers do, and the hover
   transport crosses water with its passengers, puts them out on land and takes them down with it when sunk.

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-units
   which starts the game on this map and prints the "TEST yuri-units" lines of the lua log.
   Tester, of the Yuri side, has a barracks, a war factory, a naval yard, a tech centre, a grinder and a psychic
   sensor, and a nuclear reactor for their power; Enemy has only a power plant, for the engineer to take:
     yengineer, yuri, yuripr  each trained at the barracks, in turn;
     ltnk, mind, smin, pcv    each trained at the war factory, in turn;
     yhvr                     trained at the naval yard;
     engineer-captures        the Yuri engineer trained here takes Enemy's power plant;
     hover-crosses            a hover transport with two engineers aboard, ordered from land west of the water to
                              land east of it, goes over water and arrives with both;
     hover-unloads            it puts them out there, each on land;
     hover-sunk               another, killed on water with two engineers aboard, takes them down with it.
   Each queue's units train one after another, and the hover transport's cases run one after another; the queues
   and the hover transport's cases run side by side. A failed case ends the run, and every case without a verdict
   then fails as not run. The map is revealed and the camera looks at the barracks, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Tester's buildings, apart from each other, so no building overlaps and no unit leaves into another, and Enemy's
-- power plant on the engineer's way out of the barracks. A cell is on this isometric map only where its x is well
-- above its y, and water covers the cells from x 92 to x 104 between y 4 and y 36, where the naval yard stands and
-- the hover transports cross or sink.
TesterBase = {
	{ "yabrck", CPos.New(80, 20) },
	{ "napsis", CPos.New(84, 20) },
	{ "yatech", CPos.New(88, 20) },
	{ "yaweap", CPos.New(74, 26) },
	{ "yagrnd", CPos.New(66, 26) },
	{ "yayard", CPos.New(94, 8) }
}
ReactorCell = CPos.New(66, 20)
BarracksCell = CPos.New(80, 20)
EnemyPlantCell = CPos.New(80, 32)
CrossStartCell = CPos.New(86, 30)
CrossEndCell = CPos.New(110, 30)
SunkCell = CPos.New(98, 24)

-- Enemy's power plant, which the engineer takes, placed by WorldLoaded.
EnemyPlant = nil

-- Enough for every unit Tester trains here.
StartingCash = 50000

-- An actor the script creates joins the world at the end of the tick; a second is far longer.
SettleDelay = DateTime.Seconds(1)

-- The hover transport is checked this often on its way, so it is seen on water however fast it crosses.
CrossPollInterval = 5

-- Each far longer than the walk, the crossing or the unloading takes; a case that never sees it done fails after it.
CaptureTimeout = DateTime.Seconds(45)
CrossTimeout = DateTime.Seconds(60)
UnloadTimeout = DateTime.Seconds(15)

-- Trains each type of the list for Tester in turn, each its own case, and calls onDone once they are all trained.
TrainInTurn = function(types, onDone)
	local function From(i)
		if types[i] == nil then
			if onDone ~= nil then
				onDone()
			end

			return
		end

		TestMap.Train(Tester, types[i], types[i], function()
			TestMap.Report(types[i], true, types[i] .. " trained")
			From(i + 1)
		end)
	end

	From(1)
end

-- Creates two engineers for Tester, loads them into the hover transport and returns them in a list.
LoadEngineers = function(hover)
	local passengers = {}

	for i = 1, 2 do
		local engineer = Actor.Create("yengineer", false, { Owner = Tester })
		hover.LoadPassenger(engineer)
		passengers[i] = engineer
	end

	return passengers
end

-- Sends the Yuri engineer to take Enemy's power plant.
RunCapture = function(engineer)
	local case = "engineer-captures"

	engineer.Capture(EnemyPlant)

	TestMap.WaitFor(case, function() return EnemyPlant.Owner == Tester end, CaptureTimeout,
		function() TestMap.Report(case, true, "the Yuri engineer took Enemy's power plant") end,
		"the Yuri engineer never took Enemy's power plant")
end

-- Sends a hover transport with two engineers aboard from the west shore over the water to the east shore.
RunHoverCrosses = function(onDone)
	local case = "hover-crosses"
	local sawWater = false

	local hover = Actor.Create("yhvr", true, { Owner = Tester, Location = CrossStartCell })
	local passengers = LoadEngineers(hover)

	Trigger.AfterDelay(SettleDelay, function()
		hover.Move(CrossEndCell)

		TestMap.Poll(CrossPollInterval, CrossTimeout, function()
			if Map.TerrainType(hover.Location) == "Water" then
				sawWater = true
			end

			return hover.Location == CrossEndCell
		end, function()
			if not sawWater then
				TestMap.Report(case, false, "it never went over water")
				return
			end

			if hover.PassengerCount ~= 2 then
				TestMap.Report(case, false, "it arrived with " .. hover.PassengerCount .. " passengers")
				return
			end

			TestMap.Report(case, true, "it went over water and arrived with both engineers")
			onDone(hover, passengers)
		end, function()
			TestMap.Report(case, false, "it never arrived on the far shore")
		end)
	end)
end

-- Has the hover transport put both engineers out on the east shore, and checks that each stands on land.
RunHoverUnloads = function(hover, passengers, onDone)
	local case = "hover-unloads"

	hover.UnloadPassengers()

	TestMap.WaitFor(case, function()
		return not hover.HasPassengers and passengers[1].IsInWorld and passengers[2].IsInWorld
	end, UnloadTimeout, function()
		for _, passenger in ipairs(passengers) do
			if Map.TerrainType(passenger.Location) == "Water" then
				TestMap.Report(case, false, "an engineer was put out on water")
				return
			end
		end

		TestMap.Report(case, true, "both engineers stood on land")
		onDone()
	end, "the hover transport never put both engineers out")
end

-- Kills a hover transport with two engineers aboard on water, and checks that they go down with it.
RunHoverSunk = function()
	local case = "hover-sunk"

	local hover = Actor.Create("yhvr", true, { Owner = Tester, Location = SunkCell })
	local passengers = LoadEngineers(hover)

	Trigger.AfterDelay(SettleDelay, function()
		if Map.TerrainType(hover.Location) ~= "Water" then
			TestMap.Report(case, false, "the hover transport wasn't on water")
			return
		end

		if hover.PassengerCount ~= 2 then
			TestMap.Report(case, false, "the engineers weren't aboard")
			return
		end

		hover.Kill()

		Trigger.AfterDelay(SettleDelay, function()
			if not hover.IsDead then
				TestMap.Report(case, false, "the hover transport outlived its killing")
				return
			end

			for _, passenger in ipairs(passengers) do
				if not passenger.IsDead then
					TestMap.Report(case, false, "an engineer aboard outlived the hover transport")
					return
				end
			end

			TestMap.Report(case, true, "the hover transport sank with both engineers")
		end)
	end)
end

-- Trains the Yuri engineer, sends it to take Enemy's power plant and then trains the other infantry in turn.
RunInfantry = function()
	TestMap.Train(Tester, "yengineer", "yengineer", function(engineer)
		TestMap.Report("yengineer", true, "yengineer trained")
		RunCapture(engineer)
		TrainInTurn({ "yuri", "yuripr" })
	end)
end

-- Trains the war factory's vehicles in turn.
RunVehicles = function()
	TrainInTurn({ "ltnk", "mind", "smin", "pcv" })
end

-- Runs the hover transport's cases in turn: it crosses the water, unloads its engineers and then sinks.
RunHover = function()
	RunHoverCrosses(function(hover, passengers)
		RunHoverUnloads(hover, passengers, RunHoverSunk)
	end)
end


WorldLoaded = function()
	TestMap.Start("yuri-units", { "yengineer", "yuri", "yuripr", "ltnk", "mind", "smin", "pcv", "yhvr",
		"engineer-captures", "hover-crosses", "hover-unloads", "hover-sunk" })

	Tester.Cash = StartingCash

	for _, building in ipairs(TesterBase) do
		Actor.Create(building[1], true, { Owner = Tester, Location = building[2], Faction = "yuri" })
	end

	Actor.Create("nanrct", true, { Owner = Tester, Location = ReactorCell, Faction = "russia" })
	EnemyPlant = Actor.Create("napowr", true, { Owner = Enemy, Location = EnemyPlantCell, Faction = "russia" })

	TestMap.Look(BarracksCell)

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(1, function()
		RunInfantry()
		RunVehicles()
		TrainInTurn({ "yhvr" })
		RunHover()
	end)
end
