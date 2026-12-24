--[[
   Regression test for our cheats (docs/design/cheats.md): god mode keeps weapons from harming the player's units and
   buildings, and win mission wins a mission.

   It plays itself. Run
     tools/testmaps/run_test_map.py cheats
   which starts the game on this map and prints the "TEST cheats" lines of the lua log.
   Tester, with a heavy tank and two power plants; Enemy, with two tanks that fire at the heavy tank and at a plant from
   the start; Bystander, an enemy of Enemy's with nothing of its own:
     spares         with god mode on, five seconds of fire hit the tank and the plant and leave both unharmed;
     harms-again    with god mode off, the tank is hurt;
     loses-a-unit   with god mode on again, the tank, now Bystander's, is hurt;
     takes-a-unit   given back to Tester, it is hit and unharmed;
     kills          what kills without harm isn't stopped: the tank, killed outright, dies;
     wins           win mission wins the mission for Tester.
   Each case starts when the one before it has passed, so a failed case ends the run.

   The script turns god mode on and off and wins through the methods that the cheats' orders call. The orders and the
   game menu's Cheats tab are checked in a drawn run.
]]

-- The map's actors, which the engine names after their keys in map.yaml.
-- luacheck: read globals Spared Plant ShooterA ShooterB

Tester = Player.GetPlayer("Tester")
Bystander = Player.GetPlayer("Bystander")

-- The tanks fire for this long before a spared target is looked at; a target that isn't spared is hurt within the
-- longer time.
FireTime = DateTime.Seconds(5)
HarmTimeout = DateTime.Seconds(10)

-- A kill, and the win, take effect within this.
EndTimeout = DateTime.Seconds(3)

-- How often weapons have hit each of Tester's targets: a harmless hit still counts.
Hits = { Spared = 0, Plant = 0 }

-- The enemy's tanks sleep, as the map has them, so that they do only what they are told; each holds its fire but for
-- its target, so that it harms only what its case looks at.
local function SetOn(shooter, target)
	shooter.Stance = "HoldFire"
	shooter.Attack(target, true, true)
end

-- Gives the heavy tank to a player and, once it is the player's, sets the enemy's first tank on it, then calls andThen.
-- A unit takes its new owner's stance at the end of the tick, so the tank is told to hold its fire after that.
local function HandTank(tank, owner, andThen)
	tank.Owner = owner
	Trigger.AfterDelay(1, function()
		tank.Stance = "HoldFire"
		SetOn(ShooterA, tank)
		andThen()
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
	local health = Spared.Health
	TestMap.WaitFor("harms-again", function() return Spared.Health < health end, HarmTimeout, function()
		TestMap.Report("harms-again", true, "with god mode off, the tank was hurt")
		passed()
	end, "with god mode off, the tank wasn't hurt")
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

local function Wins()
	local hasWon = false
	Trigger.OnPlayerWon(Tester, function() hasWon = true end)
	Tester.WinMission()
	TestMap.WaitFor("wins", function() return hasWon end, EndTimeout, function()
		TestMap.Report("wins", true, "the mission was won")
	end, "the mission wasn't won")
end

WorldLoaded = function()
	TestMap.Start("cheats", { "spares", "harms-again", "loses-a-unit", "takes-a-unit", "kills", "wins" })
	TestMap.Look(Spared.Location)

	Trigger.OnDamaged(Spared, function() Hits.Spared = Hits.Spared + 1 end)
	Trigger.OnDamaged(Plant, function() Hits.Plant = Hits.Plant + 1 end)

	Tester.GodMode = true
	-- No player has seen anything before the first tick, and an attack on what its owner hasn't seen ends at once.
	Trigger.AfterDelay(1, function() SetOn(ShooterB, Plant) end)
	HandTank(Spared, Tester, function()
		TestMap.RunInTurn({ Spares, HarmsAgain, LosesAUnit, TakesAUnit, Kills, Wins })
	end)
end
