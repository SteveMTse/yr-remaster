--[[
   Regression test for the weather control device's lightning storm: the device charges it, and used on a cell it
   raises a storm there for about seven seconds that strikes the ground around the cell with lightning, its last bolts
   landing a few seconds after the storm has ended.

   It plays itself. Run
     tools/testmaps/run_test_map.py lightningstorm
   which starts the game on this map and prints the "TEST lightningstorm" lines of the lua log.
   Tester, Allied, with two power plants and the weather control device; Enemy, Soviet, with one power plant on the
   cell the storm is raised over:
     charges  the power is not ready at first, and it charges;
     strikes  used on that cell, it spends its charge, and the storm hurts the plant within half a minute;
     ends     the storm is over twenty seconds after the power's use: five more seconds leave the plant unharmed.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at the target
   cell once the power is used, so a run can also be watched.

   The map's rules cut the power's charge to ten seconds and make the enemy plant tough enough to outlast the whole
   storm. The power is used as a player uses it (OrderSupportPower), through its charge.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

PowerOrderName = "WeatherControlDevice"

-- A cell is on this isometric map only where its x is well above its y. Tester's base stands along row 20, and the
-- enemy plant far from it, out of the storm's reach.
PlantCells = { CPos.New(36, 20), CPos.New(40, 20) }
WeatherCell = CPos.New(45, 20)
TargetCell = CPos.New(90, 30)

-- Actors a script creates join the world only at the end of the tick, so the power is first read, and the power's
-- state after its use, a second later.
SettleDelay = DateTime.Seconds(1)

-- The first bolts land within seconds of the power's use.
StrikeTimeout = DateTime.Seconds(30)
PollDelay = DateTime.Seconds(1)

-- The storm lasts about seven seconds and its last bolts land a few after it, so twenty seconds after the use nothing
-- strikes any more; the plant is watched for five more.
StormOverDelay = DateTime.Seconds(20)
EndCheckDelay = DateTime.Seconds(5)

-- The enemy plant on the target cell, placed by WorldLoaded, and its health as Tester used the power.
TargetPlant = nil
TargetHealthBeforeUse = 0

-- Ticks since Tester used the power: the strikes case times out half a minute after the use, not after it starts, and
-- the ends case waits twenty seconds from it.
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

local function RunStrikes(onDone)
	TestMap.Look(TargetCell)
	TargetHealthBeforeUse = TargetPlant.Health
	Tester.OrderSupportPower(PowerOrderName, TargetCell)

	local function Check()
		if TargetPlant.IsDead or TargetPlant.Health < TargetHealthBeforeUse then
			TestMap.Report("strikes", true, "the storm left the plant " .. DescribeHealth(TargetPlant))
			onDone()
		elseif SincePowerUse >= StrikeTimeout then
			TestMap.Report("strikes", false, "half a minute after the power's use the plant is still "
				.. DescribeHealth(TargetPlant))
		else
			SincePowerUse = SincePowerUse + PollDelay
			Trigger.AfterDelay(PollDelay, Check)
		end
	end

	Trigger.AfterDelay(SettleDelay, function()
		SincePowerUse = SettleDelay
		if Tester.IsSupportPowerReady(PowerOrderName) then
			TestMap.Report("strikes", false, "the power was still ready after its use")
			return
		end

		Check()
	end)
end

local function RunEnds()
	-- A storm whose first strike on the plant came this late leaves no time to watch for its end.
	if SincePowerUse >= StormOverDelay then
		TestMap.Report("ends", false, "the storm first hurt the plant " .. SincePowerUse / DateTime.Seconds(1)
			.. " seconds after the power's use, past the 20 after which it should be over")
		return
	end

	Trigger.AfterDelay(StormOverDelay - SincePowerUse, function()
		if TargetPlant.IsDead then
			TestMap.Report("ends", false, "the plant died in the storm, so the storm's end can't be seen")
			return
		end

		local healthAtEnd = TargetPlant.Health
		Trigger.AfterDelay(EndCheckDelay, function()
			if not TargetPlant.IsDead and TargetPlant.Health == healthAtEnd then
				TestMap.Report("ends", true, "between 20 and 25 seconds after the power's use the plant stayed "
					.. DescribeHealth(TargetPlant))
			else
				TestMap.Report("ends", false, "20 seconds after the power's use the plant was at " .. healthAtEnd
					.. " health, and 5 seconds later it is " .. DescribeHealth(TargetPlant))
			end
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("lightningstorm", { "charges", "strikes", "ends" })

	for _, cell in ipairs(PlantCells) do
		Actor.Create("gapowr", true, { Owner = Tester, Location = cell })
	end

	Actor.Create("gaweat", true, { Owner = Tester, Location = WeatherCell })
	TargetPlant = Actor.Create("napowr", true, { Owner = Enemy, Location = TargetCell })

	Trigger.AfterDelay(SettleDelay, function()
		RunCharges(function()
			RunStrikes(RunEnds)
		end)
	end)
end
