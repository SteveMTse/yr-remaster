--[[
   Regression test for the ships that fight with aircraft of their own: how many of them fly, what their bombs do,
   when they come home, and what becomes of them when one is lost or the ship is. An aircraft aboard isn't in the
   world, so a case counts those that are.

   It plays itself. Run
     tools/testmaps/run_test_map.py carrier
   which starts the game on this map and prints the "TEST carrier" lines of the lua log.
   Tester owns the ships, Enemy the tanks and the submarine. The first six cases share one carrier and its target:
     flies-all           ordered to attack a tank, the carrier launches every aircraft it carries;
     bombs               each of them hits the tank, for exactly what a bomb deals;
     comes-home          told to stop, the ship calls them back aboard and stays where it is;
     flies-again         ordered to attack once more, it launches the same aircraft, and each hits the tank again;
     replaced            one shot down is replaced, and not before its time;
     sinks-along         the aircraft in the air go down with the ship;
     changes-hands       those of a ship that changes hands change with it, and fly home to it;
     hunts-submarine     a destroyer's own aircraft finds and hits a submarine under water.
   Each case runs after the last, so a failed case stops the later ones. While the first five run, no more aircraft
   than the ship carries may ever fly at once.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Water covers the cells from x 50 to x 65 between y 4 and y 45, with land east of it. Each target stands fourteen
-- cells east of its carrier, on the land and within the launcher's range, so that no ship has to move.
CarrierCell = CPos.New(58, 10)
TankCell = CPos.New(72, 10)
TakenCarrierCell = CPos.New(58, 25)
TakenTankCell = CPos.New(72, 25)

-- The destroyer sees what is under water for twelve cells, and sends its aircraft ten.
DestroyerCell = CPos.New(54, 40)
SubmarineCell = CPos.New(61, 40)

-- The map's rules: how many aircraft a carrier has, what a bomb deals to a tank or a submarine, whatever part of it
-- is hit, and after how many ticks a lost aircraft is replaced.
CarrierPlanes = 2
BombDamage = 100
RespawnTicks = 300

-- An actor that a script creates joins the world at the end of the tick, so its first order comes a second later.
SettleDelay = DateTime.Seconds(1)

-- The submarine dives after a second.
DiveDelay = DateTime.Seconds(3)

-- A launch takes two seconds, and as long again for the aircraft to take on new bombs.
LaunchTimeout = DateTime.Seconds(20)

-- A flight of fourteen cells takes a few seconds; twice as long again for the second aircraft, which starts later.
BombTimeout = DateTime.Seconds(30)
HomeTimeout = DateTime.Seconds(40)

-- Places an actor that fires only when ordered.
Place = function(type, owner, cell)
	local actor = Actor.Create(type, true, { Owner = owner, Location = cell, Facing = Angle.West })
	actor.Stance = "HoldFire"

	return actor
end

-- One that is shot down stays in the world for the rest of the tick.
PlanesOf = function(player)
	return Utils.Where(Map.ActorsInWorld, function(a)
		return not a.IsDead and a.Type == "hornet" and a.Owner == player
	end)
end

-- Calls onFlying with a ship's aircraft as soon as all of them are in the air at once. It looks every tick, since
-- each comes home for new bombs after a few seconds.
WhenAllFly = function(case, onFlying)
	local flying = { }

	TestMap.Poll(1, LaunchTimeout, function()
		flying = PlanesOf(Tester)

		return #flying == CarrierPlanes
	end, function()
		onFlying(flying)
	end, function()
		TestMap.Report(case, false, #flying .. " of " .. CarrierPlanes .. " aircraft flew")
	end)
end

-- Fails the first of the cases that has no verdict yet as soon as more aircraft fly than the ship carries, and ends
-- with the last of them.
WatchNumber = function(cases)
	local function Look()
		local open = Utils.Where(cases, function(case) return not TestMap.HasResult(case) end)
		if #open == 0 then
			return
		end

		local flying = #PlanesOf(Tester)
		if flying > CarrierPlanes then
			TestMap.Report(open[1], false, flying .. " aircraft flew from a ship that carries " .. CarrierPlanes)
		end

		Trigger.AfterDelay(1, Look)
	end

	Look()
end

local carrier, tank, planes

-- Calls onDone with the tank's hits from now on, once each of the aircraft has hit it.
WhenEachHits = function(case, onDone)
	local hits = { }
	Trigger.OnDamaged(tank, function(_, attacker, damage)
		hits[#hits + 1] = { By = attacker, Damage = damage }
	end)

	TestMap.WaitFor(case, function()
		return Utils.All(planes, function(plane)
			return Utils.Any(hits, function(hit) return hit.By == plane end)
		end)
	end, BombTimeout, function()
		onDone(hits)
	end, "not each of the " .. #planes .. " aircraft hit the tank")
end

RunFliesAll = function(onDone)
	carrier = Place("carrier", Tester, CarrierCell)
	tank = Place("htnk", Enemy, TankCell)
	TestMap.Look(CarrierCell)

	Trigger.AfterDelay(SettleDelay, function()
		carrier.Attack(tank, false, true)
		WhenAllFly("flies-all", function(flying)
			planes = flying
			TestMap.Report("flies-all", true, #flying .. " aircraft flew")
			onDone()
		end)
	end)
end

RunBombs = function(onDone)
	WhenEachHits("bombs", function(hits)
		local wrong = Utils.Where(hits, function(hit) return hit.Damage ~= BombDamage end)
		if #wrong > 0 then
			TestMap.Report("bombs", false, "a hit dealt " .. wrong[1].Damage .. ", not " .. BombDamage)
			return
		end

		TestMap.Report("bombs", true, #hits .. " hits, from both aircraft, dealt " .. BombDamage .. " each")
		onDone()
	end)
end

RunComesHome = function(onDone)
	WhenAllFly("comes-home", function(flying)
		carrier.Stop()

		TestMap.WaitFor("comes-home", function() return #PlanesOf(Tester) == 0 end, HomeTimeout, function()
			if Utils.Any(flying, function(plane) return plane.IsDead end) then
				TestMap.Report("comes-home", false, "an aircraft was lost on its way home")
			elseif carrier.Location ~= CarrierCell then
				TestMap.Report("comes-home", false, "the ship left its place")
			else
				TestMap.Report("comes-home", true, "both aircraft went aboard, and the ship kept its place")
				onDone()
			end
		end, "an aircraft was still in the air")
	end)
end

-- They dropped bombs before they came home, so without new ones some hit would fail to come.
RunFliesAgain = function(onDone)
	carrier.Attack(tank, false, true)

	WhenAllFly("flies-again", function(flying)
		local same = Utils.All(flying, function(plane)
			return Utils.Any(planes, function(before) return before == plane end)
		end)

		if not same then
			TestMap.Report("flies-again", false, "other aircraft flew")
			return
		end

		WhenEachHits("flies-again", function()
			TestMap.Report("flies-again", true, "the same aircraft flew again, and each hit the tank")
			onDone()
		end)
	end)
end

-- The order to attack still stands.
RunReplaced = function(onDone)
	WhenAllFly("replaced", function(flying)
		local lostAt = DateTime.GameTime
		flying[1].Kill()

		TestMap.Poll(1, RespawnTicks + LaunchTimeout, function()
			return #PlanesOf(Tester) == CarrierPlanes
		end, function()
			local waited = DateTime.GameTime - lostAt
			local inTime = waited >= RespawnTicks
			TestMap.Report("replaced", inTime, "the next aircraft flew " .. waited .. " ticks after the loss")
			if inTime then
				onDone()
			end
		end, function()
			TestMap.Report("replaced", false, "the lost aircraft was never replaced")
		end)
	end)
end

-- A ship that leaves the world takes its aircraft out of it in any case, so it counts only that they were killed.
RunSinksAlong = function(onDone)
	local fell = 0
	Utils.Do(PlanesOf(Tester), function(plane)
		Trigger.OnKilled(plane, function() fell = fell + 1 end)
	end)

	carrier.Kill()

	Trigger.AfterDelay(SettleDelay, function()
		local passed = fell == CarrierPlanes and #PlanesOf(Tester) == 0
		TestMap.Report("sinks-along", passed, fell .. " of " .. CarrierPlanes .. " aircraft fell with the ship")
		if passed then
			onDone()
		end
	end)
end

RunChangesHands = function(onDone)
	local ship = Place("carrier", Tester, TakenCarrierCell)
	local target = Place("htnk", Enemy, TakenTankCell)
	TestMap.Look(TakenCarrierCell)

	local function FlyHome(flying)
		TestMap.WaitFor("changes-hands", function() return #PlanesOf(Enemy) == 0 end, HomeTimeout, function()
			if Utils.Any(flying, function(plane) return plane.IsDead end) then
				TestMap.Report("changes-hands", false, "an aircraft was lost on its way home")
			elseif ship.IsDead then
				TestMap.Report("changes-hands", false, "the ship sank")
			else
				TestMap.Report("changes-hands", true, "both aircraft changed hands and went aboard")
				onDone()
			end
		end, "an aircraft never went aboard the ship that had changed hands")
	end

	Trigger.AfterDelay(SettleDelay, function()
		ship.Attack(target, false, true)
		WhenAllFly("changes-hands", function(flying)
			-- A change of owner doesn't end what a unit does, so whoever takes one tells it to stop.
			ship.Owner = Enemy
			ship.Stop()

			Trigger.AfterDelay(SettleDelay, function()
				if Utils.Any(flying, function(plane) return plane.IsDead or plane.Owner ~= Enemy end) then
					TestMap.Report("changes-hands", false, "an aircraft didn't change hands with its ship")
				else
					FlyHome(flying)
				end
			end)
		end)
	end)
end

-- The launcher takes nothing but what is under water, so no aircraft would start if the submarine hadn't dived. The
-- first hit brings it up, where the destroyer's gun reaches it too, so only that hit counts.
RunHuntsSubmarine = function(onDone)
	local destroyer = Place("dest", Tester, DestroyerCell)
	local submarine = Place("sub", Enemy, SubmarineCell)
	TestMap.Look(DestroyerCell)

	local first
	Trigger.OnDamaged(submarine, function(_, attacker, damage)
		first = first or { By = attacker.Type, Damage = damage }
	end)

	Trigger.AfterDelay(DiveDelay, function()
		destroyer.Attack(submarine, false, true)

		TestMap.WaitFor("hunts-submarine", function() return first ~= nil end, BombTimeout, function()
			local bombed = first.By == "asw" and first.Damage == BombDamage
			TestMap.Report("hunts-submarine", bombed, "the first hit was a " .. first.By .. "'s and dealt " .. first.Damage)
			if bombed then
				onDone()
			end
		end, "nothing hit the submarine")
	end)
end

WorldLoaded = function()
	TestMap.Start("carrier", { "flies-all", "bombs", "comes-home", "flies-again", "replaced", "sinks-along",
		"changes-hands", "hunts-submarine" })

	WatchNumber({ "flies-all", "bombs", "comes-home", "flies-again", "replaced" })
	TestMap.RunInTurn({ RunFliesAll, RunBombs, RunComesHome, RunFliesAgain, RunReplaced, RunSinksAlong,
		RunChangesHands, RunHuntsSubmarine })
end
