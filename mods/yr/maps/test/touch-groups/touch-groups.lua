--[[
   Drawn regression test for the closed iPhone Duo's control groups (docs/design/ios-layouts.md, D-300). It plays
   itself in a window of the closed Duo's safe area with the touch layout:
     tools/testmaps/run_test_map.py touch-groups --touch-window 594x433
   There a Groups button stands in place of the strip, and its tap opens the pad. A box drawn round two tanks selects
   them, and a finger held on the pad's key 1 makes them group 1 and folds the pad; a tap on a third tank selects it
   alone. Opened again by a tap on the button's badge of the groups in use, which a widget that took the tap would
   leave closed, the pad's key 1 selects the group and folds it, and a tap on open ground sends the two tanks there.
   Two fingers move the view away from them, and a second tap on key 1, whose group is now the selection, shows the
   tanks again. The button folds the pad without a pick, and the "more" commands fold it as it folds them. The steps
   leave pictures in Captures/Interface in the support folder, and a widget that isn't as they require stops the
   game. The script gives the verdicts:
     group      both tanks arrive where the tap after the pad's key sent them: the hold made them the group, and
                the tap selected it;
     first-tap  that tap, with the third tank selected, left the view where it was;
     show       the view, which the two fingers moved away from the tanks, comes back to them after the second
                tap;
     steps      the game went on after the steps.

   The camera looks at the centre cell, so at the first zoom and a UI scale of one a cell's place on the screen is
   its offset from there, 30 * (dx - dy) points across and 15 * (dx + dy) down. The steps' box runs from -90, 15 to
   60, 90, below the open pad.
]]

Centre = CPos.New(80, 40) --                                 0, 0
TankCells = { CPos.New(81, 42), CPos.New(82, 41) } --     -30, 45 and 30, 45
OtherTankCell = CPos.New(85, 40) --                        150, 75
SendSpot = CPos.New(77, 39) --                             -60, -60

-- The view has left the tanks once it looks this far from where they were sent, and is back once it looks this
-- near; the tap sent them more than four cells from where they start. Until the two fingers move it, it looks at
-- the centre.
AwayFromSpot = WDist.FromCells(4).Length
AtSpot = WDist.FromCells(2).Length
AtCentre = WDist.FromCells(1).Length

ArrivalTimeout = DateTime.Seconds(30)
ShowTimeout = DateTime.Seconds(40)

-- The steps take about twenty seconds; the game goes on while they run.
StepsDone = DateTime.Seconds(40)
StepsTimeout = DateTime.Seconds(60)

Near = function(actor, cell, cells)
	return not actor.IsDead and (actor.Location - cell).Length <= cells
end

-- Lua's world vectors have no length of their own.
LooksWithin = function(cell, distance)
	local offset = Camera.Position - Map.CenterOfCell(cell)
	return offset.X * offset.X + offset.Y * offset.Y <= distance * distance
end

WorldLoaded = function()
	local tester = Player.GetPlayer("Tester")
	TestMap.Start("touch-groups", { "group", "first-tap", "show", "steps" })
	TestMap.Look(Centre)
	local tanks = { }
	Utils.Do(TankCells, function(cell)
		tanks[#tanks + 1] = Actor.Create("mtnk", true, { Owner = tester, Location = cell })
	end)

	Actor.Create("mtnk", true, { Owner = tester, Location = OtherTankCell })

	-- The tanks arrive before the two fingers move the view.
	TestMap.WaitFor("group", function()
		return Utils.All(tanks, function(tank) return Near(tank, SendSpot, 2) end)
	end, ArrivalTimeout, function()
		TestMap.Report("group", true, "both tanks went where the tap after the pad's key sent them")
		local stayed = LooksWithin(Centre, AtCentre)
		TestMap.Report("first-tap", stayed, stayed and "the pad's tap that selected the group left the view where it was"
			or "the pad's tap that selected the group, with another tank selected, moved the view")
	end, "the tanks never got where the tap after the pad's key sent them")

	TestMap.WaitFor("show", function() return not LooksWithin(SendSpot, AwayFromSpot) end, ShowTimeout, function()
		TestMap.WaitFor("show", function() return LooksWithin(SendSpot, AtSpot) end, ShowTimeout, function()
			TestMap.Report("show", true, "the second tap on the group brought the view back to the tanks")
		end, "the view never came back to the tanks")
	end, "the view never left the tanks")

	TestMap.WaitFor("steps", function() return DateTime.GameTime > StepsDone end, StepsTimeout, function()
		TestMap.Report("steps", true, "the game went on after the steps")
	end, "the steps never got past their end")
end
