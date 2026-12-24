--[[
   Regression test for what only the first game's missions name (docs/design/mission-pieces.md): a ship, a plane and
   animations.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-pieces
   which starts the game on this map and prints the "TEST mission-pieces" lines of the lua log. The cases show that
     ship            nobody can build the ship that only missions place, and, told to attack a tank fourteen cells
                     away, it hits it with its missiles;
     cargo-plane     a trigger brings a team of the missions' cargo plane, which flies to its waypoint carrying
                     nobody, and the plane leaves the map at its nearest edge once its team has ended;
     animations      a trigger plays both animations, the first with a sound, and one that the mod had before;
                     it fails only where one of them crashes the game, so its pictures show the rest.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at each case's
   place as it starts. What no script can tell, the pictures show: the ship with its missiles aboard and without them,
   the plane, and how each animation is drawn, the arrow over the tank that it points at.
]]

Red = Player.GetPlayer("Red")

-- What map.yaml names.
-- luacheck: globals Ship

-- On land, fourteen cells east of the ship on the lake: within reach of its missiles and beyond their least
-- distance, as the dreadnought's own test map has it.
TargetCell = CPos.New(72, 10)

-- Actors that a script creates join the world only at the end of the tick, so the ship is told to attack the tank a
-- second after the tank is placed.
SettleDelay = DateTime.Seconds(1)

-- Far longer than a missile takes from the deck to its target.
HitTimeout = DateTime.Minutes(1)

-- Far longer than the plane takes to come in, to cross half the map and to leave it.
FlightTimeout = DateTime.Minutes(3)

-- The trigger plays everything at once.
ShowTimeout = DateTime.Seconds(5)

RunShip = function(onDone)
	local case = "ship"
	TestMap.Look(Ship.Location)
	if Actor.BuildTime("vlad") ~= 0 or Actor.BuildTime("dred") == 0 then
		TestMap.Report(case, false, "the missions' ship can be built, or the dreadnought can't")
		return
	end

	local tank = Actor.Create("htnk", true, { Owner = Red, Location = TargetCell })
	tank.Stance = "HoldFire"
	Trigger.AfterDelay(SettleDelay, function()
		Ship.Attack(tank, true, true)
		TestMap.WaitFor(case, function() return tank.Health < tank.MaxHealth end, HitTimeout, function()
			-- So that it shoots at nothing of the later cases.
			Ship.Stop()
			Ship.Stance = "HoldFire"
			TestMap.Report(case, true, "nobody can build it, and its missiles hit the tank")
			onDone()
		end, "the ship's missiles never hit the tank")
	end)
end

-- Whether the plane was taken off the map at a cell past the edge nearest to its destination, as one is that leaves
-- the map there and flies on a little beyond it: nearer that edge than the destination, which is far from it.
LeftAtTheNearestEdge = function(cell, destination)
	local edge = Map.ClosestEdgeCell(destination)
	return (cell - edge).Length < (destination - edge).Length / 2
end

RunCargoPlane = function(onDone)
	local case = "cargo-plane"
	local destination = Mission.Waypoint(2)
	TestMap.Look(Mission.Waypoint(1))
	Mission.Force("plane-comes")
	TestMap.WaitFor(case, function() return #Red.GetActorsByType("cargoplane") > 0 end, FlightTimeout, function()
		local planes = Red.GetActorsByType("cargoplane")
		local plane = planes[1]
		if #planes ~= 1 or plane.HasProperty("PassengerCount") then
			TestMap.Report(case, false, #planes .. " planes came, not 1, or the plane has room for passengers")
			return
		end

		local goneAt
		Trigger.OnRemovedFromWorld(plane, function(gone) goneAt = gone.Location end)
		TestMap.WaitFor(case, function() return Mission.Local(2) end, FlightTimeout, function()
			TestMap.Look(destination)
			TestMap.WaitFor(case, function() return goneAt ~= nil end, FlightTimeout, function()
				if not LeftAtTheNearestEdge(goneAt, destination) then
					TestMap.Report(case, false, "the plane went elsewhere than past the edge nearest to its waypoint")
					return
				end

				TestMap.Report(case, true, "its team flew it to its waypoint, carrying nobody, and it left the map")
				onDone()
			end, "the plane never left the map")
		end, "the plane's team never came to its waypoint")
	end, "the trigger brought no plane")
end

RunAnimations = function(onDone)
	local case = "animations"
	TestMap.Look(Mission.Waypoint(4))
	Mission.Force("shows")
	TestMap.WaitFor(case, function() return Mission.Local(3) end, ShowTimeout, function()
		TestMap.Report(case, true, "the trigger played the three animations, the first with a sound")
		onDone()
	end, "the trigger never came to its end")
end

WorldLoaded = function()
	TestMap.Start("mission-pieces", { "ship", "cargo-plane", "animations" })

	TestMap.RunInTurn({ RunShip, RunCargoPlane, RunAnimations })
end
