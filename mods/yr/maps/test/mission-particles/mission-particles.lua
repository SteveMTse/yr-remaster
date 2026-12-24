--[[
   Regression test for the particle systems that a mission plays (docs/design/mission-particles.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-particles
   which starts the game on this map and prints the "TEST mission-particles" lines of the lua log.
   triggers.yaml holds one trigger for each case, which this script springs, and rules.yaml the map's own systems. The
   cases all run at once, each at a waypoint of its own, and count in ticks from the one in which their trigger springs:
     smoke-lasts-its-lifetime   a smoke system stands on its waypoint until its lifetime is over, then goes;
     sparks-go-when-thrown      a spark system goes once it has thrown its sparks;
     smoke-stays-for-ever       a smoke system without a lifetime stays;
     two-at-one-place           a trigger that springs twice puts two systems on one place, which go one after the
                                other;
     under-the-fog              a system where the player sees nothing comes and goes as one that he sees.
   The particles themselves change nothing in the game, so the script can't see them: a run shows them to whoever
   watches it, at the first four waypoints, and its view goes to the sparks while they fly and then to the smoke that
   stays.
]]

local Neutral, Tester = Player.GetPlayer("Neutral"), Player.GetPlayer("Tester")

-- The waypoints that the player sees; the last case's is far from all of them.
SeenWaypoints = { 1, 2, 3, 4 }

-- Where the view goes, so many ticks after the cases begin: to the sparks, which fly for a moment, then to the
-- smoke that stays.
ViewTour = { { 0, 2 }, { 35, 3 } }

-- How many systems of a type stand on a waypoint. A system belongs to whoever owns the world.
CountAt = function(type, waypoint)
	local cell = Mission.Waypoint(waypoint)
	return #Utils.Where(Neutral.GetActorsByType(type), function(system) return system.Location == cell end)
end

-- Checks, so many ticks from now, how many systems of the type stand on the waypoint; each check is { ticks, count }.
-- The case passes once every check has held, and Holds, if given, says what else must be so by then.
ExpectCounts = function(case, type, waypoint, checks, holds)
	local left = #checks
	Utils.Do(checks, function(check)
		Trigger.AfterDelay(check[1], function()
			local found = CountAt(type, waypoint)
			if found ~= check[2] then
				TestMap.Report(case, false, found .. " stood there after " .. check[1] .. " ticks, not " .. check[2])
				return
			end

			left = left - 1
			if left > 0 then
				return
			end

			local wrong = holds and holds()
			TestMap.Report(case, not wrong, wrong or "came and went when it should")
		end)
	end)
end

-- The cases follow, in the order of the list above.

SmokeLastsItsLifetime = function()
	Mission.Force("smoke-lasts-its-lifetime")
	ExpectCounts("smoke-lasts-its-lifetime", "test-smoke", 1, { { 2, 1 }, { 55, 1 }, { 65, 0 } })
end

SparksGoWhenThrown = function()
	Mission.Force("sparks-go-when-thrown")
	ExpectCounts("sparks-go-when-thrown", "test-sparks", 2, { { 2, 1 }, { 25, 1 }, { 35, 0 } })
end

SmokeStaysForEver = function()
	Mission.Force("smoke-stays-for-ever")
	ExpectCounts("smoke-stays-for-ever", "test-smoke-forever", 3, { { 2, 1 }, { 600, 1 } })
end

TwoAtOnePlace = function()
	Mission.Force("two-at-one-place")
	Trigger.AfterDelay(20, function() Mission.Force("two-at-one-place") end)
	ExpectCounts("two-at-one-place", "test-smoke", 4, { { 25, 2 }, { 70, 1 }, { 90, 0 } }, function()
		local sprang = #Springs["two-at-one-place"]
		if sprang ~= 2 then
			return "its trigger sprang " .. sprang .. " times, not 2"
		end
	end)
end

UnderTheFog = function()
	Mission.Force("under-the-fog")
	ExpectCounts("under-the-fog", "test-smoke", 5, { { 2, 1 }, { 55, 1 }, { 65, 0 } })
end

WorldLoaded = function()
	TestMap.Start("mission-particles", {
		"smoke-lasts-its-lifetime", "sparks-go-when-thrown", "smoke-stays-for-ever", "two-at-one-place", "under-the-fog"
	})
	Watch("two-at-one-place")

	Utils.Do(SeenWaypoints, function(waypoint)
		Actor.Create("camera", true, { Owner = Tester, Location = Mission.Waypoint(waypoint) })
	end)

	Utils.Do(ViewTour, function(stop)
		Trigger.AfterDelay(1 + stop[1], function() Camera.Position = Map.CenterOfCell(Mission.Waypoint(stop[2])) end)
	end)

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({ SmokeLastsItsLifetime, SparksGoWhenThrown, SmokeStaysForEver, TwoAtOnePlace, UnderTheFog },
			function(scene) scene() end)
	end)
end
