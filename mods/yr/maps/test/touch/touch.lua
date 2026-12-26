--[[
   The touch controls (docs/design/touch-input.md), played by a finger on an iPhone or iPad. The device test
   (platform/ios/DeviceTests.swift, TouchTests) taps, holds and drags where this map puts its units and spots, and
   each case passes once the units that it orders arrive where it sends them. Nothing plays it on the Mac.

   The camera looks at the centre cell, so at the first zoom and a UI scale of one a cell's place on the screen is
   its offset from there, 30 * (dx - dy) points across and 15 * (dx + dy) down; the device test keeps the same
   table. The cases, in the order that the device test plays them:
     tap               a tap on a tank selects it, and a tap on open ground sends it there;
     double-tap        a double tap on a soldier selects every soldier on the screen, and a tap sends them;
     box               one finger dragged around both tanks selects them, and a tap sends them;
     strip             a hold on the first group's button, in the strip or on a closed Duo's pad, makes the tanks
                       its group, a two-finger tap deselects them, and a tap on the button and one on open ground
                       send the group;
     deselect          the tap on open ground right after the two-finger tap sends no tank there;
     ring-force-move   with the group still selected, a hold on open ground opens the ring there, and its
                       force-move sends the tanks to the spot held;
     ring-attack-move  the same with the ring's attack-move;
     fold-hold         a hold on the strip's fold button, or on a closed Duo's Groups button, leaves the group
                       selected, and a tap sends it;
     minimap           a tap on the minimap moves the view there, and sends nothing;
     placement         a tap on the build bar's first card builds it, a tap on the card once it is ready shows
                       its outline, a tap on the ground moves the outline there, and the check mark places it
                       (docs/design/ios-layouts.md).
   A base stands off the screen, so that the build bar has cards and the radar shows the minimap; the
   placement's case looks at it.
]]

Centre = CPos.New(80, 40) --          0, 0
TankCells = { CPos.New(76, 41), CPos.New(78, 43) } -- -150, -45 and -150, 15
SoldierCells = { CPos.New(83, 43), CPos.New(84, 42), CPos.New(82, 44) } -- 0, 90; 60, 90 and -60, 90
TapSpot = CPos.New(74, 42) --      -240, -60
SoldierSpot = CPos.New(78, 48) --  -300, 90
BoxSpot = CPos.New(76, 38) --       -60, -90
DeselectSpot = CPos.New(82, 40) --   60, 30
StripSpot = CPos.New(79, 35) --     120, -90
ForceMoveSpot = CPos.New(82, 38) -- 120, 0
AttackMoveSpot = CPos.New(85, 41) -- 120, 90
FoldSpot = CPos.New(80, 42) --      -60, 30
PlacementLook = CPos.New(96, 36) -- the camera's cell for the placement's case
PlacementSpot = CPos.New(97, 35) --  60, 0 from there, beside the base

-- The device test waits for each step to show before it plays the next, so a case that gets nowhere in this
-- long never will.
CaseTime = DateTime.Minutes(3)

-- The minimap's centre, which the device test taps, is cells away from the centre cell: the view has moved once
-- it looks this far away. A unit that the tap sent would have left in the time that the case waits after that.
ViewMoved = WDist.FromCells(10).Length
MinimapOrderTime = DateTime.Seconds(5)

-- Lua's world vectors have no length of their own.
FartherThan = function(vector, distance)
	return vector.X * vector.X + vector.Y * vector.Y > distance * distance
end

Near = function(actor, cell, cells)
	return not actor.IsDead and (actor.Location - cell).Length <= cells
end

AllNear = function(actors, cell, cells)
	for _, actor in ipairs(actors) do
		if not Near(actor, cell, cells) then
			return false
		end
	end

	return true
end

OwnedNear = function(player, cell, cells)
	return Utils.Where(Map.ActorsInCircle(Map.CenterOfCell(cell), WDist.FromCells(cells)), function(actor)
		return actor.Owner == player
	end)
end

AnyNear = function(actors, cell, cells)
	for _, actor in ipairs(actors) do
		if Near(actor, cell, cells) then
			return true
		end
	end

	return false
end

-- A case that passes once check holds; afterwards, if given, passes the cases that its arrival settles too.
Arrival = function(case, check, detail, failure, afterwards)
	return function(onPassed)
		TestMap.WaitFor(case, check, CaseTime, function()
			TestMap.Report(case, true, detail)
			if afterwards then
				afterwards()
			end

			onPassed()
		end, failure)
	end
