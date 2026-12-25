--[[
   Drawn regression test for the touch HUD on a compact screen (docs/design/ios-layouts.md). It plays itself, in a
   window of a phone's safe area with the touch layout. Run
     tools/testmaps/run_test_map.py touch-hud --touch-window 832x419
   for the iPhone 17 Pro Max, or 594x433 for the closed iPhone Duo; touch-hud-regular plays it on a regular screen,
   such as the iPad Pro 11-inch's 1210x814, with this script. The map's InterfaceSteps act as a finger would: with
   nothing selected the commands can't be used; the "more" commands, and on a compact screen the production tabs, stay
   folded until their buttons open them, and close again as one is used or the button is pressed again; on a compact
   screen the bar's next row button shows, as the buildings are more than a row. They leave pictures in
   Captures/Interface in the support folder, and a widget that isn't as they require stops the game. The script
   gives the verdict once the steps are past:
     steps  the game went on after the HUD's steps.
]]

Centre = CPos.New(80, 40)

-- The steps take about four seconds; the game goes on while they run.
StepsDone = DateTime.Seconds(12)
StepsTimeout = DateTime.Seconds(30)

-- touch-hud-regular's own script names its map before this one runs.
TestName = TestName or "touch-hud"

WorldLoaded = function()
	local tester = Player.GetPlayer("Tester")
	TestMap.Start(TestName, { "steps" })
	TestMap.Look(Centre)
	tester.Cash = 10000

	-- A base whose barracks and factory give the bar its tabs.
	Actor.Create("gacnst", true, { Owner = tester, Location = Centre })
	Actor.Create("gapowr", true, { Owner = tester, Location = CPos.New(84, 37) })
	Actor.Create("gapile", true, { Owner = tester, Location = CPos.New(85, 42) })
	Actor.Create("gaweap", true, { Owner = tester, Location = CPos.New(74, 44) })

	TestMap.WaitFor("steps", function() return DateTime.GameTime > StepsDone end, StepsTimeout, function()
		TestMap.Report("steps", true, "the game went on after the HUD's steps")
	end, "the game didn't go on after the HUD's steps")
end
