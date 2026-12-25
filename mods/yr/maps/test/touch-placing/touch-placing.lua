--[[
   Drawn regression test for placing by drag, then confirm (docs/design/ios-layouts.md, D-293). It plays itself, in
   a window of a device's safe area with the touch layout. Run
     tools/testmaps/run_test_map.py touch-placing --touch-window 832x419
   for the iPhone 17 Pro Max, 594x433 for the closed iPhone Duo, 951x648 for the open one or 1210x814 for the iPad
   Pro 11-inch. The map's InterfaceSteps press as a finger would. First the cursor over the construction yard must
   be the one that selects it. The build bar's first card, the power plant, is built, and a tap on it starts its
   placing, with the outline at the middle of the view, on the yard. A drag from the yard's cell moves the outline
   two cells up and right, its buttons with it, and the X cancels the placing. A second tap on the card starts it
   again; a tap on one of the yard's cells puts the outline's lowest cell there, over the yard, where the check mark
   places nothing and the placing stays on; two fingers that pan on the X move the view and leave the placing on; a
   tap on open ground puts the outline there, and a finger held on the check mark places the power plant and ends
   the placing. They leave pictures in Captures/Interface in the support folder, and a widget or a cursor that isn't
   as they require stops the game. The script gives the verdict once the steps are past:
     placed  one power plant stands, its lowest cell the one tapped on open ground: the taps are at cells'
             middles, which the engine's search for the cell under a point used to take for the cell below.
]]

Centre = CPos.New(80, 40)

-- The power plant's two by two cells stand with their lowest cell where the last tap is, on open ground within the
-- yard's reach.
Spot = CPos.New(84, 38)
PlantTopLeft = CPos.New(83, 37)

-- The steps take up to about twenty-eight seconds, in the largest window, whose pictures take the longest to save;
-- the game goes on while they run.
StepsDone = DateTime.Seconds(40)
StepsTimeout = DateTime.Seconds(60)

WorldLoaded = function()
	local tester = Player.GetPlayer("Tester")
	TestMap.Start("touch-placing", { "placed" })
	TestMap.Look(Centre)
	tester.Cash = 10000
	Actor.Create("gacnst", true, { Owner = tester, Location = Centre })

	TestMap.WaitFor("placed", function() return DateTime.GameTime > StepsDone end, StepsTimeout, function()
		local plants = tester.GetActorsByType("gapowr")
		if #plants ~= 1 then
			TestMap.Report("placed", false, "the steps left " .. #plants .. " power plants, not one")
			return
		end

		local at = plants[1].Location
		local detail = "the power plant stands at " .. at.X .. "," .. at.Y
		if at ~= PlantTopLeft then
			detail = detail .. ", not at " .. PlantTopLeft.X .. "," .. PlantTopLeft.Y
		end

		detail = detail .. ", whose lowest cell is the tapped " .. Spot.X .. "," .. Spot.Y
		TestMap.Report("placed", at == PlantTopLeft, detail)
	end, "the steps never got past their end")
end
