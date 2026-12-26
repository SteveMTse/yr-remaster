--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   Spies and the Yuri side (docs/design/original-mechanics.md). Tester plays the Yuri side, whose own spy the script
   makes, since the side trains none. The cases, one after another:
   - refinery-cash: a spy in Enemy's Yuri refinery takes half of Enemy's money for Tester;
   - barracks-veteran: a Yuri soldier is a rookie, and once a spy has been in Enemy's barracks the next is a veteran;
   - factory-veteran: the same for a Yuri vehicle and Enemy's war factory;
   - factory-aircraft: after that spy, the aircraft that the Yuri war factory builds is a veteran too.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

EnemyCash = 4000

-- How long a spy may take to reach a building beside it and go in.
SpyTimeout = DateTime.Seconds(30)

-- Where a spy comes out, from the top left corner of its building: it walks about a cell a second.
SpyOffset = CVec.New(-2, 1)

Buildings = {
	{ Type = "yabrck", Owner = Tester, Cell = CPos.New(30, 20) },
	{ Type = "yaweap", Owner = Tester, Cell = CPos.New(40, 20) },
	{ Type = "yatech", Owner = Tester, Cell = CPos.New(50, 20) },
	{ Type = "gapile", Owner = Enemy, Cell = CPos.New(60, 20) },
	{ Type = "gaweap", Owner = Enemy, Cell = CPos.New(70, 20) },
	{ Type = "yarefn", Owner = Enemy, Cell = CPos.New(84, 20) },
}

-- The buildings by type, once made.
Made = {}

-- Sends a spy of Tester's into Enemy's building of that type and calls onEntered once it is in.
SendSpy = function(case, type, onEntered)
	local target = Made[type]
	local spy = Actor.Create("spy", true, { Owner = Tester, Location = target.Location + SpyOffset })

	-- An activity given in the tick the spy is made is lost; the other test maps' spies wait as well.
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		spy.Infiltrate(target)
		TestMap.WaitFor(case, function() return spy.IsDead end, SpyTimeout, onEntered,
			"the spy never went into the " .. type)
	end)
end

CheckRefinery = function(onDone)
	local case = "refinery-cash"
	SendSpy(case, "yarefn", function()
		local half = EnemyCash / 2
		local passed = Tester.Cash == half and Enemy.Cash == half
		TestMap.Report(case, passed, "Tester has " .. Tester.Cash .. " and Enemy " .. Enemy.Cash .. " of Enemy's "
			.. EnemyCash)
		if passed then
			onDone()
		end
	end)
end

-- Trains a unit of the type before and after a spy goes into Enemy's building, and passes the case when the first is
-- a rookie and the second a veteran.
CheckVeterans = function(case, unit, building, onDone)
	TestMap.Train(Tester, unit, case, function(rookie)
		if rookie.Level ~= 0 then
			TestMap.Report(case, false, "the " .. unit .. " trained before the spy went in has level " .. rookie.Level)
			return
		end

		SendSpy(case, building, function()
			TestMap.Train(Tester, unit, case, function(veteran)
				TestMap.Report(case, veteran.Level == 1, "the " .. unit .. " trained after the spy went into the "
					.. building .. " has level " .. veteran.Level)
				if veteran.Level == 1 then
					onDone()
				end
			end)
		end)
	end)
end

-- The war factory's aircraft doesn't inherit the vehicles' template, so it carries the spy's bonus by its own.
CheckAircraft = function(onDone)
	local case = "factory-aircraft"
	TestMap.Train(Tester, "disk", case, function(disk)
		TestMap.Report(case, disk.Level == 1, "the disk trained after the spy has level " .. disk.Level)
		if disk.Level == 1 then
			onDone()
		end
	end)
end

WorldLoaded = function()
	TestMap.Start("spy-effects", { "refinery-cash", "barracks-veteran", "factory-veteran", "factory-aircraft" })
	for _, building in ipairs(Buildings) do
		Made[building.Type] = Actor.Create(building.Type, true, { Owner = building.Owner, Location = building.Cell })
	end

	Tester.Cash = 0
	Enemy.Cash = EnemyCash
	TestMap.RunInTurn({
		CheckRefinery,
		function(onDone)
			Tester.Cash = 10000
			CheckVeterans("barracks-veteran", "init", "gapile", onDone)
		end,
		function(onDone) CheckVeterans("factory-veteran", "ltnk", "gaweap", onDone) end,
		CheckAircraft,
	})
end
