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
   Each case starts when the one before it has passed, so a failed case ends the run. The steps need a window that is
   drawn: they stop the game without one, where their pictures would be blank and their waits, on the clock, would
   outlast the cases. Test map `cheats` checks the same cheats without a window, through the methods their orders call.
]]

-- The map's actors, which the engine names after their keys in map.yaml.
-- luacheck: read globals Spared Plant ShooterA ShooterB

Tester = Player.GetPlayer("Tester")

-- The steps open the tab a second into the game, and the game stands still while it is open, so god mode is on within
-- a few seconds of game time.
GodModeTimeout = DateTime.Seconds(5)

-- The steps click win mission at least eleven and a half seconds of the clock after going back to the game.
WinTimeout = DateTime.Seconds(30)

-- The run ends with this verdict, which can only come once the world goes on after the last step, so after the last
-- picture, which that step waits for.
local function Wins(hasWon)
	TestMap.WaitFor("wins", hasWon, WinTimeout, function()
		TestMap.Report("wins", true, "the tab's button won the mission")
	end, "the mission wasn't won")
end

WorldLoaded = function()
	TestMap.Start("cheats-tab", { "god-mode-on", "spares", "wins" })
	TestMap.Look(Spared.Location)

	CountHits()

	-- The win comes from an order, which may arrive while the menu stands the game still.
	local won = false
	Trigger.OnPlayerWon(Tester, function() won = true end)

	TestMap.WaitFor("god-mode-on", function() return Tester.GodMode end, GodModeTimeout, function()
		TestMap.Report("god-mode-on", true, "the tab's checkbox turned god mode on")
		-- The enemy's tanks sleep, as the map has them, until god mode is on: fire before it would harm the targets.
		SetOnTank(Spared)
		SetOn(ShooterB, Plant)
		Spares(function()
			Wins(function() return won end)
		end)
	end, "god mode stayed off")
end
