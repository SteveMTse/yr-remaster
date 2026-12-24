--[[
   What the test maps share that lay ore where a case needs it and when, as the scripting API has no call that lays
   ore. They load the ore drop's rules and weapons (yr|rules/test-ore-drop.yaml, yr|weapons/test-ore-drop.yaml).
]]

-- Lays ore on each cell from the first up to but not including the second, as an ore drill might, and calls `onLaid`
-- once it lies there. A drop that a script makes comes into the world only as the tick ends, and one that dies before
-- lays no ore, so the drops die a tick later.
LayOre = function(from, to, onLaid)
	local neutral = Player.GetPlayer("Neutral")
	local drops = { }
	for x = from.X, to.X - 1 do
		for y = from.Y, to.Y - 1 do
			drops[#drops + 1] = Actor.Create("oredrop", true, { Owner = neutral, Location = CPos.New(x, y) })
		end
	end

	Trigger.AfterDelay(1, function()
		Utils.Do(drops, function(drop) drop.Kill() end)
		onLaid()
	end)
end
