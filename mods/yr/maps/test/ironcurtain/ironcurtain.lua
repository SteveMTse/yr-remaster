--[[
   Regression test for the iron curtain: an iron curtain device charges it, and used on a cell it leaves the vehicles
   and buildings in the three by three cells around that cell unharmed for a while.

   It plays itself. Run
     tools/testmaps/run_test_map.py ironcurtain
   which starts the game on this map and prints the "TEST ironcurtain" lines of the lua log.
   Tester, Soviet, with two reactors, an iron curtain device and two heavy tanks; Enemy, Allied, with two tanks that
   hold their fire until the protects case sets them on Tester's:
     charges    the power is not ready at first, and it charges;
     protects   used on one tank's cell, it spends its charge, and five seconds of fire leave that tank unharmed and
                hurt the other;
     wears-off  within half a minute of the power's use, the curtained tank is hurt.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at the curtained
   tank once the power is used, so a run can also be watched.

   The map's rules cut the power's charge and the curtain to ten seconds each. The power is used as a player uses it
   (OrderSupportPower), through its charge.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Upstream's rules give the power no order name, so it has the engine's default.
PowerOrderName = "GrantExternalConditionPowerInfoOrder"

-- A cell is on this isometric map only where its x is well above its y. Tester's base stands along row 20, and its two
-- tanks ten rows apart, so the curtain's three by three cells cover only one of them.
ReactorCells = { CPos.New(36, 20), CPos.New(40, 20) }
IronCurtainCell = CPos.New(45, 20)
CurtainedCell = CPos.New(62, 20)
ExposedCell = CPos.New(62, 30)

-- Each enemy tank stands five cells east of its target and a row south of it, outside the curtain and in range.
AttackerOffset = CVec.New(5, 1)

-- Actors a script creates join the world only at the end of the tick, so the power is first read, and the power's
-- state after its use, a second later.
SettleDelay = DateTime.Seconds(1)

-- The curtain lasts ten seconds, so the enemy fires for five before the curtained tank is looked at.
FireDelay = DateTime.Seconds(5)

-- It outlasts the curtain's ten seconds, with time for a tank to fire again.
WearOffTimeout = DateTime.Seconds(30)
PollDelay = DateTime.Seconds(1)

-- Tester's tanks and the enemy tanks set on them, placed by WorldLoaded, and the health of Tester's as the enemy
-- opened fire.
CurtainedTank = nil
ExposedTank = nil
CurtainedAttacker = nil
ExposedAttacker = nil
CurtainedHealthAtFire = 0
ExposedHealthAtFire = 0

-- Ticks since Tester used the power: the wears-off case times out half a minute after the use, not after it starts.
SincePowerUse = 0

local function DescribeHealth(actor)
	if actor.IsDead then
		return "dead"
	end

	return "at " .. actor.Health .. " of " .. actor.MaxHealth .. " health"
end

-- A dead actor's health can't be read, and a dead one has lost it all.
local function LostHealth(actor, healthBefore)
	return actor.IsDead or actor.Health < healthBefore
end

local function PlaceTank(owner, type, cell)
	local tank = Actor.Create(type, true, { Owner = owner, Location = cell })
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

local function RunProtects(onDone)
	TestMap.Look(CurtainedCell)
	Tester.OrderSupportPower(PowerOrderName, CurtainedCell)

	Trigger.AfterDelay(SettleDelay, function()
		SincePowerUse = SettleDelay
		if Tester.IsSupportPowerReady(PowerOrderName) then
			TestMap.Report("protects", false, "the power was still ready after its use")
			return
		end

		CurtainedAttacker.Attack(CurtainedTank)
		ExposedAttacker.Attack(ExposedTank)
		CurtainedHealthAtFire = CurtainedTank.Health
		ExposedHealthAtFire = ExposedTank.Health

		Trigger.AfterDelay(FireDelay, function()
			SincePowerUse = SincePowerUse + FireDelay
			local passed = not LostHealth(CurtainedTank, CurtainedHealthAtFire)
				and LostHealth(ExposedTank, ExposedHealthAtFire)
			TestMap.Report("protects", passed, "the curtained tank is " .. DescribeHealth(CurtainedTank)
				.. " and the exposed one " .. DescribeHealth(ExposedTank))
			if passed then
				onDone()
			end
		end)
	end)
end

local function RunWearsOff()
	local function Check()
		if LostHealth(CurtainedTank, CurtainedHealthAtFire) then
			TestMap.Report("wears-off", true, "the curtain is down and the tank " .. DescribeHealth(CurtainedTank))
		elseif SincePowerUse >= WearOffTimeout then
			TestMap.Report("wears-off", false, "half a minute after the power's use the tank is still "
				.. DescribeHealth(CurtainedTank))
		else
			SincePowerUse = SincePowerUse + PollDelay
			Trigger.AfterDelay(PollDelay, Check)
		end
	end

	Check()
end

WorldLoaded = function()
	TestMap.Start("ironcurtain", { "charges", "protects", "wears-off" })

	for _, cell in ipairs(ReactorCells) do
		Actor.Create("napowr", true, { Owner = Tester, Location = cell })
	end

	Actor.Create("nairon", true, { Owner = Tester, Location = IronCurtainCell })
	CurtainedTank = PlaceTank(Tester, "htnk", CurtainedCell)
	ExposedTank = PlaceTank(Tester, "htnk", ExposedCell)
	CurtainedAttacker = PlaceTank(Enemy, "mtnk", CurtainedCell + AttackerOffset)
	ExposedAttacker = PlaceTank(Enemy, "mtnk", ExposedCell + AttackerOffset)

	Trigger.AfterDelay(SettleDelay, function()
		RunCharges(function()
			RunProtects(RunWearsOff)
		end)
	end)
end
