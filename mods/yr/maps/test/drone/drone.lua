--[[
   Regression test for the terror drone (dron): it kills a soldier with one bite, and it leaps into an enemy vehicle
   and rides in it, hitting it from inside until the vehicle dies, the drone is killed, or the two are no longer
   enemies.

   It plays itself. Run
     tools/testmaps/run_test_map.py drone
   which starts the game on this map and prints the "TEST drone" lines of the lua log.
   Tester owns the drones and Enemy the rest unless a case says otherwise; each case places its own actors in a lane
   of its own:
     soldier-dies           ordered at an elite GI, the drone kills it with one bite and stands on its cell;
     rides-and-hits         ordered at a heavy tank, it goes inside, and the tank takes HitDamage from it every
                            HitGap ticks;
     kills-and-goes-on      the tank it kills lets it out unharmed, and it leaps at a second tank of its own accord;
     host-killed            a tank it rides in, killed by the script, takes it along: it never comes back out;
     depot-repair-kills     a tank it rides in, sent to Enemy's service depot, has it killed by the depot's repair;
     elite-heal-keeps       an elite tank it rides in heals itself and keeps it inside;
     changes-sides          a tank it rides in, handed to Tester, lets it out beside itself;
     changes-sides-aboard   one that is aboard Enemy's transport when the transport is handed to Tester keeps it until
                            the transport unloads, and then lets it out beside itself;
     aboard-no-damage       a tank it rides in takes no hit while aboard a transport, and the countdown to its
                            next hit waits until the tank is out;
     transport-destroyed    a tank it rides in dies with the transport it is aboard, and the drone with it;
     second-drone-ignores   a second drone ordered at a tank the first rides in leaves it alone, and goes into a
                            free one;
     host-moves             a tank that drives off as the drone leaps still takes it in;
     host-dies              a tank killed as the drone lands on it leaves the drone free on the ground;
     order-during-leap      a drone ordered elsewhere as it leaps lands, goes there and leaves the tank alone, and
                            a second drone can then go in;
     husk-cell              a tank that leaves a unit on its cell when the drone kills it lets the drone out beside
                            the cell;
     no-free-cell           one with every cell around it held as well kills the drone;
     never-building         a drone left to pick its own targets passes over a building and a tank that keeps drones
                            out, and leaps at a heavy tank brought in after them;
     owner-defeated         a drone of Doomed's, a third side, dies inside Enemy's tank when Doomed is defeated,
                            nothing comes out, and another drone can then get in;
     parachute-out-of-reach a tank under its parachute is out of a drone's reach until it has landed;
     held-keeps-order       a drone held as it is ordered at a soldier keeps the order: it leaves him alone while
                            held, and bites him once let go;
     held-before-entry      one held as it lands on a tank stays out while held, and once let go leaps after the tank,
                            which has driven off meanwhile, and goes in.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's lane as it starts, so a run can also be watched.

   The map's rules and weapons fix the numbers the cases check: a heavy tank's health, a drone's hit and its rate. A
   vehicle that leaves a unit on its cell when it dies stands in for one that leaves a husk, which no ground vehicle
   here does. Unlike the other test maps, this one keeps the engine's conquest rules, which kill the units of a side
   that is defeated, as owner-defeated's is; each side owns a power plant well below the lanes, so that none is
   defeated for owning nothing.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Doomed = Player.GetPlayer("Doomed")

-- Every case has a lane of its own: its drone stands on the lane's cell and the rest a few cells east of it. The
-- lanes stand eight rows or twenty columns apart, far beyond the three cells a drone looks for targets in, and every
-- vehicle here holds its fire, so no case reaches another's actors. A cell is on this isometric map only where its x
-- is well above its y and their sum stays well below 144.
SoldierDiesLane = CPos.New(20, 6)
RidesAndHitsLane = CPos.New(40, 6)
KillsAndGoesOnLane = CPos.New(60, 6)
HostKilledLane = CPos.New(80, 6)
DepotRepairKillsLane = CPos.New(100, 6)
EliteHealKeepsLane = CPos.New(28, 14)
ChangesSidesLane = CPos.New(48, 14)
ChangesSidesAboardLane = CPos.New(68, 14)
AboardNoDamageLane = CPos.New(88, 14)
TransportDestroyedLane = CPos.New(108, 14)
SecondDroneIgnoresLane = CPos.New(36, 22)
HostMovesLane = CPos.New(56, 22)
HostDiesLane = CPos.New(76, 22)
OrderDuringLeapLane = CPos.New(96, 22)
HuskCellLane = CPos.New(44, 30)
NoFreeCellLane = CPos.New(64, 30)
NeverBuildingLane = CPos.New(84, 30)
OwnerDefeatedLane = CPos.New(52, 38)
ParachuteOutOfReachLane = CPos.New(72, 38)
HeldKeepsOrderLane = CPos.New(92, 38)
HeldBeforeEntryLane = CPos.New(104, 30)

-- Where a lane's first target stands: two cells east of its drone, inside the three cells the drone leaps.
TargetOffset = CVec.New(2, 0)

-- Where a lane's service depot has its corner: clear of the drone and the tank, which drives round to its dock.
DepotOffset = CVec.New(5, -1)

-- Where a lane's transport stands: three rows below the tank, which drives into it.
TransportOffset = CVec.New(2, 3)

-- What this map's weapons make a ride deal: HitDamage every HitGap ticks, so twenty hits kill a heavy tank.
HitDamage = 100
HitGap = 25

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second
-- after it places them.
SettleDelay = DateTime.Seconds(1)

-- Twenty hits a second apart kill a heavy tank; forty seconds also cover the leap and a drive to a depot.
KillTimeout = DateTime.Seconds(40)

-- Long enough for several hits, or for a drone that would leap to have leapt.
HoldDelay = DateTime.Seconds(5)

-- A drone let out comes back into the world in the tick its vehicle dies or changes hands, or in the one after.
ReleaseTimeout = DateTime.Seconds(3)

-- A tank drives the three cells into its transport, and a transport unloads it, within a few seconds.
BoardTimeout = DateTime.Seconds(10)

-- A drone of Tester's, facing east towards its lane's targets, which leaps only when ordered.
CreateDrone = function(cell)
	return CreateHoldingFire("dron", Tester, cell)
end

-- Calls onOut once the drone is back in the world, looking every tick; fails the case if it isn't within
-- ReleaseTimeout. The check runs in the first tick it is out, before it can move.
WhenOut = function(case, drone, onOut)
	TestMap.Poll(1, ReleaseTimeout, function() return drone.IsInWorld end, onOut, function()
		TestMap.Report(case, false, "the drone never came out")
	end)
end

-- True when two cells touch, along a side or at a corner.
Adjacent = function(a, b)
	return math.max(math.abs(a.X - b.X), math.abs(a.Y - b.Y)) == 1
end

-- Passes the case with detail if the drone stands beside the tank, and fails it with both cells otherwise.
ReportBeside = function(case, drone, tank, onDone, detail)
	local at, by = drone.Location, tank.Location
	if Adjacent(at, by) then
		TestMap.Report(case, true, detail)
		onDone()
	else
		local cells = at.X .. "," .. at.Y .. ", not beside the tank on " .. by.X .. "," .. by.Y
		TestMap.Report(case, false, "the drone came out on " .. cells)
	end
end

-- Orders the tank into the transport and calls onAboard in the tick it has left the world, looking every tick.
WhenAboard = function(case, tank, transport, onAboard)
	tank.EnterTransport(transport)
	TestMap.Poll(1, BoardTimeout, function() return not tank.IsInWorld end, onAboard, function()
		TestMap.Report(case, false, "the tank never boarded the transport")
	end)
end

-- Has the transport unload and calls onUnloaded in the tick the tank is back in the world, looking every tick.
WhenUnloaded = function(case, tank, transport, onUnloaded)
	transport.UnloadPassengers()
	TestMap.Poll(1, BoardTimeout, function() return tank.IsInWorld end, onUnloaded, function()
		TestMap.Report(case, false, "the transport never unloaded the tank")
	end)
end

-- A soldier the drone leaps at dies of the one bite, even an elite one, whose rank shields him from part of every
-- hit, and the drone stands on the soldier's cell, which is kept beforehand because a dead soldier has none.
RunSoldierDies = function(onDone)
	local case = "soldier-dies"
	TestMap.Look(SoldierDiesLane)

	local cell = SoldierDiesLane + TargetOffset
	local drone = CreateDrone(SoldierDiesLane)
	local soldier = CreateHoldingFire("e1", Enemy, cell)
	soldier.GiveLevels(soldier.MaxLevel, true)
	local hits = RecordHits(soldier, drone)

	Trigger.AfterDelay(SettleDelay, function()
		if soldier.Level ~= soldier.MaxLevel then
			TestMap.Report(case, false, "the soldier isn't elite, so the case shows nothing")
			return
		end

		drone.Attack(soldier, true, true)

		TestMap.WaitFor(case, function() return soldier.IsDead end, LeapTimeout, function()
			if #hits ~= 1 then
				TestMap.Report(case, false, "the soldier took " .. #hits .. " bites")
			elseif drone.Location ~= cell then
				local at = drone.Location
				TestMap.Report(case, false, "the drone stands on " .. at.X .. "," .. at.Y .. ", not the soldier's cell")
			else
				TestMap.Report(case, true, "one bite killed the soldier, and the drone stands on its cell")
				onDone()
			end
		end, "the soldier never died")
	end)
end

-- A tank the drone leaps at takes it in and loses health to it at the weapon's rate: three hits, each of the map's
-- damage and a reload apart. The tank is strong enough to outlast them.
RunRidesAndHits = function(onDone)
	local case = "rides-and-hits"
	TestMap.Look(RidesAndHitsLane)

	local drone = CreateDrone(RidesAndHitsLane)
	local tank = CreateHoldingFire("htnk", Enemy, RidesAndHitsLane + TargetOffset)
	local hits = RecordHits(tank, drone)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			TestMap.WaitFor(case, function() return #hits >= 3 end, DateTime.Seconds(5), function()
				for i = 1, 3 do
					local gap = i > 1 and hits[i].Tick - hits[i - 1].Tick or HitGap
					if hits[i].Damage ~= HitDamage then
						TestMap.Report(case, false, "hit " .. i .. " dealt " .. hits[i].Damage)
						return
					elseif gap ~= HitGap then
						TestMap.Report(case, false, "hit " .. i .. " came " .. gap .. " ticks after the one before")
						return
					end
				end

				TestMap.Report(case, true, "three hits of " .. HitDamage .. ", " .. HitGap .. " ticks apart")
				onDone()
			end, "the tank took fewer than three hits from the drone")
		end)
	end)
end

-- A drone that kills its tank comes out unharmed and, left to pick its own targets, goes into the next tank in reach.
-- The second tank stands out of the drone's reach at first and in it once the drone is out on the first tank's cell.
RunKillsAndGoesOn = function(onDone)
	local case = "kills-and-goes-on"
	TestMap.Look(KillsAndGoesOnLane)

	local drone = Actor.Create("dron", true, { Owner = Tester, Location = KillsAndGoesOnLane, Facing = Angle.East })
	local first = CreateHoldingFire("htnk", Enemy, KillsAndGoesOnLane + TargetOffset)
	local second = CreateHoldingFire("htnk", Enemy, KillsAndGoesOnLane + TargetOffset + TargetOffset)
	local hits = RecordHits(second, drone)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(first, true, true)

		TestMap.WaitFor(case, function() return first.IsDead end, KillTimeout, function()
			WhenOut(case, drone, function()
				if drone.Health < drone.MaxHealth then
					TestMap.Report(case, false, "the drone came out with " .. drone.Health .. " of " .. drone.MaxHealth)
					return
				end

				TestMap.WaitFor(case, function() return #hits > 0 end, LeapTimeout, function()
					TestMap.Report(case, true, "the drone came out unharmed and went on into the second tank")
					onDone()
				end, "the drone never went on into the second tank")
			end)
		end, "the drone never killed the first tank")
	end)
