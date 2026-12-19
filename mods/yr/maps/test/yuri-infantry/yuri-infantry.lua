--[[
   Regression test for the Yuri side's infantry: its initiate, the dogs a captured barracks lets it train, and the
   soldiers its own buildings leave behind when they are sold or destroyed; a building Tester takes from Enemy leaves
   the crew of that building's builder instead.

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-infantry
   which starts the game on this map and prints the "TEST yuri-infantry" lines of the lua log.
   Tester, of the Yuri side, has a power plant and a barracks; Enemy has a Soviet barracks and Allied an Allied one,
   and both are Tester's enemies. The buildings the cases sell are the map's, as a building a script creates plays
   its build-up first, during which it can't be sold:
     initiate-fires-in-open         an initiate in the open shoots an Enemy conscript that holds its fire;
     initiate-fires-from-garrison   an initiate aboard a bunker shoots an Enemy conscript beside it;
     initiate-fires-from-fortress   an initiate aboard a battle fortress shoots an Enemy conscript beside it;
     elite-initiate-fires-...       the same three, each with an elite initiate, which fires its elite weapons;
     dogs-from-captured-barracks    both dogs are refused until Tester takes a barracks, and then only the dog of
                                    the side whose barracks it took is trained;
     crew-on-sale                   a sold Yuri barracks leaves an initiate, each construction yard made for Tester,
                                    Yuri, Allied or Soviet, its Yuri engineer alone, and each naval yard and the
                                    Yuri wall nothing;
     crew-on-death                  every Yuri building, destroyed in turn, leaves its own crew, and the naval yard,
                                    the psychic tower and the wall none;
     captured-building-crew         a Soviet barracks that Tester takes from Enemy and sells leaves a conscript.
   The crew cases count every soldier type a crew could hold, so a crew of the wrong side's soldiers fails as surely
   as a missing one.
   The map's weapons make the conscript's carbine harmless, and each conscript the initiates shoot wears an armor
   that only the weapon its case checks harms, so a case passes only if the initiate fires that weapon. The cases
   run one after another, and each clears the soldiers it made before passing, so no soldier of one case fights in
   the next and every count starts afresh. A failed case ends the run, and every case without a verdict then fails
   as not run. The camera looks at Tester's buildings, so a run can also be watched.
]]

-- Tester, of the Yuri side, trains and owns everything this map checks.
Tester = Player.GetPlayer("Tester")

-- Enemy owns the Soviet barracks whose dog Tester trains once it has taken it, and the conscripts shot at.
Enemy = Player.GetPlayer("Enemy")

-- Allied owns the Allied barracks whose dog is checked once Tester takes it.
Allied = Player.GetPlayer("Allied")

-- Enough for every building and soldier created here.
StartingCash = 50000

-- An actor the script creates joins the world at the end of the tick, so the script waits before counting.
SettleDelay = DateTime.Seconds(1)

-- The initiate's first shot lands well within this.
FireTimeout = DateTime.Seconds(20)

-- The engineer walks to the building and takes it well within this.
CaptureTimeout = DateTime.Seconds(45)

-- A sold building is gone from the world well within this.
SellTimeout = DateTime.Seconds(30)

-- Every soldier type a crew could hold, counted before and after each sale and each death, so a crew of the wrong
-- side's soldiers fails as surely as a missing one.
CrewTypes = { "init", "yengineer", "e2", "sengineer", "e1", "engineer" }

-- The other soldiers the cases make: the dogs and the conscripts the initiates shoot.
CaseSoldierTypes = { "ydog", "yadog", "e2.open", "e2.open.elite", "e2.garrison", "e2.garrison.elite" }

-- Where crew-on-death creates each building in turn: clear of the map's own, and far from the map's edges, since a
-- crew comes out on its building's cells, and a soldier off the map stops the game.
DeathCell = CPos.New(90, 4)

