--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   The skirmish crate's gifts (docs/design/original-mechanics.md). In each case a soldier of Tester's walks onto a
   crate that gives one gift for certain; Stranger is Tester's ally and stands by. Beside means a cell from the crate,
   off means five. The cases, one after another:
   - money: Tester gets the crate's sum;
   - reveal: a far cell that Tester never saw is explored;
   - veteran: the taker and a stranger beside the crate rise one rank, a comrade off stays a rookie;
   - healbase: all that Tester has is whole again, a soldier far off too, and a stranger's tank beside the crate is not;
   - unit: one vehicle of the crate's list, and only one, comes for Tester beside the crate;
   - no-room: a crate whose only vehicle is a ship, on dry land, gives its money instead, and no ship.
]]

Tester = Player.GetPlayer("Tester")
Stranger = Player.GetPlayer("Stranger")
Neutral = Player.GetPlayer("Neutral")

-- What the map's test crates give.
CrateSum = 600
GiftedUnits = { "mtnk", "htnk" }

-- How long a soldier may take to reach a crate three cells off, and a gift to show.
StepTimeout = DateTime.Seconds(30)

FarCell = CPos.New(90, 50)

-- Puts the crate down, walks a fresh soldier of Tester's onto it from three cells away and calls onTaken once the
-- crate is gone and the soldier stands where it lay.
TakeCrate = function(case, type, cell, onTaken)
	local crate = Actor.Create(type, true, { Owner = Neutral, Location = cell })
	local taker = Actor.Create("e1", true, { Owner = Tester, Location = cell + CVec.New(-3, 0) })

	-- An order given in the tick the soldier is made is lost.
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		taker.Move(cell)
		TestMap.WaitFor(case, function() return crate.IsDead and taker.IsIdle and taker.Location == cell end,
			StepTimeout, function() onTaken(taker) end, "the soldier never took the " .. type)
	end)
end

CheckMoney = function(onDone)
	local case = "money"
	Tester.Cash = 0
	TakeCrate(case, "skirmishcrate.money", CPos.New(30, 20), function()
		TestMap.Report(case, Tester.Cash == CrateSum, "Tester has " .. Tester.Cash .. " of the crate's " .. CrateSum)
		if Tester.Cash == CrateSum then
			onDone()
		end
	end)
end

CheckReveal = function(onDone)
	local case = "reveal"
	if Tester.HasExplored(FarCell) then
		TestMap.Report(case, false, "Tester had seen the far cell before the crate")
		return
	end

	TakeCrate(case, "skirmishcrate.reveal", CPos.New(40, 20), function()
		local explored = Tester.HasExplored(FarCell)
		TestMap.Report(case, explored, explored and "the far cell is explored" or "the far cell is still unexplored")
		if explored then
			onDone()
		end
	end)
end

CheckVeteran = function(onDone)
	local case = "veteran"
	local cell = CPos.New(50, 20)
	local stranger = Actor.Create("e2", true, { Owner = Stranger, Location = cell + CVec.New(0, 1) })
	local comrade = Actor.Create("e1", true, { Owner = Tester, Location = cell + CVec.New(5, 0) })
	TakeCrate(case, "skirmishcrate.veteran", cell, function(taker)
		local passed = taker.Level == 1 and stranger.Level == 1 and comrade.Level == 0
		TestMap.Report(case, passed, "the taker has level " .. taker.Level .. ", the stranger beside "
			.. stranger.Level .. " and the comrade off " .. comrade.Level)
		if passed then
			onDone()
		end
	end)
end

CheckHealBase = function(onDone)
	local case = "healbase"
	local cell = CPos.New(60, 20)
	local own = Actor.Create("e1", true, { Owner = Tester, Location = CPos.New(80, 50) })
	local strangers = Actor.Create("htnk", true, { Owner = Stranger, Location = cell + CVec.New(0, 1) })
	own.Health = math.floor(own.MaxHealth / 2)
	strangers.Health = math.floor(strangers.MaxHealth / 2)
	TakeCrate(case, "skirmishcrate.healbase", cell, function()
		local whole = own.Health == own.MaxHealth
		local passed = whole and TestMap.IsHurt(strangers)
		TestMap.Report(case, passed, "Tester's soldier far off is " .. (whole and "whole" or "still hurt")
			.. " and the stranger's tank beside " .. (TestMap.IsHurt(strangers) and "still hurt" or "whole"))
		if passed then
			onDone()
		end
	end)
end

-- The vehicles of the gifted types that Tester has.
Gifts = function()
	return Tester.GetActorsByTypes(GiftedUnits)
end

CheckUnit = function()
	local case = "unit"
	local cell = CPos.New(70, 20)
	if #Gifts() ~= 0 then
		TestMap.Report(case, false, "Tester had a vehicle of the crate's list before it")
		return
	end

	TakeCrate(case, "skirmishcrate.unit", cell, function()
		TestMap.WaitFor(case, function() return #Gifts() > 0 end, StepTimeout, function()
			-- A second gift would come in the same frame as the first; a second later shows it.
			Trigger.AfterDelay(DateTime.Seconds(1), function()
				local gifts = Gifts()
				local gift = gifts[1]
				local beside = math.abs(gift.Location.X - cell.X) <= 1 and math.abs(gift.Location.Y - cell.Y) <= 1
				TestMap.Report(case, #gifts == 1 and beside, #gifts .. " vehicles came, the first a " .. gift.Type
					.. " at " .. gift.Location.X .. "," .. gift.Location.Y)
			end)
		end, "no vehicle came")
	end)
end

CheckNoRoom = function(onDone)
	local case = "no-room"
	Tester.Cash = 0
	TakeCrate(case, "skirmishcrate.shipless", CPos.New(80, 20), function()
		Trigger.AfterDelay(DateTime.Seconds(1), function()
			local ships = #Tester.GetActorsByType("dest")
			local passed = Tester.Cash == CrateSum and ships == 0
			TestMap.Report(case, passed, "Tester has " .. Tester.Cash .. " of the crate's " .. CrateSum .. " and "
				.. ships .. " ships")
			if passed then
				onDone()
			end
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("skirmish-crates", { "money", "reveal", "veteran", "healbase", "no-room", "unit" })
	TestMap.RunInTurn({ CheckMoney, CheckReveal, CheckVeteran, CheckHealBase, CheckNoRoom, CheckUnit })
end