end

-- A tank killed with the drone inside takes the drone along: the drone dies, and never comes back into the world.
RunHostKilled = function(onDone)
	local case = "host-killed"
	TestMap.Look(HostKilledLane)

	local drone = CreateDrone(HostKilledLane)
	local tank = CreateHoldingFire("htnk", Enemy, HostKilledLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			-- From here on, the drone joins the world again only if the tank lets it out.
			local cameOut = false
			Trigger.OnAddedToWorld(drone, function() cameOut = true end)
			tank.Kill()

			Trigger.AfterDelay(ReleaseTimeout, function()
				if cameOut then
					TestMap.Report(case, false, "the drone came out of the dead tank")
				elseif not drone.IsDead then
					TestMap.Report(case, false, "the drone outlived the tank")
				else
					TestMap.Report(case, true, "the drone died with the tank")
					onDone()
				end
			end)
		end)
	end)
end

-- A tank sent to its side's service depot with the drone inside has the drone killed by the depot's repair, a heal
-- from someone other than the tank and the drone. The tank goes once the drone has hurt it: a depot sends an unhurt
-- vehicle away.
RunDepotRepairKills = function(onDone)
	local case = "depot-repair-kills"
	TestMap.Look(DepotRepairKillsLane)

	local drone = CreateDrone(DepotRepairKillsLane)
	local tank = CreateHoldingFire("htnk", Enemy, DepotRepairKillsLane + TargetOffset)
	local depot = Actor.Create("gadept", true, { Owner = Enemy, Location = DepotRepairKillsLane + DepotOffset })
	local hits = RecordHits(tank, drone)
	local killer
	Trigger.OnKilled(drone, function(_, by) killer = by end)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		TestMap.WaitFor(case, function() return #hits > 0 end, LeapTimeout, function()
			tank.OrderRepair(depot)

			TestMap.WaitFor(case, function() return drone.IsDead end, KillTimeout, function()
				if killer == depot then
					TestMap.Report(case, true, "the depot's repair killed the drone")
					onDone()
				else
					TestMap.Report(case, false, "the drone was killed by " .. (killer and killer.Type or "no one"))
				end
			end, "the drone outlived the tank's stay at the depot")
		end, "the drone never hit the tank")
	end)
