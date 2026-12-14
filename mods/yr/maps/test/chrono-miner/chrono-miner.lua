--[[
   Regression test for the Chrono Miner (OpenRA.Mods.RA2 ChronoResourceDelivery).

   It plays itself. Run
     tools/testmaps/run_test_map.py chrono-miner
   which starts the game on this map and prints the "TEST chrono-miner" lines of the
   lua log. Six cases:
     trip          a full miner jumps to its refinery's dock instead of driving there;
     held          a full miner held on its way home stays where it was held, though its dock is free, and
                   jumps to the dock once let go;
     held-harvest  a miner held as it harvests takes in no ore, and goes on harvesting once let go;
     destroyed     the refinery is destroyed while a full miner is on its way to it;
     captured      the refinery changes owner while a full miner is on its way to it;
     sold          the refinery is being sold while a full miner is on its way to it.
   The cases run one after another. In held and the last three, an unarmed enemy vehicle holds the dock
   cell so the jump has to wait. In held the vehicle is removed as the miner is held, so that only the
   hold keeps it from jumping. In the last three it is removed once the refinery is lost: the miner
   must not jump to that dock, and should jump to the refinery it can still use. The script holds a
   miner by granting it a temporal beam's frozen condition, as the beam's hold does.
   The map is revealed and the camera moves to each case, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- The two 7x7 ore fields in map.bin, and a refinery spot 11 cells from each.
FieldA = CPos.New(90, 20)
RefinerySpotA = CPos.New(76, 26)
FieldB = CPos.New(60, -20)
RefinerySpotB = CPos.New(46, -14)

-- Where the camera looks, between a field and its refinery spot.
ViewA = CPos.New(83, 23)
ViewB = CPos.New(53, -17)

-- A miner moves at most one cell per tick, so a bigger step is a jump.
JumpCells = 2
-- How far from the dock a returning miner is when the refinery is lost: far enough that a
-- jump to that dock is still a jump (each field's ore starts 8 cells from its dock).
LossDistance = 5
-- A miner this far from the dock has left to harvest.
FarDistance = 7
-- A held miner would look for a jump every ten ticks, and take in a bale of ore every few, so a hold this long
-- would see it do either.
HoldTicks = 100
-- A miner let go jumps, or takes in ore again, well within this.
ReleaseTimeout = DateTime.Seconds(5)

Watched = { }
Refineries = { }
DockOffset = nil

Distance = function(a, b)
	local d = a - b
	return math.max(math.abs(d.X), math.abs(d.Y))
end

-- True when the miner landed on the dock of a refinery it may still use.
LandedOnUsableDock = function(cell)
	for _, refinery in ipairs(Refineries) do
		if not refinery.IsDead and refinery.Owner == Tester and Distance(cell, refinery.Location + DockOffset) <= 1 then
			return true
		end
	end

	return false
end

CreateRefinery = function(spot)
	local refinery = Actor.Create("garefn", true, { Owner = Tester, Location = spot })
	Refineries[#Refineries + 1] = refinery
	return refinery
end

-- Watches a miner on its next trip home and makes `lose` take the refinery away on the way;
-- calls `done` once the case has a verdict.
WatchLoss = function(name, miner, refinery, lose, done)
	local dock = refinery.Location + DockOffset
	local blocker = nil
	local lost = false

	local finish = function(passed, detail)
		if not TestMap.HasResult(name) then
			Watched[miner] = nil
			TestMap.Report(name, passed, detail)
			done()
		end
	end

	Watched[miner] = {
		last = miner.Location,
		moved = function(here)
			local distance = Distance(here, dock)
			if blocker == nil and distance >= FarDistance then
				blocker = Actor.Create("smcv", true, { Owner = Enemy, Location = dock })
			elseif blocker ~= nil and not lost and distance <= LossDistance then
				lost = true
				lose(refinery)
				blocker.Destroy()
			end
		end,
		jumped = function(from, to)
			if not lost then
				finish(false, "jumped before the refinery was lost")
			elseif Distance(to, dock) <= 1 then
				finish(false, "jumped to the lost refinery's dock")
			elseif LandedOnUsableDock(to) then
				finish(true, "jumped " .. Distance(from, to) .. " cells to another refinery")
			else
				finish(false, "jumped to a cell that is no usable dock")
			end
		end
	}

	Trigger.AfterDelay(DateTime.Minutes(5), function()
		finish(false, "timed out " .. Distance(miner.Location, dock) .. " cells from the lost dock")
	end)
end

-- The trip's miner, on its way home with its dock held, is held once it is within LossDistance of the dock, and the
-- dock is freed: it must stay where it was held while the hold lasts, and jump to the dock once let go.
StartHeld = function(miner, refinery)
	local dock = refinery.Location + DockOffset
	local blocker = nil
	local heldAt = nil
	local hold = nil

	local finish = function(passed, detail)
		if not TestMap.HasResult("held") then
			Watched[miner] = nil
			if hold ~= nil then
				miner.RevokeCondition(hold)
			end

			TestMap.Report("held", passed, detail)
			StartHeldHarvest(miner, refinery)
		end
	end

	local letGo = function()
		miner.RevokeCondition(hold)
		hold = nil
		Trigger.AfterDelay(ReleaseTimeout, function()
			finish(false, "never jumped once let go, " .. Distance(miner.Location, dock) .. " cells from the dock")
		end)
	end

	Watched[miner] = {
		last = miner.Location,
		moved = function(here)
			local distance = Distance(here, dock)
			if hold ~= nil and here ~= heldAt then
				finish(false, "moved " .. Distance(here, heldAt) .. " cells while held")
			elseif blocker == nil and distance >= FarDistance then
				blocker = Actor.Create("smcv", true, { Owner = Enemy, Location = dock })
			elseif heldAt == nil and blocker ~= nil and distance <= LossDistance then
				heldAt = here
				hold = miner.GrantCondition("chronodisable")
				blocker.Destroy()
				Trigger.AfterDelay(HoldTicks, letGo)
			end
		end,
		jumped = function(from, to)
			if heldAt == nil then
				finish(false, "jumped before it was held")
			elseif hold ~= nil then
				finish(false, "jumped " .. Distance(from, to) .. " cells while held")
			elseif Distance(to, dock) <= 1 then
				finish(true, "stayed put while held, and jumped " .. Distance(from, to) .. " cells to the dock once let go")
			else
				finish(false, "jumped to a cell that is not the dock once let go")
			end
		end
	}

	Trigger.AfterDelay(DateTime.Minutes(5), function()
		finish(false, "timed out " .. Distance(miner.Location, dock) .. " cells from the dock")
	end)
end

-- The same miner, out harvesting again, is held in the tick a bale has gone in, so as it harvests: it must take in no
-- ore while the hold lasts, and go on harvesting once let go.
StartHeldHarvest = function(miner, refinery)
	local last = miner.Fullness
	local noted = nil
	local hold = nil

	local finish = function(passed, detail)
		if not TestMap.HasResult("held-harvest") then
			Watched[miner] = nil
			if hold ~= nil then
				miner.RevokeCondition(hold)
			end

			TestMap.Report("held-harvest", passed, detail)
			StartDestroyed(miner, refinery)
		end
	end

	local letGo = function()
		local fullness = miner.Fullness
		if fullness ~= noted then
			finish(false, "took in ore while held: " .. noted .. "% full when held, " .. fullness .. "% when let go")
			return
		end

		miner.RevokeCondition(hold)
		hold = nil
		TestMap.Poll(1, ReleaseTimeout, function() return miner.Fullness > noted end, function()
			finish(true, "took in no ore while held, and went on harvesting once let go")
		end, function()
			finish(false, "took in no ore once let go")
		end)
	end

	Watched[miner] = {
		last = miner.Location,
		moved = function()
			local fullness = miner.Fullness
			if noted == nil and fullness > last and fullness < 100 then
				noted = fullness
				hold = miner.GrantCondition("chronodisable")
				Trigger.AfterDelay(HoldTicks, letGo)
			end

			last = fullness
		end,
		jumped = function(from, to)
			if hold ~= nil then
				finish(false, "jumped " .. Distance(from, to) .. " cells while held")
			end
		end
	}

	Trigger.AfterDelay(DateTime.Minutes(5), function()
		finish(false, "timed out, never seen harvesting")
	end)
end

StartTrip = function()
	TestMap.Look(ViewA)
	local refinery = CreateRefinery(RefinerySpotA)
	local miner = Actor.Create("cmin", true, { Owner = Tester, Location = FieldA })

	Watched[miner] = {
		last = miner.Location,
		moved = function() end,
		jumped = function(from, to)
			Watched[miner] = nil
			if Distance(to, refinery.Location) > 4 then
				TestMap.Report("trip", false, "jumped away from its refinery")
				return
			end

			DockOffset = to - refinery.Location
			TestMap.Report("trip", true, "jumped " .. Distance(from, to) .. " cells to its refinery's dock")

			StartHeld(miner, refinery)
		end
	}

	miner.FindResources()
	Trigger.AfterDelay(DateTime.Minutes(3), function()
		if not TestMap.HasResult("trip") then
			TestMap.Report("trip", false, "never jumped")
			TestMap.Report("held", false, "not run")
			TestMap.Report("held-harvest", false, "not run")
			TestMap.Report("destroyed", false, "not run")
			TestMap.Report("captured", false, "not run")
			TestMap.Report("sold", false, "not run")
		end
	end)
end

-- Refinery A stays usable while refinery B is destroyed under miner B.
StartDestroyed = function(minerA, refineryA)
	TestMap.Look(ViewB)
	local refineryB = CreateRefinery(RefinerySpotB)
	local minerB = Actor.Create("cmin", true, { Owner = Tester, Location = FieldB })
	WatchLoss("destroyed", minerB, refineryB, function(lost) lost.Kill() end, function()
		StartCaptured(minerA, refineryA)
	end)

	minerB.FindResources()
end

-- A new refinery on B's spot stays usable while refinery A is captured under miner A.
-- The sold case follows.
StartCaptured = function(minerA, refineryA)
	TestMap.Look(ViewA)
	local refineryB2 = CreateRefinery(RefinerySpotB)
	WatchLoss("captured", minerA, refineryA, function(lost) lost.Owner = Enemy end, function()
		StartSold(minerA, refineryA, refineryB2)
	end)
end

-- A new refinery on A's spot stays usable while refinery B2 is sold under the miner.
StartSold = function(miner, capturedRefinery, refinery)
	TestMap.Look(ViewB)
	capturedRefinery.Destroy()
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		CreateRefinery(RefinerySpotA)
		WatchLoss("sold", miner, refinery, function(lost) lost.Sell() end, function() end)
	end)
end

WorldLoaded = function()
	TestMap.Start("chrono-miner", { "trip", "held", "held-harvest", "destroyed", "captured", "sold" })
	StartTrip()
end

Tick = function()
	-- The callbacks add and remove watches, which pairs() must not see mid-traversal.
	local watches = { }
	for miner, watch in pairs(Watched) do
		watches[#watches + 1] = { miner = miner, watch = watch }
	end

	for _, entry in ipairs(watches) do
		local miner = entry.miner
		local watch = entry.watch
		if not miner.IsDead then
			local here = miner.Location
			if Distance(here, watch.last) >= JumpCells then
				watch.jumped(watch.last, here)
			else
				watch.moved(here)
			end

			watch.last = here
		end
	end
end
