--[[
   A short skirmish played by a finger on an iPhone or iPad (D-261). The device test (platform/ios/DeviceTests.swift,
   SkirmishTests) taps where this map puts the player's MCV and the spots where it builds, and each step passes once
   the game shows what the taps asked for. No test plays it on the Mac.

   The camera looks three cells below the centre cell, so that the test's points fit between the touch HUD's top and
   its build bar: at the first zoom and a UI scale of one the centre cell stands 90 points above the screen's centre,
   and a cell's place is its offset from the centre cell, 30 * (dx - dy) points across and 15 * (dx + dy) down; the
   device test keeps the same table. The steps, in the order that the device test plays them:
     deploy       two taps on the MCV select it and deploy it into a construction yard;
     power-plant  the build bar builds a power plant, and a tap on the ground and the check mark place it;
     barracks     the build bar builds barracks, and a tap and the check mark place them;
     soldiers     a tap on the barracks and one on open ground set their rally point, and the infantry tab trains
                  soldiers, who gather there;
     victory      after the app has been in the background and back, one finger's box selects the soldiers and a
                  tap on the enemy's reactor sends them against it; it falls, and the game declares the victory.
   The placed buildings may stand a cell off the spot tapped, as a building's footprint centres on it.
]]

Centre = CPos.New(80, 40) --        0, 0, where the MCV stands; its yard covers -1, -1 to 2, 2
PowerSpot = CPos.New(83, 37) --   180, 0
BarracksSpot = CPos.New(85, 42) -- 90, 105
RallySpot = CPos.New(88, 41) --   210, 135
ReactorCell = CPos.New(81, 33) --  the reactor's top left; the device test taps its cell 82, 34 at 240, -60

-- The device test trains this many soldiers.
SoldierCount = 5

-- The device test waits for each step to show before it plays the next, so a step that gets nowhere in this long
-- never will. The victory comes after the half minute in the background and the soldiers' walk.
StepTime = DateTime.Minutes(3)

Near = function(actor, cell, cells)
	return not actor.IsDead and (actor.Location - cell).Length <= cells
end

-- The tester's actors of the type that stand near the cell.
CountNear = function(player, type, cell, cells)
	return #Utils.Where(player.GetActorsByType(type), function(actor) return Near(actor, cell, cells) end)
end

Step = function(case, check, detail, failure)
	return function(onPassed)
		TestMap.WaitFor(case, check, StepTime, function()
			TestMap.Report(case, true, detail)
			onPassed()
		end, failure)
	end
end

WorldLoaded = function()
	local tester = Player.GetPlayer("Tester")
	local enemy = Player.GetPlayer("Enemy")
	TestMap.Start("touch-skirmish", { "deploy", "power-plant", "barracks", "soldiers", "victory" })
	TestMap.Look(Centre + CVec.New(3, 3))

	Actor.Create("amcv", true, { Owner = tester, Location = Centre })
	tester.Cash = 10000

	-- The test maps have no conquest rules: the tester wins by its objective, which the reactor's fall completes.
	-- The game is over as the victory comes, so the verdict is given then.
	local reactor = Actor.Create("napowr", true, { Owner = enemy, Location = ReactorCell })
	local objective = tester.AddPrimaryObjective("Destroy the enemy's reactor.")
	Trigger.OnKilled(reactor, function()
		tester.MarkCompletedObjective(objective)
	end)
	Trigger.OnPlayerWon(tester, function()
		TestMap.Report("victory", true,
			"the soldiers that the box selected destroyed the reactor, and the game declared the victory")
	end)

	TestMap.RunInTurn({
		Step("deploy", function() return #tester.GetActorsByType("gacnst") > 0 end,
			"the MCV deployed into a construction yard", "the MCV never deployed"),
		Step("power-plant", function() return CountNear(tester, "gapowr", PowerSpot, 2) > 0 end,
			"the power plant built from the build bar stands where the ground was tapped",
			"no power plant was placed where the ground was tapped"),
		Step("barracks", function() return CountNear(tester, "gapile", BarracksSpot, 2) > 0 end,
			"the barracks built from the build bar stand where the ground was tapped",
			"no barracks were placed where the ground was tapped"),
		Step("soldiers", function() return CountNear(tester, "e1", RallySpot, 1) >= SoldierCount end,
			"the soldiers trained from the infantry tab gathered at the rally point tapped",
			"the soldiers never all gathered at the rally point tapped"),
		function(onPassed)
			TestMap.WaitFor("victory", function() return TestMap.HasResult("victory") end, StepTime, onPassed,
				"the reactor never fell, or the game declared no victory")
		end,
	})
end