end

-- An elite tank heals itself with the drone inside and keeps it: unlike a depot's repair, the tank's own healing leaves
-- the drone alone. This map's elite heavy tanks heal every second, even while they are being hit.
RunEliteHealKeeps = function(onDone)
	local case = "elite-heal-keeps"
	TestMap.Look(EliteHealKeepsLane)

	local drone = CreateDrone(EliteHealKeepsLane)
	local tank = CreateHoldingFire("htnk", Enemy, EliteHealKeepsLane + TargetOffset)
	tank.GiveLevels(2, true)
	local heals = 0
	Trigger.OnDamaged(tank, function(_, attacker, damage)
		if attacker == tank and damage < 0 then
			heals = heals + 1
		end
	end)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			TestMap.WaitFor(case, function() return heals >= 3 end, HoldDelay, function()
				if IsInside(drone) then
					TestMap.Report(case, true, "the tank healed itself " .. heals .. " times and kept the drone inside")
					onDone()
				else
					local where = drone.IsDead and "dead" or "out of the tank"
					TestMap.Report(case, false, "the drone is " .. where .. " after the tank's own heals")
				end
			end, "the elite tank healed itself fewer than three times")
		end)
	end)
end

-- A tank handed to the drone's side lets the drone out on a free cell beside it: the two are no longer enemies.
RunChangesSides = function(onDone)
	local case = "changes-sides"
	TestMap.Look(ChangesSidesLane)

	local drone = CreateDrone(ChangesSidesLane)
	local tank = CreateHoldingFire("htnk", Enemy, ChangesSidesLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			tank.Owner = Tester

			WhenOut(case, drone, function()
				ReportBeside(case, drone, tank, onDone, "the drone came out beside the tank once it was Tester's")
			end)
		end)
	end)