end

PlaceAll = function(type, owner, cells)
	local actors = { }
	for _, cell in ipairs(cells) do
		actors[#actors + 1] = Actor.Create(type, true, { Owner = owner, Location = cell })
	end

	return actors
end

WorldLoaded = function()
	local tester = Player.GetPlayer("Tester")
	TestMap.Start("touch", { "tap", "double-tap", "box", "strip", "deselect", "ring-force-move", "ring-attack-move",
		"fold-hold", "minimap", "placement" })
	TestMap.Look(Centre)

	local tanks = PlaceAll("mtnk", tester, TankCells)
	local soldiers = PlaceAll("e1", tester, SoldierCells)
	Actor.Create("gacnst", true, { Owner = tester, Location = CPos.New(92, 24) })
	Actor.Create("gapowr", true, { Owner = tester, Location = CPos.New(98, 24) })
	Actor.Create("gapile", true, { Owner = tester, Location = CPos.New(92, 31) })
	Actor.Create("gaairc", true, { Owner = tester, Location = CPos.New(98, 31) })
	Actor.Create("gapowr", true, { Owner = tester, Location = CPos.New(101, 24) })
	tester.Cash = 10000

	local tankWentToDeselectSpot = false
	Trigger.OnEnteredProximityTrigger(Map.CenterOfCell(DeselectSpot), WDist.FromCells(1), function(actor)
		if actor.Type == "mtnk" then
			tankWentToDeselectSpot = true
		end
	end)

	local function ReportDeselect()
		TestMap.Report("deselect", not tankWentToDeselectSpot, tankWentToDeselectSpot
			and "a tank went to the ground tapped after the two-finger tap, which left it selected"
			or "the tap after the two-finger tap sent nothing")
	end

	TestMap.RunInTurn({
		Arrival("tap", function() return Near(tanks[1], TapSpot, 2) end,
			"the tank tapped went to the ground tapped", "the tank never reached the ground tapped"),
		Arrival("double-tap", function() return AllNear(soldiers, SoldierSpot, 2) end,
			"every soldier went to the ground tapped", "the soldiers never all reached the ground tapped"),
		Arrival("box", function() return AllNear(tanks, BoxSpot, 2) end,
			"both tanks in the box went to the ground tapped", "the tanks never both reached the ground tapped"),
		Arrival("strip", function() return AllNear(tanks, StripSpot, 2) end,
			"the group that the hold made went to the ground tapped", "the group never reached the ground tapped",
			ReportDeselect),
		Arrival("ring-force-move", function() return AnyNear(tanks, ForceMoveSpot, 1) end,
			"the ring's force-move sent the group to the spot held", "no tank reached the spot held for the force-move"),
		Arrival("ring-attack-move", function() return AnyNear(tanks, AttackMoveSpot, 1) end,
			"the ring's attack-move sent the group to the spot held", "no tank reached the spot held for the attack-move"),
		Arrival("fold-hold", function() return AnyNear(tanks, FoldSpot, 1) end,
			"the group stayed selected through the hold on the fold or Groups button, and went to the ground tapped",
			"no tank reached the ground tapped after the hold on the fold or Groups button"),
		function(onPassed)
			local centre = Map.CenterOfCell(Centre)
			TestMap.WaitFor("minimap", function() return FartherThan(Camera.Position - centre, ViewMoved) end, CaseTime,
				function()
					Trigger.AfterDelay(MinimapOrderTime, function()
						local stayed = AllNear(tanks, FoldSpot, 2)
						TestMap.Report("minimap", stayed, stayed and "the tap on the minimap moved the view and sent nothing"
							or "the tap on the minimap moved the view and sent the group there")
						if stayed then
							onPassed()
						end
					end)
				end, "the tap on the minimap never moved the view")
		end,
		function(onPassed)
			TestMap.Look(PlacementLook)
			local before = #OwnedNear(tester, PlacementSpot, 2)
			Arrival("placement", function() return #OwnedNear(tester, PlacementSpot, 2) > before end,
				"the structure built from the build bar stands where the ground was tapped",
				"no structure was placed where the ground was tapped")(onPassed)
		end,
	})
end
