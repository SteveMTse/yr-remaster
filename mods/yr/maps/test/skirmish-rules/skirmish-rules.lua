--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   The original's skirmish rules (docs/design/original-mechanics.md). The map starts unexplored, and the fog keeps
   the skirmish lobby's default. The cases:
   - no-fog: a cell a soldier saw stays seen once the soldier is gone, as the original has no fog of war;
   - superweapons: the lobby's superweapons checkbox is ticked, so superweapon buildings can be built;
   - normal-time: Tester, with power to spare, trains a soldier, and its time is the normal one;
   - low-power-scaled: a player with three quarters of the power it drains builds at three quarters of the speed;
   - low-power-floor: a player with a fifth of it builds no slower than the rule's least speed;
   - low-power-ceiling: a player a little short builds no faster than the rule's greatest speed on low power.
   Every player trains a soldier at the same tick from a barracks that draws no power. Random dealing the Yuri side is
   the lint CheckRandomFactions's to check.
]]

Tester = Player.GetPlayer("Tester")

-- The rule's numbers in rules.yaml.
PenaltyModifier = 100
MinimumSpeed = 50
MaximumSpeed = 90

-- Each player's barracks, what drains its power beside the source every player has, and the speed that power is to
-- give; Tester's time is the normal one the others are judged by.
Builders = {
	{ Player = Tester, Cell = CPos.New(30, 20), Case = "normal-time", Speed = 100 },
	{
		Player = Player.GetPlayer("Short75"), Cell = CPos.New(40, 20), Drain = "power.drain133", Speed = 75,
		Case = "low-power-scaled"
	},
	{
		Player = Player.GetPlayer("Short20"), Cell = CPos.New(50, 20), Drain = "power.drain500", Speed = MinimumSpeed,
		Case = "low-power-floor"
	},
	{
		Player = Player.GetPlayer("Short97"), Cell = CPos.New(60, 20), Drain = "power.drain103", Speed = MaximumSpeed,
		Case = "low-power-ceiling"
	},
}

-- The soldier that looks at a cell and goes, far from every other unit. On the isometric grid a cell lies on the map
-- only where its x is at least its y.
LookoutCell = CPos.New(70, 40)
SeenCell = CPos.New(71, 40)

-- The original's rule, as LowPowerProduction has it: the speed, in percent, of a player with that power.
Speed = function(provided, drained)
	if provided >= drained then
		return 100
	end

	local providedPercent = provided <= 0 and 0 or math.floor(provided * 100 / drained)
	local speed = 100 - math.floor((100 - providedPercent) * PenaltyModifier / 100)
	return math.max(MinimumSpeed, math.min(MaximumSpeed, speed))
end

CheckFog = function()
	local lookout = Actor.Create("e1", true, { Owner = Tester, Location = LookoutCell })
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		if not Tester.HasExplored(SeenCell) then
			TestMap.Report("no-fog", false, "the soldier never saw the cell beside it")
			return
		end

		lookout.Destroy()
		Trigger.AfterDelay(DateTime.Seconds(2), function()
			TestMap.Report("no-fog", Tester.Sees(SeenCell), Tester.Sees(SeenCell)
				and "the cell stayed seen with no one near" or "the cell went under fog")
		end)
	end)
end

CheckSuperweapons = function()
	local ticked = Tester.HasPrerequisites({ "global-superweapons" })
	TestMap.Report("superweapons", ticked, ticked and "the checkbox is ticked" or "the checkbox isn't ticked")
end

-- A player's time is right when it is the normal time times the modifier the rule gives its power, within a tick or
-- two and a fiftieth for the queue's rounding.
Judge = function(builder, normalTicks)
	local p = builder.Player
	local speed = Speed(p.PowerProvided, p.PowerDrained)
	if speed ~= builder.Speed then
		TestMap.Report(builder.Case, false, "the player's power gives speed " .. speed .. "% where the case means "
			.. builder.Speed .. "%")
		return
	end

	local expected = math.floor(normalTicks * math.floor(10000 / speed) / 100)
	local slack = 2 + math.floor(expected / 50)
	local passed = math.abs(builder.Ticks - expected) <= slack
	TestMap.Report(builder.Case, passed, "speed " .. speed .. "%: " .. builder.Ticks .. " ticks, expected " .. expected
		.. " from the normal " .. normalTicks)
end

TrainAll = function()
	local ordered = DateTime.GameTime
	local left = #Builders
	for _, builder in ipairs(Builders) do
		TestMap.Train(builder.Player, "e1", builder.Case, function()
			builder.Ticks = DateTime.GameTime - ordered
			if builder.Player == Tester then
				local speed = Speed(Tester.PowerProvided, Tester.PowerDrained)
				TestMap.Report(builder.Case, speed == builder.Speed, "Tester, at speed " .. speed .. "%, trained in "
					.. builder.Ticks .. " ticks")
			end

			left = left - 1
			if left == 0 then
				for i = 2, #Builders do
					Judge(Builders[i], Builders[1].Ticks)
				end
			end
		end)
	end
end

SetPower = function()
	for _, builder in ipairs(Builders) do
		local p = builder.Player
		p.Cash = 10000
		Actor.Create("gapile", true, { Owner = p, Location = builder.Cell })
		Actor.Create("power.source", true, { Owner = p, Location = builder.Cell + CVec.New(0, 4) })
		if builder.Drain then
			Actor.Create(builder.Drain, true, { Owner = p, Location = builder.Cell + CVec.New(1, 4) })
		end
	end
end

WorldLoaded = function()
	TestMap.Start("skirmish-rules",
		{ "no-fog", "superweapons", "normal-time", "low-power-scaled", "low-power-floor", "low-power-ceiling" })
	CheckSuperweapons()
	CheckFog()
	SetPower()
	Trigger.AfterDelay(DateTime.Seconds(1), TrainAll)
end
