--[[
   Regression test for ships' repair: a damaged ship ordered to a naval yard waits beside it while the yard repairs it,
   at its owner's cost, since it can't reach the yard's centre (D-102).

   It plays itself. Run
     tools/testmaps/run_test_map.py ship-repair
   which starts the game on this map and prints the "TEST ship-repair" lines of the lua log.
   Tester owns every yard and every ship. The map places the six yards on its sea, as a building a script creates plays
   its build-up first: one of each side's in the first row, and in the second row three Yuri yards that their cases
   destroy, sell and hand to Enemy. Each case places its own ship six cells east of a yard and removes it once done.
   The cases:
     allied-yard        a damaged destroyer ordered to the Allied yard is repaired whole beside it, at the cost of
                        each step;
     soviet-yard        so is one ordered to the Soviet yard;
     yuri-yard          and one ordered to the Yuri yard;
     squid-repaired     a damaged giant squid is repaired whole too;
     hover-repaired     and a damaged hover transport;
     waits-for-money    a ship whose owner has no money isn't repaired until the money comes, and then is whole;
     ordered-away       a ship sent elsewhere mid-repair is repaired no further;
     whole-ignored      a whole ship ordered to a yard stays where it is;
     yard-destroyed     a ship whose yard is destroyed mid-repair is repaired no further;
     yard-sold          nor one whose yard is sold;
     yard-captured      nor one whose yard Enemy takes, as a captured actor is a new target to the engine.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's yard as it starts, so a run can also be watched.

   The map's rules fix every number a case counts on: each yard repairs 100 hit points a step, a step every ten
   ticks, and a whole repair costs half a ship's cost; every ship has a strength of 2000 and costs 2000.
]]

-- The yards the map places: see above.
-- luacheck: read globals AlliedYard SovietYard YuriYard DestroyedYard SoldYard
-- yard-captured hands CapturedYard to Enemy.
-- luacheck: globals CapturedYard

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Where a case's ship starts, from its yard's top-left cell: six cells east of the yard's four, on the sea, beyond the
-- four cells within which it is repaired, so that it moves first.
ShipOffset = CVec.New(10, 1)

-- Where ordered-away sends its ship: far off on the sea, well beyond the yard's reach.
AwayOffset = CVec.New(10, 12)

-- A ship starts at half its strength, 1000 of 2000, so a whole repair takes ten steps of 100 at 50 each.
WholeCost = 500

-- Plenty for every repair here.
StartingCash = 10000

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second after
-- it places them.
SettleDelay = DateTime.Seconds(1)

-- A ship sails the six cells to its yard within seconds, and ten steps take a hundred ticks: forty seconds leave no
-- doubt that a ship not yet whole never will be.
RepairTimeout = DateTime.Seconds(40)

-- How long a case watches a ship that must not be repaired, or must not move: long enough for several steps.
StillWatch = DateTime.Seconds(4)

-- A sold yard plays its build-up backwards before it goes, in a few seconds.
SellTimeout = DateTime.Seconds(10)

-- Creates a destroyer, or a ship of the given type, of Tester's at its yard's starting cell, holding its fire, at half
-- its strength.
CreateDamagedShip = function(yard, type)
	local ship = Actor.Create(type or "dest", true, { Owner = Tester, Location = yard.Location + ShipOffset,
		Facing = Angle.West })
	ship.Stance = "HoldFire"
	ship.Health = math.floor(ship.MaxHealth / 2)

	return ship
end

-- Calls onWhole once the ship is whole, looking once a second; fails the case if it isn't within RepairTimeout.
WhenWhole = function(case, ship, onWhole)
	TestMap.WaitFor(case, function() return ship.Health == ship.MaxHealth end, RepairTimeout, onWhole,
		"it was never repaired whole")
end

-- Calls onStarted once the yard has repaired the ship at least one step, looking every tick; fails the case if it
-- hasn't within RepairTimeout.
WhenRepairing = function(case, ship, onStarted)
	local start = ship.Health
	TestMap.Poll(1, RepairTimeout, function() return ship.Health > start end, onStarted, function()
		TestMap.Report(case, false, "the yard never began to repair it")
	end)
end

-- Calls onStill if the ship's health doesn't rise for StillWatch, looking every tick; fails the case with failure and
-- the rise if it does. Only a rise counts, as a destroyed yard's blast may hurt the ship.
WhenUnrepaired = function(case, ship, failure, onStill)
	local health = ship.Health
	TestMap.Poll(1, StillWatch, function() return ship.Health > health end, function()
		TestMap.Report(case, false, failure .. ": from " .. health .. " to " .. ship.Health)
	end, onStill)
end

-- Passes the case if the ship's health doesn't rise for StillWatch from the next tick, once what the case has just done
-- has taken effect: a change of owner, or a building's removal, waits for the end of the tick.
PassIfUnrepaired = function(case, ship, failure, success, onDone)
	Trigger.AfterDelay(1, function()
		WhenUnrepaired(case, ship, failure, function()
			ship.Destroy()
			TestMap.Report(case, true, success)
			onDone()
		end)
	end)
end

-- Orders a damaged ship of the type to the yard, and passes the case once it is whole, at the cost of a whole repair.
RunRepairedWhole = function(case, yard, type, onDone)
	TestMap.Look(yard.Location)
	local ship = CreateDamagedShip(yard, type)

	Trigger.AfterDelay(SettleDelay, function()
		local cash = Tester.Cash
		ship.OrderRepair(yard)

		WhenWhole(case, ship, function()
			local paid = cash - Tester.Cash
			ship.Destroy()
			if paid ~= WholeCost then
				TestMap.Report(case, false, "its repair cost " .. paid .. ", not " .. WholeCost)
				return
			end

			TestMap.Report(case, true, "it was repaired whole beside the yard for " .. paid)
			onDone()
		end)
	end)
