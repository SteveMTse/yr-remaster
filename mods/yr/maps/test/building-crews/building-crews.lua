--[[
   Regression test for the crew that leaves a building, counted as the original counts it (D-155,
   docs/design/building-crews.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py building-crews
   which starts the game on this map and prints the "TEST building-crews" lines of the lua log.
   The map's rules give each side a divisor and its buildings a refund of their own, and fix every chance at none or
   all, so each count is exact whatever the import gives. Tester is of the Yuri side, Enemy of the Soviet side and
   Allied of the Allied side; Loser is Soviet too, Sailor of a side whose crew is a ship, and Sideless of a side with
   no crew. Sold:
     yuri-sale               a Yuri player's building leaves its refund over the divisor in initiates;
     soviet-sale             a Soviet player's, as many conscripts;
     allied-sale             an Allied player's, at twice the divisor, fewer GIs;
     at-least-one            a refund below the divisor still leaves one;
     at-most-five            a refund of many more leaves five;
     engineer                a building whose every member may be an engineer leaves one, of the seller's side, and
                             the rest its soldiers, as a sale lets one engineer out at most;
     armed-technician        an armed building whose every member may be a technician leaves technicians;
     unarmed-no-technician   an unarmed one with the same chance leaves its side's soldiers;
     captured-sale           a building Tester's engineer takes leaves half as many, Tester's, and no engineer;
     captured-twice          one taken back by Enemy's engineer still leaves half, not a quarter, and Enemy's;
     given-sale              a building handed to Tester by script, not taken, leaves its whole crew, Tester's;
     neutral-sale            a building of a player who doesn't play leaves nobody;
     sold-and-killed         a building killed as it is sold, before the sale reaches its crew, leaves only what its
                             death spares, here nobody, and its sale nobody more;
     killed-after-sale       as does one killed after its sale let the crew out, in the same tick;
     sailor-sale             a building whose side's crew can't stand on its cells, ships on land, leaves nobody;
     sideless-sale           a building of a side with no crew leaves nobody.
   Destroyed, each cell of the foundation letting one out:
     falls                   a building leaves its count;
     engineer-falls          one whose every member may be an engineer leaves engineers only, as a destruction lets
                             out any number of them;
     armed-falls             an armed one whose every member may be a technician leaves a technician from its cell;
     captured-falls          a taken one half of it, each cell by the odds for a taken building;
     spared                  one whose cells spare a survivor by a chance of one in a million leaves none;
     captured-spared         as does a taken one whose cells spare one so rarely once it is taken;
     neutral-falls           a building of a player who doesn't play leaves nobody;
     sailor-falls            nor one whose crew can't stand on its cells;
     lost-owner              nor one whose owner has just lost the game;
     erased                  nor one a chrono legionnaire erases, which is killed out of the world (D-049).
   Every case counts each soldier a crew could hold, of every player, so a crew of the wrong kind or side fails as
   surely as a missing one, and every crew must come out on its building's cells, or a step from them. The cases run one
   after another, each on a cell of its own, and each clears the soldiers it made before the next. A failed case ends
   the run, and every case without a verdict then fails as not run. The camera looks at where the cases build, so a run
   can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Allied = Player.GetPlayer("Allied")
Creeps = Player.GetPlayer("Creeps")
Loser = Player.GetPlayer("Loser")
Sailor = Player.GetPlayer("Sailor")
Sideless = Player.GetPlayer("Sideless")
Players = { Tester, Enemy, Allied, Creeps, Loser, Sailor, Sideless }

-- Every soldier a crew could hold, and the sailors' ship.
CrewTypes = { "init", "yengineer", "e2", "sengineer", "e1", "engineer", "ctech", "dest" }

-- A created actor joins the world at the end of its tick, and a crew at the end of the building's last.
SettleDelay = DateTime.Seconds(1)

-- A building plays its build-up before it can be sold, and then its sale; a legionnaire takes a while to erase one.
GoneTimeout = DateTime.Seconds(60)

-- How many cells across each type's foundation is; the rest are two by two.
Foundations = { ["crewtest.armed"] = 1 }

-- An engineer walks to the building from two cells away.
CaptureTimeout = DateTime.Seconds(45)

-- The cell of each case's building, a row of them far from the map's edges: on its isometric grid, a cell's x and y
-- together must stay within the map's rows.
NextColumn = 16
NextCell = function()
	NextColumn = NextColumn + 4
	return CPos.New(NextColumn, 12)
end

-- How many of each crew soldier each player has.
CountCrew = function()
	local counts = { }
	for _, player in ipairs(Players) do
		for _, soldier in ipairs(CrewTypes) do
			counts[player.InternalName .. " " .. soldier] = #player.GetActorsByType(soldier)
		end
	end

	return counts
end

-- What came of the crew against what was due: nil when each player has gained exactly the soldiers due, else a
-- description of the first difference. `due` maps "<player> <soldier>" to a count.
CrewDifference = function(before, after, due)
	for key in pairs(due) do
		if after[key] == nil then
			return "no count for " .. key .. ", which names no player's crew soldier"
		end
	end

	for key, count in pairs(after) do
		local gained = count - before[key]
		local expected = due[key] or 0
		if gained ~= expected then
			return gained .. " " .. key .. " where " .. expected .. " were due"
		end
	end

	return nil
end

-- Destroys every crew soldier, then calls onCleared once they have left the world.
ClearSoldiers = function(onCleared)
	for _, player in ipairs(Players) do
		for _, soldier in ipairs(CrewTypes) do
			for _, unit in ipairs(player.GetActorsByType(soldier)) do
				unit.Destroy()
			end
		end
	end

	Trigger.AfterDelay(SettleDelay, onCleared)
end

-- Creates the building and calls onReady with it once it is in the world.
Build = function(type, owner, onReady)
	local building = Actor.Create(type, true, { Owner = owner, Location = NextCell() })
	TestMap.Look(building.Location)
	Trigger.AfterDelay(SettleDelay, function() onReady(building) end)
end

-- Has the player's engineer take the building, then calls onTaken.
Capture = function(case, building, engineerType, player, onTaken)
	local engineer = Actor.Create(engineerType, true, { Owner = player, Location = building.Location + CVec.New(-2, 0) })
	engineer.Capture(building)
	TestMap.WaitFor(case, function() return building.Owner == player end, CaptureTimeout, onTaken,
		player.InternalName .. "'s engineer never took the " .. building.Type)
end

-- Whether the cell is on the foundation of `size` cells across from origin, or beside it.
NearFoundation = function(cell, origin, size)
	local offset = cell - origin
	return offset.X >= -1 and offset.X <= size and offset.Y >= -1 and offset.Y <= size
end

-- The first crew soldier, of any player, that stands near none of the foundations, each of `size` cells across from
-- one of origins; nil when all do. Each case clears the soldiers before the next, so every one there is its
-- buildings'. It is asked the tick after the crew come out, when a nudged one may have taken its first step. With
-- two buildings four cells apart the two zones touch, so a crew that comes out by the other building passes: the case
-- asks only that no crew comes out away from both.
Stray = function(origins, size)
	for _, player in ipairs(Players) do
		for _, soldier in ipairs(CrewTypes) do
			for _, unit in ipairs(player.GetActorsByType(soldier)) do
				if not Utils.Any(origins, function(origin) return NearFoundation(unit.Location, origin, size) end) then
					return unit
				end
			end
		end
	end

	return nil
end

-- Ends the case once the crew that `act` lets out of the building, by selling or killing it, is the one due.
Expect = function(case, building, act, due, detail, onDone)
	local before = CountCrew()
	local origin = building.Location
	local stray = nil
	local strayAt = nil
	Trigger.OnRemovedFromWorld(building, function()
		Trigger.AfterDelay(1, function()
			stray = Stray({ origin }, Foundations[building.Type] or 2)
			strayAt = stray and stray.Location
		end)
	end)

	act(building)
	TestMap.WaitFor(case, function() return building.IsDead end, GoneTimeout, function()
		Trigger.AfterDelay(SettleDelay, function()
			local difference = CrewDifference(before, CountCrew(), due)
			if difference then
				TestMap.Report(case, false, "the " .. building.Type .. " left " .. difference)
				return
			end

			if stray then
				TestMap.Report(case, false, "a " .. stray.Type .. " of the crew came out at " .. tostring(strayAt)
					.. ", off the building at " .. tostring(origin))
				return
			end

			TestMap.Report(case, true, detail)
			ClearSoldiers(onDone)
		end)
	end, "the " .. building.Type .. " never went")
end

-- Sells the building, again each second while its build-up keeps it from selling.
Sell = function(building)
	building.Sell()
	Trigger.AfterDelay(SettleDelay, function()
		if not building.IsDead then
			Sell(building)
		end
	end)
end

Kill = function(building)
	building.Kill()
end

-- A case that builds `type` for `owner`, and sells or kills it.
Case = function(case, type, owner, act, due, detail)
	return function(onDone)
		Build(type, owner, function(building) Expect(case, building, act, due, detail, onDone) end)
	end
end

-- A case whose building Tester's engineer takes from Enemy first.
TakenCase = function(case, type, act, due, detail)
	return function(onDone)
		Build(type, Enemy, function(building)
			Capture(case, building, "yengineer", Tester, function() Expect(case, building, act, due, detail, onDone) end)
		end)
	end
end

RunCapturedTwice = function(onDone)
	local case = "captured-twice"
	Build("crewtest.dear", Enemy, function(building)
		Capture(case, building, "yengineer", Tester, function()
			Capture(case, building, "sengineer", Enemy, function()
				Expect(case, building, Sell, { ["Enemy e2"] = 3 },
					"taken back, the building left half its crew, of its last owner's side", onDone)
			end)
		end)
	end)
end

-- The loser fails its only objective, and loses the game; then its building falls. The test maps have no conquest
-- rules, so nothing else kills it, and the game ends once no player has an objective left open: Tester keeps one.
RunLostOwner = function(onDone)
	local case = "lost-owner"
	Tester.AddPrimaryObjective("Finish the crews test.")
	Build("crewtest", Loser, function(building)
		Expect(case, building, function()
			Loser.MarkFailedObjective(Loser.AddPrimaryObjective("Lose the crews test."))
			Trigger.AfterDelay(SettleDelay, function()
				if not building.IsDead then
					building.Kill()
				end
			end)
		end, { }, "the building of a player who has lost left nobody", onDone)
	end)
end

RunErased = function(onDone)
	local case = "erased"
	Build("crewtest.frail", Enemy, function(building)
		local legionnaire = Actor.Create("cleg", true, { Owner = Tester, Location = building.Location + CVec.New(-3, 0) })
		Expect(case, building, function() legionnaire.Attack(building, true, true) end, { },
			"the erased building left nobody", function()
				legionnaire.Destroy()
				onDone()
			end)
	end)
end

-- A script kills the building as it is sold: the script hears of the sale before the building's crew does, so the
-- building hears of the kill first. Its case's building spares nobody when it falls, so a crew means the sale came
-- first, or let a second crew out.
KillOnSale = function(building)
	Trigger.OnSold(building, function() building.Kill() end)
	Sell(building)
end

-- Two buildings made in one tick finish their build-up together, so selling both reaches both sales in one tick,
-- the one made first first. The second's sale kills the first, whose sale has let its crew out but which is still
-- in the world until the tick ends. Each lets its crew out once: six initiates.
RunKilledAfterSale = function(onDone)
	local case = "killed-after-sale"
	local first = Actor.Create("crewtest", true, { Owner = Tester, Location = NextCell() })
	local second = Actor.Create("crewtest", true, { Owner = Tester, Location = NextCell() })
	TestMap.Look(first.Location)
	local firstSold = false
	local order = "the second building's sale never came"
	Trigger.OnSold(first, function() firstSold = true end)
	Trigger.OnSold(second, function()
		if firstSold and not first.IsDead then
			order = nil
			first.Kill()
		else
			order = "the first building was " .. (firstSold and "already dead" or "not yet sold") .. " at the second's sale"
		end
	end)

	local origins = { first.Location, second.Location }
	local stray = nil
	local strayAt = nil
	Trigger.OnRemovedFromWorld(second, function()
		Trigger.AfterDelay(1, function()
			stray = Stray(origins, 2)
			strayAt = stray and stray.Location
		end)
	end)

	local before = CountCrew()
	local function SellBoth()
		first.Sell()
		second.Sell()
		Trigger.AfterDelay(SettleDelay, function()
			if not first.IsDead or not second.IsDead then
				SellBoth()
			end
		end)
	end

	Trigger.AfterDelay(SettleDelay, SellBoth)
	TestMap.WaitFor(case, function() return first.IsDead and second.IsDead end, GoneTimeout, function()
		Trigger.AfterDelay(SettleDelay, function()
			if order then
				TestMap.Report(case, false, order)
				return
			end

			local difference = CrewDifference(before, CountCrew(), { ["Tester init"] = 6 })
			if difference then
				TestMap.Report(case, false, "the two buildings left " .. difference)
				return
			end

			if stray then
				TestMap.Report(case, false, "a " .. stray.Type .. " of the crews came out at " .. tostring(strayAt)
					.. ", off both buildings")
				return
			end

			TestMap.Report(case, true, "killed after its sale in the same tick, the building left its crew once")
			ClearSoldiers(onDone)
		end)
	end, "the buildings never went")
end

RunGivenSale = function(onDone)
	local case = "given-sale"
	Build("crewtest", Enemy, function(building)
		building.Owner = Tester
		TestMap.WaitFor(case, function() return building.Owner == Tester end, GoneTimeout, function()
			Expect(case, building, Sell, { ["Tester init"] = 3 },
				"handed over, not taken, the building left its whole crew, of its new owner's side", onDone)
		end, "the building never changed hands")
	end)
end

Cases = {
	{ "yuri-sale", Case("yuri-sale", "crewtest", Tester, Sell, { ["Tester init"] = 3 },
		"the refund over the Yuri divisor left three initiates") },
	{ "soviet-sale", Case("soviet-sale", "crewtest", Enemy, Sell, { ["Enemy e2"] = 3 },
		"the same refund left three conscripts of a Soviet seller") },
	{ "allied-sale", Case("allied-sale", "crewtest", Allied, Sell, { ["Allied e1"] = 1 },
		"at twice the divisor, an Allied seller had one GI") },
	{ "at-least-one", Case("at-least-one", "crewtest.poor", Tester, Sell, { ["Tester init"] = 1 },
		"a refund below the divisor still left one") },
	{ "at-most-five", Case("at-most-five", "crewtest.rich", Tester, Sell, { ["Tester init"] = 5 },
		"a refund of twenty-four left five") },
	{ "engineer", Case("engineer", "crewtest.engineer", Tester, Sell, { ["Tester yengineer"] = 1, ["Tester init"] = 2 },
		"a sale let one engineer of the seller's side out, and the rest its soldiers") },
	{ "armed-technician", Case("armed-technician", "crewtest.armed", Tester, Sell, { ["Tester ctech"] = 3 },
		"every member of the armed building was a technician") },
	{ "unarmed-no-technician", Case("unarmed-no-technician", "crewtest.unarmed", Tester, Sell,
		{ ["Tester init"] = 3 }, "an unarmed building left no technician") },
	{ "captured-sale", TakenCase("captured-sale", "crewtest.engineer", Sell, { ["Tester init"] = 1 },
		"taken, it left half its crew, Tester's, and no engineer") },
	{ "captured-twice", RunCapturedTwice },
	{ "given-sale", RunGivenSale },
	{ "neutral-sale", Case("neutral-sale", "crewtest", Creeps, Sell, { },
		"a building of a player who doesn't play left nobody") },
	{ "sold-and-killed", Case("sold-and-killed", "crewtest.spared", Tester, KillOnSale, { },
		"killed as its sale ended, it left what its death spared, nobody, and its sale nobody more") },
	{ "killed-after-sale", RunKilledAfterSale },
	{ "sailor-sale", Case("sailor-sale", "crewtest", Sailor, Sell, { },
		"a crew of ships had no cell to stand on, and none came out") },
	{ "sideless-sale", Case("sideless-sale", "crewtest", Sideless, Sell, { },
		"a building of a side with no crew left nobody") },
	{ "falls", Case("falls", "crewtest", Tester, Kill, { ["Tester init"] = 3 },
		"destroyed, its cells let out its whole count") },
	{ "engineer-falls", Case("engineer-falls", "crewtest.engineer", Tester, Kill, { ["Tester yengineer"] = 3 },
		"destroyed, it let out engineers only, with no cap of one") },
	{ "armed-falls", Case("armed-falls", "crewtest.armed", Tester, Kill, { ["Tester ctech"] = 1 },
		"destroyed, the armed building's one cell let a technician out") },
	{ "captured-falls", TakenCase("captured-falls", "crewtest.spared", Kill, { ["Tester init"] = 1 },
		"taken and destroyed, it let out half, by the odds for a taken building") },
	{ "spared", Case("spared", "crewtest.spared", Tester, Kill, { },
		"cells that spare a survivor by a chance of one in a million spared none") },
	{ "captured-spared", TakenCase("captured-spared", "crewtest.flipped", Kill, { },
		"cells that spare a survivor so rarely once taken spared none") },
	{ "neutral-falls", Case("neutral-falls", "crewtest", Creeps, Kill, { },
		"a destroyed building of a player who doesn't play left nobody") },
	{ "sailor-falls", Case("sailor-falls", "crewtest", Sailor, Kill, { },
		"a destroyed building's crew of ships had no cell to stand on") },
	{ "lost-owner", RunLostOwner },
	{ "erased", RunErased }
}

WorldLoaded = function()
	local names = { }
	local runs = { }
	for i, entry in ipairs(Cases) do
		names[i] = entry[1]
		runs[i] = entry[2]
	end

	TestMap.Start("building-crews", names)
	Trigger.AfterDelay(SettleDelay, function() TestMap.RunInTurn(runs) end)
end
