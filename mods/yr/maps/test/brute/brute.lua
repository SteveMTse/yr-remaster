--[[
   Regression test for the brute: the Yuri side's strong soldier, who walks up to what it attacks and punches it.

   It plays itself. Run
     tools/testmaps/run_test_map.py brute
   which starts the game on this map and prints the "TEST brute" lines of the lua log.
   Tester, of the Yuri side, has a Yuri barracks and a battle bunker; Enemy, Soviet, has a Soviet barracks and the three
   power plants the brute punches. The map places them, as a building a script creates plays its build-up first. The
   map's rules give the brute fists of its own, which kill a soldier with one blow, and dress what it punches in armor
   of the map's own, which the blow hits in full. The soldier it punches is the map's own conscript, which leaves a
   marker where it falls when the brute's death type kills it:
     punches-soldier          a brute ordered to attack a soldier four cells off walks up to it and kills it with the
                              brute's death type;
     punches-vehicle          it harms a tank it is ordered to attack;
     seeks-enemies            with no order, it walks up to a soldier four cells off and kills it, and leaves one ten
                              cells off alone, beyond the six the map's rules have it look;
     punches-building         with no order, it leaves a power plant two cells off alone; ordered to attack it, it
                              harms it;
     punches-on-the-way       ordered to move and attack past another power plant, it stops to harm that;
     punches-on-guard         ordered to guard a tank that stands beside a third, it harms that too;
     punches-from-fortress    aboard a battle fortress told to fire at will, it kills a soldier beside the fortress;
     dies-with-transport      a brute aboard a flak track dies with it;
     occupies-no-building     a click on the battle bunker sends an initiate in, and not a brute;
     trains-at-yuri-barracks  Enemy's Soviet barracks can't train a brute, and Tester's Yuri barracks trains one.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at each case's
   cell as it starts, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- The power plants that punches-building, punches-on-the-way and punches-on-guard punch, the bunker that
-- occupies-no-building clicks on, and the barracks that trains-at-yuri-barracks trains at: see above.
-- luacheck: read globals PunchedPlant PassedPlant GuardedPlant TesterBunker TesterBarracks

-- Enough for the brute Tester trains.
StartingCash = 50000

-- Actors a script creates join the world only at the end of the tick.
SettleDelay = DateTime.Seconds(1)

-- A brute walks four cells and lands its first blow well within this; a target it hasn't hurt by then, it never will.
PunchTimeout = DateTime.Seconds(30)

-- An idle brute looks around several times a second, so one that hasn't set out by now has seen nothing it goes for.
IdleDelay = DateTime.Seconds(5)

-- Each case's cell, twenty cells from every other, far beyond any weapon's reach. A cell (x, y) is on this isometric
-- map where x is at least y + 2 and x + y lies between 1 and 144. Each of the map's power plants, and the bunker,
-- stands two cells east of its case's cell.
PunchesSoldierCell = CPos.New(30, 8)
PunchesVehicleCell = CPos.New(50, 8)
PunchesBuildingCell = CPos.New(70, 8)
FortressCell = CPos.New(90, 8)
TransportCell = CPos.New(110, 8)
SeeksEnemiesCell = CPos.New(50, -12)
OnTheWayCell = CPos.New(70, -12)
OccupiesCell = CPos.New(90, -12)
OnGuardCell = CPos.New(30, -12)

-- True once the actor is dead or has lost health.
Hurt = function(actor)
	return actor.IsDead or actor.Health < actor.MaxHealth
end

-- True while a marker stands within a cell of the cell: a soldier fell there to the brute's death type.
MarkedNear = function(cell)
	local markers = Map.ActorsInCircle(Map.CenterOfCell(cell), WDist.FromCells(1), function(actor)
		return actor.Type == "brutemarker"
	end)

	return #markers > 0
end

-- Calls onHurt once the target is dead or has lost health, looking once a second; fails the case with the failure if
-- it hasn't by PunchTimeout.
WhenHurt = function(case, target, onHurt, failure)
	TestMap.WaitFor(case, function() return Hurt(target) end, PunchTimeout, onHurt, failure)
end

-- The soldier stands four cells off, beyond the fists' reach, so the brute must walk up to it; how it died shows in
-- the marker it leaves, which joins the world at the end of the tick.
RunPunchesSoldier = function(onDone)
	local case = "punches-soldier"
	local fellAt
	TestMap.Look(PunchesSoldierCell)
	local brute = CreateHoldingFire("brute", Tester, PunchesSoldierCell)
	local victim = CreateHoldingFire("victim", Enemy, PunchesSoldierCell + CVec.New(4, 0))
	Trigger.OnKilled(victim, function(self) fellAt = self.Location end)

	Trigger.AfterDelay(SettleDelay, function()
		brute.Attack(victim)
		WhenHurt(case, victim, function()
			if not victim.IsDead then
				TestMap.Report(case, false, "the blow left the soldier alive")
				return
			end

			Trigger.AfterDelay(SettleDelay, function()
				if not MarkedNear(fellAt) then
					TestMap.Report(case, false, "the soldier died by another death type than the brute's")
					return
				end

				TestMap.Report(case, true, "the brute walked four cells to the soldier and killed it with the brute's "
					.. "death type")
				onDone()
			end)
		end, "the brute never hurt the soldier")
	end)
end

-- The tank stands three cells off, beyond the fists' reach, so the brute must walk up to it; it wears the map's armor,
-- which the blow hits in full.
RunPunchesVehicle = function(onDone)
	local case = "punches-vehicle"
	TestMap.Look(PunchesVehicleCell)
	local brute = CreateHoldingFire("brute", Tester, PunchesVehicleCell)
	local tank = CreateHoldingFire("htnk", Enemy, PunchesVehicleCell + CVec.New(3, 0))

	Trigger.AfterDelay(SettleDelay, function()
		brute.Attack(tank)
		WhenHurt(case, tank, function()
			TestMap.Report(case, true, "the brute punched a tank")
			onDone()
		end, "the brute never hurt the tank")
	end)
end

-- Given no order, a brute on the stance it is trained with goes for an enemy near it: its fists would reach none that
-- stays where it stands. A second soldier, beyond the distance the map's rules have it look, stays whole.
RunSeeksEnemies = function(onDone)
	local case = "seeks-enemies"
	TestMap.Look(SeeksEnemiesCell)
	local far = CreateHoldingFire("victim", Enemy, SeeksEnemiesCell + CVec.New(-10, 0))
	local near = CreateHoldingFire("victim", Enemy, SeeksEnemiesCell + CVec.New(4, 0))
	local brute = Actor.Create("brute", true, { Owner = Tester, Location = SeeksEnemiesCell })

	WhenHurt(case, near, function()
		Trigger.AfterDelay(IdleDelay, function()
			if Hurt(far) or brute.IsDead or (brute.Location - far.Location).Length < 10 then
				TestMap.Report(case, false, "the brute went for the soldier ten cells off")
				return
			end

			TestMap.Report(case, true, "with no order, the brute walked up to the soldier four cells off and hit it, "
				.. "and left the one ten cells off alone")
			onDone()
		end)
	end, "with no order, the brute never hurt the soldier four cells off")
end

-- A brute goes for no building that bears no weapon unless it is told to, even on the stance it is trained with; told
-- to attack one, it walks up to it and punches it. The plant is the map's, since a building a script creates builds up
-- first.
RunPunchesBuilding = function(onDone)
	local case = "punches-building"
	TestMap.Look(PunchesBuildingCell)
	local brute = Actor.Create("brute", true, { Owner = Tester, Location = PunchesBuildingCell })

	Trigger.AfterDelay(SettleDelay + IdleDelay, function()
		if Hurt(PunchedPlant) or brute.Location ~= PunchesBuildingCell then
			TestMap.Report(case, false, "with no order, the brute went for the power plant")
			return
		end

		brute.Attack(PunchedPlant)
		WhenHurt(case, PunchedPlant, function()
			TestMap.Report(case, true, "with no order, the brute left the power plant alone; told to attack it, it "
				.. "punched it")
			onDone()
		end, "the brute never hurt the power plant")
	end)
end

-- Told to move and attack, a brute goes for the buildings on its way too, which it leaves alone while it is idle: a
-- computer's squads move so, and walk past an unarmed base otherwise.
RunPunchesOnTheWay = function(onDone)
	local case = "punches-on-the-way"
	TestMap.Look(OnTheWayCell)
	local brute = Actor.Create("brute", true, { Owner = Tester, Location = OnTheWayCell })

	Trigger.AfterDelay(SettleDelay, function()
		brute.AttackMove(OnTheWayCell + CVec.New(10, 0))
		WhenHurt(case, PassedPlant, function()
			TestMap.Report(case, true, "told to move and attack past a power plant, the brute stopped to punch it")
			onDone()
		end, "told to move and attack, the brute never hurt the power plant on its way")
	end)
end

-- The engine walks a unit that guards another behind it as if told to move and attack, so a brute on guard goes for the
-- buildings it comes near as well.
RunPunchesOnGuard = function(onDone)
	local case = "punches-on-guard"
	TestMap.Look(OnGuardCell)
	local brute = Actor.Create("brute", true, { Owner = Tester, Location = OnGuardCell })
	local guarded = CreateHoldingFire("htnk", Tester, OnGuardCell + CVec.New(0, 2))

	Trigger.AfterDelay(SettleDelay, function()
		if not brute.OrderGuard(guarded) then
			TestMap.Report(case, false, "the brute refused to guard the tank")
			return
		end

		WhenHurt(case, GuardedPlant, function()
			TestMap.Report(case, true, "on guard over a tank beside a power plant, the brute punched the plant")
			onDone()
		end, "on guard over a tank beside a power plant, the brute never hurt the plant")
	end)
end

-- A battle fortress fires its passengers' weapons, so a brute aboard punches what stands beside it. The fortress holds
-- its fire until the brute is aboard, and how the soldier died shows in the marker it leaves.
RunPunchesFromFortress = function(onDone)
	local case = "punches-from-fortress"
	local fellAt
	TestMap.Look(FortressCell)
	local fortress = CreateHoldingFire("bfrt", Tester, FortressCell)
	local brute = Actor.Create("brute", false, { Owner = Tester })
	fortress.LoadPassenger(brute)
	local victim = CreateHoldingFire("victim", Enemy, FortressCell + CVec.New(1, 0))
	Trigger.OnKilled(victim, function(self) fellAt = self.Location end)

	Trigger.AfterDelay(SettleDelay, function()
		fortress.Stance = "AttackAnything"
		WhenHurt(case, victim, function()
			if not victim.IsDead then
				TestMap.Report(case, false, "the blow left the soldier alive")
				return
			end

			Trigger.AfterDelay(SettleDelay, function()
				if not MarkedNear(fellAt) then
					TestMap.Report(case, false, "the soldier died by another death type than the brute's")
					return
				end

				TestMap.Report(case, true, "a brute aboard the fortress killed the soldier beside it with its fists")
				onDone()
			end)
		end, "the fortress never hurt the soldier beside it")
	end)
end

-- A passenger dies with its transport unless the transport lets it out first. The brute is put aboard at once, so the
-- case waits on no walk.
RunDiesWithTransport = function(onDone)
	local case = "dies-with-transport"
	TestMap.Look(TransportCell)
	local transport = CreateHoldingFire("htk", Tester, TransportCell)
	local brute = Actor.Create("brute", false, { Owner = Tester })
	transport.LoadPassenger(brute)

	Trigger.AfterDelay(SettleDelay, function()
		if transport.PassengerCount ~= 1 then
			TestMap.Report(case, false, "the brute isn't aboard")
			return
		end

		transport.Kill()
		Trigger.AfterDelay(SettleDelay, function()
			if not brute.IsDead then
				TestMap.Report(case, false, "the brute outlived its transport")
				return
			end

			TestMap.Report(case, true, "the brute died with the flak track it rode in")
			onDone()
		end)
	end)
end

-- The bunker takes only the soldiers that may occupy buildings, as the civilian buildings do. The brute inherits the
-- conscript, who may, but may not itself.
RunOccupiesNoBuilding = function(onDone)
	local case = "occupies-no-building"
	TestMap.Look(OccupiesCell)
	local brute = CreateHoldingFire("brute", Tester, OccupiesCell)
	local initiate = CreateHoldingFire("init", Tester, OccupiesCell + CVec.New(-1, 0))

	Trigger.AfterDelay(SettleDelay, function()
		if initiate.ClickOrderFor(TesterBunker) ~= "EnterTransport" then
			TestMap.Report(case, false, "a click on the bunker wouldn't send the initiate in, which shows nothing")
			return
		end

		if brute.ClickOrderFor(TesterBunker) == "EnterTransport" then
			TestMap.Report(case, false, "a click on the bunker would send the brute in")
			return
		end

		TestMap.Report(case, true, "a click on the bunker would send the initiate in, and not the brute")
		onDone()
	end)
end

-- The brute is the Yuri side's: a Soviet barracks may not train one, and a Yuri barracks may.
RunTrainsAtYuriBarracks = function(onDone)
	local case = "trains-at-yuri-barracks"
	TestMap.Look(TesterBarracks.Location)
	Tester.Cash = StartingCash
	Enemy.Cash = StartingCash
	TestMap.CheckRefused(Enemy, "brute", case, function()
		TestMap.Train(Tester, "brute", case, function()
			TestMap.Report(case, true, "a Soviet barracks refused the brute and a Yuri barracks trained one")
			onDone()
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("brute", {
		"punches-soldier",
		"punches-vehicle",
		"seeks-enemies",
		"punches-building",
		"punches-on-the-way",
		"punches-on-guard",
		"punches-from-fortress",
		"dies-with-transport",
		"occupies-no-building",
		"trains-at-yuri-barracks"
	})

	TestMap.RunInTurn({
		RunPunchesSoldier,
		RunPunchesVehicle,
		RunSeeksEnemies,
		RunPunchesBuilding,
		RunPunchesOnTheWay,
		RunPunchesOnGuard,
		RunPunchesFromFortress,
		RunDiesWithTransport,
		RunOccupiesNoBuilding,
		RunTrainsAtYuriBarracks
	})
end
