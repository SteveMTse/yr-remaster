--[[
   Drawn regression test for the game menu's Cheats tab in a mission (docs/design/cheats.md): its god mode keeps the
   enemy's fire from harming the player's units and buildings, and its win mission wins the mission.

   It plays itself, in a window. Run
     tools/testmaps/run_test_map.py cheats-tab
   which starts the game on this map and prints the "TEST cheats-tab" lines of the lua log. The map's InterfaceSteps
   click as a player would: they open the Cheats tab, tick god mode and go back to the game; ten seconds later they open
   the tab again, click win mission, show the objectives and go back to the game. Each leaves a picture in
   Captures/Interface in the support folder, and a button that isn't on screen stops the game. The script looks at
   what the clicks did:
     god-mode-on  the tab's checkbox turned god mode on;
     spares       with god mode on, five seconds of the enemy's fire hit the heavy tank and the power plant and leave
                  both unharmed;
     wins         the tab's button won the mission.
   Each case starts when the one before it has passed, so a failed case ends the run. Without a window there are no
   clicks: test map `cheats` checks the same cheats through the methods that their orders call.
]]

-- The map's actors, which the engine names after their keys in map.yaml.
-- luacheck: read globals Spared Plant ShooterA ShooterB

Tester = Player.GetPlayer("Tester")

-- The steps open the tab a second into the game, and the game stands still while it is open, so god mode is on within
-- a few seconds of game time.
GodModeTimeout = DateTime.Seconds(5)

-- The tanks fire for this long before the targets are looked at.
FireTime = DateTime.Seconds(5)

-- The steps click win mission ten seconds of the clock after going back to the game.
WinTimeout = DateTime.Seconds(30)

-- The engine writes the last picture on a worker thread a moment after its step, and the run ends with the last
-- verdict: the game goes on for long enough after the win (GameOverDelay in rules.yaml) to wait this out.
PictureTime = DateTime.Seconds(6)

-- How often weapons have hit each of Tester's targets: a harmless hit still counts.
Hits = { Spared = 0, Plant = 0 }

-- The enemy's tanks sleep, as the map has them, until god mode is on: fire before it would harm the targets. Each holds
-- its fire but for its target, and the heavy tank holds its own, so that neither side harms anything else.
local function HoldFire(unit)
	unit.Stance = "HoldFire"
end

local function SetOn(shooter, target)
	HoldFire(shooter)
	shooter.Attack(target, true, true)
end

local function Spares(passed)
	local health = { Spared = Spared.Health, Plant = Plant.Health }
	HoldFire(Spared)
	SetOn(ShooterA, Spared)
	SetOn(ShooterB, Plant)
	Trigger.AfterDelay(FireTime, function()
		local spared = Spared.Health == health.Spared and Plant.Health == health.Plant
		local hit = Hits.Spared > 0 and Hits.Plant > 0
		TestMap.Report("spares", spared and hit, "the tank was hit " .. Hits.Spared .. " times and the plant "
			.. Hits.Plant .. ", and they kept their health: " .. tostring(spared))
		if spared and hit then
			passed()
		end
	end)
end

local function Wins(hasWon)
	TestMap.WaitFor("wins", hasWon, WinTimeout, function()
		Trigger.AfterDelay(PictureTime, function()
			TestMap.Report("wins", true, "the tab's button won the mission")
		end)
	end, "the mission wasn't won")
end

WorldLoaded = function()
	TestMap.Start("cheats-tab", { "god-mode-on", "spares", "wins" })
	TestMap.Look(Spared.Location)

	Trigger.OnDamaged(Spared, function() Hits.Spared = Hits.Spared + 1 end)
	Trigger.OnDamaged(Plant, function() Hits.Plant = Hits.Plant + 1 end)

	-- The win comes from an order, which may arrive while the menu stands the game still.
	local won = false
	Trigger.OnPlayerWon(Tester, function() won = true end)

	TestMap.WaitFor("god-mode-on", function() return Tester.GodMode end, GodModeTimeout, function()
		TestMap.Report("god-mode-on", true, "the tab's checkbox turned god mode on")
		Spares(function()
			Wins(function() return won end)
		end)
	end, "god mode stayed off")
end
