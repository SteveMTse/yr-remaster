--[[
   Regression test for Tesla troopers charging a coil (docs/design/tesla-charge.md, D-154): each trooper
   that keeps charging holds one token of the coil's `charged`; two keep the coil online without power,
   and three, or one while the power is full, make it fire its charged bolt.

   It plays itself. Run
     tools/testmaps/run_test_map.py tesla-charge
   which starts the game on this map and prints the "TEST tesla-charge" lines of the lua log.
   Tester, Russian, has one Tesla coil and, at first, power plants; its ally Friend lends a trooper, and
   Enemy's tank, holding its fire, stands within the coil's reach for it to strike.
     full-power-plain      with power and nobody charging, the coil strikes with its plain bolt;
     standing-beside       a trooper beside the coil that doesn't aim its charge at it charges nothing;
     enemy-cannot-charge   an enemy's trooper that attacks the coil charges nothing;
     one-overpowers        one trooper's charge, with power, makes it strike with its charged bolt;
     steady-charge         while the trooper keeps at it the charge holds at every tick;
     charge-runs-out       once the trooper is gone the charge runs out, and the plain bolt is back;
     ally-charges          an ally's trooper charges it as the owner's does;
     trooper-changes-hands a trooper taken by another player stops charging, and the charge runs out;
     coil-changes-hands    a coil taken by another player keeps its old owner's charge only until it runs out;
     short-of-power-dark   with the plants gone and nobody charging, the coil strikes nothing;
     one-short             one trooper's charge, without power, neither keeps it working nor charges its bolt;
     two-keep-online       two keep it working, with the plain bolt;
     three-overpower       three make it strike with its charged bolt without power.
   What the coil is, the script reads from the owner's prerequisites that the map's rules give while the
   coil's own conditions hold, and which bolt it strikes with from what each strike takes from the tank:
   the map's weapons give the two bolts damages of their own. The cases run one after another; a failed
   one ends the run.
]]

Tester = Player.GetPlayer("Tester")
Friend = Player.GetPlayer("Friend")
Enemy = Player.GetPlayer("Enemy")
Creeps = Player.GetPlayer("Creeps")

-- On the map, apart from each other; the troopers stand within their charge's reach of the coil, and the tank
-- within the coil's.
CoilCell = CPos.New(70, 20)
PowerPlantCells = { CPos.New(80, 10), CPos.New(60, 10) }
TrooperCells = { CPos.New(71, 22), CPos.New(69, 22), CPos.New(72, 20) }
BesideCell = CPos.New(71, 20)
TankCell = CPos.New(66, 20)

-- What a strike of each bolt takes from the tank: the map's weapons' damages, at full against its armour.
PlainStrike = 20
ChargedStrike = 60

-- Long enough for the coil to finish its build-up and a trooper to walk up and charge.
StateTimeout = DateTime.Seconds(20)

-- How long the steady case watches the charge, tick by tick.
SteadyTicks = DateTime.Seconds(10)

-- How long a state that must not come is watched for, once the charge that might bring it has arrived: the coil
-- would strike more than once in it.
HoldTicks = DateTime.Seconds(3)

-- The coil, the tank, its owner's power plants, the trooper of the cases with power and those of the cases without.
Coil = nil
Tank = nil
PowerPlants = { }
First = nil
Troopers = { }

Has = function(prerequisite, player)
	return (player or Tester).HasPrerequisites({ prerequisite })
end

-- The coil's state as words, for a failure's detail.
State = function()
	return "online " .. tostring(Has("test-online")) .. ", overpowered " .. tostring(Has("test-overpowered"))
		.. ", charges " .. tostring(Has("test-charged-1")) .. "/" .. tostring(Has("test-charged-2")) .. "/"
		.. tostring(Has("test-charged-3"))
end

-- A trooper of the owner given, at the cell, set to charge the coil.
Charge = function(owner, cell)
	local trooper = Actor.Create("shk", true, { Owner = owner, Location = cell })
	trooper.Attack(Coil, true, false)
	return trooper
end

-- Waits until the check holds, then calls onDone; otherwise fails the case with the coil's state.
Await = function(case, check, what, onDone)
	TestMap.Poll(1, StateTimeout, check, onDone, function()
		TestMap.Report(case, false, what .. " never came: " .. State())
	end)
