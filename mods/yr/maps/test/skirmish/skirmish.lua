--[[
   Regression test for a long game of AIs: four AIs, two Allied and two Soviet, build up and fight for twenty
   minutes with the new units and buildings that the AI's build lists name.

   It plays itself. Run
     tools/testmaps/run_test_map.py skirmish --timeout 2400
   which starts the game on this map and prints the "TEST skirmish" lines of the lua log; the timeout allows for slow
   machines. AI1 to AI4 fight each other while Observer, the local player, watches the whole map:
     plays   the AIs play twenty minutes of game time, which the runner fails if the game crashes or throws first.
   Its verdict lists the most of each new type the AIs had on the field at once. That is a record, not a check: the
   AI picks at random among the buildings it still wants, so one may come too late to finish in twenty minutes.
   The camera tours the map and each base in turn, so a run can also be watched.

   A map launched this way plays at the default speed, whatever its options say, so twenty minutes of game time take
   twenty of the clock.
]]

-- Every AI starts rich, so that twenty minutes reach late-game armies.
StartingCash = 50000

-- Each AI starts from a construction yard in its own corner. Given MCVs instead, the AIs drive them towards the
-- middle of the map before deploying, away from where the camera looks.
Bases = {
	{ Player = "AI1", Yard = "gacnst", Cell = CPos.New(27, -9) },
	{ Player = "AI2", Yard = "gacnst", Cell = CPos.New(119, -101) },
	{ Player = "AI3", Yard = "nacnst", Cell = CPos.New(81, 45) },
	{ Player = "AI4", Yard = "nacnst", Cell = CPos.New(173, -47) },
}

Tour = {
	CPos.New(100, -28),
	Bases[1].Cell,
	Bases[2].Cell,
	Bases[3].Cell,
	Bases[4].Cell,
}

TourStep = DateTime.Seconds(30)

-- The new units and buildings that the AI's build lists name and that bring mechanics of their own: the Guardian GI,
-- battle fortress, robot tank and siege chopper, the industrial plant and the robot control center, the V3 launcher,
-- Boris, the terror drone and the chrono legionnaire. The lists also name the Allied dog, which is upstream's dog with
-- art, voices and a name of its own, and the dreadnought, which no AI can build on this map's dry land.
WatchedTypes = { "ggi", "bfrt", "robo", "schp", "naindp", "garobo", "v3", "boris", "dron", "cleg" }

-- A unit built and lost between two counts goes uncounted.
CountStep = DateTime.Seconds(30)
PlayTime = DateTime.Minutes(20)

-- The four AI players, and the most of each watched type they had on the field at once.
AIs = { }
MostSeen = { }

local function ShowNext(index)
	Camera.Position = Map.CenterOfCell(Tour[index])
	Trigger.AfterDelay(TourStep, function() ShowNext(index % #Tour + 1) end)
end

local function CountWatchedTypes()
	for _, actorType in ipairs(WatchedTypes) do
		local seen = 0
		for _, ai in ipairs(AIs) do
			seen = seen + #ai.GetActorsByType(actorType)
		end

		if seen > (MostSeen[actorType] or 0) then
			MostSeen[actorType] = seen
		end
	end
end

local function DescribeMostSeen()
	local counts = { }
	for _, actorType in ipairs(WatchedTypes) do
		counts[#counts + 1] = actorType .. " " .. (MostSeen[actorType] or 0)
	end

	return table.concat(counts, ", ")
end

WorldLoaded = function()
	TestMap.Start("skirmish", { "plays" })

	for _, base in ipairs(Bases) do
		local ai = Player.GetPlayer(base.Player)
		ai.Cash = StartingCash
		Actor.Create(base.Yard, true, { Owner = ai, Location = base.Cell })
		AIs[#AIs + 1] = ai
	end

	for tick = CountStep, PlayTime - CountStep, CountStep do
		Trigger.AfterDelay(tick, CountWatchedTypes)
	end

	Trigger.AfterDelay(PlayTime, function()
		CountWatchedTypes()
		TestMap.Report("plays", true, "the AIs played twenty minutes; the most on the field at once: " .. DescribeMostSeen())
	end)

	ShowNext(1)
end
