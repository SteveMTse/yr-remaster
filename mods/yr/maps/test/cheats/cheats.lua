--[[
   Regression test for our cheats (docs/design/cheats.md): god mode keeps weapons from harming the player's units and
   buildings, a chrono legionnaire's beam included, and win mission wins a mission.

   It plays itself. Run
     tools/testmaps/run_test_map.py cheats
   which starts the game on this map and prints the "TEST cheats" lines of the lua log.
   Tester, with a heavy tank and a power plant; Enemy, with two tanks that fire at the tank and at the plant from the
   start, and the legionnaires that the erasure cases bring in, each in a lane of its own with a soldier of Tester's;
   Bystander, an enemy of Enemy's with nothing of its own:
     spares         with god mode on, five seconds of fire hit the tank and the plant and leave both unharmed;
     harms-again    with god mode off, the tank and the plant are hurt;
     loses-a-unit   with god mode on again, the tank, now Bystander's, is hurt;
     takes-a-unit   given back to Tester, it is hit and unharmed;
     kills          god mode doesn't stop what kills without harm, as the design note says: the tank, killed outright,
                    dies;
     erases         with god mode off, a legionnaire erases its soldier;
     stops-erasing  with god mode on, a legionnaire fires for twice that time at a soldier whom Bystander has given
                    to Tester, and erases nothing;
     lets-go        god mode, turned on just before a legionnaire would erase its soldier, frees him;
     wins           win mission wins the mission for Tester.
   Each case starts when the one before it has passed, so a failed case ends the run.

   The script turns god mode on and off and wins through the methods that the cheats' orders call. The orders and the
   game menu's Cheats tab are checked in a drawn run.
]]

-- The map's actors, which the engine names after their keys in map.yaml.
-- luacheck: read globals Spared Plant ShooterA ShooterB

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Bystander = Player.GetPlayer("Bystander")

-- The tanks fire for this long before a spared target is looked at; a target that isn't spared is hurt within the
-- longer time.
FireTime = DateTime.Seconds(5)
HarmTimeout = DateTime.Seconds(10)

-- A kill, and the win, take effect within this.
EndTimeout = DateTime.Seconds(3)

-- How often weapons have hit each of Tester's targets: a harmless hit still counts.
Hits = { Spared = 0, Plant = 0 }

-- Where each erasure case's legionnaire stands, out of the tanks' way, with its soldier four cells east of it, as in
-- chrono's lanes. The lanes are alike, so each legionnaire would erase its soldier as long after its order as the first
-- does.
EraseLanes = { CPos.New(30, 0), CPos.New(30, 6), CPos.New(30, 12) }
SoldierOffset = CVec.New(4, 0)

-- Actors a script creates join the world only at the end of the tick, so a legionnaire gets its order a second after
-- it is placed.
SettleDelay = DateTime.Seconds(1)

-- How long erases waits for its soldier to go: chrono's beam erases him in ten seconds of holding him, and a
-- legionnaire facing him fires within a second of its order.
EraseTimeout = DateTime.Seconds(20)

-- lets-go turns god mode on this many ticks before its soldier would be erased: fewer than the 25 of a reload of
-- chrono's beam, which holds its target for two reloads past each shot, so that only god mode can free him in time.
LetGoMargin = 12

-- The ticks from erases's order to its soldier's erasure, which the later erasure cases go by.
local erasedAfter

-- The enemy's tanks sleep, as the map has them, so that they do only what they are told; each holds its fire but for
-- its target, so that it harms only what its case looks at.
local function SetOn(shooter, target)
	shooter.Stance = "HoldFire"
	shooter.Attack(target, true, true)
end

-- Sets the enemy's first tank on the heavy tank, which holds its fire so that it harms neither of them.
local function SetOnTank(tank)
	tank.Stance = "HoldFire"
	SetOn(ShooterA, tank)
end

-- Gives the heavy tank to a player and, once it is the player's, sets the enemy's first tank on it, then calls andThen.
-- A unit takes its new owner's stance at the end of the tick, so the tank is told to hold its fire after that.
local function HandTank(tank, owner, andThen)
	tank.Owner = owner
	Trigger.AfterDelay(1, function()
		SetOnTank(tank)
		andThen()
	end)
end

-- Places an enemy legionnaire and a soldier of Tester's in the lane, sets the legionnaire on the soldier once both are
-- in the world, and calls onFiring with the two of them. A soldier fromBystander is Bystander's at first and given to
-- Tester at once; he takes Tester's stance at the end of the tick, so he is told to hold his fire after that.
local function Erasing(lane, fromBystander, onFiring)
	local cell = EraseLanes[lane]
	TestMap.Look(cell)
	local legionnaire = CreateHoldingFire("cleg", Enemy, cell)
	local soldier = CreateHoldingFire("e1", fromBystander and Bystander or Tester, cell + SoldierOffset)
	if fromBystander then
		soldier.Owner = Tester
		Trigger.AfterDelay(1, function() soldier.Stance = "HoldFire" end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(soldier, true, true)
		onFiring(legionnaire, soldier)
	end)
end

