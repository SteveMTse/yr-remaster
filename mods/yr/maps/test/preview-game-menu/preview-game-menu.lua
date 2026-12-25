--[[
   Drawn regression test for the game menu in its flat look, which dims the world with a veil (D-298), and for its
   saved games, a sheet that fills a compact screen with its way back at the top left and a dialog on a regular one
   (D-299; docs/design/flat-panels.md). It plays itself, in a window of a phone's safe area with the touch layout. Run
     tools/testmaps/run_test_map.py preview-game-menu --touch-window 832x419
   for the iPhone 17 Pro Max, 594x433 for the closed iPhone Duo or 1210x814 for the iPad Pro 11-inch. The map's
   InterfaceSteps open the game menu by the touch HUD's menu button and its saved games by its save button, close
   them again and go back to the game. They leave pictures in Captures/Interface in the support folder, and a widget
   that isn't as they require stops the game. The script gives the verdict once the steps are past:
     steps  the game went on after the menu's steps.
]]

Centre = CPos.New(80, 40)

-- The steps take about four seconds; the game goes on while they run.
StepsDone = DateTime.Seconds(15)
StepsTimeout = DateTime.Seconds(35)

WorldLoaded = function()
	local tester = Player.GetPlayer("Tester")
	TestMap.Start("preview-game-menu", { "steps" })
	TestMap.Look(Centre)

	-- A building, so that the player has a game to save.
	Actor.Create("gacnst", true, { Owner = tester, Location = Centre })

	TestMap.WaitFor("steps", function() return DateTime.GameTime > StepsDone end, StepsTimeout, function()
		TestMap.Report("steps", true, "the game went on after the menu's steps")
	end, "the game didn't go on after the menu's steps")
end
