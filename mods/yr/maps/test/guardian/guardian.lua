--[[
   Regression test for the Guardian GI (ggi): undeployed it fires its rifle at ground targets only and a tank can
   crush it; deployed, its missiles hit vehicles and aircraft and nothing crushes it.

   It plays itself. Run
     tools/testmaps/run_test_map.py guardian
   which starts the game on this map and prints the "TEST guardian" lines of the lua log.
   Tester owns both guardians as map actors: RifleGuardian undeployed, and MissileGuardian placed deployed by the
   map's DeployState, so the cases test the deployed guardian rather than the act of deploying. Every target
   belongs to Enemy and holds its fire, and each helicopter takes off out of both guardians' reach before it flies
   in, so that whatever hits it hits an aircraft:
     rifle                 an engineer four cells east of RifleGuardian is shot down by the rifle;
     rifle-no-air          a helicopter hovering beside RifleGuardian is never hit, though it stays in the air;
     missile-tank          a tank four cells east of MissileGuardian is killed or hurt by its missiles;
     missile-air           a helicopter hovering beside MissileGuardian is hit while in the air;
     deployed-not-crushed  a tank driven through the deployed guardian's cell leaves it standing;
     held-not-crushed      the same drive over RifleGuardian, held, leaves him standing too, though his own rules
                           replace the template's gate on a crush; ordered to deploy as well, he doesn't, as a hold
                           refuses that;
     undeployed-crushed    the same drive over RifleGuardian once he is let go kills him, so that neither case before
                           could pass merely because the tank drove around the guardian, and he didn't deploy held.
   The script holds RifleGuardian by granting him a temporal beam's frozen condition, as the beam's hold does.
   Each case follows from where the last left the field, so they run one after another and a failed case ends the
   run. The camera looks at the guardians, so a run can also be watched.
]]

Enemy = Player.GetPlayer("Enemy")

-- The map places both guardians, and the engine makes each named map actor a global of this script.
-- luacheck: read globals RifleGuardian MissileGuardian

-- The guardians stand at 60,10 and 80,10; a cell is on this isometric map only where its x is well above its y.
-- Four cells east of each guardian is inside its weapons' reach; the crush cases' tanks drive there too.
RifleTargetCell = CPos.New(64, 10)
MissileTargetCell = CPos.New(84, 10)

-- Each helicopter takes off twelve or sixteen cells from the guardian its case tests, out of its reach, and then
-- hovers two cells from that guardian, well inside the reach of either of its weapons.
RifleHeliStartCell = CPos.New(48, 10)
MissileHeliStartCell = CPos.New(96, 10)
RifleHeliCell = CPos.New(62, 10)
MissileHeliCell = CPos.New(82, 10)

-- Each crush case's tank starts four cells west of the guardian it drives through.
RifleCrushStartCell = CPos.New(56, 10)
MissileCrushStartCell = CPos.New(76, 10)

-- Fifteen seconds covers a helicopter's flight in and several shots; twenty lets a tank drive the eight cells of
-- its path.
ShotDelay = DateTime.Seconds(15)
CrushDelay = DateTime.Seconds(20)

-- The map's ground is flat, so an actor above its cell's centre is in the air.
local function IsAirborne(actor)
	return actor.CenterPosition.Z > Map.CenterOfCell(actor.Location).Z
end

-- Creates an Enemy helicopter that holds its fire and flies from start to hover, and records whether anything
-- hits it and whether a hit came while it was in the air.
local function SendHelicopter(start, hover)
	local heli = Actor.Create("shad", true, { Owner = Enemy, Location = start })
	local hits = { any = false, inAir = false }
	heli.Stance = "HoldFire"
	heli.Move(hover)

	Trigger.OnDamaged(heli, function(self)
		hits.any = true
		if IsAirborne(self) then
			hits.inAir = true
		end
	end)

	return heli, hits
end

local function DescribeHealth(actor)
	if actor.IsDead then
		return "dead"
	end

	return "at " .. actor.Health .. " of " .. actor.MaxHealth .. " health"
end

-- Undeployed, the rifle reaches a ground target: an engineer has no weapon of its own, so it dies.
local function RunRifle(onDone)
	local engineer = Actor.Create("engineer", true, { Owner = Enemy, Location = RifleTargetCell })
	engineer.Stance = "HoldFire"

	Trigger.AfterDelay(ShotDelay, function()
		local dead = engineer.IsDead
		TestMap.Report("rifle", dead, "the engineer is " .. DescribeHealth(engineer))
		if dead then
			onDone()
		end
	end)
end

