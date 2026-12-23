--[[
   What the self-checking test maps in mods/yr/maps/test/ share.

   A test map lists this script before its own:
     LuaScript:
       Scripts: yr|scripts/test-map.lua, <map>.lua

   The map calls TestMap.Start once from WorldLoaded, with its name and the names of its cases;
   every case reports one verdict, and the first verdict for a case is the one that counts.
   A case that fails ends the run at once, since the later cases never get to report: every case
   without a verdict then fails as not run, and the done line follows, so the runner does not wait
   out its whole timeout for a run that is already over.
   The lines it prints are what the test runner reads from lua.log:
     TEST <map> started
     TEST <map> <case>: PASS (<detail>)        or FAIL (<detail>)
     TEST <map> done                           once every case has a verdict
   A case that trains a unit does it through TestMap.Train, and one that checks that a player can't
   build a type through TestMap.CheckRefused; one that uses a support power waits for its charge
   through TestMap.WhenPowerReady. A case that waits for something to happen polls for
   it through TestMap.Poll or TestMap.WaitFor. A map whose cases each set their own scene can run
   them one after another through TestMap.RunInTurn.
]]

TestMap = { }

-- Remembers which map is running and which cases it expects, so Report can print the lines.
TestMap.Start = function(name, cases)
	TestMap.Name = name
	TestMap.Cases = cases
	TestMap.Results = { }
	print("TEST " .. name .. " started")
end

-- Prints one verdict line, so the format lives in one place for both paths that report a case.
local function PrintVerdict(case, passed, detail)
	local verdict = "FAIL"
	if passed then
		verdict = "PASS"
	end

	print("TEST " .. TestMap.Name .. " " .. case .. ": " .. verdict .. " (" .. detail .. ")")
end

-- A case reports once: its first verdict is the one that counts. A failed case ends the run.
TestMap.Report = function(case, passed, detail)
	if TestMap.HasResult(case) then
		return
	end

	TestMap.Results[case] = passed
	PrintVerdict(case, passed, detail)

	-- The run is over: the cases that never got to report fail as not run, then the run prints done.
	if not passed then
		for _, name in ipairs(TestMap.Cases) do
			if not TestMap.HasResult(name) then
				TestMap.Results[name] = false
				PrintVerdict(name, false, "not run: " .. case .. " failed first")
			end
		end

		print("TEST " .. TestMap.Name .. " done")
		return
	end

	for _, name in ipairs(TestMap.Cases) do
		if not TestMap.HasResult(name) then
			return
		end
	end

	print("TEST " .. TestMap.Name .. " done")
end

-- True once the case has a verdict.
TestMap.HasResult = function(case)
	return TestMap.Results[case] ~= nil
end

-- Runs the cases one after another, each a function that takes the function to call once it has passed. A case
-- that fails never calls it, and its report ends the run.
TestMap.RunInTurn = function(runs)
	local function RunFrom(i)
		if runs[i] ~= nil then
			runs[i](function() RunFrom(i + 1) end)
		end
	end

	RunFrom(1)
end

-- So a run can be watched.
TestMap.Look = function(cell)
	Camera.Position = Map.CenterOfCell(cell)
end

-- True once the actor has lost any health, or died.
TestMap.IsHurt = function(actor)
	return actor.IsDead or actor.Health < actor.MaxHealth
end

-- Calls check at once and then every interval ticks until it returns true, and calls onTrue; once limit ticks
-- have gone by without that, it calls onLimit instead. The wait is counted by adding each interval to a tally as
-- the polls go by rather than by a timer of its own, which would still fire after the case had passed or failed.
TestMap.Poll = function(interval, limit, check, onTrue, onLimit)
	local waited = 0

	local function Check()
		if check() then
			onTrue()
		elseif waited >= limit then
			onLimit()
		else
			waited = waited + interval
			Trigger.AfterDelay(interval, Check)
		end
	end

	Check()
end

-- Polls once a second until check holds and then calls onDone; once timeout has gone by without that, it fails
-- the case with failure instead.
TestMap.WaitFor = function(case, check, timeout, onDone, failure)
	TestMap.Poll(DateTime.Seconds(1), timeout, check, onDone, function()
		TestMap.Report(case, false, failure)
	end)
end

-- A soldier or a vehicle trains in far less, even at a third of the speed in low power; a case whose
-- unit never comes fails after this.
TestMap.TrainTimeout = DateTime.Minutes(3)

-- Trains one unit of the type for the player and calls onTrained with it. Build gives the order and
-- returns true even when the queue drops a type the player can't build, so such a case fails when the
-- timer runs out; once the unit is trained, the timer no longer fails a case that runs on past it.
-- The queue's handler for the unit goes only once Build's function returns, and Build refuses a queue
-- that still has one, so onTrained runs a tick later, free to queue the next unit.
TestMap.Train = function(player, type, case, onTrained)
	local trained = false
	Trigger.AfterDelay(TestMap.TrainTimeout, function()
		if not trained then
			TestMap.Report(case, false, "no " .. type .. " was trained")
		end
	end)

	local started = player.Build({ type }, function(units)
		trained = true
		if #units ~= 1 then
			TestMap.Report(case, false, "expected one " .. type .. ", got " .. #units .. " units")
		elseif units[1].Type ~= type then
			TestMap.Report(case, false, "expected a " .. type .. ", got a " .. units[1].Type)
		else
			Trigger.AfterDelay(1, function()
				onTrained(units[1])
			end)
		end
	end)

	if not started then
		TestMap.Report(case, false, "the queue was busy before " .. type .. " was tried")
	end
end

-- Calls onRefused once the player's queue has refused the type. Build gives the order and returns true
-- either way, and the queue drops an order it can't build without a word, so whether it took the type
-- shows in IsProducing a tick later. No function is passed: its handler would stay registered for a unit
-- that never comes and block the queue.
TestMap.CheckRefused = function(player, type, case, onRefused)
	if not player.Build({ type }) then
		TestMap.Report(case, false, "the queue was busy before " .. type .. " was tried")
		return
	end

	Trigger.AfterDelay(1, function()
		if player.IsProducing(type) then
			TestMap.Report(case, false, "the queue took " .. type .. ", which the player can't build")
			return
		end

		onRefused()
	end)
end

-- A test map's rules shorten the charge of the power it tests to seconds; a case whose power never
-- charges, say for want of power, fails after this.
TestMap.ChargeTimeout = DateTime.Minutes(1)

-- Calls onReady once the player's support power with this order name is charged, so the case uses it
-- as a player does, through its charge.
TestMap.WhenPowerReady = function(player, orderName, case, onReady)
	TestMap.WaitFor(case, function() return player.IsSupportPowerReady(orderName) end, TestMap.ChargeTimeout, onReady,
		"the " .. orderName .. " power never charged")
end