end

-- A tank aboard a transport that is handed to the drone's side changes sides with it, but keeps the drone while it
-- is aboard, and lets the drone out beside itself once the transport unloads it.
RunChangesSidesAboard = function(onDone)
	local case = "changes-sides-aboard"
	local passed = "the drone stayed in the tank while it was aboard, and came out beside it once it was unloaded"
	TestMap.Look(ChangesSidesAboardLane)

	local drone = CreateDrone(ChangesSidesAboardLane)
	local tank = CreateHoldingFire("htnk", Enemy, ChangesSidesAboardLane + TargetOffset)
	local transport = Actor.Create("sapc", true, { Owner = Enemy, Location = ChangesSidesAboardLane + TransportOffset })

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			WhenAboard(case, tank, transport, function()
				transport.Owner = Tester

				Trigger.AfterDelay(HoldDelay, function()
					if tank.Owner ~= Tester then
						TestMap.Report(case, false, "the tank aboard stayed Enemy's when its transport changed sides")
					elseif not IsInside(drone) then
						TestMap.Report(case, false, "the drone came out while the tank was aboard")
					else
						WhenUnloaded(case, tank, transport, function()
							WhenOut(case, drone, function()
								ReportBeside(case, drone, tank, onDone, passed)
							end)
						end)
					end
				end)
			end)
		end)
	end)
end

