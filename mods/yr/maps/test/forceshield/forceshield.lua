--[[
   Regression test for the battle lab's force shield: a battle lab charges it, and used on a cell it leaves the
   buildings in the three by three cells around that cell unharmed for a while, and blacks out its owner's power for
   longer still. Units are not shielded.

   It plays itself. Run
     tools/testmaps/run_test_map.py forceshield
   which starts the game on this map and prints the "TEST forceshield" lines of the lua log.
   Tester, Allied, with two power plants, a battle lab and two barracks; Enemy, Soviet, with two heavy tanks that
   hold their fire until the shields case sets them on the barracks:
     charges        the power is not ready at first, and it charges;
     blacks-out     used on one barracks' cell, it spends its charge, and Tester has no power;
     shields        five seconds of fire leave that barracks unharmed and hurt the other;
     wears-off      within half a minute of the power's use, the shielded barracks is hurt;
     power-returns  within half a minute of the power's use, Tester has power again.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at the
   shielded barracks once the power is used, so a run can also be watched.

   The map's rules cut the power's charge to ten seconds, the shield to ten and the blackout to fifteen. The power
   is used as a player uses it (OrderSupportPower), through its charge.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

PowerOrderName = "ForceShield"

-- A cell is on this isometric map only where its x is well above its y. Tester's base stands along row 20, and the
-- two barracks ten rows apart, so the shield's three by three cells cover only one of them.
PlantCells = { CPos.New(36, 20), CPos.New(40, 20) }
LabCell = CPos.New(45, 20)
ShieldedCell = CPos.New(60, 20)
ExposedCell = CPos.New(60, 30)

-- Each tank stands six cells east of its barracks and a row south of it, well inside its gun's range.
AttackerOffset = CVec.New(6, 1)

-- Actors a script creates join the world only at the end of the tick, so the power is first read, and the power
-- state after its use, a second later.
SettleDelay = DateTime.Seconds(1)

-- The shield lasts ten seconds, so the tanks fire for five before the shielded barracks is looked at.
FireDelay = DateTime.Seconds(5)

-- Both outlast the shield's ten seconds and the blackout's fifteen, with time for a tank to fire again.
WearOffTimeout = DateTime.Seconds(30)
PowerReturnTimeout = DateTime.Seconds(30)
PollDelay = DateTime.Seconds(1)

-- The barracks and the tanks set on them, placed by WorldLoaded, and the barracks' health as the tanks opened fire.
ShieldedBarracks = nil
ExposedBarracks = nil
ShieldedAttacker = nil
ExposedAttacker = nil
ShieldedHealthAtFire = 0
ExposedHealthAtFire = 0

-- Ticks since Tester used the power: the last two cases time out half a minute after the use, not after they start.
SincePowerUse = 0

local function DescribeHealth(actor)
	if actor.IsDead then
		return "dead"
	end

	return "at " .. actor.Health .. " of " .. actor.MaxHealth .. " health"
end

local function PlaceAttacker(barracksCell)
	local tank = Actor.Create("htnk", true, { Owner = Enemy, Location = barracksCell + AttackerOffset })
	tank.Stance = "HoldFire"
	return tank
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

local function RunBlacksOut(onDone)
	TestMap.Look(ShieldedCell)
	Tester.OrderSupportPower(PowerOrderName, ShieldedCell)

	Trigger.AfterDelay(SettleDelay, function()
		SincePowerUse = SettleDelay
		local provided = Tester.PowerProvided
		local ready = Tester.IsSupportPowerReady(PowerOrderName)
		local charge = "spent"
		if ready then
			charge = "still ready"
		end

		local passed = provided == 0 and not ready
		TestMap.Report("blacks-out", passed, "Tester has " .. provided .. " power, and the power's charge is " .. charge)
		if passed then
			onDone()
		end
	end)
end

local function RunShields(onDone)
	ShieldedAttacker.Attack(ShieldedBarracks)
	ExposedAttacker.Attack(ExposedBarracks)
	ShieldedHealthAtFire = ShieldedBarracks.Health
	ExposedHealthAtFire = ExposedBarracks.Health

	Trigger.AfterDelay(FireDelay, function()
		SincePowerUse = SincePowerUse + FireDelay
		local shielded = not ShieldedBarracks.IsDead and ShieldedBarracks.Health == ShieldedHealthAtFire
		local exposed = ExposedBarracks.IsDead or ExposedBarracks.Health < ExposedHealthAtFire
		local passed = shielded and exposed
		TestMap.Report("shields", passed, "the shielded barracks is " .. DescribeHealth(ShieldedBarracks)
			.. " and the exposed one " .. DescribeHealth(ExposedBarracks))
		if passed then
			onDone()
		end
	end)
end

local function RunWearsOff(onDone)
	local function Check()
		if ShieldedBarracks.IsDead or ShieldedBarracks.Health < ShieldedHealthAtFire then
			TestMap.Report("wears-off", true, "the shield is down and the barracks " .. DescribeHealth(ShieldedBarracks))
			onDone()
		elseif SincePowerUse >= WearOffTimeout then
			TestMap.Report("wears-off", false, "half a minute after the power's use the barracks is still "
				.. DescribeHealth(ShieldedBarracks))
		else
			SincePowerUse = SincePowerUse + PollDelay
			Trigger.AfterDelay(PollDelay, Check)
		end
	end

	Check()
end

local function RunPowerReturns()
	local function Check()
		if Tester.PowerProvided > 0 then
			TestMap.Report("power-returns", true, "Tester has " .. Tester.PowerProvided .. " power again")
		elseif SincePowerUse >= PowerReturnTimeout then
			TestMap.Report("power-returns", false, "half a minute after the power's use Tester still has no power")
		else
			SincePowerUse = SincePowerUse + PollDelay
			Trigger.AfterDelay(PollDelay, Check)
		end
	end

	Check()
end

WorldLoaded = function()
	TestMap.Start("forceshield", { "charges", "blacks-out", "shields", "wears-off", "power-returns" })

	for _, cell in ipairs(PlantCells) do
		Actor.Create("gapowr", true, { Owner = Tester, Location = cell })
	end

	Actor.Create("gatech", true, { Owner = Tester, Location = LabCell })
	ShieldedBarracks = Actor.Create("gapile", true, { Owner = Tester, Location = ShieldedCell })
	ExposedBarracks = Actor.Create("gapile", true, { Owner = Tester, Location = ExposedCell })
	ShieldedAttacker = PlaceAttacker(ShieldedCell)
	ExposedAttacker = PlaceAttacker(ExposedCell)

	Trigger.AfterDelay(SettleDelay, function()
		RunCharges(function()
			RunBlacksOut(function()
				RunShields(function()
					RunWearsOff(RunPowerReturns)
				end)
			end)
		end)
	end)
end
