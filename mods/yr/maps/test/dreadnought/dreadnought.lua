--[[
   Regression test for the Soviet missile ship and its missile (dred and dmisl): ordered to attack, a dreadnought
   launches one missile per shot of its launcher weapon, each from a place of its own on the ship's deck where it
   rests and tilts up for two seconds before flying an arc to where the target stood at launch and dealing its
   weapon's damage there; a place that launched is rebuilt some seconds later, so an order left holding launches
   again. The ship does not turn towards what it shoots at: both missiles hit while it still faces away. A missile
   aboard goes down with its ship, one killed while loaded leaving none behind, and a missile in flight can be shot
   down by anti-air, bursting in the air without harming anything below it.

   It plays itself. Run
     tools/testmaps/run_test_map.py dreadnought
   which starts the game on this map and prints the "TEST dreadnought" lines of the lua log.
   Tester owns the ships and Enemy the targets and the flak track; each case places its own actors in a lane of its
   own:
     two-places            ordered to attack a tank fourteen cells east while facing away from it, so both missiles
                           stand on the deck together at two different places;
     omni                  both those missiles deal exactly what the rookie weapon does and the ship never turned;
     reloads               no new order: the rebuilt places launch again for the same;
     holds-still           ordered to attack, then stopped and sent on the way it faces as its two missiles stand
                           on the deck: it neither moves nor turns until they have left, then moves;
     sunk-aboard           a ship killed while loaded leaves no missile behind where it stood;
     shot-down             a flak track beyond the target brings one down in the air, which harms nothing below.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at the first lane, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Where each case's ship stands. A cell is on this isometric map only where its x is well above its y, and water
-- covers the cells from x 50 to x 65 between y 4 and y 45, with land east of it. Every case has a lane of its own:
-- the rows apart keep one case's actors out of another's blast.
BurstDredCell = CPos.New(58, 10)        -- two-places, omni and reloads share this ship and target
SunkDredCell = CPos.New(58, 22)         -- nothing else in this lane: only the sunken ship's side
ShotDownDredCell = CPos.New(58, 34)
HoldsStillDredCell = CPos.New(58, 40)

-- Fourteen cells east of each ship, on land: well inside its range and beyond its minimum, so only the missile's
-- own arc decides whether it lands there. The flak track stands four cells beyond its lane's target, so its twelve
-- cells' reach leaves out a missile resting on the deck, eighteen cells away, and takes in one that has flown six.
BurstTargetCell = CPos.New(72, 10)
ShotDownTargetCell = CPos.New(72, 34)
HoldsStillTargetCell = CPos.New(72, 40)
FlakCell = CPos.New(76, 34)

-- Where holds-still sends its ship as its missiles stand on the deck: four cells on the way it faces, on the water,
-- so a ship free to move would set off at once, without a turn first.
HoldsStillGoalCell = CPos.New(54, 44)

-- The map's rules fix a rookie missile at exactly this much damage on a heavy tank it lands on, and every tank here
-- has 10000 hit points, so none of them dies of one; anything else means the hit was not a missile's at all.
MissileDamage = 100

-- A missile starts on its ship's deck and leaves it within seconds; no other lane stands this close to a ship, so
-- a missile found here is the one this case just launched.
LaunchRadius = WDist.FromCells(3)

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second
-- after it places them; a ship created loaded has had its second to be loaded.
SettleDelay = DateTime.Seconds(1)

-- A missile flies about five seconds from launch to impact, so thirty cover one flight with room for the attack
-- order to take hold and for both shots of the burst to come away.
HitTimeout = DateTime.Seconds(30)

-- A ship rebuilds a place it launched from in six seconds, so forty-five also cover the reload of both places.
ReloadTimeout = DateTime.Seconds(45)

-- A launch is watched every tick rather than once a second, since a missile stands on its deck for only two seconds
-- before it flies; thirty seconds of ticks is far more than the six it takes to rebuild a place. Counted in ticks,
-- not seconds, by the poll that looks for the missile.
LaunchTimeout = DateTime.Seconds(30)

-- A missile the sunken ship let go of would be beside where it stood within a tick, so five seconds of looking for
-- one leaves no doubt; nothing here launches on its own.
AboardWatch = DateTime.Seconds(5)

-- How long shot-down watches its target stay unharmed once the missile is brought down: twice a whole flight, so a
-- missile whose flight or warheads outlived it would have hit the target by then.
UnharmedWatch = DateTime.Seconds(10)

-- Far longer than the rest of the missiles' time on the deck, so a ship that hasn't moved by then never will.
MoveTimeout = DateTime.Seconds(10)

-- A ship only fires when ordered, and these cases order every one they place.
CreateDreadnought = function(cell, facing)
	local ship = Actor.Create("dred", true, { Owner = Tester, Location = cell, Facing = facing })
	ship.Stance = "HoldFire"

	return ship
end

-- A heavy tank as the target: it takes what a missile deals and never answers fire.
CreateTank = function(cell)
	local tank = Actor.Create("htnk", true, { Owner = Enemy, Location = cell, Facing = Angle.East })
	tank.Stance = "HoldFire"

	return tank
end

-- The damage of each hit an actor takes from a dreadnought's missile. A missile's damage is credited to its ship
-- while that ship stands under the missile's owner, and to the missile itself otherwise, so both types are kept.
RecordHits = function(actor)
	local hits = { }
	Trigger.OnDamaged(actor, function(_, attacker, damage)
		if attacker ~= nil and (attacker.Type == "dred" or attacker.Type == "dmisl") then
			hits[#hits + 1] = damage
		end
	end)

	return hits
end

-- True when two positions are no further apart than the distance, leaving out their heights.
HorizontallyWithin = function(a, b, distance)
	local dx = a.X - b.X
	local dy = a.Y - b.Y

	return dx * dx + dy * dy <= distance.Length * distance.Length
end

-- The missiles within LaunchRadius of a position, or none; a case remembers the position its ship stood in.
MissilesNear = function(position)
	return Map.ActorsInCircle(position, LaunchRadius, function(a) return a.Type == "dmisl" end)
end

-- Calls onLaunched with the missiles as soon as count of them appear near the ship. It looks every tick, since a
-- missile is only beside its ship for seconds and a once-a-second look can miss it; LaunchTimeout of ticks without
-- enough fails the case. The check remembers what it found so that onTrue can hand it on.
WhenLaunched = function(case, ship, count, onLaunched)
	local found

	TestMap.Poll(1, LaunchTimeout, function()
		found = MissilesNear(ship.CenterPosition)

		return #found >= count
	end, function()
		onLaunched(found)
	end, function()
		if #found == 0 then
			TestMap.Report(case, false, "no missile was launched")
		else
			TestMap.Report(case, false, "only one missile was launched")
		end
	end)
end

-- The first case places the ship and target the next two share, orders the attack and waits for both missiles of
-- the burst. They stand on the deck together for a while before they fly, so it passes once two stand there apart:
-- each came from a place of its own.
RunTwoPlaces = function(onDone)
	local ship = CreateDreadnought(BurstDredCell, Angle.West)
	local target = CreateTank(BurstTargetCell)
	local hits = RecordHits(target)

	Trigger.AfterDelay(SettleDelay, function()
		ship.Attack(target, true, true)

		WhenLaunched("two-places", ship, 2, function(missiles)
			if missiles[1].CenterPosition ~= missiles[2].CenterPosition then
				TestMap.Report("two-places", true, "two missiles stood on the deck at two places")
				onDone(ship, hits)
			else
				TestMap.Report("two-places", false, "both missiles stood at the same place")
			end
		end)
	end)
end

-- Both of those missiles fly at a target fourteen cells east while the ship faces west, away from it: nothing turns
-- it towards what it shoots at. Each hit must be exactly what the rookie weapon deals, or one was not a missile's.
RunOmni = function(ship, hits, onDone)
	TestMap.WaitFor("omni", function() return #hits >= 2 end, HitTimeout, function()
		if hits[1] == MissileDamage and hits[2] == MissileDamage and ship.Facing == Angle.West then
			TestMap.Report("omni", true, "both missiles hit while the ship still faced away")
			onDone()
		elseif ship.Facing ~= Angle.West then
			TestMap.Report("omni", false, "the ship turned towards its target")
		else
			TestMap.Report("omni", false, "the hits dealt " .. hits[1] .. " and " .. hits[2])
		end
	end, "the missiles didn't both hit the target")
end

-- No new order: the attack still holds, so the rebuilt places launch again for the same. This is the last of the
-- three cases to use this ship, so it is stopped before the verdict hands on: a ship left ordered to attack would
-- go on launching for the rest of the run.
RunReloads = function(ship, hits, onDone)
	TestMap.WaitFor("reloads", function() return #hits >= 4 end, ReloadTimeout, function()
		if hits[3] == MissileDamage and hits[4] == MissileDamage then
			TestMap.Report("reloads", true, "both places were rebuilt and launched again")
			ship.Stop()
			onDone()
		else
			TestMap.Report("reloads", false, "the third and fourth hits dealt " .. hits[3] .. " and " .. hits[4])
		end
	end, "the ship didn't launch again")
end

-- Ordered to attack, then stopped as soon as its two missiles are seen on the deck and sent on the way it faces:
-- while they rest and tilt there the ship can neither move nor turn, and once both have flown it moves as ordered.
-- The world ticks every activity before it looks, so a ship freed in the tick its last missile leaves would stir in
-- that same tick; it looks every tick, and the ship must first stir in a later one. It runs before shot-down, whose
-- flak track would otherwise fire at this lane's missiles.
RunHoldsStill = function(onDone)
	local ship = CreateDreadnought(HoldsStillDredCell, Angle.West)
	local target = CreateTank(HoldsStillTargetCell)

	Trigger.AfterDelay(SettleDelay, function()
		ship.Attack(target, true, true)

		WhenLaunched("holds-still", ship, 2, function(missiles)
			local stood = ship.CenterPosition
			local faced = ship.Facing
			local decks = { }
			local left = { }
			for i, missile in ipairs(missiles) do
				decks[i] = missile.CenterPosition
			end

			-- The tick the last missile left the deck, or nil while one still stands there.
			local function LastLeft()
				local last = 0
				for i = 1, #missiles do
					if left[i] == nil then
						return nil
					end

					last = math.max(last, left[i])
				end

				return last
			end

			ship.Stop()
			ship.Move(HoldsStillGoalCell)

			TestMap.Poll(1, MoveTimeout, function()
				-- A missile that has left is not read again: it dies when it lands.
				for i, missile in ipairs(missiles) do
					if left[i] == nil and missile.CenterPosition ~= decks[i] then
						left[i] = DateTime.GameTime
					end
				end

				return ship.CenterPosition ~= stood or ship.Facing ~= faced
			end, function()
				local last = LastLeft()
				if last == nil then
					TestMap.Report("holds-still", false, "the ship moved while a missile stood on the deck")
				elseif last == DateTime.GameTime then
					TestMap.Report("holds-still", false, "the ship moved in the tick its last missile left")
				else
					TestMap.Report("holds-still", true, "the ship held still until its missiles had left the deck, then moved")
					onDone()
				end
			end, function()
				TestMap.Report("holds-still", false, "the ship never moved once its missiles had left")
			end)
		end)
	end)
end

-- Killed while both missiles are still aboard: they go down with it, so nothing appears where it stood. The
-- position is remembered before the kill, since a dead actor's own centre cannot be trusted afterwards.
RunSunkAboard = function(onDone)
	local ship = CreateDreadnought(SunkDredCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		local stood = ship.CenterPosition
		ship.Kill()

		TestMap.Poll(DateTime.Seconds(1), AboardWatch, function() return #MissilesNear(stood) > 0 end, function()
			TestMap.Report("sunk-aboard", false, "a missile left the sunken ship")
		end, function()
			TestMap.Report("sunk-aboard", true, "no missile left the sunken ship")
			onDone()
		end)
	end)
end

-- The last case: a flak track four cells beyond the target brings the missile down as it flies. The ship is stopped
-- as soon as its first missile stands on the deck, so the burst's second shot never comes; the track keeps its own
-- stance, since it has to fire at a missile in flight without an order. The missile must die to the track, away
-- from its ship's deck and above the ground, and the target must stay unharmed after it.
RunShotDown = function()
	local ship = CreateDreadnought(ShotDownDredCell, Angle.East)
	local target = CreateTank(ShotDownTargetCell)
	local hits = RecordHits(target)

	Actor.Create("htk", true, { Owner = Enemy, Location = FlakCell, Facing = Angle.West })

	Trigger.AfterDelay(SettleDelay, function()
		ship.Attack(target, true, true)

		WhenLaunched("shot-down", ship, 1, function(missiles)
			local missile = missiles[1]
			local deck = ship.CenterPosition
			local diedAt, killer

			ship.Stop()

			Trigger.OnKilled(missile, function(victim, by)
				diedAt = victim.CenterPosition
				killer = by
			end)

			TestMap.WaitFor("shot-down", function() return diedAt ~= nil or #hits >= 1 end, HitTimeout, function()
				if diedAt == nil then
					TestMap.Report("shot-down", false, "the missile hit the target: nothing brought it down")
				elseif killer == nil or killer.Type ~= "htk" then
					TestMap.Report("shot-down", false, "something other than the flak track killed the missile")
				elseif HorizontallyWithin(diedAt, deck, LaunchRadius) then
					TestMap.Report("shot-down", false, "the missile was brought down on the deck, not in flight")
				elseif diedAt.Z <= 0 then
					TestMap.Report("shot-down", false, "the missile came down on the ground, not in the air")
				else
					Trigger.AfterDelay(UnharmedWatch, function()
						if #hits == 0 then
							TestMap.Report("shot-down", true,
								"the flak track brought the missile down in the air and the target is unharmed")
						else
							TestMap.Report("shot-down", false, "the target was hit after the missile was brought down")
						end
					end)
				end
			end, "the flak track never brought the missile down")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("dreadnought", { "two-places", "omni", "reloads", "holds-still", "sunk-aboard", "shot-down" })

	TestMap.Look(BurstDredCell)

	RunTwoPlaces(function(ship, hits)
		RunOmni(ship, hits, function()
			RunReloads(ship, hits, function()
				RunHoldsStill(function()
					RunSunkAboard(function()
						RunShotDown()
					end)
				end)
			end)
		end)
	end)
end
