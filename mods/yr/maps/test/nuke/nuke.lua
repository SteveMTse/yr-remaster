--[[
   Regression test for the missile silo's nuke: a silo charges it, and used on a cell it launches a missile that lands
   there some seconds later and wrecks what stands around it.

   It plays itself. Run
     tools/testmaps/run_test_map.py nuke
   which starts the game on this map and prints the "TEST nuke" lines of the lua log.
   Tester, Soviet, with two reactors and a missile silo; Enemy, Allied, with one power plant far from them:
     charges   the power is not ready at first, and it charges;
     launches  used on the plant's cell, it spends its charge;
     strikes   within a minute of the power's use, the plant is hurt or destroyed.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at the plant
   once the power is used, so a run can also be watched.

   The map's rules cut the power's charge to ten seconds. The power is used as a player uses it (OrderSupportPower),
   through its charge.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Upstream's rules give the power no order name, so it has the engine's default.
PowerOrderName = "NukePowerInfoOrder"

-- A cell is on this isometric map only where its x is well above its y. Tester's base stands along row 20, and the
-- plant far from it, where the blast can't reach Tester's buildings.
ReactorCells = { CPos.New(36, 20), CPos.New(40, 20) }
SiloCell = CPos.New(45, 20)
TargetCell = CPos.New(90, 30)

-- Actors a script creates join the world only at the end of the tick, so the power is first read, and the power's
-- state after its use, a second later.
SettleDelay = DateTime.Seconds(1)

-- The missile lands well within a minute of its launch.
StrikeTimeout = DateTime.Minutes(1)
PollDelay = DateTime.Seconds(1)

-- The plant the missile is aimed at, placed by WorldLoaded.
TargetPlant = nil

-- Ticks since Tester used the power: the strikes case times out a minute after the use, not after it starts.
SincePowerUse = 0

local function DescribeHealth(actor)
	if actor.IsDead then
		return "dead"
	end

	return "at " .. actor.Health .. " of " .. actor.MaxHealth .. " health"
end

local function RunCharges(onDone)
	if Tester.IsSupportPowerReady(PowerOrderName) then
		TestMap.Report("charges", false, "the power was ready before its charge had run")
		return
	end

	TestMap.WhenPowerReady(Tester, PowerOrderName, "charges", function()
		TestMap.Report("charges", true, "the power was not ready at first, and charged")
		onDone()
	end)
end

local function RunLaunches(onDone)
	TestMap.Look(TargetCell)
	Tester.OrderSupportPower(PowerOrderName, TargetCell)

	Trigger.AfterDelay(SettleDelay, function()
		SincePowerUse = SettleDelay
		local ready = Tester.IsSupportPowerReady(PowerOrderName)
		local charge = "spent"
		if ready then
			charge = "still ready"
		end

		TestMap.Report("launches", not ready, "a second after its use the power's charge is " .. charge)
		if not ready then
			onDone()
		end
	end)
end

local function RunStrikes()
	local function Check()
		if TargetPlant.IsDead or TargetPlant.Health < TargetPlant.MaxHealth then
			TestMap.Report("strikes", true, "the plant is " .. DescribeHealth(TargetPlant) .. " after the strike")
		elseif SincePowerUse >= StrikeTimeout then
			TestMap.Report("strikes", false, "a minute after the power's use the plant is still "
				.. DescribeHealth(TargetPlant))
		else
			SincePowerUse = SincePowerUse + PollDelay
			Trigger.AfterDelay(PollDelay, Check)
		end
	end

	Check()
end

WorldLoaded = function()
	TestMap.Start("nuke", { "charges", "launches", "strikes" })

	for _, cell in ipairs(ReactorCells) do
		Actor.Create("napowr", true, { Owner = Tester, Location = cell })
	end

	Actor.Create("namisl", true, { Owner = Tester, Location = SiloCell })
	TargetPlant = Actor.Create("gapowr", true, { Owner = Enemy, Location = TargetCell })

	Trigger.AfterDelay(SettleDelay, function()
		RunCharges(function()
			RunLaunches(RunStrikes)
		end)
	end)
end
