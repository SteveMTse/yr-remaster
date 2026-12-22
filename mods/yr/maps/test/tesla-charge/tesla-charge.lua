--[[
   Regression test for Tesla troopers charging a coil (docs/design/tesla-charge.md, D-154): each trooper
   that keeps charging holds one token of the coil's `charged`; two keep the coil online without power,
   and three, or one while the power is full, make it fire its charged bolt.

   It plays itself. Run
     tools/testmaps/run_test_map.py tesla-charge
   which starts the game on this map and prints the "TEST tesla-charge" lines of the lua log.
   Tester, Russian, has one Tesla coil and, at first, power plants. Its allied Friend lends a trooper.
     full-power-plain     with power and nobody charging, the coil is online and fires its plain bolt;
     standing-beside      a trooper beside the coil that doesn't aim its charge at it charges nothing;
     one-overpowers       one trooper's charge, with power, makes it fire its charged bolt;
     steady-charge        while the trooper keeps at it the charge holds at every tick;
     charge-runs-out      once the trooper is gone the charge runs out, and the plain bolt is back;
     ally-charges         an ally's trooper charges it as the owner's does;
     short-of-power-dark  with the plants gone and nobody charging, the coil is off;
     one-short            one trooper's charge, without power, neither keeps it online nor charges its bolt;
     two-keep-online      two keep it online, with the plain bolt;
     three-overpower      three make it fire its charged bolt without power.
   What the coil is, the script reads from the owner's prerequisites that the map's rules give while the
   coil's own conditions hold. The cases run one after another; a failed one ends the run.
]]

Tester = Player.GetPlayer("Tester")
Friend = Player.GetPlayer("Friend")

-- On the map, apart from each other; the troopers stand within their charge's reach of the coil.
CoilCell = CPos.New(70, 20)
PowerPlantCells = { CPos.New(80, 10), CPos.New(60, 10) }
TrooperCells = { CPos.New(71, 22), CPos.New(69, 22), CPos.New(72, 20) }
BesideCell = CPos.New(71, 20)

-- Long enough for the coil to finish its build-up and a trooper to walk up and charge.
StateTimeout = DateTime.Seconds(20)

-- How long the steady case watches the charge, tick by tick.
SteadyTicks = DateTime.Seconds(10)

-- The coil, its owner's power plants, the trooper of the cases with power and those of the cases without.
Coil = nil
PowerPlants = { }
First = nil
Troopers = { }

-- How long a state that must not come is watched for, once the charge that might bring it has arrived.
HoldTicks = DateTime.Seconds(3)

Has = function(prerequisite)
	return Tester.HasPrerequisites({ prerequisite })
end

-- The coil's state as words, for a failure's detail.
State = function()
	return "online " .. tostring(Has("test-online")) .. ", overpowered " .. tostring(Has("test-overpowered"))
		.. ", charges " .. tostring(Has("test-charged-1")) .. "/" .. tostring(Has("test-charged-2")) .. "/"
		.. tostring(Has("test-charged-3"))
end

-- A trooper of the owner given, at the index's cell, set to charge the coil.
Charge = function(owner, index)
	local trooper = Actor.Create("shk", true, { Owner = owner, Location = TrooperCells[index] })
	trooper.Attack(Coil, true, false)
	return trooper
end

-- Waits until the check holds, then calls onDone; otherwise fails the case with the coil's state.
Await = function(case, check, what, onDone)
	TestMap.Poll(1, StateTimeout, check, onDone, function()
		TestMap.Report(case, false, what .. " never came: " .. State())
	end)
end

-- Watches the check every tick for the ticks given; passes the case if it held throughout.
Holds = function(case, check, ticks, detail, onDone)
	local watched = 0
	local function Watch()
		if not check() then
			TestMap.Report(case, false, "after " .. watched .. " ticks: " .. State())
		elseif watched >= ticks then
			TestMap.Report(case, true, detail)
			onDone()
		else
			watched = watched + 1
			Trigger.AfterDelay(1, Watch)
		end
	end

	Watch()
end

Online = function() return Has("test-online") end
Overpowered = function() return Has("test-overpowered") end
OnlinePlain = function() return Online() and not Overpowered() end

