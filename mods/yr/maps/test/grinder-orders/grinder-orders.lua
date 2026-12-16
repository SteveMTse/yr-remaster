--[[
   Regression test for how an order into a grinder (yagrnd) ends: which units can be ordered in, and what
   becomes of a unit on its way when it or its grinder is held or changes hands, or the grinder is sold or
   destroyed.

   It plays itself. Run
     tools/testmaps/run_test_map.py grinder-orders
   which starts the game on this map and prints the "TEST grinder-orders" lines of the lua log.
   Tester is a human player and Enemy its enemy; every case has a lane of its own with a grinder at its
   head and its unit east of it:
     aircraft        an aircraft can't be ordered in: it has no order for a grinder, and a click on one
                     doesn't give one;
     rocketeer       nor can the rocketeer, which flies as aircraft do;
     engineer        an engineer's click on a damaged grinder repairs it, and on a whole one sends it in;
     unit-held       a unit held on its way goes in once the hold ends;
     grinder-held    a unit waits at a held grinder's door and goes in once the hold ends;
     held-entering   a unit already going in when its grinder is held steps back out to the door, and goes in
                     once the hold ends;
     grinder-owner   a unit whose grinder changes hands on its way stops, unharmed, and no one is paid;
     unit-owner      a unit that changes hands on its way stops, and no one is paid;
     sold            a unit whose grinder is sold on its way stops, unharmed, and no one is paid;
     destroyed       a unit whose grinder is destroyed on its way stops, unharmed, and no one is paid.
   A unit whose walk is cut short stops at once, within a cell of where it was.
   The cases run one after another through TestMap.RunInTurn, the camera looking at a case's lane as it
   starts; a failed case ends the run and the later ones fail as not run. The waits for a grinder and the
   share are grinder-test.lua's.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Apart from each other, so no grinder overlaps another's units and no unit walks into another lane. A cell
-- is on this isometric map only where its x is above its y and the two add up to less than the map's height,
-- 146: a building placed past that edge fails to be created.
AircraftCell = CPos.New(20, 6)
RocketeerCell = CPos.New(40, 6)
EngineerCell = CPos.New(60, 6)
UnitHeldCell = CPos.New(80, 6)
GrinderHeldCell = CPos.New(100, 6)
GrinderOwnerCell = CPos.New(40, 30)
UnitOwnerCell = CPos.New(60, 30)
SoldCell = CPos.New(80, 30)
DestroyedCell = CPos.New(100, 30)
HeldEnteringCell = CPos.New(60, 54)

-- Where a case's unit stands: eight cells east of its grinder, so that its walk takes several seconds.
UnitOffset = CVec.New(8, 0)

-- How long a unit walks towards its grinder before a case holds it, changes the hands of it or its grinder, or
-- sells or destroys the grinder.
UnderWay = DateTime.Seconds(1)

-- How long a unit whose walk was cut short has to stop: one that stops at once does so within a cell, while one
-- that walks on still has several cells to go, or has gone some way by the time its grinder is gone.
StopDelay = DateTime.Seconds(2)

-- How long the unit-held case holds its unit, and the grinder-held case its grinder: long enough for the unit to
-- reach the held grinder's door well within the hold. A unit that has stood still for StandStill there is taken to
-- be waiting at the door, which grinder-held watches it keep until the hold ends; held-entering finds it there after
-- DoorCheck.
UnitHoldTime = DateTime.Seconds(5)
GrinderHoldTime = DateTime.Seconds(20)
DoorCheck = DateTime.Seconds(15)
StandStill = DateTime.Seconds(1)

-- held-entering lets its grinder go once its unit waits at the door, and holds it again EnterDelay ticks later:
-- the unit begins to go in on the first of them and is still on its way in by then. That second hold lasts
-- ReholdTime, and the case looks StepBackCheck into it for the unit back at the door.
EnterDelay = 3
ReholdTime = DateTime.Seconds(6)
StepBackCheck = DateTime.Seconds(4)

-- An actor of the type can't be ordered into a grinder: it has no order for one, and a click on one doesn't send
-- it in. The e2 beside it shows when the grinder takes units in.
CannotGoInThen = function(case, type, cell, onDone)
	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = cell })
	local probe = Actor.Create("e2", true, { Owner = Tester, Location = cell + UnitOffset })
	local unit = Actor.Create(type, true, { Owner = Tester, Location = cell + UnitOffset + CVec.New(0, 3) })

	WhenReady(case, probe, grinder, function()
		if unit.HasProperty("OrderGrind") then
			TestMap.Report(case, false, "the " .. type .. " can be ordered into a grinder")
		else
			local click = unit.ClickOrderFor(grinder)
			if click == "Grind" then
				TestMap.Report(case, false, "a click on the grinder sends the " .. type .. " in")
			else
				TestMap.Report(case, true, "the " .. type .. " has no order for a grinder, and a click on one gives it "
					.. tostring(click))
				onDone()
			end
		end
	end)
