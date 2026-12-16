--[[
   Regression test for the Yuri side's units (yuri-vehicles.yaml and yuri-infantry.yaml): each trains at the side's
   own production building, the Yuri engineer takes a building as the other sides' engineers do, the slave miner
   gives the prerequisite a refinery gives, and the hover transport crosses water with its passengers, puts them out
   on land but not on water, takes an order to be repaired at the side's naval yard and takes its passengers down
   with it when sunk.

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-units
   which starts the game on this map and prints the "TEST yuri-units" lines of the lua log.
   Tester, of the Yuri side, has a barracks, a war factory, a naval yard, a tech centre, a grinder and a psychic
   sensor, and a nuclear reactor for their power; Enemy has only a power plant, for the engineer to take:
     yengineer, yuri, yuripr  each trained at the barracks, in turn;
     ltnk, mind, smin, pcv    each trained at the war factory, in turn;
     smin-refinery            the slave miner, trained while Tester has no refinery, gives it refinery undeployed;
     yhvr                     trained at the naval yard;
     engineer-captures        the Yuri engineer trained here takes Enemy's power plant;
     hover-crosses            a hover transport with two engineers aboard, ordered from land west of the water to
                              land east of it, goes over water and arrives with both;
     hover-sunk               another, killed on water with two engineers aboard, takes them down with it;
     hover-unloads            the first, told to unload on water beside the east shore, keeps both aboard, and back
                              on land puts both out;
     hover-repair-order       damaged and ordered to Tester's naval yard to be repaired, it sets off for the yard.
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
ShoreWaterCell = CPos.New(104, 30)
SunkCell = CPos.New(98, 24)

-- Enemy's power plant, which the engineer takes, placed by WorldLoaded.
EnemyPlant = nil

-- Enough for every unit Tester trains here.
StartingCash = 50000

-- An actor the script creates joins the world at the end of the tick; a second is far longer.
SettleDelay = DateTime.Seconds(1)

-- The hover transport is checked this often on its way, so it is seen on water however fast it crosses.
CrossPollInterval = 5

-- Each far longer than the walk, the crossing, the unloading or the trip to the yard takes; a case that never sees it
-- done fails after it.
CaptureTimeout = DateTime.Seconds(45)
CrossTimeout = DateTime.Seconds(60)
UnloadTimeout = DateTime.Seconds(15)
RepairTimeout = DateTime.Seconds(60)

-- A ship sent to the naval yard stops within this many cells of the yard's top left cell, and the hover transport
-- starts far further away.
YardReach = 6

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

-- Calls onThere once the hover transport has gone to the cell and stopped.
MoveAndStop = function(hover, cell, case, onThere)
	hover.Move(cell)

	TestMap.WaitFor(case, function() return hover.Location == cell and hover.IsIdle end, UnloadTimeout, onThere,
		"the hover transport never stopped at " .. tostring(cell))
end

-- Tells the hover transport to unload on the water's edge, where it must keep both engineers aboard though the land
-- beside it would take them, and then on the east shore, where it must put both out.
RunHoverUnloads = function(hover, passengers, onDone)
	local case = "hover-unloads"

	MoveAndStop(hover, ShoreWaterCell, case, function()
		if Map.TerrainType(hover.Location) ~= "Water" then
			TestMap.Report(case, false, "the hover transport didn't stand on water by the shore")
			return
		end

		hover.UnloadPassengers()

		-- Where its transport may not unload, the unloading ends after its delays with the passengers still aboard.
		TestMap.WaitFor(case, function() return hover.IsIdle end, UnloadTimeout, function()
			if hover.PassengerCount ~= 2 then
				TestMap.Report(case, false, "it put an engineer out while it stood on water")
				return
			end

			MoveAndStop(hover, CrossEndCell, case, function()
				hover.UnloadPassengers()

				TestMap.WaitFor(case, function()
					return not hover.HasPassengers and passengers[1].IsInWorld and passengers[2].IsInWorld
				end, UnloadTimeout, function()
					TestMap.Report(case, true, "it kept both engineers aboard on water and put both out on land")
					onDone()
				end, "the hover transport never put both engineers out on land")
			end)
		end, "the hover transport never finished unloading on water")
	end)
end

-- Damages the hover transport and orders it to Tester's naval yard to be repaired: the yard must take the order, so
-- the transport sets off for it. A ship stops beside a naval yard rather than reaching its dock (see the side's
-- design note), so the case checks the order rather than the repair, and stops the transport there.
RunHoverRepairOrder = function(hover)
	local case = "hover-repair-order"
	local yard = Tester.GetActorsByType("yayard")[1]

	hover.Health = math.floor(hover.MaxHealth / 2)
	hover.OrderRepair(yard)

	TestMap.WaitFor(case, function()
		return math.max(math.abs(hover.Location.X - yard.Location.X), math.abs(hover.Location.Y - yard.Location.Y))
			<= YardReach
	end, RepairTimeout, function()
		hover.Stop()
		TestMap.Report(case, true, "it set off for the Yuri naval yard to be repaired")
	end, "it never set off for the Yuri naval yard")
end

-- Kills a hover transport with two engineers aboard on water, and checks that they go down with it.
RunHoverSunk = function(onDone)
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
			onDone()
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

-- Trains the war factory's vehicles in turn, and checks that the slave miner, trained while Tester has no refinery,
-- gives it the prerequisite refinery before it deploys.
RunVehicles = function()
	local case = "smin-refinery"

	if Tester.HasPrerequisites({ "refinery" }) then
		TestMap.Report(case, false, "Tester had refinery before the slave miner")
		return
	end

	TrainInTurn({ "ltnk", "mind", "smin" }, function()
		Trigger.AfterDelay(SettleDelay, function()
			if #Tester.GetActorsByType("smin") ~= 1 or #Tester.GetActorsByType("yarefn") ~= 0 then
				TestMap.Report(case, false, "Tester's miners weren't one undeployed slave miner")
				return
			end

			if not Tester.HasPrerequisites({ "refinery" }) then
				TestMap.Report(case, false, "the slave miner gave Tester no refinery")
				return
			end

			TestMap.Report(case, true, "the undeployed slave miner gave Tester refinery")
			TrainInTurn({ "pcv" })
		end)
	end)
end

-- Runs the hover transport's cases in turn: it crosses the water, another sinks, and then the first unloads its
-- engineers and takes a repair order. Engineers outlive a transport sunk on water only if it may put passengers out
-- on water and they can stand there. A break allowing both would also have the first transport put its engineers
-- out on water when told to unload there, failing the unloading; so the sinking runs before the unloading, and that
-- break fails the sinking.
RunHover = function()
	RunHoverCrosses(function(hover, passengers)
		RunHoverSunk(function()
			RunHoverUnloads(hover, passengers, function()
				RunHoverRepairOrder(hover)
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("yuri-units", { "yengineer", "yuri", "yuripr", "ltnk", "mind", "smin", "smin-refinery", "pcv",
		"yhvr", "engineer-captures", "hover-crosses", "hover-sunk", "hover-unloads", "hover-repair-order" })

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
