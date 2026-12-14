--[[
   Regression test for the V3 rocket launcher and its rocket (v3 and v3rocket): ordered to attack, a launcher turns
   to face its target and launches the one rocket it carries, which flies an arc and deals its weapon's damage where
   the target stood at launch; the launcher rebuilds that rocket some seconds later, so an order left holding
   launches again. A rocket aboard belongs to the launcher: killed, the launcher takes it along, and captured, the
   next rocket is the new owner's. A rocket in flight keeps its owner whatever becomes of its launcher.

   It plays itself. Run
     tools/testmaps/run_test_map.py v3
   which starts the game on this map and prints the "TEST v3" lines of the lua log.
   Tester owns the launchers and Enemy the targets unless a case says otherwise; each case places its own actors in a
   lane of its own:
     faces                ordered to attack a tank twelve cells east while facing away from it, the launcher
                          turns to face it before its rocket leaves;
     launches             that rocket deals exactly what the rookie weapon does where the target stood;
     reloads              no new order: the attack still holds and the rebuilt rocket hits for the same;
     elite                at the top rank, the next hit is far more than twice the rookie figure, so it came
                          from the elite weapon;
     holds-still          ordered to attack, then stopped and sent on towards its target as its rocket stands on
                          it: it neither moves nor turns until the tick after the rocket has left, then moves;
     killed-aboard        a launcher killed while loaded leaves no rocket behind where it stood;
     killed-after-launch  its launcher killed once its rocket is away: the rocket still hits;
     captured-aboard      Enemy takes a loaded launcher and shoots with it, so its next rocket is Enemy's;
     in-flight-owner      Enemy takes the launcher after the launch: the rocket in flight stays Tester's and
                          hits;
     target-gone          the target killed once the rocket is away: it still lands where the target stood, on
                          a witness tank one cell off;
     target-moved         the mover ordered off that cell as the rocket flies: the rocket lands where it was,
                          not where it went.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The
   camera looks at the first lane, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Where each case's launcher stands. A cell is on this isometric map only where its x is well above its y, and
-- every case has a lane of its own: the rows apart keep one case's actors out of another's blast, and the lanes at
-- x 90 stand thirty cells east of the ones at x 60.
LaunchesLauncherCell = CPos.New(60, 10)         -- launches, reloads and elite share this launcher and target
KilledAboardCell = CPos.New(60, 20)             -- nothing else in this lane: only the dead launcher's side
KilledAfterLauncherCell = CPos.New(60, 30)
CapturedLauncherCell = CPos.New(60, 40)
InFlightLauncherCell = CPos.New(90, 30)
TargetGoneLauncherCell = CPos.New(90, 20)
TargetMovedLauncherCell = CPos.New(90, 10)
HoldsStillLauncherCell = CPos.New(90, 40)

-- Twelve cells east of each launcher: well inside its range in these rules, so only the rocket's own arc decides
-- whether it lands there. The witness tanks stand one cell beside their lane's target, which is as far as a
-- rocket's blast reaches.
LaunchesTargetCell = CPos.New(72, 10)
KilledAfterTargetCell = CPos.New(72, 30)
CapturedBaitCell = CPos.New(72, 40)             -- Tester's own tank: the captured launcher has something to shoot
InFlightTargetCell = CPos.New(102, 30)
TargetGoneTargetCell = CPos.New(102, 20)
TargetGoneWitnessCell = CPos.New(102, 19)
TargetMovedMoverCell = CPos.New(102, 10)
TargetMovedWitnessCell = CPos.New(102, 9)
HoldsStillTargetCell = CPos.New(102, 40)

-- Where the mover is sent as its rocket flies: eight cells on, far enough that neither tank is within a blast of
-- the cell the rocket lands in.
TargetMovedGoalCell = CPos.New(110, 10)

-- Where holds-still sends its launcher as its rocket stands on it: six cells on towards the target it faces, so a
-- launcher free to move would set off at once, without a turn first, and still stop six cells short of the blast.
HoldsStillGoalCell = CPos.New(96, 40)

-- The map's rules fix the rookie rocket at exactly this much damage on a tank it lands on, and every tank here has
-- 10000 hit points, so none of them dies of one; the elite weapon deals three times as much before the rank's
-- firepower bonus, which no rookie hit reaches even with that bonus added.
RookieDamage = 100

-- A rocket starts on its launcher's side and leaves it within seconds; no other lane stands this close to a
-- launcher, so a rocket found here is the one this case just launched.
LaunchRadius = WDist.FromCells(3)

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second
-- after it places them; a launcher created loaded has had its second to be loaded.
SettleDelay = DateTime.Seconds(1)

-- A rocket flies about four seconds from launch to impact, so thirty cover one flight with room for the attack
-- order to take hold and the launcher to turn towards its target.
HitTimeout = DateTime.Seconds(30)

-- Launchers rebuild a rocket in six seconds, so forty-five also cover the reload of the second and third rockets.
ReloadTimeout = DateTime.Seconds(45)

-- A launch is watched every tick rather than once a second, since a rocket leaves its launcher's side within
-- seconds; thirty seconds of ticks is far more than the six it takes to rebuild one. Counted in ticks, not
-- seconds, by the poll that looks for the rocket.
LaunchTimeout = DateTime.Seconds(30)

-- A rocket the dead launcher let go of would be beside where it stood within a tick, so five seconds of looking
-- for one leaves no doubt; nothing here launches on its own.
AboardWatch = DateTime.Seconds(5)

-- Far longer than the rest of the rocket's time on the launcher, so a launcher that hasn't moved by then never will.
MoveTimeout = DateTime.Seconds(10)

-- A launcher only fires when ordered, and these cases order every one of them. Each one starts facing north-west,
-- away from its target, so it has to turn round to face it before it launches.
CreateLauncher = function(owner, cell)
	local launcher = Actor.Create("v3", true, { Owner = owner, Location = cell, Facing = Angle.NorthWest })
	launcher.Stance = "HoldFire"

	return launcher
end

-- Each target stands twelve cells east of its launcher as the cells are numbered, which this isometric map draws
-- to the south-east, so this is the facing a launcher turns to before it launches.
TowardsTarget = Angle.SouthEast

-- A heavy tank as the target: it takes what a rocket deals and never answers fire.
CreateTank = function(owner, cell)
	local tank = Actor.Create("htnk", true, { Owner = owner, Location = cell, Facing = Angle.East })
	tank.Stance = "HoldFire"

	return tank
end

-- The damage of each hit an actor takes from a V3's rocket. Only those count: in target-gone the dead target's own
-- explosion could reach the witness beside it. A rocket's damage is credited to its launcher while that launcher
-- stands under the rocket's owner, and to the rocket itself otherwise, so both types are kept.
RecordHits = function(actor)
	local hits = { }
	Trigger.OnDamaged(actor, function(_, attacker, damage)
		if attacker ~= nil and (attacker.Type == "v3" or attacker.Type == "v3rocket") then
			hits[#hits + 1] = damage
		end
	end)

	return hits
end

-- The rockets within LaunchRadius of a position, or none; a case remembers the position its launcher stood in.
RocketsNear = function(position)
	return Map.ActorsInCircle(position, LaunchRadius, function(a) return a.Type == "v3rocket" end)
end

-- The first rocket near an actor, or nil once it has flown off.
RocketNear = function(actor)
	return RocketsNear(actor.CenterPosition)[1]
end

-- Calls onLaunched with the rocket as soon as one appears near the launcher. It looks every tick, since a rocket is
-- only beside its launcher for seconds and a once-a-second look can miss it; LaunchTimeout of ticks without one
-- fails the case. The check remembers the rocket it found so that onTrue can hand it on.
WhenLaunched = function(case, launcher, onLaunched)
	local rocket

	TestMap.Poll(1, LaunchTimeout, function()
		rocket = RocketNear(launcher)

		return rocket ~= nil
	end, function()
		onLaunched(rocket)
	end, function()
		TestMap.Report(case, false, "no rocket was launched")
	end)
end

-- The first case places the launcher and target the next three share and orders the attack; the launcher starts
-- facing away and must face the target before its rocket leaves, as the original's does.
RunFaces = function(onDone)
	local launcher = CreateLauncher(Tester, LaunchesLauncherCell)
	local target = CreateTank(Enemy, LaunchesTargetCell)
	local hits = RecordHits(target)

	Trigger.AfterDelay(SettleDelay, function()
		launcher.Attack(target, true, true)

		WhenLaunched("faces", launcher, function()
			if launcher.Facing == TowardsTarget then
				TestMap.Report("faces", true, "the launcher turned to face its target before it launched")
				onDone(launcher, hits)
			else
				TestMap.Report("faces", false, "the launcher launched facing " .. launcher.Facing.Angle)
			end
		end)
	end)
end

-- That first rocket deals exactly what the rookie weapon deals; anything else means the hit was not a V3's at all.
RunLaunches = function(hits, onDone)
	TestMap.WaitFor("launches", function() return #hits >= 1 end, HitTimeout, function()
		if hits[1] == RookieDamage then
			TestMap.Report("launches", true, "one rocket dealt " .. hits[1])
			onDone()
		else
			TestMap.Report("launches", false, "the first hit dealt " .. hits[1])
		end
	end, "no rocket hit the target")
end

-- No new order: the attack order still holds, so the launcher rebuilds its rocket and launches again for the same.
RunReloads = function(hits, onDone)
	TestMap.WaitFor("reloads", function() return #hits >= 2 end, ReloadTimeout, function()
		if hits[2] == RookieDamage then
			TestMap.Report("reloads", true, "the second rocket dealt " .. hits[2])
			onDone()
		else
			TestMap.Report("reloads", false, "the second hit dealt " .. hits[2])
		end
	end, "no second rocket was launched")
end

-- The top rank: the next hit comes from the elite weapon, which deals far more than twice what the rookie one does.
-- This is the last of the four cases to use this launcher, so it is stopped before the verdict hands on: a launcher
-- left ordered to attack would go on launching for the rest of the run.
RunElite = function(launcher, hits, onDone)
	-- Veteran, then elite.
	launcher.GiveLevels(2, true)

	TestMap.WaitFor("elite", function() return #hits >= 3 end, ReloadTimeout, function()
		if hits[3] > 2 * RookieDamage then
			TestMap.Report("elite", true, "the third rocket dealt " .. hits[3])
			launcher.Stop()
			onDone()
		else
			TestMap.Report("elite", false, "the third hit dealt " .. hits[3])
		end
	end, "no third rocket was launched")
end

-- Ordered to attack, then stopped as soon as its rocket is seen on it and sent on towards its target: while the
-- rocket rests and tilts there the launcher can neither move nor turn, and once the rocket has flown it moves as
-- ordered. The world ticks every activity before it looks, so a launcher freed in the tick its rocket leaves would
-- stir in that same tick; it looks every tick, and the launcher must first stir in a later one.
RunHoldsStill = function(onDone)
	local launcher = CreateLauncher(Tester, HoldsStillLauncherCell)
	local target = CreateTank(Enemy, HoldsStillTargetCell)

	Trigger.AfterDelay(SettleDelay, function()
		launcher.Attack(target, true, true)

		WhenLaunched("holds-still", launcher, function(rocket)
			local stood = launcher.CenterPosition
			local faced = launcher.Facing
			local rail = rocket.CenterPosition
			local left

			launcher.Stop()
			launcher.Move(HoldsStillGoalCell)

			TestMap.Poll(1, MoveTimeout, function()
				if left == nil and rocket.CenterPosition ~= rail then
					left = DateTime.GameTime
				end

				return launcher.CenterPosition ~= stood or launcher.Facing ~= faced
			end, function()
				if left == nil then
					TestMap.Report("holds-still", false, "the launcher moved while its rocket stood on it")
				elseif left == DateTime.GameTime then
					TestMap.Report("holds-still", false, "the launcher moved in the tick its rocket left")
				else
					TestMap.Report("holds-still", true, "the launcher held still until its rocket had left, then moved")
					onDone()
				end
			end, function()
				TestMap.Report("holds-still", false, "the launcher never moved once its rocket had left")
			end)
		end)
	end)
end

-- Killed while its rocket is still aboard: the rocket goes with it, so nothing appears where it stood. The position
-- is remembered before the kill, since a dead actor's own centre cannot be trusted afterwards.
RunKilledAboard = function(onDone)
	local launcher = CreateLauncher(Tester, KilledAboardCell)

	Trigger.AfterDelay(SettleDelay, function()
		local stood = launcher.CenterPosition
		launcher.Kill()

		TestMap.Poll(DateTime.Seconds(1), AboardWatch, function() return #RocketsNear(stood) > 0 end, function()
			TestMap.Report("killed-aboard", false, "a rocket left the dead launcher")
		end, function()
			TestMap.Report("killed-aboard", true, "no rocket left the dead launcher")
			onDone()
		end)
	end)
end

-- Killed once its rocket is away: a rocket in flight is on its own, so it still lands where the target stood.
RunKilledAfterLaunch = function(onDone)
	local launcher = CreateLauncher(Tester, KilledAfterLauncherCell)
	local target = CreateTank(Enemy, KilledAfterTargetCell)
	local hits = RecordHits(target)

	Trigger.AfterDelay(SettleDelay, function()
		launcher.Attack(target, true, true)

		WhenLaunched("killed-after-launch", launcher, function()
			launcher.Kill()

			TestMap.WaitFor("killed-after-launch", function() return #hits >= 1 end, HitTimeout, function()
				TestMap.Report("killed-after-launch", true, "the rocket hit after its launcher died")
				onDone()
			end, "no rocket hit the target")
		end)
	end)
end

-- Enemy takes a loaded launcher, so the next rocket it launches is Enemy's; the bait is Tester's own tank, which
-- Enemy can shoot at without any of Tester's other actors. A change of owner reaches the actor only at the end of
-- the tick, so the order waits out SettleDelay after it and the stance is set again there: an attack must be ordered
-- from the new owner's stance and not from the one the launcher had under Tester.
RunCapturedAboard = function(onDone)
	local launcher = CreateLauncher(Tester, CapturedLauncherCell)
	local bait = CreateTank(Tester, CapturedBaitCell)

	Trigger.AfterDelay(SettleDelay, function()
		launcher.Owner = Enemy

		Trigger.AfterDelay(SettleDelay, function()
			launcher.Stance = "HoldFire"
			launcher.Attack(bait, true, true)

			WhenLaunched("captured-aboard", launcher, function(rocket)
				if rocket.Owner == Enemy then
					TestMap.Report("captured-aboard", true, "the captured launcher's rocket is Enemy's")
					launcher.Stop()
					onDone()
				else
					TestMap.Report("captured-aboard", false, "the rocket belongs to " .. rocket.Owner.Name)
				end
			end)
		end)
	end)
end

-- The launcher changes hands after its rocket is away: the change reaches the launcher and not the rocket already in
-- the air, which keeps flying as Tester's. Its owner is read a tick later, once the change has settled.
RunInFlightOwner = function(onDone)
	local launcher = CreateLauncher(Tester, InFlightLauncherCell)
	local target = CreateTank(Enemy, InFlightTargetCell)
	local hits = RecordHits(target)

	Trigger.AfterDelay(SettleDelay, function()
		launcher.Attack(target, true, true)

		WhenLaunched("in-flight-owner", launcher, function(rocket)
			launcher.Owner = Enemy

			Trigger.AfterDelay(1, function()
				if rocket.Owner ~= Tester then
					TestMap.Report("in-flight-owner", false, "the rocket in flight changed hands")
					return
				end

				TestMap.WaitFor("in-flight-owner", function() return #hits >= 1 end, HitTimeout, function()
					TestMap.Report("in-flight-owner", true, "the rocket kept its owner and hit")
					launcher.Stop()
					onDone()
				end, "no rocket hit the target")
			end)
		end)
	end)
end

-- The target is killed once its rocket is away: the damage lands where the target stood at launch, not wherever the
-- launcher can find now, so it falls on the witness tank one cell off instead. Only a V3's or its rocket's own hit
-- counts here, since the dead target's explosion would reach that witness too.
RunTargetGone = function(onDone)
	local launcher = CreateLauncher(Tester, TargetGoneLauncherCell)
	local target = CreateTank(Enemy, TargetGoneTargetCell)
	local witness = CreateTank(Enemy, TargetGoneWitnessCell)
	local hits = RecordHits(witness)

	Trigger.AfterDelay(SettleDelay, function()
		launcher.Attack(target, true, true)

		WhenLaunched("target-gone", launcher, function()
			target.Kill()

			TestMap.WaitFor("target-gone", function() return #hits >= 1 end, HitTimeout, function()
				TestMap.Report("target-gone", true, "the rocket landed where its dead target stood")
				launcher.Stop()
				onDone()
			end, "no rocket came down on the witness beside the target")
		end)
	end)
end

-- The mover is ordered off the cell as its rocket flies: the damage lands where it stood at launch and not where it
-- walked to. The last case, so nothing follows it; a hit on the mover itself would mean the rocket followed it.
RunTargetMoved = function()
	local launcher = CreateLauncher(Tester, TargetMovedLauncherCell)
	local mover = CreateTank(Enemy, TargetMovedMoverCell)
	local witness = CreateTank(Enemy, TargetMovedWitnessCell)
	local moverHits = RecordHits(mover)
	local witnessHits = RecordHits(witness)

	Trigger.AfterDelay(SettleDelay, function()
		launcher.Attack(mover, true, true)

		WhenLaunched("target-moved", launcher, function()
			mover.Move(TargetMovedGoalCell)

			TestMap.WaitFor("target-moved", function() return #witnessHits >= 1 or #moverHits >= 1 end, HitTimeout, function()
				if #moverHits == 0 then
					TestMap.Report("target-moved", true, "the rocket landed where the mover was")
				else
					TestMap.Report("target-moved", false, "the rocket followed the mover")
				end
			end, "no rocket came down on the witness beside the mover")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("v3", { "faces", "launches", "reloads", "elite", "holds-still", "killed-aboard",
		"killed-after-launch", "captured-aboard", "in-flight-owner", "target-gone", "target-moved" })

	TestMap.Look(LaunchesLauncherCell)

	RunFaces(function(launcher, hits)
		RunLaunches(hits, function()
			RunReloads(hits, function()
				RunElite(launcher, hits, function()
					RunHoldsStill(function()
						RunKilledAboard(function()
							RunKilledAfterLaunch(function()
								RunCapturedAboard(function()
									RunInFlightOwner(function()
										RunTargetGone(function()
											RunTargetMoved()
										end)
									end)
								end)
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end