RunFullPowerPlain = function(onDone)
	local case = "full-power-plain"
	Await(case, function() return Tester.PowerState == "Normal" and Online() end, "the coil online", function()
		Holds(case, function() return OnlinePlain() and not Has("test-charged-1") end, HoldTicks,
			"online, with the plain bolt", onDone)
	end)
end

RunStandingBeside = function(onDone)
	local case = "standing-beside"
	local trooper = Actor.Create("shk", true, { Owner = Tester, Location = BesideCell })
	Holds(case, function() return not Has("test-charged-1") end, HoldTicks,
		"a trooper beside the coil, not aiming at it, charged nothing", function()
			trooper.Kill()
			onDone()
		end)
end

RunOneOverpowers = function(onDone)
	local case = "one-overpowers"
	First = Charge(Tester, 1)
	Await(case, function() return Has("test-charged-1") end, "a trooper's charge", function()
		Await(case, Overpowered, "the charged bolt", function()
			TestMap.Report(case, true, "one trooper and full power: the charged bolt")
			onDone()
		end)
	end)
end

RunSteadyCharge = function(onDone)
	Holds("steady-charge", function() return Online() and Overpowered() end, SteadyTicks,
		"the charge held at every tick while the trooper kept at it", onDone)
end

RunChargeRunsOut = function(onDone)
	local case = "charge-runs-out"
	First.Kill()
	Await(case, function() return not Has("test-charged-1") end, "the end of the charge", function()
		Holds(case, OnlinePlain, HoldTicks, "with the trooper gone, the charge ran out", onDone)
	end)
end

RunAllyCharges = function(onDone)
	local case = "ally-charges"
	local trooper = Charge(Friend, 2)
	Await(case, Overpowered, "an ally's charge", function()
		trooper.Kill()
		Await(case, function() return not Has("test-charged-1") end, "the end of the ally's charge", function()
			TestMap.Report(case, true, "an ally's trooper charged the coil")
			onDone()
		end)
	end)
end

RunShortOfPowerDark = function(onDone)
	local case = "short-of-power-dark"
	Utils.Do(PowerPlants, function(plant) plant.Kill() end)
	Await(case, function() return Tester.PowerState ~= "Normal" and not Online() end, "the coil off", function()
		Holds(case, function() return not Online() and not Overpowered() end, HoldTicks,
			"without power and charge, the coil was off", onDone)
	end)
end

RunOneShort = function(onDone)
	local case = "one-short"
	Troopers[1] = Charge(Tester, 1)
	Await(case, function() return Has("test-charged-1") end, "a trooper's charge", function()
		Holds(case, function() return not Online() and not Overpowered() end, HoldTicks,
			"one trooper without power: still off", onDone)
	end)
end

RunTwoKeepOnline = function(onDone)
	local case = "two-keep-online"
	Troopers[2] = Charge(Tester, 2)
	Await(case, function() return Has("test-charged-2") end, "two troopers' charge", function()
		Holds(case, function() return OnlinePlain() and not Has("test-charged-3") end, HoldTicks,
			"two troopers without power: online, with the plain bolt", onDone)
	end)
end

RunThreeOverpower = function(onDone)
	local case = "three-overpower"
	Troopers[3] = Charge(Tester, 3)
	Await(case, function() return Has("test-charged-3") end, "three troopers' charge", function()
		Await(case, function() return Online() and Overpowered() end, "the charged bolt", function()
			TestMap.Report(case, true, "three troopers without power: online, with the charged bolt")
			onDone()
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("tesla-charge", { "full-power-plain", "standing-beside", "one-overpowers", "steady-charge", "charge-runs-out",
		"ally-charges", "short-of-power-dark", "one-short", "two-keep-online", "three-overpower" })
	TestMap.Look(CoilCell)

	for _, cell in ipairs(PowerPlantCells) do
		PowerPlants[#PowerPlants + 1] = Actor.Create("napowr", true, { Owner = Tester, Location = cell })
	end

	Coil = Actor.Create("tesla", true, { Owner = Tester, Location = CoilCell })

	TestMap.RunInTurn({ RunFullPowerPlain, RunStandingBeside, RunOneOverpowers, RunSteadyCharge, RunChargeRunsOut, RunAllyCharges,
		RunShortOfPowerDark, RunOneShort, RunTwoKeepOnline, RunThreeOverpower })
end