-- The rifle reaches only ground targets, so a helicopter hovering in its reach is never hit.
local function RunRifleNoAir(onDone)
	local heli, hits = SendHelicopter(RifleHeliStartCell, RifleHeliCell)

	Trigger.AfterDelay(ShotDelay, function()
		local hovering = not heli.IsDead and IsAirborne(heli)
		local passed = hovering and not hits.any
		local where = hovering and "hovering" or "not in the air"
		local hit = hits.any and "was hit" or "was never hit"
		TestMap.Report("rifle-no-air", passed, "the helicopter " .. hit .. ", " .. where .. ", " .. DescribeHealth(heli))

		if passed then
			heli.Destroy()
			onDone()
		end
	end)
end

-- Deployed, the missiles reach a vehicle: a tank four cells east is killed or at least hurt.
local function RunMissileTank(onDone)
	local tank = Actor.Create("htnk", true, { Owner = Enemy, Location = MissileTargetCell })
	tank.Stance = "HoldFire"

	Trigger.AfterDelay(ShotDelay, function()
		local passed = tank.IsDead or tank.Health < tank.MaxHealth
		TestMap.Report("missile-tank", passed, "the tank is " .. DescribeHealth(tank))

		if passed then
			if not tank.IsDead then
				tank.Destroy()
			end

			onDone()
		end
	end)
end

-- The missiles reach an aircraft too: a helicopter hovering in their reach is hit while in the air.
local function RunMissileAir(onDone)
	local heli, hits = SendHelicopter(MissileHeliStartCell, MissileHeliCell)

	Trigger.AfterDelay(ShotDelay, function()
		local hit = hits.inAir and "was hit in the air" or "was never hit in the air"
		TestMap.Report("missile-air", hits.inAir, "the helicopter " .. hit .. ", " .. DescribeHealth(heli))

		if hits.inAir then
			if not heli.IsDead then
				heli.Destroy()
			end

			onDone()
		end
	end)
end

-- Drives an Enemy tank that holds its fire from one cell to another, through the guardian's, after telling the
-- guardian to hold its fire too, so that it can't shoot the tank down on the way.
local function DriveTankThrough(guardian, from, to)
	guardian.Stance = "HoldFire"
	local tank = Actor.Create("htnk", true, { Owner = Enemy, Location = from })
	tank.Stance = "HoldFire"
	tank.Move(to)
	return tank
end

-- Nothing crushes the deployed guardian: a tank driven through its cell leaves it standing.
local function RunDeployedNotCrushed(onDone)
	local tank = DriveTankThrough(MissileGuardian, MissileCrushStartCell, MissileTargetCell)

	Trigger.AfterDelay(CrushDelay, function()
		local alive = not MissileGuardian.IsDead
		TestMap.Report("deployed-not-crushed", alive, "the deployed guardian is " .. DescribeHealth(MissileGuardian))

		if alive then
			if not tank.IsDead then
				tank.Destroy()
			end

			onDone()
		end
	end)
end

-- Nothing crushes a guardian a temporal beam holds, though his own rules replace the template's gate on his crush,
-- and he doesn't deploy when ordered to, as a hold refuses. He is let go once the drive is over.
local function RunHeldNotCrushed(onDone)
	local hold = RifleGuardian.GrantCondition("chronodisable")
	RifleGuardian.OrderDeploy()
	local tank = DriveTankThrough(RifleGuardian, RifleCrushStartCell, RifleTargetCell)

	Trigger.AfterDelay(CrushDelay, function()
		local alive = not RifleGuardian.IsDead
		TestMap.Report("held-not-crushed", alive, "the held guardian is " .. DescribeHealth(RifleGuardian))

		if alive then
			if not tank.IsDead then
				tank.Destroy()
			end

			RifleGuardian.RevokeCondition(hold)
			onDone()
		end
	end)
end

-- The control for both crush cases before it: the same drive over the undeployed guardian, let go, kills him.
local function RunUndeployedCrushed()
	DriveTankThrough(RifleGuardian, RifleCrushStartCell, RifleTargetCell)

	Trigger.AfterDelay(CrushDelay, function()
		TestMap.Report("undeployed-crushed", RifleGuardian.IsDead, "the guardian driven over is "
			.. DescribeHealth(RifleGuardian))
	end)
end

WorldLoaded = function()
	TestMap.Start("guardian", {
		"rifle", "rifle-no-air", "missile-tank", "missile-air", "deployed-not-crushed", "held-not-crushed",
		"undeployed-crushed"
	})

	TestMap.Look(CPos.New(70, 10))

	RunRifle(function()
		RunRifleNoAir(function()
			RunMissileTank(function()
				RunMissileAir(function()
					RunDeployedNotCrushed(function()
						RunHeldNotCrushed(RunUndeployedCrushed)
					end)
				end)
			end)
		end)
	end)
end
