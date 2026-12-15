--[[
   What the grinder's two test maps share: the share a human player is paid, and the waits that see a grinder
   ready to take a unit in and the unit gone into it, which the slave miner's hands map uses too. A map lists it
   after test-map.lua and mind-control-test.lua, whose TestMap and Whereabouts it uses.
]]

-- The share of its worth a human player is paid for a unit with no value of its own: both maps' rules give
-- yagrnd this.
RefundPercent = 40

-- A grinder the script creates builds up before it takes anyone in; a case waits for it to be ready rather
-- than guess how long that takes, and fails after this.
ReadyTimeout = DateTime.Seconds(30)

-- Eight cells of walking, and a transport's unloading at the door, take far less than this, so a unit that
-- isn't in by then never will be.
GrindTimeout = DateTime.Seconds(60)

-- Actors a script creates join the world only at the end of the tick, so a case that orders them at once
-- waits this long first: an order to attack an actor not yet in the world is dropped.
OrderDelay = DateTime.Seconds(1)

-- What a human player is paid for a unit worth this much, floored as the engine floors it.
HumanShare = function(worth)
	return math.floor(worth * RefundPercent / 100)
end

-- Calls onReady once a player's plain click on the grinder would name "Grind", looking once a second; an
-- order given while the grinder doesn't take the unit in is dropped, so every case waits for this first.
WhenReady = function(case, unit, grinder, onReady)
	TestMap.WaitFor(case, function() return unit.ClickOrderFor(grinder) == "Grind" end, ReadyTimeout, onReady,
		"the grinder was never ready")
end

-- Orders the unit into the grinder as a player's click does, calls onOrdered at once if it is given, and hands
-- onPaid what the grinder's owner gained once the unit is gone. The cash is taken just before the order, since
-- that gain is the payment where nothing else earns or spends money, as on the grinder's maps. A unit that isn't
-- gone by GrindTimeout fails the case with where it was then.
GrindThen = function(case, unit, grinder, onPaid, onOrdered)
	WhenReady(case, unit, grinder, function()
		local owner = grinder.Owner
		local cash = owner.Cash

		unit.OrderGrind(grinder)
		if onOrdered then
			onOrdered()
		end

		TestMap.Poll(DateTime.Seconds(1), GrindTimeout, function() return unit.IsDead end,
			function() onPaid(owner.Cash - cash) end,
			function()
				TestMap.Report(case, false, "the " .. unit.Type .. " never went into the grinder: " .. Whereabouts(unit))
			end)
	end)
end
