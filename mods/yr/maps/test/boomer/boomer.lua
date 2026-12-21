--[[
   Regression test for the Yuri submarine and its cruise missile (bsub and cmisl): ordered to attack a ship, a
   Boomer fires torpedoes at it and launches no missile; ordered to attack a target on land, it launches a cruise
   missile whichever way its hull faces, rebuilt aboard a while after each launch. While its missile stands aboard
   the Boomer neither moves nor turns. A missile in flight is on its own: if the Boomer dies or changes owner it
   flies on as Tester's and hits, and an elite Boomer launches the elite missile.

   It plays itself. Run
     tools/testmaps/run_test_map.py boomer
   which starts the game on this map and prints the "TEST boomer" lines of the lua log.
   Tester owns the Boomers and Enemy the targets; each case places its own actors in a lane of its own:
     built-at-yard          the Yuri naval yard trains a Boomer for Tester, which is removed at once so it can't
                            stray into another lane;
     torpedoes-at-sea       ordered to attack a ship six cells off, it fires two torpedoes and no missile;
     missile-on-land        a missile hits a tank fourteen cells east while the Boomer still faces away from it;
     rebuilds               no new order: the rebuilt missile launches again at the same tank;
     holds-still            ordered to attack, then stopped and sent on the way it faces as its missile stands
                            aboard: it neither moves nor turns until the missile has left, then moves;
     killed-mid-flight      a Boomer killed once its missile is away leaves it flying on as Tester's;
     taken-mid-flight       Enemy takes a Boomer once its missile is away, which keeps its owner and hits;
     elite-missile          an elite Boomer's missile deals the elite weapon's damage, not a rookie's;
     torpedoes-at-hover-transport
                            a hover transport on the water takes two torpedoes and no missile;
     missile-at-hover-transport
                            the same Boomer launches a missile at a hover transport ashore, which hits it.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each lane as its case begins, so a run can also be watched.
]]

-- The map places the Yuri naval yard that trains the first case's Boomer, with the radar and power it needs.
-- luacheck: read globals Yard

-- Tester owns the Boomers this map places and trains, Enemy the ships and tanks they shoot at.
Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Where each case's Boomer stands and what it shoots at. A cell is on this isometric map only where its x is well
-- above its y, and water covers the cells from x 50 to x 65 between y 4 and y 45, with land east of it: a Boomer in
-- one of these lanes has water west of it and land east. Every case has a lane of its own, five rows or more apart:
-- a missile's blast can still graze the next lane's tank, so each case counts only its own Boomer's hits (RecordHits).
-- The tanks stand fourteen cells east of their Boomers, inside the missile's reach of eighteen cells and beyond its
-- minimum of three. The last two cases share a Boomer, and the lane between the yard's and the first torpedoes'.
TorpedoBoomerCell = CPos.New(54, 14)     -- on the water, six rows below the yard's own lane
TorpedoShipCell = CPos.New(60, 14)       -- six cells east of its Boomer and still on the water: inside 6c512
LandBoomerCell = CPos.New(58, 20)        -- missile-on-land and rebuilds share this Boomer and target
LandTankCell = CPos.New(72, 20)
HoldsStillBoomerCell = CPos.New(58, 26)
HoldsStillTankCell = CPos.New(72, 26)
HoldsStillGoalCell = CPos.New(54, 30)    -- four cells on the way a west-facing Boomer faces, on the water
KilledBoomerCell = CPos.New(58, 33)
KilledTankCell = CPos.New(72, 33)
TakenBoomerCell = CPos.New(58, 38)
TakenTankCell = CPos.New(72, 38)
EliteBoomerCell = CPos.New(58, 44)
EliteTankCell = CPos.New(72, 44)
TransportBoomerCell = CPos.New(57, 10)
AfloatTransportCell = CPos.New(63, 10)   -- six cells east of its Boomer and still on the water: inside 6c512
AshoreTransportCell = CPos.New(72, 10)

-- The damage of a rookie's missile on the heavy tank it lands on and of an elite's before its rank's firepower bonus.
-- Every target here has 10000 hit points, so none dies of one; anything else means the hit was not a missile's at all.
MissileDamage = 120
EliteMissileDamage = 360

-- What each torpedo deals to the ship it hits, and how many of them are waited for before torpedoes-at-sea judges its
-- lane: two shots are far more than any other lane can put into one actor.
TorpedoDamage = 70
TorpedoHits = 2