-- A tank aboard a transport takes no hits from the drone inside it, and the drone's countdown to its next hit waits:
-- the ticks before boarding and after unloading add up to one gap. A tank out of the world can't be hit anyway, so
-- only that timing tells whether the countdown waits or runs on aboard.
RunAboardNoDamage = function(onDone)
	local case = "aboard-no-damage"
	TestMap.Look(AboardNoDamageLane)

	local drone = CreateDrone(AboardNoDamageLane)
	local tank = CreateHoldingFire("htnk", Enemy, AboardNoDamageLane + TargetOffset)
	local transport = Actor.Create("sapc", true, { Owner = Enemy, Location = AboardNoDamageLane + TransportOffset })
	local hits = RecordHits(tank, drone)

	-- What is wrong with the first hit after unloading, if anything. The helpers notice the tank leave or rejoin the
	-- world in the tick it does or the one after, hence the slack. A countdown that ran on aboard would be off by the
	-- time aboard beyond a whole number of gaps, so a time aboard within a tick more than the slack of such a number
	-- would show nothing.
	local slack = 2
	local mistimed = function(lastHit, boardedAt, unloadedAt, nextHit)
		local aboard = (unloadedAt - boardedAt) % HitGap
		if aboard <= slack + 1 or aboard >= HitGap - slack - 1 then
			return "the tank was aboard too near a whole number of hit gaps, so the case shows nothing"
		end

		local expected = HitGap - (boardedAt - lastHit)
		if math.abs(nextHit - unloadedAt - expected) > slack then
			return "the first hit after unloading came " .. nextHit - unloadedAt .. " ticks after it, not " .. expected
		end
	end

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			TestMap.WaitFor(case, function() return #hits > 0 end, HoldDelay, function()
				WhenAboard(case, tank, transport, function()
					local boardedAt = DateTime.GameTime
					local boarded = #hits

					Trigger.AfterDelay(HoldDelay, function()
						if #hits > boarded then
							TestMap.Report(case, false, #hits - boarded .. " hits landed while the tank was aboard")
							return
						end

						WhenUnloaded(case, tank, transport, function()
							local unloadedAt = DateTime.GameTime
							TestMap.WaitFor(case, function() return #hits > boarded end, HoldDelay, function()
								local lastHit, nextHit = hits[boarded].Tick, hits[boarded + 1].Tick
								local failure = mistimed(lastHit, boardedAt, unloadedAt, nextHit)
								if not IsInside(drone) then
									TestMap.Report(case, false, "the drone left the tank once it was unloaded")
								elseif failure then
									TestMap.Report(case, false, failure)
								else
									TestMap.Report(case, true, "no hit aboard; the countdown resumed where it stopped")
									onDone()
								end
							end, "the drone never hit the tank again once it was unloaded")
						end)
					end)
				end)
			end, "the drone never hit the tank")
		end)
	end)
end

-- A tank aboard a transport that dies dies with it, out of the world, and takes the drone inside it along.
RunTransportDestroyed = function(onDone)
	local case = "transport-destroyed"
	TestMap.Look(TransportDestroyedLane)

	local drone = CreateDrone(TransportDestroyedLane)
	local tank = CreateHoldingFire("htnk", Enemy, TransportDestroyedLane + TargetOffset)
	local transport = Actor.Create("sapc", true, { Owner = Enemy, Location = TransportDestroyedLane + TransportOffset })

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			WhenAboard(case, tank, transport, function()
				transport.Kill()

				Trigger.AfterDelay(ReleaseTimeout, function()
					if not tank.IsDead then
						TestMap.Report(case, false, "the tank survived its transport")
					elseif not drone.IsDead then
						TestMap.Report(case, false, "the drone outlived the tank")
					else
						TestMap.Report(case, true, "the transport's death killed the tank and the drone inside it")
						onDone()
					end
				end)
			end)
		end)
	end)
end

-- A tank one drone rides loses the target type drones look for, so a second drone ordered at it leaves it alone: once
-- the first is inside, nothing but the target type keeps the second off. The second stands five cells south of the
-- tank, beyond the three cells a drone leaps and looks for targets in, so that only the order could send it to the
-- ridden tank. A free tank brought in afterwards shows that the second drone does go into one it may enter.
RunSecondDroneIgnores = function(onDone)
	local case = "second-drone-ignores"
	TestMap.Look(SecondDroneIgnoresLane)

	local drone = CreateDrone(SecondDroneIgnoresLane)
	local tank = CreateHoldingFire("htnk", Enemy, SecondDroneIgnoresLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			local cell = SecondDroneIgnoresLane + CVec.New(2, 5)
			local second = Actor.Create("dron", true, { Owner = Tester, Location = cell, Facing = Angle.North })
			local hits = RecordHits(tank, second)

			Trigger.AfterDelay(SettleDelay, function()
				second.Attack(tank)

				Trigger.AfterDelay(HoldDelay, function()
					if #hits > 0 then
						TestMap.Report(case, false, "the second drone hit the ridden tank")
						return
					end

					if not (second.IsInWorld and second.Location == cell) then
						TestMap.Report(case, false, "the second drone left its cell")
						return
					end

					CreateHoldingFire("htnk", Enemy, cell + CVec.New(2, 0))
					WhenInside(case, second, function()
						TestMap.Report(case, true, "the second drone left the ridden tank alone and went into a free one")
						onDone()
					end, "the second drone never went into the free tank")
				end)
			end)
		end)
	end)
end

