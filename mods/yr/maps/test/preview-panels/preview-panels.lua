--[[
   Drawn regression test for the panels that main menu 2 opens, in their flat look (D-298): on a compact screen each
   is a sheet that fills the screen with its way back at the top left (D-299), on a regular one a dialog
   (docs/design/flat-panels.md). It plays itself, in a window of a phone's safe area with the touch layout. Run
     tools/testmaps/run_test_map.py preview-panels --touch-window 832x419
   for the iPhone 17 Pro Max, or 594x433 for the closed iPhone Duo; preview-panels-regular plays it on a regular
   screen, such as the iPad Pro 11-inch's 1210x814, with this script. The map's rules show the menu over the map, and
   its InterfaceSteps open the replays, the server browser, the music and the credits as a finger would and close
   each by its way back, then open the missions, which stay open, as their way back disconnects the game behind the
   menu, which here is this map's; on a compact screen the replays' filters open, stay open while a filter's list
   opens and closes, and fold again by their button. They leave pictures in Captures/Interface in the support folder,
   and a widget that isn't as they require stops the game.
   The script gives the verdict once the steps are past:
     steps  the game went on after the panels' steps.
]]

Centre = CPos.New(80, 40)

-- The steps take about twelve seconds; the game goes on while they run.
StepsDone = DateTime.Seconds(30)
StepsTimeout = DateTime.Seconds(50)

-- preview-panels-regular's own script names its map before this one runs.
TestName = TestName or "preview-panels"

WorldLoaded = function()
	TestMap.Start(TestName, { "steps" })
	TestMap.Look(Centre)

	TestMap.WaitFor("steps", function() return DateTime.GameTime > StepsDone end, StepsTimeout, function()
		TestMap.Report("steps", true, "the game went on after the panels' steps")
	end, "the game didn't go on after the panels' steps")
end