end

-- An aircraft can't be ordered into a grinder.
RunAircraft = function(onDone)
	TestMap.Look(AircraftCell)
	CannotGoInThen("aircraft", "shad", AircraftCell, onDone)
end

-- Nor can the rocketeer, which flies as aircraft do.
RunRocketeer = function(onDone)
	TestMap.Look(RocketeerCell)
	CannotGoInThen("rocketeer", "jumpjet", RocketeerCell, onDone)
end

-- An engineer's click on a damaged grinder repairs it, and on a whole one sends it in.
RunEngineer = function(onDone)
	TestMap.Look(EngineerCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = EngineerCell })
	local engineer = Actor.Create("engineer", true, { Owner = Tester, Location = EngineerCell + UnitOffset })
	local expected = HumanShare(Actor.Cost("engineer"))

	WhenReady("engineer", engineer, grinder, function()
		grinder.Health = math.floor(grinder.MaxHealth / 2)
		local damagedClick = engineer.ClickOrderFor(grinder)
		grinder.Health = grinder.MaxHealth

		if damagedClick ~= "InstantRepair" then
			TestMap.Report("engineer", false, "a click on a damaged grinder gives the engineer "
				.. tostring(damagedClick) .. ", not InstantRepair")
		else
			GrindThen("engineer", engineer, grinder, function(payment)
				if payment ~= expected then
					TestMap.Report("engineer", false, "paid " .. payment .. ", expected " .. expected)
				else
					TestMap.Report("engineer", true, "a click on a damaged grinder repairs it, and the engineer went into"
						.. " a whole one, paid " .. payment)
					onDone()
				end
			end)
		end
	end)
end

-- A unit held on its way goes in once the hold ends, and its grinder's owner is paid.
RunUnitHeld = function(onDone)
	TestMap.Look(UnitHeldCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = UnitHeldCell })
	local unit = Actor.Create("e2", true, { Owner = Tester, Location = UnitHeldCell + UnitOffset })
	local expected = HumanShare(Actor.Cost("e2"))
	local released = false

	GrindThen("unit-held", unit, grinder, function(payment)
		if not released then
			TestMap.Report("unit-held", false, "the e2 went in while it was held")
		elseif payment ~= expected then
			TestMap.Report("unit-held", false, "paid " .. payment .. ", expected " .. expected)
		else
			TestMap.Report("unit-held", true, "the e2 went in once its hold ended, paid " .. payment)
			onDone()
		end
	end, function()
		Trigger.AfterDelay(UnderWay, function()
			unit.GrantCondition("chronodisable", UnitHoldTime)
			Trigger.AfterDelay(UnitHoldTime, function() released = true end)
		end)
	end)
end