-- Every Yuri building and the soldiers it leaves when destroyed, as our rules list them (D-086); a type it leaves
-- none of is left out. The naval yard, the psychic tower and the wall leave none.
Survivors = {
	{ type = "yacnst", crew = { yengineer = 1, init = 6 } },
	{ type = "yapowr", crew = { init = 3 } },
	{ type = "yabrck", crew = { init = 3 } },
	{ type = "yaweap", crew = { init = 6 } },
	{ type = "yappet", crew = { init = 7 } },
	{ type = "yagntc", crew = { init = 7 } },
	{ type = "yagrnd", crew = { init = 3 } },
	{ type = "yarefn", crew = { init = 3 } },
	{ type = "napsis", crew = { init = 3 } },
	{ type = "yatech", crew = { init = 9 } },
	{ type = "naclon", crew = { init = 4 } },
	{ type = "yayard", crew = {} },
	{ type = "yapsyt", crew = {} },
	{ type = "gafwll", crew = {} }
}

-- Enemy's barracks, which the dogs case takes.
EnemyBarracks = nil

-- Allied's barracks, taken by the dogs case for the allied dog.
AlliedBarracks = nil

-- The barracks, the three construction yards, the three naval yards and the wall that crew-on-sale sells, and the
-- Soviet barracks that captured-building-crew takes and sells, which the map places: a building a script creates
-- plays its build-up first, during which it can't be sold.
-- luacheck: read globals SoldBarracks SoldYard SoldAlliedYard SoldSovietYard TakenBarracks
-- luacheck: read globals SoldAlliedNavalYard SoldSovietNavalYard SoldYuriNavalYard SoldYuriWall

-- Returns the number of actors of the type the player owns.
CountOf = function(player, actorType)
	return #player.GetActorsByType(actorType)
end

-- Returns true when the actor is dead or its health is below the given health.
Hurt = function(actor, health)
	return actor.IsDead or actor.Health < health
end

-- Creates Tester's engineer at the cell and sends it to take the building; onTaken() runs once Tester owns it, and
-- the case fails when the building is still someone else's after CaptureTimeout.
Capture = function(engineerCell, building, case, onTaken)
	local engineer = Actor.Create("yengineer", true, { Owner = Tester, Location = engineerCell })

	engineer.Capture(building)

	TestMap.WaitFor(case, function() return building.Owner == Tester end, CaptureTimeout,
		onTaken,
		"the engineer never took the " .. building.Type)
end

-- Destroys every actor of the types that the player owns.
DestroyAll = function(player, actorTypes)
	for _, actorType in ipairs(actorTypes) do
		for _, unit in ipairs(player.GetActorsByType(actorType)) do
			unit.Destroy()
		end
	end
end

-- Destroys every soldier the cases make that Tester or Enemy owns, so no soldier of one case fights in the next, and
-- calls onCleared() once they have left the world, so every count of the next case starts afresh.
ClearSoldiers = function(onCleared)
	for _, player in ipairs({ Tester, Enemy }) do
		DestroyAll(player, CrewTypes)
		DestroyAll(player, CaseSoldierTypes)
	end

	Trigger.AfterDelay(SettleDelay, onCleared)
end

-- The conscripts the initiates shoot, by rank: each wears an armor that only the one weapon the initiate should
-- fire there harms (weapons.yaml), so a shot of any other weapon of its own, or of the carbine, leaves it whole.
-- The open targets serve the open and the battle fortress, which fires its passengers' open blasts.
OpenTarget = { rookie = "e2.open", elite = "e2.open.elite" }
GarrisonTarget = { rookie = "e2.garrison", elite = "e2.garrison.elite" }

-- How a case's report names the initiate of its rank.
InitiateName = { rookie = "the initiate", elite = "the elite initiate" }

-- Raises the initiate to the rank: an elite initiate fires its elite weapons in place of its plain ones.
Promote = function(initiate, rank)
	if rank == "elite" then
		initiate.GiveLevels(initiate.MaxLevel, true)
	end
end