-- Two levels take a new unit from rookie to elite, which is what gives it the elite missile instead of this one.
EliteLevels = 2

-- A missile starts on its Boomer's hull and leaves it within seconds; no other lane stands this close to a Boomer, so
-- a missile found here is the one this case just launched.
LaunchRadius = WDist.FromCells(3)

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second after
-- it places them; a Boomer created with an attack order still holding has had its second to launch.
SettleDelay = DateTime.Seconds(1)

-- A missile flies about five seconds from launch to impact and a torpedo takes less, so thirty cover one flight with
-- room for the attack order to take hold before it is judged.
HitTimeout = DateTime.Seconds(30)

-- The place aboard is rebuilt five seconds after a launch, so forty-five leaves far more than enough of it for an
-- order still holding to launch again without any new one.
ReloadTimeout = DateTime.Seconds(45)

-- A launch is watched every tick rather than once a second, since a missile stands on the hull for only two seconds
-- before it flies; thirty seconds of ticks is far more than the five it takes to rebuild the place. Counted in ticks,
-- not seconds, by the poll that looks for the missile.
LaunchTimeout = DateTime.Seconds(30)

-- A missile that has left its hull would be a cell or two off within a tick, so ten seconds of looking for one leaves
-- no doubt; nothing here launches on its own.
LeaveTimeout = DateTime.Seconds(10)

-- Far longer than the rest of the missiles' time on the hull, so a Boomer that hasn't moved by then never will.
MoveTimeout = DateTime.Seconds(10)

-- The Boomer and the hits on its target that missile-on-land places and rebuilds goes on with: no new actors are
-- placed for the second case and no new order is given, since the attack order still holds when it begins.
LandBoomer = nil
LandHits = nil

-- The Boomer that fires torpedoes at the hover transport afloat and then a missile at the one ashore.
TransportBoomer = nil

-- A Boomer only fires when ordered, and these cases order every one they place.
CreateBoomer = function(cell, facing)
	local boomer = Actor.Create("bsub", true, { Owner = Tester, Location = cell, Facing = facing })
	boomer.Stance = "HoldFire"

	return boomer
end

-- A heavy tank as the target on land: it takes what a missile deals and never answers fire.
CreateTank = function(cell)
	local tank = Actor.Create("htnk", true, { Owner = Enemy, Location = cell, Facing = Angle.East })
	tank.Stance = "HoldFire"

	return tank
end

-- A destroyer as the target on the water: it takes what a torpedo deals and never answers fire.
CreateShip = function(cell)
	local ship = Actor.Create("dest", true, { Owner = Enemy, Location = cell, Facing = Angle.West })
	ship.Stance = "HoldFire"

	return ship
end

-- A hover transport, which goes over water and land alike. It has no weapon to hold fire with.
CreateTransport = function(cell)
	return Actor.Create("lcrf", true, { Owner = Enemy, Location = cell, Facing = Angle.West })
end

