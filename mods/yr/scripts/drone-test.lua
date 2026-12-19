--[[
   What the test maps of the terror drone, the chrono legionnaire, the berserk gas, the poison cloud and the disc's
   drain share: units that fire only when ordered and that a case takes off the map at once, the hits one unit lands
   on another, and a drone watched as it leaps, goes into a vehicle and hits it from inside. Each map lists it after
   test-map.lua:
     LuaScript:
       Scripts: yr|scripts/test-map.lua, yr|scripts/drone-test.lua, <map>.lua
]]

-- A drone two cells from its target leaps at once and is inside within a second or two; ten seconds leave no doubt
-- that one which isn't never will be. In ticks, as the polls that use it look every tick.
LeapTimeout = DateTime.Seconds(10)

-- Creates an actor that fires only when ordered, so that no case's actors shoot at another's.
CreateHoldingFire = function(type, owner, cell, facing)
	local actor = Actor.Create(type, true, { Owner = owner, Location = cell, Facing = facing or Angle.East })
	actor.Stance = "HoldFire"

	return actor
end

-- Takes the actor off the map at once, if it still lives. Destroy alone queues the removal behind what the actor is
-- doing, which, for a drone gassing a tank or a disc draining a building, may never end.
Remove = function(actor)
	if actor.IsDead then
		return
	end

	actor.Stop()
	actor.Destroy()
end

-- True while the drone rides in a vehicle: alive, but out of the world.
IsInside = function(drone)
	return not drone.IsDead and not drone.IsInWorld
end

-- The hits the drone deals the vehicle, each with the tick it landed on and its damage, in the order they land.
RecordHits = function(vehicle, drone)
	local hits = { }
	Trigger.OnDamaged(vehicle, function(_, attacker, damage)
		if attacker == drone then
			hits[#hits + 1] = { Tick = DateTime.GameTime, Damage = damage }
		end
	end)

	return hits
end

-- Calls onInside once the drone has gone into a vehicle, looking every tick; fails the case if it hasn't within
-- LeapTimeout, with the case's own failure if it gives one.
WhenInside = function(case, drone, onInside, failure)
	TestMap.Poll(1, LeapTimeout, function() return IsInside(drone) end, onInside, function()
		TestMap.Report(case, false, failure or "the drone never went inside")
	end)
end

-- Calls onLeaping on the first tick the drone's centre has left the point it stood on: two cells from its target and
-- facing it, a drone ordered to attack moves only by leaping.
WhenLeaping = function(case, drone, onLeaping)
	local stood = drone.CenterPosition
	TestMap.Poll(1, LeapTimeout, function() return drone.CenterPosition ~= stood end, onLeaping, function()
		TestMap.Report(case, false, "the drone never leapt")
	end)
end
