--[[
   Regression test for radiation as the original leaves it (D-157, docs/design/radiation.md): a site where a shot
   lands, which harms the units on it every so often, by its level, and fades to nothing in even steps.

   It plays itself. Run
     tools/testmaps/run_test_map.py radiation
   which starts the game on this map and prints the "TEST radiation" lines of the lua log.
   The map's rules fix the layer's numbers, and its weapons a bomb's site, of the level Level, reaching two cells, so
   that the cells beside its own take half. A bomb is a soldier whose death leaves the site where he stands; Tester
   owns every unit, as radiation harms whoever stands on it. The cases, in the order they run:
     vehicle-harmed      a tank on a site loses what its level takes in the time;
     infantry-harmed     as does a soldier;
     beside-harmed-less  a tank a cell from the site's own takes half as much;
     beyond-spared       one three cells away takes none;
     building-spared     a building on the site takes none, as in the original;
     immune-spared       nor a tank immune to radiation;
     frozen-spared       nor one a temporal beam holds;
     passengers-spared   a soldier aboard a bus on a site takes none, as the bus does;
     stronger            two shots on a cell make one site of their sum, lasting as long as that, so a tank on it is
                         still harmed after one shot's site would have faded;
     fades               a site is gone once its time is up: a tank on it from the first is harmed, and one that comes
                         after takes nothing.
   Each case places its own actors in a lane of its own and takes them off the map once it passes; the cases run one
   after another, and a failed case ends the run. The camera looks at each lane as its case starts.
]]

Tester = Player.GetPlayer("Tester")

-- The layer's numbers in the map's rules, and the level of a bomb's site in its weapons.
LevelFactor = 10
DurationMultiple = 2
LevelDelay = 20
ApplicationDelay = 5
Level = 110

-- How long each case watches its units, and how long a site lasts.
Window = 50
Duration = Level * DurationMultiple

-- A created actor joins the world at the end of its tick.
SettleDelay = DateTime.Seconds(1)

Beside = CVec.New(1, 0)
Beyond = CVec.New(3, 0)

NextColumn = 12
NextLane = function()
	NextColumn = NextColumn + 8
	return CPos.New(NextColumn, 12)
end

Create = function(type, cell)
	return Actor.Create(type, true, { Owner = Tester, Location = cell })
end

Remove = function(actor)
	if not actor.IsDead then
		actor.Destroy()
	end
end

Pass = function(case, detail, actors, onDone)
	TestMap.Report(case, true, detail)
	Utils.Do(actors, Remove)
	onDone()
end

-- Whole numbers divide as the layer divides them, dropping the fraction.
Div = function(a, b)
	return math.floor(a / b)
end

-- The level a site of the level and steps given leaves after the ticks, as the layer falls a step each LevelDelay.
LevelAfter = function(level, steps, ticks)
	return Div(level * (steps - Div(ticks, LevelDelay)), steps)
end

-- The least and most a unit on a site loses from the tick `from` after the site was made to the tick `to`: as many
-- applications as fit, or one more, each harming by the level's share at the end of the time, or at its start.
Harm = function(level, steps, from, to)
	local applications = Div(to - from, ApplicationDelay)
	local least = applications * Div(LevelAfter(level, steps, to) * LevelFactor, 100)
	local most = (applications + 1) * Div(LevelAfter(level, steps, from) * LevelFactor, 100)
	return least, most
end

-- Places the bombs on the cell and the units given, and once they are in the world sets the bombs off together. Calls
-- onBlast with each unit's health as the sites are made.
Blast = function(cell, bombs, units, onBlast)
	local bombers = { }
	for i = 1, bombs do
		bombers[i] = Create("radbomb", cell)
	end

	Trigger.AfterDelay(SettleDelay, function()
		local before = { }
		for i, unit in ipairs(units) do
			before[i] = unit.Health
		end
		Utils.Do(bombers, function(bomb) bomb.Kill() end)
		onBlast(before)
	end)
end

-- Fails the case unless the unit lost from least to most.
CheckLoss = function(case, unit, lost, least, most)
	if lost < least or lost > most then
		TestMap.Report(case, false, "the " .. unit.Type .. " lost " .. lost .. ", where " .. least .. " to " .. most
			.. " were expected")
		return false
	end

	return true
end

-- A unit on the site loses what a bomb's site takes in the time, whoever owns the bomb.
HarmedOnSite = function(case, type)
	return function(onDone)
		local lane = NextLane()
		TestMap.Look(lane)
		local unit = Create(type, lane)
		Blast(lane, 1, { unit }, function(before)
			Trigger.AfterDelay(Window, function()
				local least, most = Harm(Level, Div(Duration, LevelDelay), 0, Window)
				if CheckLoss(case, unit, before[1] - unit.Health, least, most) then
					Pass(case, "the " .. type .. " on the site lost " .. before[1] - unit.Health, { unit }, onDone)
				end
			end)
		end)
	end
end