-- A tank that drives off as the drone leaps at it still takes the drone in: the leap follows the tank, though it
-- lands the drone on the cell the tank left, and the drone goes in from there. The tank sets off as the leap starts,
-- already facing its way, and leaves its cell before the drone, which leaps slowly here, lands.
RunHostMoves = function(onDone)
	local case = "host-moves"
	TestMap.Look(HostMovesLane)

	local drone = CreateDrone(HostMovesLane)
	local tank = CreateHoldingFire("htnk", Enemy, HostMovesLane + TargetOffset, Angle.SouthEast)
	local hits = RecordHits(tank, drone)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenLeaping(case, drone, function()
			tank.Move(HostMovesLane + CVec.New(8, 0))

			-- The drone takes the cell the tank was on as the leap started once it lands.
			TestMap.Poll(1, LeapTimeout, function() return drone.Location ~= HostMovesLane end, function()
				if tank.Location == drone.Location then
					TestMap.Report(case, false, "the tank was still on its cell when the drone landed")
					return
				end

				WhenInside(case, drone, function()
					TestMap.WaitFor(case, function() return #hits > 0 end, DateTime.Seconds(3), function()
						TestMap.Report(case, true, "the tank that drove off as the drone leapt took it in")
						onDone()
					end, "the drone went in but never hit the tank")
				end)
			end, function() TestMap.Report(case, false, "the drone never landed") end)
		end)
	end)
end

-- A tank killed as the drone lands on it leaves the drone on the ground, free: the leap has attacked by then, but the
-- drone goes in only once it has finished landing, and a dead tank takes nothing in. The tank dies in the tick the
-- drone takes its cell.
RunHostDies = function(onDone)
	local case = "host-dies"
	TestMap.Look(HostDiesLane)

	local drone = CreateDrone(HostDiesLane)
	local tank = CreateHoldingFire("htnk", Enemy, HostDiesLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		TestMap.Poll(1, LeapTimeout, function() return drone.Location == tank.Location end, function()
			tank.Kill()

			Trigger.AfterDelay(HoldDelay, function()
				if drone.IsDead then
					TestMap.Report(case, false, "the drone died")
				elseif not drone.IsInWorld then
					TestMap.Report(case, false, "the drone went into the dead tank")
				else
					TestMap.Report(case, true, "the drone stayed on the ground, free")
					onDone()
				end
			end)
		end, function() TestMap.Report(case, false, "the drone never landed") end)
	end)
end

-- An order given while the drone leaps cancels its attack, though not the leap, which still attacks as it lands: the
-- drone must then obey the order rather than go in, as a player who gave it expects. A script's move waits for the
-- order before it to end, so the attack is dropped first, as a player's order drops it. The tank is then free for
-- another drone, as a leap's claim on its target ends with the leap.
RunOrderDuringLeap = function(onDone)
	local case = "order-during-leap"
	TestMap.Look(OrderDuringLeapLane)

	local goal = OrderDuringLeapLane + CVec.New(0, 3)
	local drone = CreateDrone(OrderDuringLeapLane)
	local tank = CreateHoldingFire("htnk", Enemy, OrderDuringLeapLane + TargetOffset)
	local hits = RecordHits(tank, drone)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenLeaping(case, drone, function()
			drone.Stop()
			drone.Move(goal)

			TestMap.WaitFor(case, function() return drone.IsInWorld and drone.Location == goal end,
				DateTime.Seconds(10), function()
					if #hits > 0 then
						TestMap.Report(case, false, "the drone hit the tank " .. #hits .. " times")
						return
					end

					-- On the cell the first drone leapt from, which it has left.
					local second = CreateDrone(OrderDuringLeapLane)
					Trigger.AfterDelay(SettleDelay, function()
						second.Attack(tank, true, true)

						WhenInside(case, second, function()
							TestMap.Report(case, true, "the drone went where ordered and left the tank alone, and a "
								.. "second drone went into the tank")
							onDone()
						end, "the second drone never went in: the first drone's leap still kept the tank")
					end)
				end, "the drone never reached the cell it was ordered to")
		end)
	end)
end

-- A drone that kills its tank comes out on the tank's cell, but this tank leaves a unit there, as a husk would, so the
-- drone comes out beside it. The unit takes the cell as the tank dies, a tick before the drone comes back.
RunHuskCell = function(onDone)
	local case = "husk-cell"
	TestMap.Look(HuskCellLane)

	local drone = CreateDrone(HuskCellLane)
	local tank = CreateHoldingFire("ttnk", Enemy, HuskCellLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			local tankCell = tank.Location
			local cameOut
			Trigger.OnAddedToWorld(drone, function() cameOut = drone.Location end)

			TestMap.WaitFor(case, function() return cameOut ~= nil end, KillTimeout, function()
				if cameOut == tankCell then
					TestMap.Report(case, false, "the drone came out on the dead tank's cell")
				elseif not Adjacent(cameOut, tankCell) then
					TestMap.Report(case, false, "the drone came out on " .. cameOut.X .. "," .. cameOut.Y ..
						", not beside the dead tank's cell")
				else
					TestMap.Report(case, true, "the drone came out beside the cell its tank left a unit on")
					onDone()
				end
			end, "the drone never came out of the dead tank")
		end)
	end)
end

