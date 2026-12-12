--[[
   Regression test for the Chrono Miner (OpenRA.Mods.RA2 ChronoResourceDelivery).

   It plays itself. Run
     ./launch-game.sh Game.Mod=yr Launch.Map=chrono-miner Graphics.VSync=False
   and read the "TEST chrono-miner" lines in the lua log. Four cases:
     trip       a full miner jumps to its refinery's dock instead of driving there;
     destroyed  the refinery is destroyed while a full miner is on its way to it;
     captured   the refinery changes owner while a full miner is on its way to it;
     sold       the refinery is being sold while a full miner is on its way to it.
   The cases run one after another. In the last three, an unarmed enemy vehicle holds the dock
   cell so the jump has to wait. Once the refinery is lost the vehicle is removed: the miner
   must not jump to that dock, and should jump to the refinery it can still use.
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

Results = { }
Watched = { }
Refineries = { }
DockOffset = nil

Distance = function(a, b)
	local d = a - b
	return math.max(math.abs(d.X), math.abs(d.Y))
end

Report = function(name, passed, detail)
	if Results[name] ~= nil then
		return
	end

	Results[name] = passed
	local verdict = "FAIL"
	if passed then
		verdict = "PASS"
	end

	print("TEST chrono-miner " .. name .. ": " .. verdict .. " (" .. detail .. ")")
	if Results.trip ~= nil and Results.destroyed ~= nil and Results.captured ~= nil and Results.sold ~= nil then
		print("TEST chrono-miner done")
	end
end

Look = function(cell)
	Camera.Position = Map.CenterOfCell(cell)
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
		if Results[name] == nil then
			Watched[miner] = nil
			Report(name, passed, detail)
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

StartTrip = function()
	Look(ViewA)
	local refinery = CreateRefinery(RefinerySpotA)
	local miner = Actor.Create("cmin", true, { Owner = Tester, Location = FieldA })

	Watched[miner] = {
		last = miner.Location,
		moved = function() end,
		jumped = function(from, to)
			Watched[miner] = nil
			if Distance(to, refinery.Location) > 4 then
				Report("trip", false, "jumped away from its refinery")
				return
			end

			DockOffset = to - refinery.Location
			Report("trip", true, "jumped " .. Distance(from, to) .. " cells to its refinery's dock")

			StartDestroyed(miner, refinery)
		end
	}

	miner.FindResources()
	Trigger.AfterDelay(DateTime.Minutes(3), function()
		if Results.trip == nil then
			Report("trip", false, "never jumped")
			Report("destroyed", false, "not run")
			Report("captured", false, "not run")
			Report("sold", false, "not run")
		end
	end)
end

-- Refinery A stays usable while refinery B is destroyed under miner B.
StartDestroyed = function(minerA, refineryA)
	Look(ViewB)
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
	Look(ViewA)
	local refineryB2 = CreateRefinery(RefinerySpotB)
	WatchLoss("captured", minerA, refineryA, function(lost) lost.Owner = Enemy end, function()
		StartSold(minerA, refineryA, refineryB2)
	end)
end

-- A new refinery on A's spot stays usable while refinery B2 is sold under the miner.
StartSold = function(miner, capturedRefinery, refinery)
	Look(ViewB)
	capturedRefinery.Destroy()
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		CreateRefinery(RefinerySpotA)
		WatchLoss("sold", miner, refinery, function(lost) lost.Sell() end, function() end)
	end)
end

WorldLoaded = function()
	print("TEST chrono-miner started")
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
