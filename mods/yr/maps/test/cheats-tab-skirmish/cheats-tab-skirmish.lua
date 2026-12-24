--[[
   Drawn regression test for the game menu's Cheats tab in a skirmish (docs/design/cheats.md): the tab opens with the
   engine's cheats and without win mission, which only a mission offers, greys out promote while nothing is selected,
   and its give cash gives the player cash.

   It plays itself, in a window. Run
     tools/testmaps/run_test_map.py cheats-tab-skirmish
   which starts the game on this map and prints the "TEST cheats-tab-skirmish" lines of the lua log. The map's
   InterfaceSteps click as a player would: they open the Cheats tab, require that win mission isn't on screen and that
   promote can't be clicked, click give cash and go back to the game. They leave a picture of the tab in
   Captures/Interface in the support folder, and a button that isn't as they require stops the game. The script looks
   at what the clicks did:
     gives-cash  the tab's button gave the player cash.
]]

Tester = Player.GetPlayer("Tester")

-- The steps open the tab a second into the game, and the game stands still while it is open.
CashTimeout = DateTime.Seconds(10)

-- The engine writes the tab's picture on a worker thread a moment after its step, and the run ends with the verdict.
PictureTime = DateTime.Seconds(4)

WorldLoaded = function()
	TestMap.Start("cheats-tab-skirmish", { "gives-cash" })

	local cashAtStart = Tester.Cash
	TestMap.WaitFor("gives-cash", function() return Tester.Cash > cashAtStart end, CashTimeout, function()
		Trigger.AfterDelay(PictureTime, function()
			TestMap.Report("gives-cash", true, "the tab's button gave the player cash")
		end)
	end, "the player's cash didn't rise")
end