-- As husk-cell, but with every cell around the tank held as well, the drone has nowhere to come out and dies with the
-- tank it killed. The ring goes up once the drone is inside, so that nothing is in the way of its leap.
RunNoFreeCell = function(onDone)
	local case = "no-free-cell"
	TestMap.Look(NoFreeCellLane)

	local drone = CreateDrone(NoFreeCellLane)
	local tank = CreateHoldingFire("ttnk", Enemy, NoFreeCellLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			local tankCell = tank.Location

			for dx = -1, 1 do
				for dy = -1, 1 do
					if dx ~= 0 or dy ~= 0 then
						CreateHoldingFire("mtnk", Tester, tankCell + CVec.New(dx, dy))
					end
				end
			end

			TestMap.WaitFor(case, function() return tank.IsDead end, KillTimeout, function()
				Trigger.AfterDelay(ReleaseTimeout, function()
					if drone.IsDead then
						TestMap.Report(case, true, "with no free cell, the drone died")
						onDone()
					else
						local where = drone.Location
						TestMap.Report(case, false, "the drone survived on " .. where.X .. "," .. where.Y)
					end
				end)
			end, "the drone never killed the tank")
		end)
	end)
end

-- A drone that picks its own targets leaps only at soldiers and at vehicles it may enter, so it leaves a building and
-- a tank that keeps drones out alone. A heavy tank brought in afterwards shows that it does pick what it may enter.
RunNeverBuilding = function(onDone)
	local case = "never-building"
	TestMap.Look(NeverBuildingLane)

	local drone = Actor.Create("dron", true, { Owner = Tester, Location = NeverBuildingLane, Facing = Angle.East })

	-- The plant's centre is a cell and a half from the drone, well inside the three cells the drone looks for targets
	-- in, so that only the rules can keep the drone off it.
	local plant = Actor.Create("napowr", true, { Owner = Enemy, Location = NeverBuildingLane + CVec.New(-1, 1) })
	local unenterable = CreateHoldingFire("mtnk", Enemy, NeverBuildingLane + TargetOffset)

	Trigger.AfterDelay(HoldDelay, function()
		if not (drone.IsInWorld and drone.Location == NeverBuildingLane) then
			TestMap.Report(case, false, "the drone left its cell")
			return
		end

		if plant.Health < plant.MaxHealth then
			TestMap.Report(case, false, "the power plant was hurt")
			return
		end

		if unenterable.Health < unenterable.MaxHealth then
			TestMap.Report(case, false, "the mtnk was hurt")
			return
		end

		CreateHoldingFire("htnk", Enemy, NeverBuildingLane + CVec.New(-2, 0))
		WhenInside(case, drone, function()
			TestMap.Report(case, true, "the drone passed over the building and the mtnk and went into a heavy tank")
			onDone()
		end)
	end)
end

-- A drone whose side is defeated while it rides a tank dies inside it, as its side's units all do, and nothing comes
-- out. A second drone getting into the same tank shows that the tank forgot it.
RunOwnerDefeated = function(onDone)
	local case = "owner-defeated"
	TestMap.Look(OwnerDefeatedLane)

	local drone = CreateHoldingFire("dron", Doomed, OwnerDefeatedLane)
	local tank = CreateHoldingFire("htnk", Enemy, OwnerDefeatedLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			Doomed.MarkFailedObjective(Doomed.AddPrimaryObjective("Survive the drone test."))

			Trigger.AfterDelay(ReleaseTimeout, function()
				if not drone.IsDead then
					TestMap.Report(case, false, "the drone survived its side's defeat")
					return
				end

				local drones = Map.ActorsInCircle(tank.CenterPosition, WDist.FromCells(2),
					function(a) return a.Type == "dron" end)
				if #drones > 0 then
					TestMap.Report(case, false, "a drone came out of the tank")
					return
				end

				local second = CreateDrone(OwnerDefeatedLane + CVec.New(2, 2))

				Trigger.AfterDelay(SettleDelay, function()
					second.Attack(tank, true, true)

					WhenInside(case, second, function()
						TestMap.Report(case, true, "the drone died with its side, nothing came out, and another got in")
						onDone()
					end, "a second drone never got in, so the tank still counted the dead one as inside")
				end)
			end)
		end)
	end)
end