-- A unit waits at a held grinder's door, standing still, and goes in once the hold ends.
RunGrinderHeld = function(onDone)
	TestMap.Look(GrinderHeldCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = GrinderHeldCell })
	local start = GrinderHeldCell + UnitOffset
	local unit = Actor.Create("e2", true, { Owner = Tester, Location = start })
	local expected = HumanShare(Actor.Cost("e2"))
	local released = false
	local waited = false

	GrindThen("grinder-held", unit, grinder, function(payment)
		if not released then
			TestMap.Report("grinder-held", false, "the e2 went in while its grinder was held")
		elseif not waited then
			TestMap.Report("grinder-held", false, "the e2 wasn't waiting at the held grinder's door")
		elseif payment ~= expected then
			TestMap.Report("grinder-held", false, "paid " .. payment .. ", expected " .. expected)
		else
			TestMap.Report("grinder-held", true, "the e2 waited at the door and went in once the hold ended, paid "
				.. payment)
			onDone()
		end
	end, function()
		grinder.GrantCondition("chronodisable", GrinderHoldTime)
		Trigger.AfterDelay(GrinderHoldTime, function() released = true end)

		-- The grinder's footprint comes from the importer, so the door's cell isn't known here: a unit that has left
		-- its start and stood still for StandStill is taken to be waiting at the door, and from then until a second
		-- before the hold ends, when it may go in, it must not move. Its position is watched every tick, not its cell,
		-- since a unit walking into a building keeps its cell all the way in.
		local door = nil
		local last = unit.CenterPosition
		local still = 0

		local function HasLeftTheDoor()
			if unit.IsDead or not unit.IsInWorld then
				return true
			end

			local position = unit.CenterPosition
			if door ~= nil then
				return position ~= door
			end

			if position == last and unit.Location ~= start then
				still = still + 1
				if still >= StandStill then
					door = position
				end
			else
				still = 0
			end

			last = position
			return false
		end

		-- A unit gone from the world went in, which the payment reports.
		TestMap.Poll(1, GrinderHoldTime - DateTime.Seconds(1), HasLeftTheDoor, function()
			if not unit.IsDead and unit.IsInWorld then
				TestMap.Report("grinder-held", false, "the e2 moved off the held grinder's door: " .. Whereabouts(unit))
			end
		end, function() waited = door ~= nil end)
	end)
end

-- A unit already going in when its grinder is held steps back out to the door, and goes in once the hold ends.
RunHeldEntering = function(onDone)
	TestMap.Look(HeldEnteringCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = HeldEnteringCell })
	local start = HeldEnteringCell + UnitOffset
	local unit = Actor.Create("e2", true, { Owner = Tester, Location = start })
	local expected = HumanShare(Actor.Cost("e2"))
	local released = false
	local steppedBack = false

	local function Fail(detail)
		TestMap.Report("held-entering", false, detail)
	end

	GrindThen("held-entering", unit, grinder, function(payment)
		if not released then
			Fail("the e2 went in while its grinder was held")
		elseif not steppedBack then
			Fail("the e2 wasn't back at the door while its grinder was held")
		elseif payment ~= expected then
			Fail("paid " .. payment .. ", expected " .. expected)
		else
			TestMap.Report("held-entering", true, "held as the e2 went in, the grinder let it step back out to the"
				.. " door, and took it in once let go, paid " .. payment)
			onDone()
		end
	end, function()
		-- Held at first, the grinder keeps its unit waiting at the door, where the case notes where it stands.
		local token = grinder.GrantCondition("chronodisable")
		Trigger.AfterDelay(DoorCheck, function()
			if unit.IsDead or unit.Location == start then
				Fail("the e2 never came to the held grinder's door: " .. Whereabouts(unit))
				return
			end

			local door = unit.CenterPosition
			grinder.RevokeCondition(token)
			Trigger.AfterDelay(EnterDelay, function()
				if unit.IsDead or unit.CenterPosition == door then
					Fail("the e2 hadn't begun to go in when its grinder was held again")
					return
				end

				token = grinder.GrantCondition("chronodisable")
				Trigger.AfterDelay(StepBackCheck, function()
					steppedBack = not unit.IsDead and unit.IsInWorld and unit.CenterPosition == door
				end)

				Trigger.AfterDelay(ReholdTime, function()
					released = true
					grinder.RevokeCondition(token)
				end)
			end)
		end)
	end)
end