end

-- Watches the check every tick for the ticks given; calls onDone if it held throughout.
Holds = function(case, check, ticks, onDone)
	local watched = 0
	local function Watch()
		if not check() then
			TestMap.Report(case, false, "after " .. watched .. " ticks: " .. State())
		elseif watched >= ticks then
			onDone()
		else
			watched = watched + 1
			Trigger.AfterDelay(1, Watch)
		end
	end

	Watch()
end

-- Waits for the coil's next strike at the tank and calls onStrike with what it took; fails the case if none comes.
-- Whatever else hurts the tank reads as a strike, so nothing else may: its owner fights no one else, and every
-- trooper is killed before it could turn on the tank.
NextStrike = function(case, onStrike)
	local before = Tank.Health
	Await(case, function() return Tank.Health < before end, "a strike at the tank", function()
		onStrike(before - Tank.Health)
	end)
end

-- Passes the case once the coil's next strike is of the bolt expected.
StrikesWith = function(case, expected, detail, onDone)
	NextStrike(case, function(taken)
		if taken == expected then
			TestMap.Report(case, true, detail)
			onDone()
		else
			TestMap.Report(case, false, "a strike took " .. taken .. " where " .. expected .. " was due: " .. State())
		end
	end)
end

-- Passes the case if the coil strikes nothing for HoldTicks.
StrikesNothing = function(case, detail, onDone)
	local before = Tank.Health
	Holds(case, function() return Tank.Health == before end, HoldTicks, function()
		TestMap.Report(case, true, detail)
		onDone()
	end)
end

Online = function() return Has("test-online") end
Overpowered = function() return Has("test-overpowered") end
Uncharged = function() return not Has("test-charged-1") end

-- Calls onDone once the charge has run out and the coil strikes with its plain bolt again.
WhenChargeRunsOut = function(case, detail, onDone)
	Await(case, Uncharged, "the end of the charge", function()
		StrikesWith(case, PlainStrike, detail, onDone)
	end)
end

RunFullPowerPlain = function(onDone)
	local case = "full-power-plain"
	Await(case, function() return Tester.PowerState == "Normal" and Online() end, "the coil online", function()
		StrikesWith(case, PlainStrike, "online, it struck with the plain bolt", onDone)
	end)
end

RunStandingBeside = function(onDone)
	local case = "standing-beside"
	local trooper = Actor.Create("shk", true, { Owner = Tester, Location = BesideCell })
	Holds(case, Uncharged, HoldTicks, function()
		trooper.Kill()
		StrikesWith(case, PlainStrike, "a trooper beside the coil, not aiming at it, charged nothing", onDone)
	end)
end

-- The enemy's trooper shoots the coil instead of charging it: the case asks that it did, so that the hold watched an
-- attack.
RunEnemyCannotCharge = function(onDone)
	local case = "enemy-cannot-charge"
	local trooper = Charge(Enemy, TrooperCells[1])
	Holds(case, Uncharged, HoldTicks, function()
		if not trooper.IsDead then
			trooper.Kill()
		end

		if Coil.Health == Coil.MaxHealth then
			TestMap.Report(case, false, "the enemy's trooper never attacked the coil")
			return
		end

		Coil.Health = Coil.MaxHealth
		TestMap.Report(case, true, "an enemy's trooper attacking the coil charged nothing")
		onDone()
	end)
end

RunOneOverpowers = function(onDone)
	local case = "one-overpowers"
	First = Charge(Tester, TrooperCells[1])
	Await(case, Overpowered, "the charged bolt", function()
		StrikesWith(case, ChargedStrike, "one trooper and full power: it struck with the charged bolt", onDone)
	end)
end

RunSteadyCharge = function(onDone)
	local case = "steady-charge"
	Holds(case, function() return Online() and Overpowered() end, SteadyTicks, function()
		TestMap.Report(case, true, "the charge held at every tick while the trooper kept at it")
		onDone()
	end)
end

RunChargeRunsOut = function(onDone)
	First.Kill()
	WhenChargeRunsOut("charge-runs-out", "with the trooper gone, the charge ran out", onDone)
end

RunAllyCharges = function(onDone)
	local case = "ally-charges"
	local trooper = Charge(Friend, TrooperCells[2])
	Await(case, Overpowered, "an ally's charge", function()
		trooper.Kill()
		WhenChargeRunsOut(case, "an ally's trooper charged the coil", onDone)
	end)
