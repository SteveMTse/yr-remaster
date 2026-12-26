--[[
   Drawn regression test for the menu's base (docs/design/ios-layouts.md, "The menu's base"): the map behind main
   menu 2's preview, maps/menu/base, which this map copies with a player to watch it from; tests/tools/test_menu_map.py
   keeps the two alike. It plays itself; run
     tools/testmaps/run_test_map.py menu-base
   for the Mac's own window, or add --touch-window 832x419 for the iPhone 17 Pro Max, 594x433 for the closed iPhone
   Duo, 1210x814 for the iPad Pro 11-inch or 951x648 for the open Duo. The map's rules show the menu over the base,
   which the menu centres in its preview, and the menu map's own script sets the patrols going. The InterfaceSteps
   leave pictures in Captures/Interface in the support folder. Three cases:
     patrols  every tank and soldier on patrol, the base's and the convoy's, goes from where it started;
     miner    the refinery's Chrono Miner brings its first load of ore home;
     steps    the game went on after the menu's steps.
]]

-- A unit this many cells from where it started has set out on its round.
SetOutCells = 3

-- The patrols set out within seconds; the miner drives to the ore beside its refinery, fills up and jumps home in
-- well under a minute.
PatrolTimeout = DateTime.Seconds(30)
MinerTimeout = DateTime.Minutes(2)

-- The steps take about ten seconds, and longer in the Mac's own window, whose pictures take the longest to save.
StepsDone = DateTime.Seconds(30)
StepsTimeout = DateTime.Seconds(50)

MenuLoaded = WorldLoaded

Distance = function(a, b)
	local d = a - b
	return math.max(math.abs(d.X), math.abs(d.Y))
end

-- Calls onSetOut once every one of the units has been SetOutCells from where it started.
WhenSetOut = function(units)
	local starts = { }
	local setOut = { }
	Utils.Do(units, function(unit) starts[unit] = unit.Location end)

	return function()
		local all = true
		Utils.Do(units, function(unit)
			if not unit.IsDead and Distance(unit.Location, starts[unit]) >= SetOutCells then
				setOut[unit] = true
			end

			all = all and setOut[unit] == true
		end)

		return all
	end
end

WorldLoaded = function()
	MenuLoaded()
	TestMap.Start("menu-base", { "patrols", "miner", "steps" })

	local patrols = Utils.Concat(Base.GetActorsByTypes({ "mtnk", "e1" }), Convoy.GetActorsByType("mtnk"))
	local count = #patrols
	TestMap.WaitFor("patrols", WhenSetOut(patrols), PatrolTimeout, function()
		TestMap.Report("patrols", true, "all " .. count .. " units on patrol set out")
	end, "not all " .. count .. " units on patrol set out")

	local funds = Base.Cash + Base.Resources
	TestMap.WaitFor("miner", function() return Base.Cash + Base.Resources > funds end, MinerTimeout, function()
		TestMap.Report("miner", true, "the Chrono Miner brought ore home")
	end, "the Chrono Miner brought no ore home")

	TestMap.WaitFor("steps", function() return DateTime.GameTime > StepsDone end, StepsTimeout, function()
		TestMap.Report("steps", true, "the game went on after the menu's steps")
	end, "the game didn't go on after the menu's steps")
end
