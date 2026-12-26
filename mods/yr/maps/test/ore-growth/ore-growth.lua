--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   Ore that grows and spreads (docs/design/original-mechanics.md, D-414). The map scans for ore every ScanTicks;
   ore is laid far apart at the start and each case watches its own patch, all at once:
   - grows: thin ore grows a step at a time, never more, until it is as dense as ore gets;
   - full: ore as dense as it gets stays so, and seeds a neighbour with ore of the least density;
   - thin: ore of the least density seeds its first neighbour only in the scan that saw it at the original's spreading
     density, and has grown a step in the same scan;
   - gone: ore taken away while a scan runs doesn't come back at the scan's end;
   - gems: gems neither grow nor spread.
]]

ScanTicks = 50

-- A case watches a little longer than a scan, which takes ScanTicks.
Scan = ScanTicks + 1

-- How dense ore and gems lie where a case lays them, and the least density of ore that seeds a neighbour: the
-- original's densities run from 0 and it spreads ore above 6, ours run from 1.
ThinDensity = 3
SeedDensity = 1
SpreadDensity = 8

Neighbours = {
	CVec.New(0, -1), CVec.New(1, -1), CVec.New(1, 0), CVec.New(1, 1),
	CVec.New(0, 1), CVec.New(-1, 1), CVec.New(-1, 0), CVec.New(-1, -1)
}

-- Lays ore for a case, which fails at once where it can't lie, so that a cell off the map can't make it pass.
LayFor = function(case, type, cell, density)
	local laid = Resources.Lay(type, cell, density)
	if laid == 0 then
		TestMap.Report(case, false, "no " .. type .. " may lie at " .. cell.X .. "," .. cell.Y)
	end

	return laid
end

-- Calls watch every tick until it returns true, or for limit ticks.
EveryTick = function(limit, watch, onEnd)
	local ticks = 0
	local function Tick()
		ticks = ticks + 1
		if watch(ticks) then
			return
		end

		if ticks >= limit then
			onEnd()
		else
			Trigger.AfterDelay(1, Tick)
		end
	end

	Trigger.AfterDelay(1, Tick)
end

-- The ore around a cell: how many of its neighbours have any, and the density of the last one seen.
OreAround = function(cell)
	local count, density = 0, 0
	for _, offset in ipairs(Neighbours) do
		local neighbour = cell + offset
		if Resources.TypeAt(neighbour) ~= "" then
			count = count + 1
			density = Resources.DensityAt(neighbour)
		end
	end

	return count, density
end

CheckGrows = function(cell, maxDensity)
	local case = "grows"
	LayFor(case, "Ore", cell, ThinDensity)
	local last = ThinDensity
	EveryTick(Scan * 40, function()
		local density = Resources.DensityAt(cell)
		if density < last or density > last + 1 then
			TestMap.Report(case, false, "the ore went from " .. last .. " to " .. density .. " in a tick")
			return true
		end

		last = density
		if density == maxDensity then
			TestMap.Report(case, true, "the ore grew a step at a time to " .. density)
			return true
		end
	end, function()
		TestMap.Report(case, false, "the ore is " .. last .. " of " .. maxDensity .. " after forty scans")
	end)
end

CheckFull = function(cell, maxDensity)
	local case = "full"
	EveryTick(Scan * 3, function()
		local density = Resources.DensityAt(cell)
		if density ~= maxDensity then
			TestMap.Report(case, false, "the full ore went down to " .. density)
			return true
		end

		local count, seed = OreAround(cell)
		if count > 0 then
			TestMap.Report(case, count == 1 and seed == SeedDensity, "it seeded " .. count .. " neighbours, of "
				.. seed .. " ore")
			return true
		end
	end, function()
		TestMap.Report(case, false, "no neighbour has ore after three scans")
	end)
end

CheckThin = function(cell)
	local case = "thin"
	LayFor(case, "Ore", cell, SeedDensity)
	local before = SeedDensity
	EveryTick(Scan * (SpreadDensity + 4), function()
		local density = Resources.DensityAt(cell)
		local count = OreAround(cell)
		if count > 0 then
			TestMap.Report(case, count == 1 and before == SpreadDensity and density == SpreadDensity + 1,
				"it seeded " .. count .. " neighbours as it grew from " .. before .. " to " .. density)
			return true
		end

		before = density
	end, function()
		TestMap.Report(case, false, "no neighbour has ore; the ore grew to " .. Resources.DensityAt(cell))
	end)
end

-- Cells across the map, so that a scan has looked at some of them whenever it is that the ore goes.
GoneCells = { CPos.New(30, 10), CPos.New(60, 30), CPos.New(80, 50), CPos.New(75, 65), CPos.New(90, 40) }

CheckGone = function()
	local case = "gone"
	for _, cell in ipairs(GoneCells) do
		LayFor(case, "Ore", cell, SeedDensity)
	end

	-- Halfway through a scan, so the next scan's end grows what it saw if it doesn't look again.
	Trigger.AfterDelay(ScanTicks * 5 / 2, function()
		for _, cell in ipairs(GoneCells) do
			Resources.Clear(cell)
		end

		EveryTick(Scan * 3, function()
			for _, cell in ipairs(GoneCells) do
				if Resources.TypeAt(cell) ~= "" then
					TestMap.Report(case, false, "ore of " .. Resources.DensityAt(cell) .. " came back")
					return true
				end
			end
		end, function()
			TestMap.Report(case, true, "none of it came back")
		end)
	end)
end

CheckGems = function(cell)
	local case = "gems"
	LayFor(case, "Gems", cell, ThinDensity)
	EveryTick(Scan * 10, function()
		local density = Resources.DensityAt(cell)
		local count = OreAround(cell)
		if density ~= ThinDensity or count > 0 then
			TestMap.Report(case, false, "the gems are " .. density .. " with " .. count .. " neighbours")
			return true
		end
	end, function()
		TestMap.Report(case, true, "the gems stayed " .. ThinDensity .. " and alone")
	end)
end

WorldLoaded = function()
	TestMap.Start("ore-growth", { "grows", "full", "thin", "gone", "gems" })

	-- Laying more than ore holds lays as much as it holds.
	local fullCell = CPos.New(70, 20)
	local maxDensity = LayFor("full", "Ore", fullCell, 1000)
	TestMap.Look(fullCell)

	CheckGrows(CPos.New(40, 20), maxDensity)
	CheckFull(fullCell, maxDensity)
	CheckThin(CPos.New(100, 20))
	CheckGems(CPos.New(60, 45))
	CheckGone()
end
