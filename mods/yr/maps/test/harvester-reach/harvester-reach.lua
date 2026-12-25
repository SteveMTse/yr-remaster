--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   Regression test for how far a harvester looks for ore (D-402). A friend of Wenbo's found harvesters that waited
   at a field once it ran out (25 December): upstream's harvester looked 12 cells around the cell it last took ore
   from and 24 around its refinery, where the original looks as far as its own scans say.

   It plays itself. Run
     tools/testmaps/run_test_map.py harvester-reach
   Tester holds a refinery and the harvester it comes with. A field of four cells west of the refinery holds a
   load and a little more, so the harvester docks before it runs out; a big field lies east, 26 cells from the dock
   and more from the small field, beyond upstream's reach from either. The cases, in order:
     far-field   once the near field runs out, the harvester drives to the far one;
     far-harvest it brings ore from the far field to the refinery.
]]

Tester = Player.GetPlayer("Tester")

RefineryCell = CPos.New(30, 6)

-- The far field in map.bin, from its corner to the cell past its other.
FarField = { CPos.New(59, 6), CPos.New(64, 11) }

-- The near field is a single load or two: a harvester takes it, delivers it, and is on its way within this.
ReachTimeout = DateTime.Minutes(3)

-- The way back from the far field and the unloading.
DeliverTimeout = DateTime.Minutes(2)

InFarField = function(actor)
	local cell = actor.Location
	return cell.X >= FarField[1].X and cell.X < FarField[2].X and cell.Y >= FarField[1].Y and cell.Y < FarField[2].Y
end

RunFarHarvest = function()
	local cash = Tester.Resources + Tester.Cash
	TestMap.WaitFor("far-harvest", function() return Tester.Resources + Tester.Cash > cash end, DeliverTimeout, function()
		TestMap.Report("far-harvest", true, "ore from the far field reached the refinery")
	end, "no ore came back from the far field")
end

RunFarField = function(harvester)
	TestMap.WaitFor("far-field", function() return InFarField(harvester) end, ReachTimeout, function()
		TestMap.Report("far-field", true, "the harvester went on to the far field")
		RunFarHarvest()
	end, "the harvester never reached the far field")
end

WorldLoaded = function()
	TestMap.Start("harvester-reach", { "far-field", "far-harvest" })
	TestMap.Look(CPos.New(46, 8))
	Actor.Create("narefn", true, { Owner = Tester, Location = RefineryCell })

	-- The refinery's harvester joins the world a tick or two after the refinery does.
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		local harvesters = Tester.GetActorsByType("harv")
		if #harvesters ~= 1 then
			TestMap.Report("far-field", false, "the refinery came with " .. #harvesters .. " harvesters, not one")
			return
		end

		RunFarField(harvesters[1])
	end)
end