local function Spares(passed)
	local healthAtStart = { Spared = Spared.Health, Plant = Plant.Health }
	Trigger.AfterDelay(FireTime, function()
		local spared = Spared.Health == healthAtStart.Spared and Plant.Health == healthAtStart.Plant
		local hit = Hits.Spared > 0 and Hits.Plant > 0
		TestMap.Report("spares", spared and hit, "the tank was hit " .. Hits.Spared .. " times and the plant "
			.. Hits.Plant .. ", and they kept their health: " .. tostring(spared))
		if spared and hit then
			passed()
		end
	end)
end

local function HarmsAgain(passed)
	Tester.GodMode = false
	local health = { Spared = Spared.Health, Plant = Plant.Health }
	local bothHurt = function() return Spared.Health < health.Spared and Plant.Health < health.Plant end
	TestMap.WaitFor("harms-again", bothHurt, HarmTimeout, function()
		-- No later case looks at the plant, and the erasure cases turn god mode off again.
		ShooterB.Stop()
		TestMap.Report("harms-again", true, "with god mode off, the tank and the plant were hurt")
		passed()
	end, "with god mode off, the tank and the plant weren't both hurt")
end

local function LosesAUnit(passed)
	Tester.GodMode = true
	HandTank(Spared, Bystander, function()
		local health = Spared.Health
		TestMap.WaitFor("loses-a-unit", function() return Spared.Health < health end, HarmTimeout, function()
			TestMap.Report("loses-a-unit", true, "the tank, now Bystander's, was hurt")
			passed()
		end, "the tank, now Bystander's, wasn't hurt")
	end)
end

local function TakesAUnit(passed)
	HandTank(Spared, Tester, function()
		local health = Spared.Health
		local hitsBefore = Hits.Spared
		Trigger.AfterDelay(FireTime, function()
			local hits = Hits.Spared - hitsBefore
			local spared = Spared.Health == health
			TestMap.Report("takes-a-unit", spared and hits > 0, "the tank, Tester's again, was hit " .. hits
				.. " times and kept its health: " .. tostring(spared))
			if spared and hits > 0 then
				passed()
			end
		end)
	end)
end

local function Kills(passed)
	Spared.Kill()
	TestMap.WaitFor("kills", function() return Spared.IsDead end, EndTimeout, function()
		TestMap.Report("kills", true, "the tank, killed outright with god mode on, died")
		passed()
	end, "the tank, killed outright with god mode on, lived")
end

local function Erases(passed)
	Tester.GodMode = false
	Erasing(1, false, function(_, soldier)
		local ordered = DateTime.GameTime
		Trigger.OnKilled(soldier, function() erasedAfter = DateTime.GameTime - ordered end)
		TestMap.WaitFor("erases", function() return erasedAfter ~= nil end, EraseTimeout, function()
			TestMap.Report("erases", true, "with god mode off, the soldier was erased " .. erasedAfter
				.. " ticks after the order")
			passed()
		end, "with god mode off, the soldier wasn't erased")
	end)
end

local function StopsErasing(passed)
	Tester.GodMode = true
	Erasing(2, true, function(legionnaire, soldier)
		Trigger.AfterDelay(2 * erasedAfter, function()
			local spared = not soldier.IsDead
			local firing = not legionnaire.IsIdle
			legionnaire.Stop()
			TestMap.Report("stops-erasing", spared and firing, "after twice the time an erasure took, the soldier given to "
				.. "Tester lived: " .. tostring(spared) .. ", and the legionnaire still fired at him: " .. tostring(firing))
			if spared and firing then
				passed()
			end
		end)
	end)
end

local function LetsGo(passed)
	Tester.GodMode = false
	Erasing(3, false, function(legionnaire, soldier)
		Trigger.AfterDelay(erasedAfter - LetGoMargin, function() Tester.GodMode = true end)
		Trigger.AfterDelay(2 * erasedAfter, function()
			local spared = not soldier.IsDead
			local firing = not legionnaire.IsIdle
			legionnaire.Stop()
			TestMap.Report("lets-go", spared and firing, "with god mode turned on just before his erasure, the soldier "
				.. "lived: " .. tostring(spared) .. ", and the legionnaire still fired at him: " .. tostring(firing))
			if spared and firing then
				passed()
			end
		end)
	end)
end

local function Wins()
	local hasWon = false
	Trigger.OnPlayerWon(Tester, function() hasWon = true end)
	Tester.WinMission()
	TestMap.WaitFor("wins", function() return hasWon end, EndTimeout, function()
		TestMap.Report("wins", true, "the mission was won")
	end, "the mission wasn't won")
end

WorldLoaded = function()
	TestMap.Start("cheats", { "spares", "harms-again", "loses-a-unit", "takes-a-unit", "kills", "erases",
		"stops-erasing", "lets-go", "wins" })
	TestMap.Look(Spared.Location)

	Trigger.OnDamaged(Spared, function() Hits.Spared = Hits.Spared + 1 end)
	Trigger.OnDamaged(Plant, function() Hits.Plant = Hits.Plant + 1 end)

	Tester.GodMode = true
	-- No player has seen anything before the first tick, and an attack on what its owner hasn't seen ends at once.
	Trigger.AfterDelay(1, function()
		SetOnTank(Spared)
		SetOn(ShooterB, Plant)
		TestMap.RunInTurn({ Spares, HarmsAgain, LosesAUnit, TakesAUnit, Kills, Erases, StopsErasing, LetsGo, Wins })
	end)
end
