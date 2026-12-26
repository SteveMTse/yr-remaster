--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   A high bridge's pieces on a map without the layer of their deck, as the mission import leaves a map whose decks
   all lead nowhere (D-415). The cases:
     loads     the map loads, and its pieces stand;
     falls     a piece that is destroyed leaves its dead actor in its place;
     border    a piece on the map's edge, outside the playable area but for one of its cells, beside a hut, falls,
               and the hut, which found it by that cell, carries on.
]]

-- luacheck: read globals Deck62

Neutral = Player.GetPlayer("Neutral")

CheckLoads = function(onDone)
	local case = "loads"
	local passed = not Deck62.IsDead
	TestMap.Report(case, passed, "the piece stands: " .. tostring(passed))
	if passed then
		onDone()
	end
end

-- Whether a dead piece of the type lies at the cell.
DeadAt = function(type, cell)
	for _, piece in ipairs(Neutral.GetActorsByType(type)) do
		if piece.Location == cell then
			return true
		end
	end

	return false
end

CheckFalls = function(onDone)
	local case = "falls"
	local cell = Deck62.Location
	Deck62.Kill()
	TestMap.WaitFor(case, function() return DeadAt("bridge1.dead", cell) end, DateTime.Seconds(5), function()
		TestMap.Report(case, true, "the dead piece lies in its place")
		onDone()
	end, "no dead piece lies in its place")
end

-- A piece of a deck along y, whose own cell and the one before it lie at the map's edge, outside its playable area,
-- and whose last lies inside it, by which the hut finds it.
EdgeCell = CPos.New(41, 40)
EdgeHutCell = CPos.New(45, 41)

CheckBorder = function()
	local case = "border"
	local piece = Actor.Create("bridge2", true, { Owner = Neutral, Location = EdgeCell })
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		Actor.Create("cabhut", true, { Owner = Neutral, Location = EdgeHutCell })
		Trigger.AfterDelay(DateTime.Seconds(1), function()
			piece.Kill()
			TestMap.WaitFor(case, function() return DeadAt("bridge2.dead", EdgeCell) end, DateTime.Seconds(5), function()
				-- The hut looks again at what it found each tick, and would fail at a piece it had lost.
				Trigger.AfterDelay(DateTime.Seconds(2), function()
					TestMap.Report(case, true, "the piece fell, and the hut carries on")
				end)
			end, "no dead piece lies in its place")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("high-bridge-no-deck", { "loads", "falls", "border" })
	TestMap.RunInTurn({ CheckLoads, CheckFalls, CheckBorder })
end
