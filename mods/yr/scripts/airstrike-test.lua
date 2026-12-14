--[[
   What the test maps of Boris's air strike share: boris, and boris-fog, which plays its cases under fog.

   Such a map lists this script after the one every test map shares and before its own:
     LuaScript:
       Scripts: yr|scripts/test-map.lua, yr|scripts/airstrike-test.lua, <map>.lua
   It also lists yr|rules/test-airstrike.yaml in its map.yaml's Rules, which sets the sizes of a rookie's team and an
   elite's (TeamSize below is the rookie's) and gives every power plant 10000 hit points, far more than a strike takes,
   so that none falls unless a case destroys it; and yr|weapons/test-airstrike.yaml in its Weapons, which lets Boris's
   beam reach a building eight cells away.

   A case places its own Boris, Tester's, and the building he is to mark (CreateBoris, CreateBuilding), records the
   strikes on it (RecordStrikes, Struck, ReportSpared), waits for his team to set out (WhenTeamArrives) and, at
   its end, for every plane to have left it (WhenSkyClear), so that the next case's Planes() are its own team's
   (AfterSkyClears).
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Neutral = Player.GetPlayer("Neutral")

-- The planes a rookie Boris calls: the SquadSize of his strike in yr|rules/test-airstrike.yaml.
TeamSize = 3

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second later.
SettleDelay = DateTime.Seconds(1)

-- Boris calls his team as soon as his first beam reaches the building, and it sets out from beyond the map's edge
-- in the same tick; this leaves him time to turn and aim first.
ArrivalTimeout = DateTime.Seconds(60)

-- A team flies back to where it entered and on past the map's edge before it leaves the world, which takes longer
-- than flying in.
LeaveTimeout = DateTime.Seconds(90)

-- A team flies from the map's edge to its target and fires on it well inside this.
StrikeTimeout = DateTime.Seconds(60)

-- A Boris on HoldFire, so he marks only what he is ordered to and not whatever else flies past him.
CreateBoris = function(cell)
	local boris = Actor.Create("boris", true, { Owner = Tester, Location = cell, Facing = Angle.East })
	boris.Stance = "HoldFire"

	return boris
end

-- The building a case's Boris marks: Enemy's unless an owner is given, and worth 10000 hit points under the strike
-- maps' rules.
CreateBuilding = function(cell, owner)
	return Actor.Create("gapowr", true, { Owner = owner or Enemy, Location = cell })
end

-- The strike planes in the world. A plane that flies off the map leaves the world, so these are the team still out.
Planes = function()
	return Utils.Where(Map.ActorsInWorld, function(a) return a.Type == "bpln" end)
end

-- True once the building has taken one of the strikes recorded so far.
Struck = function(strikes)
	return #strikes > 0
end

-- Ends a case whose building changed hands before any strike: passed, with spared, if the planes never struck it, and
-- failed with the count of their strikes otherwise.
ReportSpared = function(case, strikes, spared)
	if Struck(strikes) then
		TestMap.Report(case, false, "the planes struck the building " .. #strikes .. " times after it changed hands")
	else
		TestMap.Report(case, true, spared)
	end
end

-- The damage the strike planes do to a building. Only theirs counts: the building's own fire or a crashing plane's
-- wreck could damage it too.
RecordStrikes = function(building)
	local strikes = { }

	Trigger.OnDamaged(building, function(_, attacker, damage)
		if attacker ~= nil and attacker.Type == "bpln" then
			strikes[#strikes + 1] = damage
		end
	end)

	return strikes
end

-- The first of the planes that isn't Tester's, or nil.
ForeignPlane = function(planes)
	for _, plane in ipairs(planes) do
		if plane.Owner ~= Tester then
			return plane
		end
	end

	return nil
end

-- Calls onArrived with the planes once teamSize of them or more are in the world: a team joins it beyond the map's
-- edge, and is on the map only later. It polls every tick, so a case acts on the team as soon as it sets out; each
-- poll is one tick, which is what ArrivalTimeout counts.
WhenTeamArrives = function(case, teamSize, onArrived)
	TestMap.Poll(1, ArrivalTimeout, function() return #Planes() >= teamSize end, function()
		onArrived(Planes())
	end, function()
		TestMap.Report(case, false, "no team of " .. teamSize .. " arrived")
	end)
end

-- Calls onClear once no plane is left in the world. Every case after the recharge watch starts only then, so
-- Planes() never holds two teams at once. A team still out when LeaveTimeout runs out fails the case with where its
-- planes are, which tells a plane circling with missiles left from one on its way out.
WhenSkyClear = function(case, onClear)
	TestMap.Poll(DateTime.Seconds(1), LeaveTimeout, function() return #Planes() == 0 end, onClear, function()
		TestMap.Report(case, false, "the planes never left: " .. DescribePlanes(Planes()))
	end)
end

-- Each plane's owner, cell and missiles left, and whether it has nothing more to do.
DescribePlanes = function(planes)
	local described = {}
	for _, plane in ipairs(planes) do
		described[#described + 1] = plane.Owner.Name .. "'s at " .. plane.Location.X .. "," .. plane.Location.Y
			.. " with " .. plane.AmmoCount() .. " missiles" .. (plane.IsIdle and ", idle" or "")
	end

	return table.concat(described, "; ")
end

-- Runs a case once the last case's team has left, so its Planes() are its own team's; a team that never leaves
-- fails the case that waits for it.
AfterSkyClears = function(case, run, onDone)
	WhenSkyClear(case, function()
		run(onDone)
	end)
end
