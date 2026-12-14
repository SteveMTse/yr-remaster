--[[
   Regression test for the infantry only one side may build (player.yaml, allied-infantry.yaml and
   soviet-infantry.yaml): the player provides its own side's prerequisite, so a captured barracks of
   the other side doesn't give its side-only types, while the types the barracks alone allows it does.

   It plays itself. Run
     tools/testmaps/run_test_map.py sides
   which starts the game on this map and prints the "TEST sides" lines of the lua log.
   Five cases:
     allied-dog         Tester, American, with a captured Soviet barracks: the Soviet dog is refused
                        and the Allied one built;
     allied-engineer    the same for the Soviet and the Allied engineer;
     soviet-dog         Soviet, Russian, with a captured Allied barracks: the mirror of allied-dog;
     soviet-engineer    the mirror of allied-engineer;
     captured-barracks  that captured Allied barracks gives the Soviet player the Guardian GI.
   Each player's cases run one after another, since its infantry queue holds one item at a time; the
   two players' run side by side. A failed case stops its player's later cases, and the runner
   reports a case left without a verdict as failed. The map is revealed and the camera looks at
   Tester's barracks, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Soviet = Player.GetPlayer("Soviet")

-- Each player's barracks, the other side's barracks it captured, and its power plant, apart from
-- each other and from the other player's, so no building overlaps and no unit leaves into another.
-- A cell is on this isometric map only where its x is well above its y.
TesterBarracks = CPos.New(60, 10)
TesterCaptured = CPos.New(70, 10)
TesterPower = CPos.New(60, 18)
SovietBarracks = CPos.New(60, 40)
SovietCaptured = CPos.New(70, 40)
SovietPower = CPos.New(60, 48)

-- Enough for every soldier a player trains here.
StartingCash = 10000

-- A type the player must not build. Build gives the order and returns true either way, and the queue
-- drops an order it can't build without a word, so whether it took the type shows in IsProducing. No
-- function is passed: its handler would stay registered for a unit that never comes and block the
-- queue.
CheckRefused = function(player, type, case, onRefused)
	if not player.Build({ type }) then
		TestMap.Report(case, false, "the queue was busy before " .. type .. " was tried")
		return
	end

	Trigger.AfterDelay(1, function()
		if player.IsProducing(type) then
			TestMap.Report(case, false, "the queue took " .. type .. ", which the player's side forbids")
			return
		end

		onRefused()
	end)
end

-- A type the player must build.
CheckBuilt = function(player, type, case, onBuilt)
	TestMap.Train(player, type, case, function()
		TestMap.Report(case, true, type .. " trained")
		if onBuilt then
			onBuilt()
		end
	end)
end

-- One side-only pair: the other side's type first, since a refused order leaves the queue empty.
CheckSide = function(player, refused, built, case, onDone)
	CheckRefused(player, refused, case, function()
		CheckBuilt(player, built, case, onDone)
	end)
end

RunTester = function()
	CheckSide(Tester, "dog", "adog", "allied-dog", function()
		CheckSide(Tester, "sengineer", "engineer", "allied-engineer")
	end)
end

RunSoviet = function()
	CheckSide(Soviet, "adog", "dog", "soviet-dog", function()
		CheckSide(Soviet, "engineer", "sengineer", "soviet-engineer", function()
			CheckBuilt(Soviet, "ggi", "captured-barracks")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("sides", { "allied-dog", "allied-engineer", "soviet-dog", "soviet-engineer", "captured-barracks" })

	Tester.Cash = StartingCash
	Soviet.Cash = StartingCash

	-- A building keeps the faction it was made by when captured, which the Faction init sets here.
	Actor.Create("gapile", true, { Owner = Tester, Location = TesterBarracks, Faction = "america" })
	Actor.Create("nahand", true, { Owner = Tester, Location = TesterCaptured, Faction = "russia" })
	Actor.Create("gapowr", true, { Owner = Tester, Location = TesterPower, Faction = "america" })
	Actor.Create("nahand", true, { Owner = Soviet, Location = SovietBarracks, Faction = "russia" })
	Actor.Create("gapile", true, { Owner = Soviet, Location = SovietCaptured, Faction = "america" })
	Actor.Create("napowr", true, { Owner = Soviet, Location = SovietPower, Faction = "russia" })

	TestMap.Look(TesterBarracks)

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(1, function()
		RunTester()
		RunSoviet()
	end)
end
