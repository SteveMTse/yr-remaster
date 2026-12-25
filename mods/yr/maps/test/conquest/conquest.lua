--[[
   Regression test for the victory of a short game (Wenbo's play-test of 24 December, where no victory came once he
   had destroyed every enemy building he had found). With the short game on, as skirmishes start, a side is out once
   it has no building and no construction vehicle left, however many units it keeps, and the last side left wins.

   It plays itself. Run
     tools/testmaps/run_test_map.py conquest
   which starts the game on this map and prints the "TEST conquest" lines of the lua log.
   Tester holds a power plant. Enemy holds a construction yard, a power plant, barracks, a tesla coil and a sentry
   gun, with two soldiers, a tank, a harvester and an airship in the air. Rival holds a power plant and a
   construction vehicle that never deploys. Every side holds its fire, so only the script destroys anything.
     defences-hold     once every building of Enemy's but its two defences is destroyed, Enemy is still in three
                       seconds later: the original counts a defence as a building, and a friend of Wenbo's found an
                       enemy kept in by two of them (25 December);
     units-dont-count  once its defences are destroyed too, Enemy is out within two seconds, though all its
                       units were alive as the tick that put it out began, and Tester has not won yet: Rival is
                       still in;
     mcv-holds-on      once Rival's power plant is destroyed too, Rival is still in three seconds later, kept in by
                       its construction vehicle alone;
     victory           once that vehicle is destroyed, Rival is out and Tester has won within two seconds.
   Each case goes on from where the last left the game, so they run one after another and a failed case ends the
   run. The camera looks at Enemy's buildings, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Rival = Player.GetPlayer("Rival")

-- A cell is on this isometric map only where its x is well above its y.
TesterPlantCell = CPos.New(24, 4)
EnemyBuildingCells =
{
	{ "nacnst", CPos.New(60, 4) },
	{ "napowr", CPos.New(67, 4) },
	{ "nahand", CPos.New(73, 4) },
	{ "tesla", CPos.New(79, 4) },
	{ "nalasr", CPos.New(85, 4) }
}

-- The buildings of Enemy's that are defences, whose places in the list above come last.
EnemyDefenceCount = 2
EnemyUnitCells =
{
	{ "e2", CPos.New(62, 11) },
	{ "e2", CPos.New(63, 11) },
	{ "htnk", CPos.New(66, 11) },
	{ "harv", CPos.New(70, 11) }
}
EnemyAirshipCell = CPos.New(75, 11)
RivalPlantCell = CPos.New(96, 4)
RivalVehicleCell = CPos.New(100, 11)

-- A side's victory conditions look at it every tick, so a side left with nothing is out a tick or two after its
-- last building dies; two seconds leave the case room and still tell a side that stays in from one that is out.
OutTime = DateTime.Seconds(2)
HoldTime = DateTime.Seconds(3)

-- What the win and loss triggers have seen, the case that is running and the event it waits for.
Out = { }
TesterWon = false
Current = "defences-hold"
Waiting = nil

-- The units whose lives a case watches, and how many of them were alive as the latest tick began: the tick that
-- puts a side out kills its units as it does so, before the script hears of it.
WatchedUnits = nil
WatchedAlive = 0

Create = function(type, owner, cell)
	local actor = Actor.Create(type, true, { Owner = owner, Location = cell })
	if actor.HasProperty("Stance") then
		actor.Stance = "HoldFire"
	end

	return actor
end

CreateEnemy = function()
	local buildings = { }
	for i, entry in ipairs(EnemyBuildingCells) do
		buildings[i] = Create(entry[1], Enemy, entry[2])
	end

	local units = { }
	for i, entry in ipairs(EnemyUnitCells) do
		units[i] = Create(entry[1], Enemy, entry[2])
	end

	local above = Map.CenterOfCell(EnemyAirshipCell) + WVec.New(0, 0, Actor.CruiseAltitude("zep"))
	units[#units + 1] = Actor.Create("zep", true, { Owner = Enemy, CenterPosition = above, Facing = Angle.East })
	units[#units].Stance = "HoldFire"
	return buildings, units
end

-- A count of ticks, for a verdict's detail.
Ticks = function(count)
	if count == 1 then
		return "a tick"
	end

	return count .. " ticks"
end

KillAll = function(actors)
	for _, actor in ipairs(actors) do
		if not actor.IsDead then
			actor.Kill()
		end
	end
end

CountAlive = function(actors)
	local alive = 0
	for _, actor in ipairs(actors) do
		if not actor.IsDead then
			alive = alive + 1
		end
	end

	return alive
end

-- Hands a win or a loss to the case waiting for it. Any other, unless that case expects it on the way, fails the
-- case that is running, so a side that drops out too soon, even before the first case, ends the run at once.
Notice = function(event)
	local waiting = Waiting
	if waiting ~= nil and waiting.expected[event] then
		return
	end

	Waiting = nil
	if waiting ~= nil and waiting.event == event then
		waiting.onEvent()
	else
		TestMap.Report(Current, false, event .. " came first")
	end
end

-- Waits up to limit ticks for the event, letting the expected ones by; the case fails if it doesn't come.
WaitForEvent = function(case, event, expected, limit, onEvent)
	Waiting = { case = case, event = event, expected = expected, onEvent = onEvent }
	local waiting = Waiting
	Trigger.AfterDelay(limit, function()
		if Waiting == waiting then
			Waiting = nil
			TestMap.Report(case, false, "no " .. event .. " in " .. Ticks(limit))
		end
	end)
end

DefencesHold = function(buildings, onDone)
	local case = "defences-hold"
	Current = case
	for i = 1, #buildings - EnemyDefenceCount do
		buildings[i].Kill()
	end

	Trigger.AfterDelay(HoldTime, function()
		if Out.Enemy then
			TestMap.Report(case, false, "Enemy out with its defences standing")
			return
		end

		TestMap.Report(case, true, "Enemy still in " .. Ticks(HoldTime) .. " with only its defences left")
		onDone()
	end)
end

UnitsDontCount = function(buildings, units, onDone)
	local case = "units-dont-count"
	Current = case
	WatchedUnits = units
	WatchedAlive = CountAlive(units)
	local start = DateTime.GameTime
	KillAll(buildings)
	WaitForEvent(case, "Enemy out", { }, OutTime, function()
		local ticks = DateTime.GameTime - start
		local alive = WatchedAlive
		WatchedUnits = nil
		if alive < #units then
			TestMap.Report(case, false, "only " .. alive .. " of " .. #units .. " units alive as the tick began")
			return
		end

		if TesterWon then
			TestMap.Report(case, false, "Tester won while Rival was still in")
			return
		end

		TestMap.Report(case, true, "out " .. Ticks(ticks) .. " after its defences, with all " .. #units
			.. " units alive as the tick began")
		onDone()
	end)
end

McvHoldsOn = function(plant, onDone)
	local case = "mcv-holds-on"
	Current = case
	plant.Kill()
	Trigger.AfterDelay(HoldTime, function()
		if Out.Rival or TesterWon then
			TestMap.Report(case, false, "Rival out with its construction vehicle alive")
			return
		end

		TestMap.Report(case, true, "Rival still in " .. Ticks(HoldTime) .. " after its last building")
		onDone()
	end)
end

Victory = function(vehicle)
	local case = "victory"
	Current = case
	local start = DateTime.GameTime
	vehicle.Kill()
	WaitForEvent(case, "Tester won", { ["Rival out"] = true }, OutTime, function()
		if not Out.Rival then
			TestMap.Report(case, false, "Tester won while Rival was still in")
			return
		end

		TestMap.Report(case, true, "Tester won " .. Ticks(DateTime.GameTime - start) .. " after the vehicle")
	end)
end

-- The world's own actor ticks first, so this runs before the players' victory conditions in the same tick.
Tick = function()
	if WatchedUnits then
		WatchedAlive = CountAlive(WatchedUnits)
	end
end

WorldLoaded = function()
	TestMap.Start("conquest", { "defences-hold", "units-dont-count", "mcv-holds-on", "victory" })
	TestMap.Look(CPos.New(70, 6))

	Trigger.OnPlayerLost(Enemy, function()
		Out.Enemy = true
		Notice("Enemy out")
	end)
	Trigger.OnPlayerLost(Rival, function()
		Out.Rival = true
		Notice("Rival out")
	end)
	Trigger.OnPlayerLost(Tester, function() Notice("Tester out") end)
	Trigger.OnPlayerWon(Tester, function()
		TesterWon = true
		Notice("Tester won")
	end)

	Create("napowr", Tester, TesterPlantCell)
	local buildings, units = CreateEnemy()
	local rivalPlant = Create("napowr", Rival, RivalPlantCell)
	local rivalVehicle = Create("smcv", Rival, RivalVehicleCell)

	-- Actors a script creates join the world only at the end of the tick.
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		TestMap.RunInTurn({
			function(next) DefencesHold(buildings, next) end,
			function(next) UnitsDontCount(buildings, units, next) end,
			function(next) McvHoldsOn(rivalPlant, next) end,
			function() Victory(rivalVehicle) end
		})
	end)
end