end

RunTrooperChangesHands = function(onDone)
	local case = "trooper-changes-hands"
	local trooper = Charge(Tester, TrooperCells[1])
	Await(case, Overpowered, "the trooper's charge", function()
		-- A player who isn't the coil's owner's ally: mind control hands a trooper to its enemy and cancels its order
		-- too, so this is the milder of the two.
		trooper.Owner = Creeps
		WhenChargeRunsOut(case, "taken by another, the trooper stopped charging", function()
			trooper.Kill()
			onDone()
		end)
	end)
end

RunCoilChangesHands = function(onDone)
	local case = "coil-changes-hands"
	local trooper = Charge(Tester, TrooperCells[1])
	Await(case, Overpowered, "the trooper's charge", function()
		-- The owner changes at the end of the tick: the coil is Creeps' once it gives them its prerequisites, the old
		-- owner's charge still among them.
		Coil.Owner = Creeps
		Await(case, function() return Coil.Owner == Creeps and Has("test-charged-1", Creeps) end,
			"the old owner's charge on the taken coil", function()
				Await(case, function() return not Has("test-charged-1", Creeps) end, "the end of the old owner's charge",
					function()
						trooper.Kill()
						Coil.Owner = Tester
						Await(case, function() return Coil.Owner == Tester end, "the coil back with Tester", function()
							StrikesWith(case, PlainStrike,
								"taken by another, the coil kept the old owner's charge only until it ran out", onDone)
						end)
					end)
			end)
	end)
end

RunShortOfPowerDark = function(onDone)
	local case = "short-of-power-dark"
	Utils.Do(PowerPlants, function(plant) plant.Kill() end)
	Await(case, function() return Tester.PowerState ~= "Normal" and not Online() end, "the coil off", function()
		StrikesNothing(case, "without power and charge, the coil struck nothing", onDone)
	end)
end

RunOneShort = function(onDone)
	local case = "one-short"
	Troopers[1] = Charge(Tester, TrooperCells[1])
	Await(case, function() return Has("test-charged-1") end, "a trooper's charge", function()
		StrikesNothing(case, "one trooper without power: the coil struck nothing", onDone)
	end)
end

RunTwoKeepOnline = function(onDone)
	local case = "two-keep-online"
	Troopers[2] = Charge(Tester, TrooperCells[2])
	Await(case, function() return Has("test-charged-2") end, "two troopers' charge", function()
		Holds(case, function() return Online() and not Overpowered() end, HoldTicks, function()
			StrikesWith(case, PlainStrike, "two troopers without power: it struck with the plain bolt", onDone)
		end)
	end)
end

RunThreeOverpower = function(onDone)
	local case = "three-overpower"
	Troopers[3] = Charge(Tester, TrooperCells[3])
	Await(case, function() return Online() and Overpowered() end, "the charged bolt", function()
		StrikesWith(case, ChargedStrike, "three troopers without power: it struck with the charged bolt", onDone)
	end)
end

WorldLoaded = function()
	TestMap.Start("tesla-charge", {
		"full-power-plain", "standing-beside", "enemy-cannot-charge", "one-overpowers", "steady-charge",
		"charge-runs-out", "ally-charges", "trooper-changes-hands", "coil-changes-hands", "short-of-power-dark",
		"one-short", "two-keep-online", "three-overpower",
	})
	TestMap.Look(CoilCell)

	for _, cell in ipairs(PowerPlantCells) do
		PowerPlants[#PowerPlants + 1] = Actor.Create("napowr", true, { Owner = Tester, Location = cell })
	end

	Coil = Actor.Create("tesla", true, { Owner = Tester, Location = CoilCell })
	Tank = Actor.Create("htnk", true, { Owner = Enemy, Location = TankCell })
	Tank.Stance = "HoldFire"

	TestMap.RunInTurn({
		RunFullPowerPlain, RunStandingBeside, RunEnemyCannotCharge, RunOneOverpowers, RunSteadyCharge,
		RunChargeRunsOut, RunAllyCharges, RunTrooperChangesHands, RunCoilChangesHands, RunShortOfPowerDark,
		RunOneShort, RunTwoKeepOnline, RunThreeOverpower,
	})
end