-- Returns the case at the rank as TestMap.RunInTurn runs it, a function of onDone.
Ranked = function(run, case, rank)
	return function(onDone)
		run(case, rank, onDone)
	end
end

-- An initiate of the rank in the open shoots an Enemy conscript that holds its fire.
RunInitiateFiresInOpen = function(case, rank, onDone)
	local initiate = Actor.Create("init", true, { Owner = Tester, Location = CPos.New(60, 14) })

	Promote(initiate, rank)

	local conscript = Actor.Create(OpenTarget[rank], true, { Owner = Enemy, Location = CPos.New(63, 14) })

	-- Both hold their fire, so the conscript can't kill the initiate first and the initiate fires only when ordered,
	-- once the two have joined the world: an attack order needs its target in the world.
	initiate.Stance = "HoldFire"
	conscript.Stance = "HoldFire"

	Trigger.AfterDelay(SettleDelay, function()
		local health = conscript.Health

		initiate.Attack(conscript, true, true)

		TestMap.WaitFor(case, function() return Hurt(conscript, health) end, FireTimeout,
			function()
				TestMap.Report(case, true, InitiateName[rank] .. " shot the conscript in the open")
				ClearSoldiers(onDone)
			end,
			"the conscript never lost health to " .. InitiateName[rank] .. " in the open")
	end)
end

-- An initiate of the rank aboard a bunker shoots an Enemy conscript beside it.
RunInitiateFiresFromGarrison = function(case, rank, onDone)
	local bunker = Actor.Create("nabnkr", true, { Owner = Tester, Location = CPos.New(70, 14) })

	-- Created outside the world, as LoadPassenger asks, raised to its rank, and put aboard.
	local initiate = Actor.Create("init", false, { Owner = Tester })

	Promote(initiate, rank)

	bunker.LoadPassenger(initiate)

	local conscript = Actor.Create(GarrisonTarget[rank], true, { Owner = Enemy, Location = CPos.New(70, 17) })

	-- The conscript holds its fire, so only the initiate aboard shoots.
	conscript.Stance = "HoldFire"

	local health = conscript.Health

	TestMap.WaitFor(case, function() return Hurt(conscript, health) end, FireTimeout,
		function()
			TestMap.Report(case, true, InitiateName[rank] .. " shot the conscript from the bunker")
			bunker.Destroy()
			ClearSoldiers(onDone)
		end,
		"the conscript never lost health to " .. InitiateName[rank] .. " in the bunker")
end

-- An initiate of the rank aboard a battle fortress shoots an Enemy conscript beside it.
RunInitiateFiresFromFortress = function(case, rank, onDone)
	local fortress = Actor.Create("bfrt", true, { Owner = Tester, Location = CPos.New(80, 14) })

	-- Created outside the world, as LoadPassenger asks, raised to its rank, and put aboard.
	local initiate = Actor.Create("init", false, { Owner = Tester })

	Promote(initiate, rank)

	fortress.LoadPassenger(initiate)

	local conscript = Actor.Create(OpenTarget[rank], true, { Owner = Enemy, Location = CPos.New(83, 14) })

	-- The conscript holds its fire, so only the initiate aboard shoots.
	conscript.Stance = "HoldFire"

	-- An attack order needs its target in the world, which the conscript joins at the end of the tick.
	Trigger.AfterDelay(SettleDelay, function()
		local health = conscript.Health

		-- The fortress fires from where it stands: one that drove onto the conscript could crush it, and a crushed
		-- conscript must not pass as a shot.
		fortress.Attack(conscript, false, true)

		TestMap.WaitFor(case, function() return Hurt(conscript, health) end, FireTimeout,
			function()
				TestMap.Report(case, true, InitiateName[rank] .. " shot the conscript from the battle fortress")
				fortress.Destroy()
				ClearSoldiers(onDone)
			end,
			"the conscript never lost health to " .. InitiateName[rank] .. " in the battle fortress")
	end)
end

