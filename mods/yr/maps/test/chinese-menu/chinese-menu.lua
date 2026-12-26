--[[
   Drawn test of the interface in Chinese (D-423). The map's launch.settings starts the game with Player.Language=zh,
   and its rules show main menu 2 over the map; its InterfaceSteps pass through the menu, Skirmish's preview and the
   settings' display panel, leaving a picture of each in Captures/Interface in the support folder. Run
     tools/testmaps/run_test_map.py chinese-menu
   and look at the pictures: Chinese characters, which the system's font draws, and lines wrapped between them.
   A widget that isn't as the steps require stops the game. Cases:
     chinese  the menu's own messages are Chinese
     steps    the game went on after the steps
]]

Centre = CPos.New(80, 40)

-- The steps take a few seconds, and up to twenty in the Mac's own window, whose pictures take the longest to save.
StepsDone = DateTime.Seconds(30)
StepsTimeout = DateTime.Seconds(50)

WorldLoaded = function()
	TestMap.Start("chinese-menu", { "chinese", "steps" })
	TestMap.Look(Centre)

	local text = UserInterface.GetFluentMessage("button-preview-menu-campaign")
	TestMap.Report("chinese", text ~= "Campaign" and text:byte(1) >= 0xE3, "the menu's Campaign entry read " .. text)

	TestMap.WaitFor("steps", function() return DateTime.GameTime > StepsDone end, StepsTimeout, function()
		TestMap.Report("steps", true, "the game went on after the steps")
	end, "the game didn't go on after the steps")
end
