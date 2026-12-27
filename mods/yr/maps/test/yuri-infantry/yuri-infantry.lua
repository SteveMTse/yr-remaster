--[[
   Regression test for the Yuri side's infantry: its initiate, and the dogs a captured barracks lets it train. The
   crew that leaves a building is the building-crews map's (D-155).

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-infantry
   which starts the game on this map and prints the "TEST yuri-infantry" lines of the lua log.
   Tester, of the Yuri side, has a power plant and a barracks; Enemy has a Soviet barracks and Allied an Allied one,
   and both are Tester's enemies:
     initiate-fires-in-open         an initiate in the open shoots an Enemy conscript that holds its fire;
     initiate-fires-from-garrison   an initiate aboard a bunker shoots an Enemy conscript beside it;
     initiate-fires-from-fortress   an initiate aboard a battle fortress shoots an Enemy conscript beside it;
     elite-initiate-fires-...       the same three, each with an elite initiate, which fires its elite weapons;
     dogs-from-captured-barracks    both dogs are refused until Tester takes a barracks, and then only the dog of
                                    the side whose barracks it took is trained;
     dog-from-china-barracks        once the Soviet barracks is gone the Soviet kind of dog is refused again, and
                                    China's barracks, of the Soviet kind, trains it once Tester takes it.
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

-- The soldiers a case may leave behind: its initiates, and the engineers and soldiers that it makes.
LeftoverTypes = { "init", "yengineer", "e2", "sengineer", "e1", "engineer" }

-- The other soldiers the cases make: the dogs and the conscripts the initiates shoot.
CaseSoldierTypes = { "ydog", "yadog", "e2.open", "e2.open.elite", "e2.garrison", "e2.garrison.elite" }

-- Enemy's barracks, which the dogs case takes.
EnemyBarracks = nil

-- Allied's barracks, taken by the dogs case for the allied dog.
AlliedBarracks = nil

-- China's barracks, which Enemy holds and the China case takes.
ChinaBarracks = nil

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
		DestroyAll(player, LeftoverTypes)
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

-- China's barracks is of the Soviet kind (docs/design/china-side.md): taking one trains the Soviet kind of dog, which
-- the Yuri barracks alone never does.
RunDogFromChinaBarracks = function(onDone)
	local case = "dog-from-china-barracks"

	EnemyBarracks.Destroy()
	Trigger.AfterDelay(SettleDelay, function()
		TestMap.CheckRefused(Tester, "ydog", case, function()
			Capture(CPos.New(68, 30), ChinaBarracks, case, function()
				TestMap.Train(Tester, "ydog", case, function()
					TestMap.Report(case, true, "the Soviet kind of dog came only from China's captured barracks")
					ClearSoldiers(onDone)
				end)
			end)
		end)
	end)
end

WorldLoaded = function()
	Tester.Cash = StartingCash

	Actor.Create("nanrct", true, { Owner = Tester, Location = CPos.New(54, 24) })
	Actor.Create("yabrck", true, { Owner = Tester, Location = CPos.New(60, 24) })

	EnemyBarracks = Actor.Create("nahand", true, { Owner = Enemy, Location = CPos.New(60, 34) })
	AlliedBarracks = Actor.Create("gapile", true, { Owner = Allied, Location = CPos.New(72, 34) })
	ChinaBarracks = Actor.Create("cnhand", true, { Owner = Enemy, Location = CPos.New(66, 34) })

	TestMap.Start("yuri-infantry", {
		"initiate-fires-in-open",
		"elite-initiate-fires-in-open",
		"initiate-fires-from-garrison",
		"elite-initiate-fires-from-garrison",
		"initiate-fires-from-fortress",
		"elite-initiate-fires-from-fortress",
		"dogs-from-captured-barracks",
		"dog-from-china-barracks"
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
			RunDogFromChinaBarracks
		})
	end)
end
