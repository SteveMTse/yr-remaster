--[[
   Regression test for the siege chopper (schp): it is built at a war factory, fights from the air, lands where it
   is deployed, shells a tank from the ground without taking off, takes off when deployed again, and stays in the
   air when deployed over a cell it can't land on.

   It plays itself. Run
     tools/testmaps/run_test_map.py chopper
   which starts the game on this map and prints the "TEST chopper" lines of the lua log.
   Tester, Soviet, with reactors, a battle lab and a war factory:
     built         the war factory builds a chopper, which takes off by itself;
     fires-flying  ordered to attack an enemy tank eight cells east, it hits it from the air;
     lands         stopped and deployed, it comes down;
     shells        an enemy tank five cells from where it landed is hit with the chopper still on that cell;
     lifts-again   deployed again, it takes off and flies on when sent;
     blocked       deployed over a tank of its own, it stays in the air and holds its place, and once undeployed
                   it flies on.
   Each case follows from where the last left the chopper, so they run one after another and a failed case ends
   the run. The camera looks where each case starts, so a run can also be watched.

   Every deploy is ordered as a player orders it (OrderDeploy), since the engine's scripting has no call for it.
   The tanks hold their fire, so only the chopper deals damage.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- A cell is on this isometric map only where its x is well above its y. Tester's base stands along row 20, and the
-- chopper works its way east along row 10.
ReactorCells = { CPos.New(36, 20), CPos.New(40, 20), CPos.New(44, 20) }
BattleLabCell = CPos.New(50, 20)
WarFactoryCell = CPos.New(56, 20)
StartingCash = 10000
FirstTankCell = CPos.New(68, 10)

-- Inside the landed chopper's range in these rules and in the original's.
ShellingOffset = CVec.New(5, 0)

-- Where the chopper is sent once it may fly again, and how far it must get.
FlightOffset = CVec.New(8, 0)
FlightDistance = 5

-- Actors a script creates join the world only at the end of the tick, so the factory is used and a tank attacked
-- a second after they are placed. Eight seconds is long enough for the chopper to climb or come down, ten to fly
-- eight cells, and twenty to reach a tank from the factory and hit it.
SettleDelay = DateTime.Seconds(1)
ClimbDelay = DateTime.Seconds(8)
FlyDelay = DateTime.Seconds(10)
FireDelay = DateTime.Seconds(20)

-- The map is flat, so an actor is in the air exactly when it is above the ground of its own cell.
local function IsAirborne(actor)
	return actor.CenterPosition.Z > Map.CenterOfCell(actor.Location).Z
end

local function DescribeHealth(actor)
	if actor.IsDead then
		return "dead"
	end

	return "at " .. actor.Health .. " of " .. actor.MaxHealth .. " health"
end

local function DescribeHeight(actor)
	if IsAirborne(actor) then
		return "in the air"
	end

	return "on the ground"
end

local function IsDamaged(actor)
	return actor.IsDead or actor.Health < actor.MaxHealth
end

local function PlaceTank(owner, cell)
	local tank = Actor.Create("htnk", true, { Owner = owner, Location = cell })
	tank.Stance = "HoldFire"
	return tank
end

local function Distance(actor, cell)
	return (actor.Location - cell).Length
end

-- A chopper a script places stays on the ground until ordered, but one a factory builds takes off by itself.
local function RunBuilt(onDone)
	TestMap.Train(Tester, "schp", "built", function(chopper)
		Trigger.AfterDelay(ClimbDelay, function()
			local airborne = IsAirborne(chopper)
			TestMap.Report("built", airborne, "the war factory built a chopper, which is " .. DescribeHeight(chopper))
			if airborne then
				onDone(chopper)
			end
		end)
	end)
end

local function RunFiresFlying(chopper, onDone)
	local tank = PlaceTank(Enemy, FirstTankCell)
	Trigger.AfterDelay(SettleDelay, function()
		chopper.Attack(tank)

		Trigger.AfterDelay(FireDelay, function()
			local passed = IsDamaged(tank) and IsAirborne(chopper)
			TestMap.Report("fires-flying", passed,
				"the tank is " .. DescribeHealth(tank) .. " and the chopper " .. DescribeHeight(chopper))
			if not tank.IsDead then
				tank.Destroy()
			end

			if passed then
				onDone()
			end
		end)
	end)
end

-- Its cell is where the next two cases work from.
local function RunLands(chopper, onDone)
	TestMap.Look(chopper.Location)
	chopper.Stop()
	chopper.OrderDeploy()

	Trigger.AfterDelay(ClimbDelay, function()
		local landed = not IsAirborne(chopper)
		TestMap.Report("lands", landed, "the chopper is " .. DescribeHeight(chopper) .. " at " .. tostring(chopper.Location))
		if landed then
			onDone(chopper.Location)
		end
	end)
end

-- A chopper that took off to attack would no longer be down on the cell it landed on.
local function RunShells(chopper, landedAt, onDone)
	local tank = PlaceTank(Enemy, landedAt + ShellingOffset)
	Trigger.AfterDelay(SettleDelay, function()
		chopper.Attack(tank)

		Trigger.AfterDelay(FireDelay, function()
			local stayed = not IsAirborne(chopper) and chopper.Location == landedAt
			TestMap.Report("shells", IsDamaged(tank) and stayed, "the tank is " .. DescribeHealth(tank)
				.. " and the chopper " .. DescribeHeight(chopper) .. " at " .. tostring(chopper.Location))
			if not tank.IsDead then
				tank.Destroy()
			end

			if IsDamaged(tank) and stayed then
				onDone()
			end
		end)
	end)
end

local function RunLiftsAgain(chopper, landedAt, onDone)
	chopper.OrderDeploy()

	Trigger.AfterDelay(ClimbDelay, function()
		if not IsAirborne(chopper) then
			TestMap.Report("lifts-again", false, "the chopper is still on the ground")
			return
		end

		chopper.Move(landedAt + FlightOffset)
		Trigger.AfterDelay(FlyDelay, function()
			local distance = Distance(chopper, landedAt)
			TestMap.Report("lifts-again", distance >= FlightDistance,
				"the chopper took off and is " .. distance .. " cells from where it landed")
			if distance >= FlightDistance then
				onDone()
			end
		end)
	end)
end

-- Holding its place shows that the deploy took hold even though the chopper couldn't land.
local function RunBlocked(chopper)
	local blockedAt = chopper.Location
	TestMap.Look(blockedAt)
	PlaceTank(Tester, blockedAt)

	Trigger.AfterDelay(SettleDelay, function()
		chopper.OrderDeploy()

		Trigger.AfterDelay(ClimbDelay, function()
			chopper.Move(blockedAt + FlightOffset)

			Trigger.AfterDelay(FlyDelay, function()
				local held = IsAirborne(chopper) and chopper.Location == blockedAt
				if not held then
					TestMap.Report("blocked", false, "deployed over the tank, the chopper is " .. DescribeHeight(chopper)
						.. " and " .. Distance(chopper, blockedAt) .. " cells from it")
					return
				end

				chopper.Stop()
				chopper.OrderDeploy()
				chopper.Move(blockedAt + FlightOffset)

				Trigger.AfterDelay(FlyDelay, function()
					local distance = Distance(chopper, blockedAt)
					TestMap.Report("blocked", distance >= FlightDistance, "the chopper held its place in the air over "
						.. "the tank until undeployed, and is now " .. distance .. " cells from it")
				end)
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("chopper", { "built", "fires-flying", "lands", "shells", "lifts-again", "blocked" })

	Tester.Cash = StartingCash
	for _, cell in ipairs(ReactorCells) do
		Actor.Create("napowr", true, { Owner = Tester, Location = cell })
	end

	Actor.Create("natech", true, { Owner = Tester, Location = BattleLabCell })
	Actor.Create("naweap", true, { Owner = Tester, Location = WarFactoryCell })
	TestMap.Look(WarFactoryCell)

	Trigger.AfterDelay(SettleDelay, function()
		RunBuilt(function(chopper)
			RunFiresFlying(chopper, function()
				RunLands(chopper, function(landedAt)
					RunShells(chopper, landedAt, function()
						RunLiftsAgain(chopper, landedAt, function()
							RunBlocked(chopper)
						end)
					end)
				end)
			end)
		end)
	end)
end
