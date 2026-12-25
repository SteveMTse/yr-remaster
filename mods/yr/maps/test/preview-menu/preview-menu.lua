--[[
   Drawn regression test for main menu 2 (docs/design/ios-layouts.md): a list of entries at the left and the chosen
   entry's preview at the right, on the Mac and in the touch layout of iOS alike. It plays itself; run
     tools/testmaps/run_test_map.py preview-menu
   for the Mac's own window, or add --touch-window 832x419 for the iPhone 17 Pro Max, 594x433 for the closed iPhone
   Duo or 1210x814 for the iPad Pro 11-inch. The map's rules show the menu over the map, and its InterfaceSteps tap
   entries as a finger would; a widget that isn't as they require stops the game. They leave pictures in
   Captures/Interface in the support folder. The script gives the verdict once the steps are past:
     steps  the game went on after the menu's steps.
]]

Centre = CPos.New(80, 40)

-- The steps take about four seconds, and up to twenty in the Mac's own window, whose pictures take the longest to save;
-- the game goes on while they run.
StepsDone = DateTime.Seconds(30)
StepsTimeout = DateTime.Seconds(50)

WorldLoaded = function()
	TestMap.Start("preview-menu", { "steps" })
	TestMap.Look(Centre)

	TestMap.WaitFor("steps", function() return DateTime.GameTime > StepsDone end, StepsTimeout, function()
		TestMap.Report("steps", true, "the game went on after the menu's steps")
	end, "the game didn't go on after the menu's steps")
end