-- A unit takes nothing in the time.
Spared = function(case, type, offset, prepare, why)
	return function(onDone)
		local lane = NextLane()
		TestMap.Look(lane)
		local unit = Create(type, lane + offset)
		local witness = Create("htnk", lane)
		Trigger.AfterDelay(Div(SettleDelay, 2), function()
			if prepare then
				prepare(unit)
			end
		end)

		Blast(lane, 1, { unit, witness }, function(before)
			Trigger.AfterDelay(Window, function()
				if witness.Health >= before[2] then
					TestMap.Report(case, false, "the site harmed nothing, not even the tank on its own cell")
				elseif unit.Health ~= before[1] then
					TestMap.Report(case, false, "the " .. type .. " lost " .. before[1] - unit.Health)
				else
					Pass(case, why, { unit, witness }, onDone)
				end
			end)
		end)
	end
end

RunBesideHarmedLess = function(onDone)
	local case = "beside-harmed-less"
	local lane = NextLane()
	TestMap.Look(lane)
	local tank = Create("htnk", lane + Beside)
	Blast(lane, 1, { tank }, function(before)
		Trigger.AfterDelay(Window, function()
			local least, most = Harm(Div(Level, 2), Div(Duration, LevelDelay), 0, Window)
			if CheckLoss(case, tank, before[1] - tank.Health, least, most) then
				Pass(case, "the tank beside the site lost " .. before[1] - tank.Health, { tank }, onDone)
			end
		end)
	end)
end

RunPassengersSpared = function(onDone)
	local case = "passengers-spared"
	local lane = NextLane()
	TestMap.Look(lane)
	local bus = Create("bus", lane)
	-- Made on the site's cell, so that he would take its harm if a passenger could. The engine's own damage passes
	-- over an actor out of the world as well as DamagedByRadiation does, so the case holds the outcome, not the guard.
	local soldier = Actor.Create("e1", false, { Owner = Tester, Location = lane })
	bus.LoadPassenger(soldier)
	Blast(lane, 1, { bus, soldier }, function(before)
		Trigger.AfterDelay(Window, function()
			if bus.Health >= before[1] then
				TestMap.Report(case, false, "the site never harmed the bus")
			elseif soldier.Health ~= before[2] then
				TestMap.Report(case, false, "the soldier aboard lost " .. before[2] - soldier.Health)
			else
				Pass(case, "the soldier aboard the harmed bus took nothing", { bus, soldier }, onDone)
			end
		end)
	end)
end

RunStronger = function(onDone)
	local case = "stronger"
	local lane = NextLane()
	TestMap.Look(lane)
	local tank = Create("htnk", lane)
	Blast(lane, 2, { }, function()
		Trigger.AfterDelay(Duration, function()
			local from = tank.Health
			Trigger.AfterDelay(Window, function()
				local least, most = Harm(2 * Level, Div(2 * Duration, LevelDelay), Duration, Duration + Window)
				if CheckLoss(case, tank, from - tank.Health, least, most) then
					Pass(case, "the site of two shots still took " .. from - tank.Health .. " when one's would be gone",
						{ tank }, onDone)
				end
			end)
		end)
	end)
end

RunFades = function(onDone)
	local case = "fades"
	local lane = NextLane()
	TestMap.Look(lane)
	local witness = Create("htnk", lane)
	Blast(lane, 1, { witness }, function(before)
		Trigger.AfterDelay(Duration + ApplicationDelay, function()
			if witness.Health >= before[1] then
				TestMap.Report(case, false, "the site never harmed the tank on it")
				return
			end

			local late = Create("htnk", lane)
			Trigger.AfterDelay(Window, function()
				if late.Health ~= late.MaxHealth then
					TestMap.Report(case, false, "the tank that came after the site's time lost "
						.. late.MaxHealth - late.Health)
					return
				end

				Pass(case, "the site was gone once its time was up", { witness, late }, onDone)
			end)
		end)
	end)
end

Freeze = function(unit)
	unit.GrantCondition("chronodisable")
end

WorldLoaded = function()
	TestMap.Start("radiation", { "vehicle-harmed", "infantry-harmed", "beside-harmed-less", "beyond-spared",
		"building-spared", "immune-spared", "frozen-spared", "passengers-spared", "stronger", "fades" })

	TestMap.RunInTurn({
		HarmedOnSite("vehicle-harmed", "htnk"),
		HarmedOnSite("infantry-harmed", "e1"),
		RunBesideHarmedLess,
		Spared("beyond-spared", "htnk", Beyond, nil, "the tank beyond the site's reach took nothing"),
		Spared("building-spared", "gapowr", CVec.New(0, 0), nil, "the building on the site took nothing"),
		Spared("immune-spared", "radimmune", CVec.New(0, 0), nil, "the tank immune to radiation took nothing"),
		Spared("frozen-spared", "htnk", CVec.New(0, 0), Freeze, "the tank a temporal beam held took nothing"),
		RunPassengersSpared,
		RunStronger,
		RunFades
	})
end