end

RunAlliedYard = function(onDone)
	RunRepairedWhole("allied-yard", AlliedYard, "dest", onDone)
end

RunSovietYard = function(onDone)
	RunRepairedWhole("soviet-yard", SovietYard, "dest", onDone)
end

RunYuriYard = function(onDone)
	RunRepairedWhole("yuri-yard", YuriYard, "dest", onDone)
end

RunSquidRepaired = function(onDone)
	RunRepairedWhole("squid-repaired", AlliedYard, "sqd", onDone)
end

RunHoverRepaired = function(onDone)
	RunRepairedWhole("hover-repaired", SovietYard, "yhvr", onDone)
end

-- A ship that cannot pay for its repairs waits unrepaired, and is made whole once the money arrives.
RunWaitsForMoney = function(onDone)
	local case = "waits-for-money"
	TestMap.Look(YuriYard.Location)

	local ship = CreateDamagedShip(YuriYard)

	Trigger.AfterDelay(SettleDelay, function()
		Tester.Cash = 0
		ship.OrderRepair(YuriYard)

		Trigger.AfterDelay(StillWatch, function()
			WhenUnrepaired(case, ship, "it was repaired without money", function()
				Tester.Cash = StartingCash

				WhenWhole(case, ship, function()
					ship.Destroy()
					TestMap.Report(case, true, "it waited without money, and was repaired whole once the money came")
					onDone()
				end)
			end)
		end)
	end)
end

-- A ship sent away in the middle of a repair is not repaired any further.
RunOrderedAway = function(onDone)
	local case = "ordered-away"
	TestMap.Look(AlliedYard.Location)

	local ship = CreateDamagedShip(AlliedYard)

	Trigger.AfterDelay(SettleDelay, function()
		ship.OrderRepair(AlliedYard)

		WhenRepairing(case, ship, function()
			ship.Stop()
			ship.Move(AlliedYard.Location + AwayOffset)
			PassIfUnrepaired(case, ship, "it was repaired after it was sent away",
				"sent away mid-repair, it was repaired no further", onDone)
		end)
	end)
end

-- A ship already at full strength does not sail to the yard to be repaired.
RunWholeIgnored = function(onDone)
	local case = "whole-ignored"
	TestMap.Look(SovietYard.Location)

	local ship = CreateDamagedShip(SovietYard)
	ship.Health = ship.MaxHealth

	Trigger.AfterDelay(SettleDelay, function()
		local cell = ship.Location
		ship.OrderRepair(SovietYard)

		TestMap.Poll(1, StillWatch, function()
			return ship.Location ~= cell
		end, function()
			TestMap.Report(case, false, "a whole ship set off for the yard")
		end, function()
			ship.Destroy()
			TestMap.Report(case, true, "a whole ship stayed where it was")
			onDone()
		end)
	end)
end

-- A yard destroyed while it is repairing a ship: the ship must not be repaired any further.
RunYardDestroyed = function(onDone)
	local case = "yard-destroyed"
	TestMap.Look(DestroyedYard.Location)

	local ship = CreateDamagedShip(DestroyedYard)

	Trigger.AfterDelay(SettleDelay, function()
		ship.OrderRepair(DestroyedYard)

		WhenRepairing(case, ship, function()
			DestroyedYard.Kill()
			PassIfUnrepaired(case, ship, "it was repaired after its yard was destroyed",
				"its yard destroyed mid-repair, it was repaired no further", onDone)
		end)
	end)
end

-- A yard sold while it is repairing a ship: the ship must not be repaired any further.
RunYardSold = function(onDone)
	local case = "yard-sold"
	TestMap.Look(SoldYard.Location)

	local ship = CreateDamagedShip(SoldYard)

	Trigger.AfterDelay(SettleDelay, function()
		ship.OrderRepair(SoldYard)

		WhenRepairing(case, ship, function()
			SoldYard.Sell()

			TestMap.Poll(1, SellTimeout,
				function()
					return SoldYard.IsDead
				end,
				function()
					PassIfUnrepaired(case, ship, "it was repaired after its yard was sold",
						"its yard sold mid-repair, it was repaired no further", onDone)
				end,
				function()
					TestMap.Report(case, false, "the yard was never sold")
				end)
		end)
	end)
end

-- A yard Enemy takes while it is repairing a ship: the ship must not be repaired any further.
RunYardCaptured = function(onDone)
	local case = "yard-captured"
	TestMap.Look(CapturedYard.Location)

	local ship = CreateDamagedShip(CapturedYard)

	Trigger.AfterDelay(SettleDelay, function()
		ship.OrderRepair(CapturedYard)

		WhenRepairing(case, ship, function()
			CapturedYard.Owner = Enemy
			PassIfUnrepaired(case, ship, "it was repaired after Enemy took its yard",
				"Enemy took its yard mid-repair, and it was repaired no further", onDone)
		end)
	end)
end

WorldLoaded = function()
	Tester.Cash = StartingCash

	TestMap.Start("ship-repair", { "allied-yard", "soviet-yard", "yuri-yard", "squid-repaired", "hover-repaired",
		"waits-for-money", "ordered-away", "whole-ignored", "yard-destroyed", "yard-sold", "yard-captured" })
	TestMap.RunInTurn({ RunAlliedYard, RunSovietYard, RunYuriYard, RunSquidRepaired, RunHoverRepaired, RunWaitsForMoney,
		RunOrderedAway, RunWholeIgnored, RunYardDestroyed, RunYardSold, RunYardCaptured })
end