-- Orders the unit into the grinder and cuts its walk short UnderWay later. Calls onStopped if, StopDelay after
-- that, the unit has stopped within a cell of where it was cut short, alive and in the world, and neither player
-- was paid.
StopThen = function(case, unit, grinder, cutShort, onStopped)
	WhenReady(case, unit, grinder, function()
		local testerCash = Tester.Cash
		local enemyCash = Enemy.Cash

		local function CheckStopped(cell)
			if unit.IsDead or not unit.IsInWorld or not unit.IsIdle then
				TestMap.Report(case, false, "the " .. unit.Type .. " didn't stop: " .. Whereabouts(unit))
				return
			end

			if (unit.Location - cell).Length > 1 then
				TestMap.Report(case, false, "the " .. unit.Type .. " walked on before it stopped: " .. Whereabouts(unit))
				return
			end

			if Tester.Cash ~= testerCash or Enemy.Cash ~= enemyCash then
				TestMap.Report(case, false, "Tester's cash went from " .. testerCash .. " to " .. Tester.Cash ..
					", Enemy's from " .. enemyCash .. " to " .. Enemy.Cash)
				return
			end

			onStopped()
		end

		unit.OrderGrind(grinder)
		Trigger.AfterDelay(UnderWay, function()
			local cell = unit.Location
			cutShort()
			Trigger.AfterDelay(StopDelay, function() CheckStopped(cell) end)
		end)
	end)
end

-- A unit whose grinder changes hands on its way stops, unharmed and still Tester's, and no one is paid. The engine
-- counts an actor that changes hands as a new one, so the walk ends as it does for a destroyed grinder.
RunGrinderOwner = function(onDone)
	TestMap.Look(GrinderOwnerCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = GrinderOwnerCell })
	local unit = Actor.Create("e2", true, { Owner = Tester, Location = GrinderOwnerCell + UnitOffset })

	StopThen("grinder-owner", unit, grinder, function()
		grinder.Owner = Enemy
	end, function()
		if unit.Owner ~= Tester then
			TestMap.Report("grinder-owner", false, "the e2 stopped, but " .. Whereabouts(unit))
			return
		end

		TestMap.Report("grinder-owner", true, "the e2 stopped, unharmed and still Tester's, and no one was paid")
		onDone()
	end)
end

-- A unit that changes hands on its way stops, and no one is paid.
RunUnitOwner = function(onDone)
	TestMap.Look(UnitOwnerCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = UnitOwnerCell })
	local unit = Actor.Create("e2", true, { Owner = Tester, Location = UnitOwnerCell + UnitOffset })

	StopThen("unit-owner", unit, grinder, function()
		unit.Owner = Enemy
	end, function()
		if unit.Owner ~= Enemy then
			TestMap.Report("unit-owner", false, "the e2 stopped, but " .. Whereabouts(unit))
			return
		end

		TestMap.Report("unit-owner", true, "the e2 stopped once it was Enemy's, and no one was paid")
		onDone()
	end)
end

-- A unit whose grinder is sold on its way stops, unharmed, and no one is paid.
RunSold = function(onDone)
	TestMap.Look(SoldCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = SoldCell })
	local unit = Actor.Create("e2", true, { Owner = Tester, Location = SoldCell + UnitOffset })

	StopThen("sold", unit, grinder, function()
		grinder.Sell()
	end, function()
		if unit.Owner ~= Tester then
			TestMap.Report("sold", false, "the e2 stopped, but " .. Whereabouts(unit))
			return
		end

		TestMap.Report("sold", true, "the e2 stopped as its grinder was sold, and no one was paid")
		onDone()
	end)
end

-- A unit whose grinder is destroyed on its way stops, unharmed, and no one is paid.
RunDestroyed = function(onDone)
	TestMap.Look(DestroyedCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = DestroyedCell })
	local unit = Actor.Create("e2", true, { Owner = Tester, Location = DestroyedCell + UnitOffset })

	StopThen("destroyed", unit, grinder, function()
		grinder.Kill()
	end, function()
		if unit.Owner ~= Tester then
			TestMap.Report("destroyed", false, "the e2 stopped, but " .. Whereabouts(unit))
			return
		end

		TestMap.Report("destroyed", true, "the e2 stopped as soon as its grinder was destroyed, and no one was paid")
		onDone()
	end)
end

WorldLoaded = function()
	TestMap.Start("grinder-orders", { "aircraft", "rocketeer", "engineer", "unit-held", "grinder-held", "held-entering",
		"grinder-owner", "unit-owner", "sold", "destroyed" })
	TestMap.RunInTurn({ RunAircraft, RunRocketeer, RunEngineer, RunUnitHeld, RunGrinderHeld, RunHeldEntering,
		RunGrinderOwner, RunUnitOwner, RunSold, RunDestroyed })
end