-- Both dogs are refused until Tester takes a barracks, and then only the dog of that barracks' side is trained.
RunDogsFromCapturedBarracks = function(onDone)
	local case = "dogs-from-captured-barracks"

	-- With no barracks for dogs at all, both are refused.
	TestMap.CheckRefused(Tester, "ydog", case, function()
		TestMap.CheckRefused(Tester, "yadog", case, function()
			Capture(CPos.New(62, 30), EnemyBarracks, case, function()
				-- The Soviet barracks trains the Soviet dog.
				TestMap.Train(Tester, "ydog", case, function()
					-- The allied dog is still refused by a Soviet barracks.
					TestMap.CheckRefused(Tester, "yadog", case, function()
						Capture(CPos.New(74, 30), AlliedBarracks, case, function()
							-- Now the Allied barracks trains the allied dog too.
							TestMap.Train(Tester, "yadog", case, function()
								TestMap.Report(case, true,
									"both dogs were refused at first and each came only from a captured barracks")
								ClearSoldiers(onDone)
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end

-- Counts Tester's soldiers of every crew type, so that a sale or a death is checked for each soldier it could leave.
CountCrew = function()
	local counts = {}

	for _, crewType in ipairs(CrewTypes) do
		counts[crewType] = CountOf(Tester, crewType)
	end

	return counts
end

-- Returns, for the first crew type of which more or fewer came between the counts before and after than the crew
-- names, how many came and how many it names, none for a type it doesn't name; nil when each came as named.
CrewDifference = function(before, after, crew)
	for _, crewType in ipairs(CrewTypes) do
		local came = after[crewType] - before[crewType]
		local wanted = crew[crewType] or 0

		if came ~= wanted then
			return came .. " " .. crewType .. ", expected " .. wanted
		end
	end

	return nil
end

-- Sells each building of sales in turn, from position index, and checks the crew it leaves; onSold() runs once all
-- have passed. A sold building's crew joins the world before the building leaves it, so the counts are taken as soon
-- as it is gone.
SellInTurn = function(case, sales, index, onSold)
	local sale = sales[index]

	if not sale then
		onSold()
		return
	end

	-- A sold building's properties go with it, so its type is read first.
	local buildingType = sale.building.Type
	local before = CountCrew()

	sale.building.Sell()

	TestMap.WaitFor(case, function() return sale.building.IsDead end, SellTimeout,
		function()
			local difference = CrewDifference(before, CountCrew(), sale.crew)

			if difference then
				TestMap.Report(case, false, "the sold " .. buildingType .. " left " .. difference)
				return
			end

			SellInTurn(case, sales, index + 1, onSold)
		end,
		"the " .. buildingType .. " never died after it was sold")
end

-- Creates and destroys each building of Survivors in turn, from position index, and checks the soldiers it leaves;
-- onKilled() runs once all have passed. The soldiers each leaves are cleared before the next is made, so each count
-- starts afresh.
KillInTurn = function(case, index, onKilled)
	local entry = Survivors[index]

	if not entry then
		onKilled()
		return
	end

	local building = Actor.Create(entry.type, true, { Owner = Tester, Location = DeathCell })

	-- It joins the world at the end of the tick. An explosion is a kind of damage every survivor list names.
	Trigger.AfterDelay(SettleDelay, function()
		local before = CountCrew()

		building.Kill("ExplosionDeath")

		Trigger.AfterDelay(SettleDelay, function()
			local difference = CrewDifference(before, CountCrew(), entry.crew)

			if difference then
				TestMap.Report(case, false, "the destroyed " .. entry.type .. " left " .. difference)
				return
			end

			ClearSoldiers(function() KillInTurn(case, index + 1, onKilled) end)
		end)
	end)
end

-- The map gives Tester a Yuri barracks and three construction yards, Yuri, Allied and Soviet, each of which leaves
-- its crew when sold, and three naval yards and a Yuri wall, which leave none, as upstream's naval yards and walls
-- leave none to any side. The test's costs (rules.yaml) let the barracks' sale pay for one initiate and each yard's
-- for its Yuri engineer and no initiate, so each count is exact whatever the import gives, and each naval yard's and
-- the wall's for an initiate, which their rules keep back.
RunCrewOnSale = function(onDone)
	local case = "crew-on-sale"

	-- The map's actors are globals only once the map runs, so the list is made here.
	local sales = {
		{ building = SoldBarracks, crew = { init = 1 } },
		{ building = SoldYard, crew = { yengineer = 1 } },
		{ building = SoldAlliedYard, crew = { yengineer = 1 } },
		{ building = SoldSovietYard, crew = { yengineer = 1 } },
		{ building = SoldAlliedNavalYard, crew = {} },
		{ building = SoldSovietNavalYard, crew = {} },
		{ building = SoldYuriNavalYard, crew = {} },
		{ building = SoldYuriWall, crew = {} }
	}

	SellInTurn(case, sales, 1, function()
		TestMap.Report(case, true,
			"the sold barracks left an initiate, each sold yard its Yuri engineer alone, and each naval yard and the "
				.. "wall nothing")
		ClearSoldiers(onDone)
	end)
end

-- Every Yuri building, destroyed, leaves its crew, and the naval yard, the psychic tower and the wall none.
RunCrewOnDeath = function(onDone)
	local case = "crew-on-death"

	KillInTurn(case, 1, function()
		TestMap.Report(case, true, "each of the " .. #Survivors .. " Yuri buildings left its own crew")
		ClearSoldiers(onDone)
	end)
end

-- A building Tester takes from Enemy leaves the crew of its builder, a conscript at the test's costs, not initiates.
RunCapturedBuildingCrew = function(onDone)
	local case = "captured-building-crew"

	Capture(CPos.New(100, 30), TakenBarracks, case, function()
		SellInTurn(case, { { building = TakenBarracks, crew = { e2 = 1 } } }, 1, function()
			TestMap.Report(case, true, "the captured barracks left its builder's conscript")
			ClearSoldiers(onDone)
		end)
	end)
end

WorldLoaded = function()
	Tester.Cash = StartingCash

	Actor.Create("nanrct", true, { Owner = Tester, Location = CPos.New(54, 24) })
	Actor.Create("yabrck", true, { Owner = Tester, Location = CPos.New(60, 24) })

	EnemyBarracks = Actor.Create("nahand", true, { Owner = Enemy, Location = CPos.New(60, 34) })
	AlliedBarracks = Actor.Create("gapile", true, { Owner = Allied, Location = CPos.New(72, 34) })

	TestMap.Start("yuri-infantry", {
		"initiate-fires-in-open",
		"elite-initiate-fires-in-open",
		"initiate-fires-from-garrison",
		"elite-initiate-fires-from-garrison",
		"initiate-fires-from-fortress",
		"elite-initiate-fires-from-fortress",
		"dogs-from-captured-barracks",
		"crew-on-sale",
		"crew-on-death",
		"captured-building-crew"
	})

	TestMap.Look(CPos.New(70, 24))

	-- The buildings join the world at the end of this tick, so the cases start after SettleDelay.
	Trigger.AfterDelay(SettleDelay, function()
		TestMap.RunInTurn({
			Ranked(RunInitiateFiresInOpen, "initiate-fires-in-open", "rookie"),
			Ranked(RunInitiateFiresInOpen, "elite-initiate-fires-in-open", "elite"),
			Ranked(RunInitiateFiresFromGarrison, "initiate-fires-from-garrison", "rookie"),
			Ranked(RunInitiateFiresFromGarrison, "elite-initiate-fires-from-garrison", "elite"),
			Ranked(RunInitiateFiresFromFortress, "initiate-fires-from-fortress", "rookie"),
			Ranked(RunInitiateFiresFromFortress, "elite-initiate-fires-from-fortress", "elite"),
			RunDogsFromCapturedBarracks,
			RunCrewOnSale,
			RunCrewOnDeath,
			RunCapturedBuildingCrew
		})
	end)
end
