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
     falls     a piece that is destroyed leaves its dead actor in its place.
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

CheckFalls = function()
	local case = "falls"
	local cell = Deck62.Location
	Deck62.Kill()
	local function Fallen()
		for _, piece in ipairs(Neutral.GetActorsByType("bridge1.dead")) do
			if piece.Location == cell then
				return true
			end
		end

		return false
	end

	TestMap.WaitFor(case, Fallen, DateTime.Seconds(5), function()
		TestMap.Report(case, true, "the dead piece lies in its place")
	end, "no dead piece lies in its place")
end

WorldLoaded = function()
	TestMap.Start("high-bridge-no-deck", { "loads", "falls" })
	TestMap.RunInTurn({ CheckLoads, CheckFalls })
end