-- A tank under its parachute is out of a drone's reach, as it is out of a legionnaire's: a drone ordered at it stays
-- where it is, and goes in once the tank has landed. The script gives the tank its parachute's condition, which is all
-- the rules look at.
RunParachuteOutOfReach = function(onDone)
	local case = "parachute-out-of-reach"
	TestMap.Look(ParachuteOutOfReachLane)

	local drone = CreateDrone(ParachuteOutOfReachLane)
	local tank = CreateHoldingFire("htnk", Enemy, ParachuteOutOfReachLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		local parachute = tank.GrantCondition("parachute")
		drone.Attack(tank, true, true)

		Trigger.AfterDelay(HoldDelay, function()
			if not (drone.IsInWorld and drone.Location == ParachuteOutOfReachLane) then
				TestMap.Report(case, false, "the drone went at the tank under its parachute")
				return
			end

			tank.RevokeCondition(parachute)
			drone.Attack(tank, true, true)
			WhenInside(case, drone, function()
				TestMap.Report(case, true, "the drone left the tank alone under its parachute, and went in once it landed")
				onDone()
			end, "the drone never went into the tank once it landed")
		end)
	end)
end

-- A drone a temporal beam holds as it is ordered at a soldier within its leap keeps the order, as a held unit's orders
-- wait: it leaves him alone while held, and bites him once let go. It leaps only when ordered, so the case can't pass
-- merely because a free drone picks its own target. The script holds it in the tick it gets the order by granting it
-- the frozen condition, as a beam's hold does.
RunHeldKeepsOrder = function(onDone)
	local case = "held-keeps-order"
	TestMap.Look(HeldKeepsOrderLane)

	local drone = CreateDrone(HeldKeepsOrderLane)
	local soldier = CreateHoldingFire("e1", Enemy, HeldKeepsOrderLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(soldier, true, true)
		local hold = drone.GrantCondition("chronodisable")

		Trigger.AfterDelay(HoldDelay, function()
			if soldier.IsDead or soldier.Health < soldier.MaxHealth then
				TestMap.Report(case, false, "the held drone bit the soldier")
				return
			end

			drone.RevokeCondition(hold)
			TestMap.WaitFor(case, function() return soldier.IsDead end, LeapTimeout, function()
				TestMap.Report(case, true, "the held drone left the soldier alone, and bit him once let go")
				onDone()
			end, "the drone never bit the soldier once let go: it dropped its order while held")
		end)
	end)
end

-- A drone a temporal beam holds as it lands on a tank, between the bite that would take it in and its entry, stays out
-- while held, and once let go attacks the tank again, as a held unit's orders wait: the tank, which drives off two
-- cells meanwhile, has it leap after it and go in. The script holds the drone at the end of the tick it lands in, by
-- granting it the frozen condition, as a beam's hold does; a free drone would go in at the end of the next.
RunHeldBeforeEntry = function(onDone)
	local case = "held-before-entry"
	TestMap.Look(HeldBeforeEntryLane)

	local drone = CreateDrone(HeldBeforeEntryLane)
	local tank = CreateHoldingFire("htnk", Enemy, HeldBeforeEntryLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		-- A leap gives the drone the tank's cell only as it lands.
		TestMap.Poll(1, LeapTimeout, function() return drone.Location == tank.Location end, function()
			local hold = drone.GrantCondition("chronodisable")
			tank.Move(HeldBeforeEntryLane + CVec.New(4, 0))

			Trigger.AfterDelay(HoldDelay, function()
				if IsInside(drone) then
					TestMap.Report(case, false, "the held drone went into the tank")
					return
				end

				if drone.IsDead then
					TestMap.Report(case, false, "the held drone died")
					return
				end

				drone.RevokeCondition(hold)
				WhenInside(case, drone, function()
					TestMap.Report(case, true, "the held drone stayed out, and once let go leapt after the tank and went in")
					onDone()
				end, "the drone never went into the tank once let go: it dropped its attack while held")
			end)
		end, function() TestMap.Report(case, false, "the drone never landed on the tank") end)
	end)
end

WorldLoaded = function()
	TestMap.Start("drone", { "soldier-dies", "rides-and-hits", "kills-and-goes-on", "host-killed",
		"depot-repair-kills", "elite-heal-keeps", "changes-sides", "changes-sides-aboard", "aboard-no-damage",
		"transport-destroyed", "second-drone-ignores", "host-moves", "host-dies", "order-during-leap", "husk-cell",
		"no-free-cell", "never-building", "owner-defeated", "parachute-out-of-reach", "held-keeps-order",
		"held-before-entry" })

	TestMap.RunInTurn({ RunSoldierDies, RunRidesAndHits, RunKillsAndGoesOn, RunHostKilled, RunDepotRepairKills,
		RunEliteHealKeeps, RunChangesSides, RunChangesSidesAboard, RunAboardNoDamage, RunTransportDestroyed,
		RunSecondDroneIgnores, RunHostMoves, RunHostDies, RunOrderDuringLeap, RunHuskCell, RunNoFreeCell,
		RunNeverBuilding, RunOwnerDefeated, RunParachuteOutOfReach, RunHeldKeepsOrder, RunHeldBeforeEntry })
end