-- The damage of each hit an actor takes from its own case's Boomer, which isSource tells from any other attacker. A
-- missile's blast reaches about as far as the next lane, so a case counts no other lane's. A hit is credited to the
-- Boomer while it has the missile's owner, and to the missile itself once the Boomer has died or changed hands.
RecordHits = function(actor, isSource)
	local hits = { }
	Trigger.OnDamaged(actor, function(_, attacker, damage)
		if attacker ~= nil and isSource(attacker) then
			hits[#hits + 1] = damage
		end
	end)

	return hits
end

-- The usual source of a case's hits: its Boomer, which still has the missile's owner when the missile lands.
FromBoomer = function(boomer)
	return function(attacker) return attacker == boomer end
end

-- The missiles within LaunchRadius of a position, or none; a case remembers the position its Boomer stood in.
MissilesNear = function(position)
	return Map.ActorsInCircle(position, LaunchRadius, function(a) return a.Type == "cmisl" end)
end

-- Calls onLaunched with the first missile near the Boomer as soon as one appears there. It looks every tick, since a
-- missile is only beside its hull for seconds and a once-a-second look can miss it; LaunchTimeout of ticks without one
-- fails the case. The check remembers what it found so that onTrue can hand it on.
WhenLaunched = function(case, boomer, onLaunched)
	local found

	TestMap.Poll(1, LaunchTimeout, function()
		found = MissilesNear(boomer.CenterPosition)[1]

		return found ~= nil
	end, function()
		onLaunched(found)
	end, function()
		TestMap.Report(case, false, "no missile was launched")
	end)
end

-- Calls onAway once the missile's centre differs from where it stood when this was called, so it has left the hull and
-- flies. It looks every tick for the same reason; LeaveTimeout of ticks without one fails the case.
WhenAway = function(case, missile, onAway)
	local stood = missile.CenterPosition

	TestMap.Poll(1, LeaveTimeout, function() return missile.CenterPosition ~= stood end, function()
		onAway()
	end, function()
		TestMap.Report(case, false, "the missile never left the hull")
	end)
end

-- The first case checks that Tester can build a Boomer at all, through the yard's own queue as a player does. The unit
-- it trains is removed at once so that it cannot stray into one of the lanes below and be taken for another case's;
-- the camera looks at the yard rather than a lane, since no actor of its own is placed yet.
RunBuiltAtYard = function(onDone)
	local case = "built-at-yard"
	TestMap.Look(Yard.Location)

	TestMap.Train(Tester, "bsub", case, function(boomer)
		boomer.Destroy()

		TestMap.Report(case, true, "the Yuri naval yard built a Boomer")
		onDone()
	end)
end

-- Orders the Boomer to attack a vessel on the water, which its torpedoes alone may answer, and calls onHit once two of
-- them have hit it. A missile found beside the hull instead means the wrong weapon answered.
WhenTorpedoed = function(case, boomer, vessel, onHit)
	local hits = RecordHits(vessel, FromBoomer(boomer))

	Trigger.AfterDelay(SettleDelay, function()
		boomer.Attack(vessel, true, true)

		local launched

		TestMap.Poll(1, HitTimeout, function()
			launched = MissilesNear(boomer.CenterPosition)[1]

			return launched ~= nil or #hits >= TorpedoHits
		end, function()
			if launched ~= nil then
				TestMap.Report(case, false, "a missile was launched at it")
				return
			end

			if hits[1] ~= TorpedoDamage then
				TestMap.Report(case, false, "it took " .. hits[1] .. ", not a torpedo's damage")
				return
			end

			boomer.Stop()
			onHit(#hits)
		end, function()
			TestMap.Report(case, false, "only " .. #hits .. " torpedoes hit it")
		end)
	end)
end

-- The Boomer faces a ship six cells off, inside the torpedo's range of 6c512.
RunTorpedoesAtSea = function(onDone)
	local case = "torpedoes-at-sea"
	TestMap.Look(TorpedoBoomerCell)

	local boomer = CreateBoomer(TorpedoBoomerCell, Angle.East)
	WhenTorpedoed(case, boomer, CreateShip(TorpedoShipCell), function(count)
		TestMap.Report(case, true, count .. " torpedoes hit the ship and no missile was launched")
		onDone()
	end)
end

-- The Boomer faces west, away from its tank fourteen cells east, and nothing turns it round to launch: the missile must
-- hit while it still faces away. Its actors are kept in the globals rebuilds goes on with, since that case gives no new
-- order of its own and the attack ordered here is still holding when it begins.
RunMissileOnLand = function(onDone)
	local case = "missile-on-land"
	TestMap.Look(LandBoomerCell)

	LandBoomer = CreateBoomer(LandBoomerCell, Angle.West)
	local tank = CreateTank(LandTankCell)
	LandHits = RecordHits(tank, FromBoomer(LandBoomer))

	Trigger.AfterDelay(SettleDelay, function()
		local faced = LandBoomer.Facing

		LandBoomer.Attack(tank, true, true)

		WhenLaunched(case, LandBoomer, function()
			TestMap.WaitFor(case, function() return #LandHits >= 1 end, HitTimeout, function()
				if LandHits[1] ~= MissileDamage then
					TestMap.Report(case, false, "the tank took " .. LandHits[1] .. ", not a missile's damage")
				elseif LandBoomer.Facing ~= faced then
					TestMap.Report(case, false, "the Boomer turned towards the tank")
				else
					TestMap.Report(case, true, "a missile hit the tank while the Boomer still faced away")
					onDone()
				end
			end, "no missile hit the tank")
		end)
	end)
end

-- No new actors and no new order: the place aboard was rebuilt five seconds after the launch, so the order still
-- holding launches again for the same tank. This is the last of the two cases to use this Boomer, so it is stopped
-- before the verdict hands on: one left ordered to attack would go on launching for the rest of the run.
RunRebuilds = function(onDone)
	local case = "rebuilds"
	TestMap.Look(LandBoomerCell)

	TestMap.WaitFor(case, function() return #LandHits >= 2 end, ReloadTimeout, function()
		if LandHits[2] ~= MissileDamage then
			TestMap.Report(case, false, "the second hit dealt " .. LandHits[2])
		else
			TestMap.Report(case, true, "the rebuilt missile launched and hit too")
			LandBoomer.Stop()
			onDone()
		end
	end, "no second missile hit the tank")
end

-- Ordered to attack, then stopped as soon as its missile is seen on the hull and sent on the way it faces: while the
-- missile rests and tilts there the Boomer can neither move nor turn, and once it has flown the Boomer moves as
-- ordered. The world ticks every activity before it looks, so a Boomer freed in the tick its missile leaves would stir
-- in that same tick; it looks every tick, and the Boomer must first stir in a later one.
RunHoldsStill = function(onDone)
	local case = "holds-still"
	TestMap.Look(HoldsStillBoomerCell)

	local boomer = CreateBoomer(HoldsStillBoomerCell, Angle.West)
	local target = CreateTank(HoldsStillTankCell)

	Trigger.AfterDelay(SettleDelay, function()
		boomer.Attack(target, true, true)

		WhenLaunched(case, boomer, function(missile)
			local stood = boomer.CenterPosition
			local faced = boomer.Facing
			local deck = missile.CenterPosition

			-- The tick the missile left the hull, or nil while it still stands there.
			local left

			boomer.Stop()
			boomer.Move(HoldsStillGoalCell)

			TestMap.Poll(1, MoveTimeout, function()
				-- A missile that has left is not read again: it dies when it lands.
				if left == nil and missile.CenterPosition ~= deck then
					left = DateTime.GameTime
				end

				return boomer.CenterPosition ~= stood or boomer.Facing ~= faced
			end, function()
				if left == nil then
					TestMap.Report(case, false, "the Boomer moved while its missile stood on the hull")
				elseif left == DateTime.GameTime then
					TestMap.Report(case, false, "the Boomer moved in the tick its missile left")
				else
					TestMap.Report(case, true, "the Boomer held still until its missile had left, then moved")
					onDone()
				end
			end, function()
				TestMap.Report(case, false, "the Boomer never moved once its missile had left")
			end)
		end)
	end)
end

-- Killed once its missile is away: a missile in flight is on its own, so it still flies as Tester's and lands where the
-- tank stood. The kill waits for WhenAway, since one killed while loaded leaves none behind.
RunKilledMidFlight = function(onDone)
	local case = "killed-mid-flight"
	TestMap.Look(KilledBoomerCell)

	local boomer = CreateBoomer(KilledBoomerCell, Angle.West)
	local target = CreateTank(KilledTankCell)
	-- Once the Boomer is dead the hit is credited to its missile, the one this case watches leave.
	local launched
	local hits = RecordHits(target, function(attacker) return attacker == launched end)

	Trigger.AfterDelay(SettleDelay, function()
		boomer.Attack(target, true, true)

		WhenLaunched(case, boomer, function(missile)
			launched = missile
			WhenAway(case, missile, function()
				boomer.Kill()

				TestMap.WaitFor(case, function() return #hits >= 1 end, HitTimeout, function()
					if hits[1] ~= MissileDamage then
						TestMap.Report(case, false, "the missile hit for " .. hits[1])
					else
						TestMap.Report(case, true, "the missile flew on and hit after the Boomer was killed")
						onDone()
					end
				end, "no missile hit the tank")
			end)
		end)
	end)
end

-- Enemy takes a Boomer once its missile is away, as a controller takes a unit: the change reaches the Boomer and not
-- the missile already in the air, which keeps flying as Tester's. Its owner is read a tick later, once the change has
-- settled, and the Boomer, now Enemy's, is removed once the verdict is in.
RunTakenMidFlight = function(onDone)
	local case = "taken-mid-flight"
	TestMap.Look(TakenBoomerCell)

	local boomer = CreateBoomer(TakenBoomerCell, Angle.West)
	local target = CreateTank(TakenTankCell)
	-- Once the Boomer has changed hands the hit is credited to its missile, the one this case watches leave.
	local launched
	local hits = RecordHits(target, function(attacker) return attacker == launched end)

	Trigger.AfterDelay(SettleDelay, function()
		boomer.Attack(target, true, true)

		WhenLaunched(case, boomer, function(missile)
			launched = missile
			WhenAway(case, missile, function()
				boomer.Owner = Enemy

				Trigger.AfterDelay(1, function()
					-- The change of owner reset the Boomer's stance, and the next case's Boomer is in its torpedoes'
					-- reach.
					boomer.Stance = "HoldFire"
					if missile.Owner ~= Tester then
						TestMap.Report(case, false, "the missile in flight changed hands")
						return
					end

					TestMap.WaitFor(case, function() return #hits >= 1 end, HitTimeout, function()
						TestMap.Report(case, true, "the missile kept its owner and hit")
						boomer.Destroy()
						onDone()
					end, "no missile hit the tank")
				end)
			end)
		end)
	end)
end

-- The Boomer gets the two levels that make it elite before its order to attack, so the missile it launches deals the
-- elite weapon's damage; a rookie's hit would be three times less. It is stopped once the verdict is in, since nothing
-- after it needs its order.
RunEliteMissile = function(onDone)
	local case = "elite-missile"
	TestMap.Look(EliteBoomerCell)

	local boomer = CreateBoomer(EliteBoomerCell, Angle.West)
	local target = CreateTank(EliteTankCell)
	local hits = RecordHits(target, FromBoomer(boomer))

	Trigger.AfterDelay(SettleDelay, function()
		boomer.GiveLevels(EliteLevels, true)
		boomer.Attack(target, true, true)

		WhenLaunched(case, boomer, function()
			TestMap.WaitFor(case, function() return #hits >= 1 end, HitTimeout, function()
				if hits[1] < EliteMissileDamage then
					TestMap.Report(case, false, "an elite Boomer's missile dealt " .. table.concat(hits, ", "))
				else
					TestMap.Report(case, true, "an elite Boomer's missile dealt " .. hits[1])
					boomer.Stop()
					onDone()
				end
			end, "no missile hit the tank")
		end)
	end)
end

-- A hover transport on the water is a ship to the Boomer, as any other there.
RunTorpedoesAtHoverTransport = function(onDone)
	local case = "torpedoes-at-hover-transport"
	TestMap.Look(TransportBoomerCell)

	TransportBoomer = CreateBoomer(TransportBoomerCell, Angle.East)
	local transport = CreateTransport(AfloatTransportCell)
	WhenTorpedoed(case, TransportBoomer, transport, function(count)
		transport.Destroy()
		TestMap.Report(case, true, count .. " torpedoes hit the hover transport afloat and no missile was launched")
		onDone()
	end)
end

-- Ashore it is a vehicle, which no torpedo reaches and a missile does. The Boomer is the last case's, in the same lane.
RunMissileAtHoverTransport = function(onDone)
	local case = "missile-at-hover-transport"
	TestMap.Look(AshoreTransportCell)

	local transport = CreateTransport(AshoreTransportCell)
	local hits = RecordHits(transport, FromBoomer(TransportBoomer))

	Trigger.AfterDelay(SettleDelay, function()
		TransportBoomer.Attack(transport, true, true)

		WhenLaunched(case, TransportBoomer, function()
			TransportBoomer.Stop()
			TestMap.WaitFor(case, function() return #hits >= 1 end, HitTimeout, function()
				if hits[1] ~= MissileDamage then
					TestMap.Report(case, false, "the transport took " .. hits[1] .. ", not a missile's damage")
				else
					TestMap.Report(case, true, "a missile hit the hover transport ashore")
					onDone()
				end
			end, "no missile hit the transport")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("boomer", { "built-at-yard", "torpedoes-at-sea", "missile-on-land", "rebuilds", "holds-still",
		"killed-mid-flight", "taken-mid-flight", "elite-missile", "torpedoes-at-hover-transport",
		"missile-at-hover-transport" })

	TestMap.RunInTurn({ RunBuiltAtYard, RunTorpedoesAtSea, RunMissileOnLand, RunRebuilds, RunHoldsStill,
		RunKilledMidFlight, RunTakenMidFlight, RunEliteMissile, RunTorpedoesAtHoverTransport,
		RunMissileAtHoverTransport })
end
