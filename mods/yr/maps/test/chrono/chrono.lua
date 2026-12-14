--[[
   Regression test for the chrono legionnaire (cleg): its beam holds what it hits frozen, out of reach of everything
   but other legionnaires' beams, and erases it once the beams holding it have added up to ten times its strength; a
   target no beam holds any more goes free, unharmed, and the next beam starts from nothing.

   It plays itself. Run
     tools/testmaps/run_test_map.py chrono
   which starts the game on this map and prints the "TEST chrono" lines of the lua log.
   Tester owns the legionnaires and Enemy the rest unless a case says otherwise; each case places its own actors in a
   lane of its own, but for three buildings the map places, as a building a script creates plays its build-up first:
     frozen                  a tank a legionnaire holds neither drives off nor fires when ordered, and a GI can't
                             take aim at it;
     strength-ratio          a tank of twice the strength is erased EraseTicks after one held beside it;
     elite-faster            an elite legionnaire erases a tank half EraseTicks before a rookie beside it erases
                             another;
     released-unharmed       a tank no beam holds any more drives off at full health, and a new beam then needs the
                             whole of EraseTicks;
     beams-add-up            two legionnaires erase a tank sooner than one could, and the first to fire is credited;
     erased-credited         an erased tank leaves no unit on its cell and hurts nothing beside it, and the
                             legionnaire is credited with it;
     drone-erased-with-host  the drone riding in an erased tank dies with it;
     never-aircraft          a legionnaire passes over an aircraft in the air and a unit marked unwarpable, ordered
                             or left to pick its own targets, and fires on a tank brought in after them;
     splash-harmless         a barrel blown up between two tanks hurts the free one but not the held one;
     building-erased         a held sentry gun, set to fire at will, leaves a GI in its reach unharmed, and is
                             erased in EraseTicks;
     transport-frozen        a held transport ordered to unload keeps its two soldiers, who die with it, and lets
                             no other aboard;
     slowed-reload-erases    a legionnaire whose reload a condition triples still erases its tank;
     killed-releases         a legionnaire killed while it holds a tank lets it drive off at once, unharmed;
     drone-held              a tank a drone rides in takes no hit from it while held, and is hit again once let go;
     parachute-out-of-reach  a soldier ordered held under its parachute walks off as soon as it lands;
     submerged-out-of-reach  a legionnaire can't be ordered at a submerged submarine;
     rocketeer-out-of-reach  nor at a rocketeer;
     held-sub-surfaced       a submarine held before it can dive stays surfaced and is erased;
     ifv-erases              an IFV with a legionnaire aboard erases a tank with its beam in EraseTicks, as the
                             legionnaire would, and is credited with it;
     radiation-harmless      a desolator's radiation kills a free soldier and leaves a held one unhurt until it is
                             erased;
     held-mid-leap           a drone held in the middle of its leap at a tank lands without going in, and goes in
                             once let go;
     held-bite-mid-leap      one held as it leaps at a soldier lands without biting him, and bites him once let go;
     held-desolator-harmless a held desolator, deployed, gives off no radiation until let go;
     held-yard-stays         a held construction yard doesn't undeploy until let go;
     held-not-sold           a held power plant can't be sold until let go;
     held-not-crushed        a held soldier can't be crushed by a tank sent onto him until let go;
     held-changes-hands      a held tank the script hands to the legionnaire's side goes free at once, unharmed;
     held-not-captured       a held power plant can't be captured by an engineer until let go;
     held-no-teleport        a legionnaire the script holds can't teleport, while a free one beside it does at once;
     held-deploy-waits       a held terrorist's deploy, queued before the hold, waits for him to be let go, and he
                             goes off then.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's lane as it starts, so a run can also be watched.

   The map's rules and weapons fix the numbers the cases check: the targets' strengths, a beam's erase rate and its
   reload. A vehicle that leaves a unit on its cell when it dies stands in for one that leaves a husk, which no ground
   vehicle here does.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Neutral = Player.GetPlayer("Neutral")

-- held-yard-stays's construction yard and the power plants of held-not-sold and held-not-captured, which the map
-- places on their lanes' target cells: a building a script creates plays its build-up first, during which it can be
-- neither undeployed nor sold.
-- luacheck: read globals HeldYard HeldPlant CapturePlant

-- Every case has a lane of its own: its legionnaire stands on the lane's cell and the rest a few cells east of it. The
-- lanes stand eight rows or twenty columns apart, beyond any weapon's reach here, but for the last three, which stand
-- where the map had room left, at least seven cells from any other lane's actors; and every unit here holds its fire
-- unless a case says otherwise. A cell is on this isometric map only where its x is above its y and their sum is at
-- most 144, and a unit off the map can't deploy. Water covers the five by five cells from (66, 28) and from (54, 36),
-- where the two submarines stand, and the rest is land.
FrozenLane = CPos.New(20, 6)
StrengthRatioLane = CPos.New(40, 6)
EliteFasterLane = CPos.New(60, 6)
ReleasedUnharmedLane = CPos.New(80, 6)
BeamsAddUpLane = CPos.New(100, 6)
HeldYardStaysLane = CPos.New(120, 6)
ErasedCreditedLane = CPos.New(28, 14)
DroneErasedWithHostLane = CPos.New(48, 14)
NeverAircraftLane = CPos.New(68, 14)
SplashHarmlessLane = CPos.New(88, 14)
BuildingErasedLane = CPos.New(108, 14)
TransportFrozenLane = CPos.New(36, 22)
SlowedReloadErasesLane = CPos.New(56, 22)
KilledReleasesLane = CPos.New(76, 22)
DroneHeldLane = CPos.New(96, 22)
HeldDeployWaitsLane = CPos.New(116, 22)
ParachuteOutOfReachLane = CPos.New(44, 30)
SubmergedOutOfReachLane = CPos.New(64, 30)
RocketeerOutOfReachLane = CPos.New(84, 30)
HeldNotCrushedLane = CPos.New(104, 30)
HeldSubSurfacedLane = CPos.New(52, 38)
IfvErasesLane = CPos.New(72, 38)
RadiationHarmlessLane = CPos.New(92, 38)
HeldMidLeapLane = CPos.New(60, 46)
HeldBiteMidLeapLane = CPos.New(80, 46)
HeldNotSoldLane = CPos.New(68, 54)
HeldDesolatorHarmlessLane = CPos.New(72, 62)
HeldChangesHandsLane = CPos.New(83, 53)
HeldNotCapturedLane = CPos.New(134, 2)
HeldNoTeleportLane = CPos.New(6, 2)

-- Where a lane's first target stands: four cells east of its legionnaire, well inside the beam's reach here.
TargetOffset = CVec.New(4, 0)

-- Where a lane's drone stands: two cells short of the target, inside the three cells a drone leaps.
DroneOffset = CVec.New(2, 0)

-- One rookie beam erases a strength of 100, which every target here has unless a case says otherwise, in this many
-- ticks: ten times the strength at this map's 4 a tick. An elite beam takes half as long.
EraseTicks = 250

-- A beam holds its target for two of its reloads, 50 ticks here, past each shot.
HoldWindow = 50

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second
-- after it places them.
SettleDelay = DateTime.Seconds(1)

-- Well short of EraseTicks: long enough to see that a held unit does nothing, short enough that it is still there.
HoldDelay = DateTime.Seconds(3)

-- A legionnaire four cells from its target, facing it, fires within a second of its order, and one ordered at a target
-- it can't take is idle again as soon.
OrderDelay = DateTime.Seconds(1)

-- A unit's death blast has hit all it will within a second.
BlastDelay = DateTime.Seconds(1)

-- A legionnaire four cells from its target fires within a second of its order, so a target is erased well within
-- this; in ticks, as the polls that use it look every tick.
EraseTimeout = EraseTicks + DateTime.Seconds(10)

-- A legionnaire of Tester's, facing east towards its lane's targets, which fires only when ordered.
CreateLegionnaire = function(cell)
	return CreateHoldingFire("cleg", Tester, cell)
end

-- True once the actor has lost any health, or died.
IsHurt = function(actor)
	return actor.IsDead or actor.Health < actor.MaxHealth
end

-- Calls onErased with the tick the target died on and the actor credited with it, once it has died; fails the case
-- if it hasn't within timeout.
WhenErased = function(case, target, timeout, onErased)
	local erasedAt
	local eraser
	Trigger.OnKilled(target, function(_, killer)
		erasedAt = DateTime.GameTime
		eraser = killer
	end)

	TestMap.Poll(1, timeout, function() return erasedAt ~= nil end, function() onErased(erasedAt, eraser) end,
		function() TestMap.Report(case, false, "the " .. target.Type .. " was never erased") end)
end

-- Calls onMoved with the ticks it took once the actor has left its cell, looking every tick; calls onStuck once limit
-- ticks have gone by without that.
WhenMoved = function(actor, limit, onMoved, onStuck)
	local cell = actor.Location
	local start = DateTime.GameTime
	TestMap.Poll(1, limit, function() return actor.Location ~= cell end,
		function() onMoved(DateTime.GameTime - start) end, onStuck)
end

-- A held unit does nothing, and nothing but a beam can aim at it: a tank the beam holds neither fires at a GI it is
-- ordered to attack nor drives off when ordered to, and the GI, ordered to attack it in turn, can't take aim. It is a
-- medium tank, which the beam takes twice as long to erase as a heavy one here, so every check is done long before it
-- is gone, and it gets its orders two seconds after the legionnaire gets its own, once the beam holds it.
RunFrozen = function(onDone)
	local case = "frozen"
	TestMap.Look(FrozenLane)

	local legionnaire = CreateLegionnaire(FrozenLane)
	local tank = CreateHoldingFire("mtnk", Enemy, FrozenLane + TargetOffset)
	local soldier = CreateHoldingFire("e1", Tester, FrozenLane + CVec.New(4, 2))

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(tank, true, true)

		Trigger.AfterDelay(DateTime.Seconds(2), function()
			tank.Attack(soldier, true, true)

			Trigger.AfterDelay(HoldDelay, function()
				if soldier.Health < soldier.MaxHealth then
					TestMap.Report(case, false, "the held tank fired on the soldier")
					return
				end

				-- A script's move waits for the order before it to end, so the attack is dropped first.
				tank.Stop()
				tank.Move(FrozenLane + CVec.New(4, -3))
				soldier.Attack(tank, true, true)

				Trigger.AfterDelay(OrderDelay, function()
					if not soldier.IsIdle then
						TestMap.Report(case, false, "the soldier took aim at the held tank")
						return
					end

					Trigger.AfterDelay(HoldDelay, function()
						if tank.Location ~= FrozenLane + TargetOffset then
							TestMap.Report(case, false, "the held tank drove off")
						else
							TestMap.Report(case, true, "the held tank neither fired nor drove off, and wasn't aimed at")
							onDone()
						end
					end)
				end)
			end)
		end)
	end)
end

-- A unit twice as strong takes twice as long to erase: two legionnaires fire their first shots in the same tick, one at
-- a heavy tank and one at a medium tank of twice its strength, and the second tank is erased one erase's time after
-- the first.
RunStrengthRatio = function(onDone)
	local case = "strength-ratio"
	TestMap.Look(StrengthRatioLane)

	local weak = CreateHoldingFire("htnk", Enemy, StrengthRatioLane + TargetOffset)
	local strong = CreateHoldingFire("mtnk", Enemy, StrengthRatioLane + CVec.New(4, 3))
	local first = CreateLegionnaire(StrengthRatioLane)
	local second = CreateLegionnaire(StrengthRatioLane + CVec.New(0, 3))

	Trigger.AfterDelay(SettleDelay, function()
		first.Attack(weak, true, true)
		second.Attack(strong, true, true)

		WhenErased(case, weak, EraseTimeout, function(weakAt)
			WhenErased(case, strong, EraseTimeout, function(strongAt)
				local gap = strongAt - weakAt
				local detail = "the tank of twice the strength was erased " .. gap .. " ticks after the other"
				if math.abs(gap - EraseTicks) <= 2 then
					TestMap.Report(case, true, detail)
					onDone()
				else
					TestMap.Report(case, false, detail .. ", not " .. EraseTicks)
				end
			end)
		end)
	end)
end

-- An elite legionnaire erases twice as fast: a rookie and an elite one fire their first shots in the same tick at two
-- heavy tanks, and the elite's tank is erased half an erase's time before the rookie's.
RunEliteFaster = function(onDone)
	local case = "elite-faster"
	TestMap.Look(EliteFasterLane)

	local rookiesTank = CreateHoldingFire("htnk", Enemy, EliteFasterLane + TargetOffset)
	local elitesTank = CreateHoldingFire("htnk", Enemy, EliteFasterLane + CVec.New(4, 3))
	local rookie = CreateLegionnaire(EliteFasterLane)
	local elite = CreateLegionnaire(EliteFasterLane + CVec.New(0, 3))
	elite.GiveLevels(2, true)

	Trigger.AfterDelay(SettleDelay, function()
		rookie.Attack(rookiesTank, true, true)
		elite.Attack(elitesTank, true, true)

		WhenErased(case, elitesTank, EraseTimeout, function(eliteAt)
			WhenErased(case, rookiesTank, EraseTimeout, function(rookieAt)
				local gap = rookieAt - eliteAt
				local expected = EraseTicks / 2
				local detail = "the elite beam erased its tank " .. gap .. " ticks before the rookie's"
				if math.abs(gap - expected) <= 2 then
					TestMap.Report(case, true, detail)
					onDone()
				else
					TestMap.Report(case, false, detail .. ", not " .. expected)
				end
			end)
		end)
	end)
end

-- A tank a legionnaire stops holding is free once its hold lapses: it drives off at full health, and the next beam
-- starts from nothing, so it needs the whole of EraseTicks. The first beam stops well short of erasing the tank, so a
-- second beam that went on from it would be quicker.
RunReleasedUnharmed = function(onDone)
	local case = "released-unharmed"
	TestMap.Look(ReleasedUnharmedLane)

	local legionnaire = CreateLegionnaire(ReleasedUnharmedLane)
	local tank = CreateHoldingFire("htnk", Enemy, ReleasedUnharmedLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(tank, true, true)

		-- The hold lapses HoldWindow ticks after the last shot; a second leaves room for it to lapse.
		Trigger.AfterDelay(HoldDelay, function() legionnaire.Stop() end)
		Trigger.AfterDelay(HoldDelay + HoldWindow + DateTime.Seconds(1), function()
			tank.Move(ReleasedUnharmedLane + CVec.New(5, 0))
			WhenMoved(tank, DateTime.Seconds(2), function()
				if tank.Health < tank.MaxHealth then
					TestMap.Report(case, false, "the tank was hurt")
					return
				end

				local orderedAt = DateTime.GameTime
				legionnaire.Attack(tank, true, true)
				WhenErased(case, tank, EraseTimeout, function(erasedAt)
					local took = erasedAt - orderedAt
					if took < EraseTicks then
						TestMap.Report(case, false, "the next beam needed only " .. took ..
							" ticks, so it did not start from nothing")
						return
					end

					TestMap.Report(case, true, "the tank drove off unharmed, and the next beam needed " ..
						took .. " ticks")
					onDone()
				end)
			end, function()
				TestMap.Report(case, false, "the tank stayed frozen after the beam stopped")
			end)
		end)
	end)
end

-- Two beams on one tank add up, so it is erased sooner than one beam could erase it, and the legionnaire that has held
-- it longer, the first to fire, is credited. Both are legionnaires, so only the actor tells which one was.
RunBeamsAddUp = function(onDone)
	local case = "beams-add-up"
	TestMap.Look(BeamsAddUpLane)

	local first = CreateLegionnaire(BeamsAddUpLane)
	local second = CreateLegionnaire(BeamsAddUpLane + CVec.New(0, 2))
	local tank = CreateHoldingFire("htnk", Enemy, BeamsAddUpLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		first.Attack(tank, true, true)
		local orderedAt = DateTime.GameTime

		-- The second beam lands a second after the first, so its hold adds to one that is still running.
		Trigger.AfterDelay(DateTime.Seconds(1), function()
			second.Attack(tank, true, true)
		end)

		WhenErased(case, tank, EraseTimeout, function(erasedAt, eraser)
			local took = erasedAt - orderedAt
			if took >= EraseTicks then
				TestMap.Report(case, false, "two beams took " .. took .. " ticks, as long as one alone")
				return
			end

			local credited = "nothing"
			if eraser ~= nil then
				credited = eraser.Type
			end

			if eraser ~= first then
				TestMap.Report(case, false, "the erase was credited to " .. credited)
				return
			end

			TestMap.Report(case, true, "two beams erased the tank in " .. took .. " ticks, credited to the first")
			onDone()
		end)
	end)
end

-- An erased tank is taken out of the world rather than blown up: it leaves nothing on its cell, though this one
-- leaves a unit there when it dies, and hurts nothing beside it. The legionnaire and Tester are credited with it.
RunErasedCredited = function(onDone)
	local case = "erased-credited"
	TestMap.Look(ErasedCreditedLane)

	local legionnaire = CreateLegionnaire(ErasedCreditedLane)
	local spot = ErasedCreditedLane + TargetOffset
	local ttnk = CreateHoldingFire("ttnk", Enemy, spot)
	local witness = CreateHoldingFire("htnk", Enemy, ErasedCreditedLane + CVec.New(5, 0))

	Trigger.AfterDelay(SettleDelay, function()
		local killsBefore = Tester.UnitsKilled
		legionnaire.Attack(ttnk, true, true)

		WhenErased(case, ttnk, EraseTimeout, function(_, eraser)
			local credited = "nothing"
			if eraser ~= nil then
				credited = eraser.Type
			end

			Trigger.AfterDelay(SettleDelay, function()
				local left = #Map.ActorsInCircle(Map.CenterOfCell(spot), WDist.FromCells(1), function(a)
					return a.Type == "mtnk"
				end)

				if left > 0 then
					TestMap.Report(case, false, "the erased tank left a unit on its cell")
					return
				end

				if witness.Health < witness.MaxHealth then
					TestMap.Report(case, false, "the witness beside it was hurt")
					return
				end

				if eraser ~= legionnaire then
					TestMap.Report(case, false, "the erase was credited to " .. credited)
					return
				end

				local killsAfter = Tester.UnitsKilled
				if killsAfter ~= killsBefore + 1 then
					TestMap.Report(case, false, "Tester's kills went from " .. killsBefore .. " to " .. killsAfter)
					return
				end

				TestMap.Report(case, true, "the erased tank left nothing behind," ..
					" and the legionnaire and Tester were credited")
				onDone()
			end)
		end)
	end)
end

-- A drone riding in a tank the beam erases dies with it: the tank is killed out of the world, and the drone inside is
-- killed with it rather than let out.
RunDroneErasedWithHost = function(onDone)
	local case = "drone-erased-with-host"
	TestMap.Look(DroneErasedWithHostLane)

	local legionnaire = CreateLegionnaire(DroneErasedWithHostLane)
	local tank = CreateHoldingFire("htnk", Enemy, DroneErasedWithHostLane + TargetOffset)
	local drone = CreateHoldingFire("dron", Tester, DroneErasedWithHostLane + DroneOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			legionnaire.Attack(tank, true, true)

			WhenErased(case, tank, EraseTimeout, function()
				Trigger.AfterDelay(SettleDelay, function()
					if drone.IsInWorld then
						TestMap.Report(case, false, "the drone came out of the erased tank")
					elseif not drone.IsDead then
						TestMap.Report(case, false, "the drone outlived its tank")
					else
						TestMap.Report(case, true, "the drone died with the erased tank")
						onDone()
					end
				end)
			end)
		end)
	end)
end

-- A legionnaire passes over an aircraft in the air and a unit marked unwarpable, whether ordered at them or left to
-- pick its own targets, and fires on a tank brought in after them. One that takes a target keeps at it until the
-- target is erased; one that can't take it is idle again within a tick or two.
RunNeverAircraft = function(onDone)
	local case = "never-aircraft"
	local passed = "the legionnaire passed over both and erased a tank brought in after them"
	TestMap.Look(NeverAircraftLane)

	local legionnaire = CreateLegionnaire(NeverAircraftLane)
	local above = Map.CenterOfCell(NeverAircraftLane + TargetOffset) + WVec.New(0, 0, Actor.CruiseAltitude("zep"))
	local airship = Actor.Create("zep", true, { Owner = Enemy, CenterPosition = above, Facing = Angle.West })
	airship.Stance = "HoldFire"
	local unwarpable = CreateHoldingFire("apoc", Enemy, NeverAircraftLane + TargetOffset + CVec.New(0, 2))
	local tankCell = NeverAircraftLane + TargetOffset + CVec.New(0, -2)

	-- Fails the case with detail unless the legionnaire is idle, and calls onIdle if it is.
	local whenIdle = function(detail, onIdle)
		if legionnaire.IsIdle then
			onIdle()
		else
			TestMap.Report(case, false, detail)
		end
	end

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(airship, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			whenIdle("the legionnaire took the airship as its target", function()
				legionnaire.Attack(unwarpable, true, true)

				Trigger.AfterDelay(OrderDelay, function()
					whenIdle("the legionnaire took the unwarpable tank as its target", function()
						legionnaire.Stance = "AttackAnything"

						Trigger.AfterDelay(HoldDelay, function()
							whenIdle("the legionnaire, left to pick its own targets, picked one of them", function()
								local tank = CreateHoldingFire("htnk", Enemy, tankCell)
								WhenErased(case, tank, EraseTimeout, function()
									TestMap.Report(case, true, passed)
									onDone()
								end)
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end

-- A barrel blown up between a held tank and a free one hurts the free one but not the held one: nothing but the beams
-- harms a held unit. A barrel's blast stops three cells out, short of the legionnaire; a demolition truck's would kill
-- it, which lets its tank go before the blast's later rings arrive.
RunSplashHarmless = function(onDone)
	local case = "splash-harmless"
	TestMap.Look(SplashHarmlessLane)

	local legionnaire = CreateLegionnaire(SplashHarmlessLane)
	local cell = SplashHarmlessLane + TargetOffset
	local held = CreateHoldingFire("htnk", Enemy, cell)
	local barrel = Actor.Create("camisc01", true, { Owner = Neutral, Location = cell + CVec.New(1, 0) })
	local free = CreateHoldingFire("htnk", Enemy, cell + CVec.New(2, 0))

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(held, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			barrel.Kill()

			Trigger.AfterDelay(BlastDelay, function()
				if IsHurt(held) then
					TestMap.Report(case, false, "the blast hurt the held tank")
				elseif not IsHurt(free) then
					TestMap.Report(case, false, "the blast missed the free tank too, so the case shows nothing")
				else
					TestMap.Report(case, true, "the blast hurt the free tank but not the held one")
					onDone()
				end
			end)
		end)
	end)
end

-- A held sentry gun, set to fire at will, leaves a GI in its reach and the legionnaire unharmed, and is erased in
-- EraseTicks: a building is held and erased as a unit is.
RunBuildingErased = function(onDone)
	local case = "building-erased"
	TestMap.Look(BuildingErasedLane)

	local legionnaire = CreateLegionnaire(BuildingErasedLane)
	local gun = CreateHoldingFire("nalasr", Enemy, BuildingErasedLane + TargetOffset)
	local soldier = CreateHoldingFire("e1", Tester, BuildingErasedLane + TargetOffset + CVec.New(0, 2))

	Trigger.AfterDelay(SettleDelay, function()
		local orderedAt = DateTime.GameTime
		legionnaire.Attack(gun, true, true)
		Trigger.AfterDelay(OrderDelay, function() gun.Stance = "AttackAnything" end)

		-- Shots that killed the legionnaire would end its beam, and the gun would never be erased, so they are looked
		-- for long before the erase as well as at it.
		Trigger.AfterDelay(OrderDelay + HoldDelay, function()
			if IsHurt(soldier) or IsHurt(legionnaire) then
				TestMap.Report(case, false, "the held sentry gun fired")
				return
			end

			WhenErased(case, gun, EraseTimeout, function(erasedAt)
				local took = erasedAt - orderedAt
				if IsHurt(soldier) or IsHurt(legionnaire) then
					TestMap.Report(case, false, "the held sentry gun fired")
				elseif took < EraseTicks or took > EraseTicks + OrderDelay then
					TestMap.Report(case, false, "the sentry gun took " .. took .. " ticks to erase")
				else
					local detail = "the held sentry gun never fired, and was erased in " .. took .. " ticks"
					TestMap.Report(case, true, detail)
					onDone()
				end
			end)
		end)
	end)
end

-- A held transport neither unloads nor loads: ordered to unload, it keeps its two soldiers aboard, a third ordered
-- aboard stays out, and the two die with it when it is erased.
RunTransportFrozen = function(onDone)
	local case = "transport-frozen"
	TestMap.Look(TransportFrozenLane)

	local legionnaire = CreateLegionnaire(TransportFrozenLane)
	local transport = CreateHoldingFire("htk", Enemy, TransportFrozenLane + TargetOffset)
	local soldiers = { }
	for i = 1, 2 do
		soldiers[i] = Actor.Create("e2", false, { Owner = Enemy })
		transport.LoadPassenger(soldiers[i])
	end

	local boarder = CreateHoldingFire("e2", Enemy, TransportFrozenLane + TargetOffset + CVec.New(0, 2))

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(transport, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			transport.UnloadPassengers()
			boarder.EnterTransport(transport)

			Trigger.AfterDelay(HoldDelay, function()
				local aboard = transport.PassengerCount
				if aboard < #soldiers then
					TestMap.Report(case, false, "the held transport let " .. #soldiers - aboard .. " soldiers out")
					return
				end

				if aboard > #soldiers or not boarder.IsInWorld then
					TestMap.Report(case, false, "the held transport took a soldier aboard")
					return
				end

				WhenErased(case, transport, EraseTimeout, function()
					local living = 0
					for _, soldier in ipairs(soldiers) do
						if not soldier.IsDead then
							living = living + 1
						end
					end

					if living > 0 then
						TestMap.Report(case, false, living .. " of its soldiers outlived the erased transport")
					else
						TestMap.Report(case, true,
							"the held transport kept its two soldiers, took no other, and they died with it")
						onDone()
					end
				end)
			end)
		end)
	end)
end

-- A legionnaire whose reload a condition triples still erases its tank in EraseTicks: its beam holds the tank for two
-- of its own reloads, so the tank is never let go between shots.
RunSlowedReloadErases = function(onDone)
	local case = "slowed-reload-erases"
	TestMap.Look(SlowedReloadErasesLane)

	local legionnaire = CreateLegionnaire(SlowedReloadErasesLane)
	local tank = CreateHoldingFire("htnk", Enemy, SlowedReloadErasesLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.GrantCondition("slowed")
		local orderedAt = DateTime.GameTime
		legionnaire.Attack(tank, true, true)

		WhenErased(case, tank, EraseTimeout, function(erasedAt)
			local took = erasedAt - orderedAt
			if took > EraseTicks + OrderDelay then
				TestMap.Report(case, false, "the slowed legionnaire took " .. took .. " ticks to erase its tank")
			else
				TestMap.Report(case, true, "the slowed legionnaire erased its tank in " .. took .. " ticks")
				onDone()
			end
		end)
	end)
end

-- A legionnaire killed while its beam holds a tank lets go of it at once, not when the beam's last shot would have
-- worn off, and leaves it unharmed. The tank, ordered to drive off as the legionnaire dies and already facing its way,
-- must leave its cell in less than half the beam's reload: a beam that held on for the rest of its window would keep
-- it at least a whole reload.
RunKilledReleases = function(onDone)
	local case = "killed-releases"
	TestMap.Look(KilledReleasesLane)

	local legionnaire = CreateLegionnaire(KilledReleasesLane)
	local tank = CreateHoldingFire("htnk", Enemy, KilledReleasesLane + TargetOffset, Angle.SouthEast)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(tank, true, true)

		Trigger.AfterDelay(HoldDelay, function()
			legionnaire.Kill()
			tank.Move(KilledReleasesLane + CVec.New(8, 0))

			WhenMoved(tank, HoldWindow / 5, function(ticks)
				if tank.Health < tank.MaxHealth then
					TestMap.Report(case, false, "the tank was hurt")
				else
					local detail = "the tank drove off unharmed " .. ticks .. " ticks after its legionnaire died"
					TestMap.Report(case, true, detail)
					onDone()
				end
			end, function() TestMap.Report(case, false, "the tank stayed frozen after its legionnaire died") end)
		end)
	end)
end

-- A vehicle a drone is in takes no harm from the drone while a beam holds it, and loses health to it again once the
-- beam lets go. The legionnaire fires only once the drone has hit, the health compared is taken a second later, when
-- the beam holds the tank, and killing the legionnaire lets go long before the beam could erase the tank.
RunDroneHeld = function(onDone)
	local case = "drone-held"
	TestMap.Look(DroneHeldLane)

	local legionnaire = CreateLegionnaire(DroneHeldLane)
	local tank = CreateHoldingFire("htnk", Enemy, DroneHeldLane + TargetOffset)
	local drone = CreateHoldingFire("dron", Tester, DroneHeldLane + CVec.New(4, 2), Angle.North)
	local hits = RecordHits(tank, drone)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenInside(case, drone, function()
			TestMap.WaitFor(case, function() return #hits > 0 end, DateTime.Seconds(3), function()
				legionnaire.Attack(tank, true, true)

				Trigger.AfterDelay(DateTime.Seconds(1), function()
					local held = tank.Health
					Trigger.AfterDelay(HoldDelay, function()
						if tank.Health < held then
							TestMap.Report(case, false, "the held tank lost health to the drone")
							return
						end

						legionnaire.Kill()
						TestMap.WaitFor(case, function() return tank.Health < held end, DateTime.Seconds(3), function()
							TestMap.Report(case, true, "the drone did no harm while the tank was held, and hit after")
							onDone()
						end, "the drone never hit the tank again once the beam let go")
					end)
				end)
			end, "the drone never hit the tank")
		end)
	end)
end

-- A soldier under its parachute is out of the beam's reach: the legionnaire, ordered at it as it falls, can't take
-- aim, and the soldier lands alive and walks off at once. It falls slowly here, so that a beam that could hold it in
-- the air would erase it on the way down, or leave it held where it lands.
RunParachuteOutOfReach = function(onDone)
	local case = "parachute-out-of-reach"
	TestMap.Look(ParachuteOutOfReachLane)

	local legionnaire = CreateLegionnaire(ParachuteOutOfReachLane)
	local drop = ParachuteOutOfReachLane + TargetOffset
	local start = Map.CenterOfCell(drop + CVec.New(-8, 0)) + WVec.New(0, 0, Actor.CruiseAltitude("pdplane"))
	local plane = Actor.Create("pdplane", true, { Owner = Enemy, CenterPosition = start, Facing = Angle.SouthEast })
	plane.LoadPassenger(Actor.Create("e2", false, { Owner = Enemy }))

	local soldier
	Trigger.OnPassengerExited(plane, function(_, passenger)
		soldier = passenger
		soldier.Stance = "HoldFire"
	end)

	plane.Paradrop(drop)

	-- A soldier who jumps joins the world only at the end of the tick, and can't be aimed at before.
	local falling = function() return soldier ~= nil and soldier.IsInWorld end
	TestMap.Poll(1, DateTime.Seconds(30), falling, function()
		legionnaire.Attack(soldier, true, true)

		local landed = function() return soldier.IsDead or soldier.CenterPosition.Z == 0 end
		TestMap.Poll(1, DateTime.Seconds(30), landed, function()
			if soldier.IsDead then
				TestMap.Report(case, false, "the soldier was erased under its parachute")
				return
			end

			soldier.Move(drop + CVec.New(0, 2))
			WhenMoved(soldier, OrderDelay, function()
				TestMap.Report(case, true, "the soldier the beam was ordered at as it fell landed and walked off")
				onDone()
			end, function() TestMap.Report(case, false, "the soldier couldn't walk off once it landed") end)
		end, function() TestMap.Report(case, false, "the soldier never landed") end)
	end, function() TestMap.Report(case, false, "no soldier jumped") end)
end

-- A submarine that has dived is out of the beam's reach: a legionnaire, which sees it here, is ordered at it once it
-- has had time to dive, and it is still there a little after a beam would have erased it.
RunSubmergedOutOfReach = function(onDone)
	local case = "submerged-out-of-reach"
	TestMap.Look(SubmergedOutOfReachLane)

	local legionnaire = CreateLegionnaire(SubmergedOutOfReachLane)
	local sub = CreateHoldingFire("sub", Enemy, SubmergedOutOfReachLane + TargetOffset)

	Trigger.AfterDelay(HoldDelay, function()
		legionnaire.Attack(sub, true, true)

		TestMap.Poll(1, EraseTicks + DateTime.Seconds(2), function() return sub.IsDead end, function()
			TestMap.Report(case, false, "the submerged submarine was erased")
		end, function()
			TestMap.Report(case, true, "the submerged submarine was out of the beam's reach")
			onDone()
		end)
	end)
end

-- A rocketeer is out of the beam's reach: no aircraft is erasable, and it is still there a little after a beam would
-- have erased it.
RunRocketeerOutOfReach = function(onDone)
	local case = "rocketeer-out-of-reach"
	TestMap.Look(RocketeerOutOfReachLane)

	local legionnaire = CreateLegionnaire(RocketeerOutOfReachLane)
	local rocketeer = CreateHoldingFire("jumpjet", Enemy, RocketeerOutOfReachLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(rocketeer, true, true)

		TestMap.Poll(1, EraseTicks + DateTime.Seconds(2), function() return rocketeer.IsDead end, function()
			TestMap.Report(case, false, "the rocketeer was erased")
		end, function()
			TestMap.Report(case, true, "the rocketeer was out of the beam's reach")
			onDone()
		end)
	end)
end

-- A submarine the beam holds can't dive: the legionnaire fires before the submarine's first dive is due, and the
-- held submarine stays surfaced, in the beam's reach, until it is erased.
RunHeldSubSurfaced = function(onDone)
	local case = "held-sub-surfaced"
	TestMap.Look(HeldSubSurfacedLane)

	local legionnaire = CreateLegionnaire(HeldSubSurfacedLane)
	local sub = CreateHoldingFire("sub", Enemy, HeldSubSurfacedLane + TargetOffset)

	-- The order goes out once the submarine is in the world, long before its dive is due.
	Trigger.AfterDelay(1, function() legionnaire.Attack(sub, true, true) end)
	WhenErased(case, sub, EraseTimeout, function()
		TestMap.Report(case, true, "the held submarine stayed surfaced and was erased")
		onDone()
	end)
end

-- An IFV carrying a legionnaire fires the legionnaire's beam, and the beam holds and erases as it does from the
-- legionnaire: the tank is erased EraseTicks after the IFV's first shot, which comes within OrderDelay of its order,
-- and the IFV, which fired the beam, is credited with it.
RunIfvErases = function(onDone)
	local case = "ifv-erases"
	TestMap.Look(IfvErasesLane)

	local ifv = CreateHoldingFire("fv", Tester, IfvErasesLane)
	ifv.LoadPassenger(Actor.Create("cleg", false, { Owner = Tester }))
	local tank = CreateHoldingFire("htnk", Enemy, IfvErasesLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		local orderedAt = DateTime.GameTime
		ifv.Attack(tank, true, true)

		WhenErased(case, tank, EraseTimeout, function(erasedAt, eraser)
			local took = erasedAt - orderedAt
			if took < EraseTicks or took > EraseTicks + OrderDelay then
				TestMap.Report(case, false, "the tank was erased " .. took .. " ticks after the IFV's order, not "
					.. EraseTicks .. " after its first shot")
				return
			end

			if eraser ~= ifv then
				TestMap.Report(case, false, "the erase was credited to something other than the IFV")
				return
			end

			TestMap.Report(case, true, "the IFV erased the tank " .. took .. " ticks after its order, and was credited")
			onDone()
		end)
	end)
end

-- Radiation is the one harm that reaches a held unit through no weapon, so no target type keeps it off: the frozen
-- condition's damage modifier does. A desolator's radiation kills a free soldier and leaves a held one beside it
-- unhurt until the beam erases it.
RunRadiationHarmless = function(onDone)
	local case = "radiation-harmless"
	TestMap.Look(RadiationHarmlessLane)

	-- Nine cells east of the legionnaire, five beyond the soldier it holds: both soldiers stand in the radiation, and the
	-- legionnaire out of it.
	local desolatorOffset = CVec.New(9, 0)

	local legionnaire = CreateLegionnaire(RadiationHarmlessLane)
	local cell = RadiationHarmlessLane + TargetOffset
	local held = CreateHoldingFire("e2", Enemy, cell)
	local free = CreateHoldingFire("e2", Enemy, cell + CVec.New(2, 0))

	Trigger.AfterDelay(SettleDelay, function()
		local orderedAt = DateTime.GameTime
		legionnaire.Attack(held, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			local desolator = CreateHoldingFire("deso", Neutral, RadiationHarmlessLane + desolatorOffset)
			desolator.GrantCondition("deployed")

			Trigger.AfterDelay(HoldDelay, function()
				if IsHurt(held) then
					TestMap.Report(case, false, "the radiation hurt the held soldier")
					return
				end

				if not free.IsDead then
					TestMap.Report(case, false, "the free soldier outlived the radiation, so the case shows nothing")
					return
				end

				WhenErased(case, held, EraseTimeout, function(erasedAt, eraser)
					local took = erasedAt - orderedAt
					if took < EraseTicks or took > EraseTicks + OrderDelay then
						TestMap.Report(case, false, "the soldier was erased " .. took .. " ticks after the order, not "
							.. EraseTicks .. " after its first shot")
						return
					end

					if eraser ~= legionnaire then
						TestMap.Report(case, false, "the erase was credited to something other than the legionnaire")
						return
					end

					TestMap.Report(case, true, "the radiation killed the free soldier and left the held one unhurt "
						.. "until it was erased")
					onDone()
				end)
			end)
		end)
	end)
end

-- Kills the legionnaire, which ends its hold at once, as killed-releases shows, and calls onReleased a second later.
WhenReleased = function(legionnaire, onReleased)
	legionnaire.Kill()
	Trigger.AfterDelay(DateTime.Seconds(1), onReleased)
end

-- Calls onLanded once the drone stands on the target's cell, which a leap gives it only as it lands; fails the case if
-- it hasn't landed within LeapTimeout.
WhenLanded = function(case, drone, target, onLanded)
	TestMap.Poll(1, LeapTimeout, function() return drone.Location == target.Location end, onLanded, function()
		TestMap.Report(case, false, "the drone never landed on the " .. target.Type .. "'s cell")
	end)
end

-- A drone held by a beam in the middle of its leap at a tank lands on the tank's cell without going in, and the tank
-- is unhurt; once the beam has let go, its attack goes on, as a held unit's orders do, and it goes in, so the case
-- can't pass merely because it never could. The drone and the tank stand where a lane's drone and first target stand,
-- well within the beam's reach, and the leap lasts long enough here for the legionnaire, ordered as it starts, to hold
-- the drone in the air. What keeps the held drone out is its paused movement: the leap ends with a short move onto the
-- drone's spot in the cell, which turns it first, and a held unit's turn waits, so neither the leap nor the entry
-- queued after it ends until the hold does. The case passes with the drone's armaments and InfestOnAttack unpaused,
-- then; held-bite-mid-leap shows the armaments' pause.
RunHeldMidLeap = function(onDone)
	local case = "held-mid-leap"
	TestMap.Look(HeldMidLeapLane)

	local legionnaire = CreateLegionnaire(HeldMidLeapLane)
	local drone = CreateHoldingFire("dron", Enemy, HeldMidLeapLane + DroneOffset)
	local tank = CreateHoldingFire("htnk", Tester, HeldMidLeapLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)

		WhenLeaping(case, drone, function()
			legionnaire.Attack(drone, true, true)

			WhenLanded(case, drone, tank, function()
				-- A free drone would have gone in within the tick it landed, and hit the tank within a second.
				Trigger.AfterDelay(DateTime.Seconds(2), function()
					if IsInside(drone) then
						TestMap.Report(case, false, "the held drone went into the tank")
						return
					end

					if drone.IsDead then
						TestMap.Report(case, false, "the held drone died")
						return
					end

					if IsHurt(tank) then
						TestMap.Report(case, false, "the held drone hurt the tank")
						return
					end

					WhenReleased(legionnaire, function()
						WhenInside(case, drone, function()
							TestMap.Report(case, true, "the drone landed held, left the tank alone, and went in once let go")
							onDone()
						end, "the drone never went into the tank once the beam let go")
					end)
				end)
			end)
		end)
	end)
end

-- A drone held by a beam in the middle of its leap at a soldier lands on the soldier's cell without biting him; once
-- the beam has let go, its attack goes on and it bites him, so the case can't pass merely because it never could. It
-- is laid out as held-mid-leap is, with a soldier for the tank.
RunHeldBiteMidLeap = function(onDone)
	local case = "held-bite-mid-leap"
	TestMap.Look(HeldBiteMidLeapLane)

	local legionnaire = CreateLegionnaire(HeldBiteMidLeapLane)
	local drone = CreateHoldingFire("dron", Enemy, HeldBiteMidLeapLane + DroneOffset)
	local soldier = CreateHoldingFire("e1", Tester, HeldBiteMidLeapLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(soldier, true, true)

		WhenLeaping(case, drone, function()
			legionnaire.Attack(drone, true, true)

			WhenLanded(case, drone, soldier, function()
				-- A free drone bites as it lands.
				Trigger.AfterDelay(DateTime.Seconds(2), function()
					if IsHurt(soldier) then
						TestMap.Report(case, false, "the held drone bit the soldier")
						return
					end

					WhenReleased(legionnaire, function()
						TestMap.WaitFor(case, function() return soldier.IsDead end, LeapTimeout, function()
							TestMap.Report(case, true, "the drone landed held, left the soldier alone, and bit him once let go")
							onDone()
						end, "the drone never bit the soldier once the beam let go")
					end)
				end)
			end)
		end)
	end)
end

-- A desolator held by a beam gives off no radiation, even deployed; once the beam has let go, it does, so the case
-- can't pass merely because it never could. Once the beam holds it, the script grants it the condition its deploy
-- grants, as if it had deployed before. A neutral soldier, whom nothing here aims at, stands two cells from it, well
-- inside its radiation.
RunHeldDesolatorHarmless = function(onDone)
	local case = "held-desolator-harmless"
	TestMap.Look(HeldDesolatorHarmlessLane)

	local legionnaire = CreateLegionnaire(HeldDesolatorHarmlessLane)
	local cell = HeldDesolatorHarmlessLane + TargetOffset
	local desolator = CreateHoldingFire("deso", Enemy, cell)
	local soldier = CreateHoldingFire("e2", Neutral, cell + CVec.New(0, -2))

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(desolator, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			desolator.GrantCondition("deployed")

			Trigger.AfterDelay(HoldDelay, function()
				if IsHurt(soldier) then
					TestMap.Report(case, false, "the held desolator's radiation hurt the soldier")
					return
				end

				WhenReleased(legionnaire, function()
					TestMap.WaitFor(case, function() return IsHurt(soldier) end, HoldDelay, function()
						TestMap.Report(case, true, "the held desolator gave off no radiation, and did once let go")
						onDone()
					end, "the desolator gave off no radiation once the beam let go")
				end)
			end)
		end)
	end)
end

-- A construction yard held by a beam doesn't undeploy when told to, so it can't escape the beam as a vehicle; once the
-- beam has let go, it does, so the case can't pass merely because it never could.
RunHeldYardStays = function(onDone)
	local case = "held-yard-stays"
	TestMap.Look(HeldYardStaysLane)

	local legionnaire = CreateLegionnaire(HeldYardStaysLane)
	local yard = HeldYard

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(yard, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			yard.Deploy()

			Trigger.AfterDelay(HoldDelay, function()
				if yard.IsDead then
					TestMap.Report(case, false, "the held yard undeployed")
					return
				end

				WhenReleased(legionnaire, function()
					yard.Deploy()
					TestMap.WaitFor(case, function() return yard.IsDead end, DateTime.Seconds(5), function()
						TestMap.Report(case, true, "the held yard stayed, and undeployed once let go")
						onDone()
					end, "the yard never undeployed once the beam let go")
				end)
			end)
		end)
	end)
end

-- A building held by a beam can't be sold: a sale started while it is held leaves it standing; once the beam has let
-- go, a sale does take it, so the case can't pass merely because it never could.
RunHeldNotSold = function(onDone)
	local case = "held-not-sold"
	TestMap.Look(HeldNotSoldLane)

	local legionnaire = CreateLegionnaire(HeldNotSoldLane)
	local plant = HeldPlant

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(plant, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			plant.Sell()

			Trigger.AfterDelay(HoldDelay, function()
				if plant.IsDead then
					TestMap.Report(case, false, "the held power plant was sold")
					return
				end

				WhenReleased(legionnaire, function()
					plant.Sell()
					TestMap.WaitFor(case, function() return plant.IsDead end, DateTime.Seconds(5), function()
						TestMap.Report(case, true, "the held power plant stayed, and was sold once let go")
						onDone()
					end, "the power plant was never sold once the beam let go")
				end)
			end)
		end)
	end)
end

-- A soldier held by a beam can't be crushed: a tank sent onto his cell leaves him alive; once the beam has let go, the
-- tank does crush him, so the case can't pass merely because it never could. The tank stands two cells from him, and a
-- soldier here never steps out of a tank's way. A crush is told from any other death by its killer, the tank.
RunHeldNotCrushed = function(onDone)
	local case = "held-not-crushed"
	TestMap.Look(HeldNotCrushedLane)

	local legionnaire = CreateLegionnaire(HeldNotCrushedLane)
	local cell = HeldNotCrushedLane + TargetOffset
	local soldier = CreateHoldingFire("e1", Enemy, cell)
	local tank = CreateHoldingFire("htnk", Tester, cell + CVec.New(0, -2))
	local crushed = false
	Trigger.OnKilled(soldier, function(_, killer) crushed = killer == tank end)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(soldier, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			tank.Move(cell)

			Trigger.AfterDelay(HoldDelay, function()
				if soldier.IsDead then
					TestMap.Report(case, false, crushed and "the tank crushed the held soldier" or "the held soldier died")
					return
				end

				WhenReleased(legionnaire, function()
					tank.Move(cell)
					TestMap.WaitFor(case, function() return soldier.IsDead end, DateTime.Seconds(5), function()
						if not crushed then
							TestMap.Report(case, false, "the soldier died of something other than the tank")
							return
						end

						TestMap.Report(case, true, "the tank left the held soldier alone, and crushed him once let go")
						onDone()
					end, "the tank never crushed the soldier once the beam let go")
				end)
			end)
		end)
	end)
end

-- A unit that changes hands while a beam holds it goes free at once, unharmed, as a shot fired at it before the
-- change no longer hits it: a tank the script hands to Tester, whose legionnaire holds it, drives off within a few
-- ticks, though the legionnaire's last shot would have held it for at least another reload.
RunHeldChangesHands = function(onDone)
	local case = "held-changes-hands"
	TestMap.Look(HeldChangesHandsLane)

	local legionnaire = CreateLegionnaire(HeldChangesHandsLane)
	local tank = CreateHoldingFire("htnk", Enemy, HeldChangesHandsLane + TargetOffset, Angle.SouthEast)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(tank, true, true)

		Trigger.AfterDelay(HoldDelay, function()
			tank.Owner = Tester
			tank.Move(HeldChangesHandsLane + CVec.New(6, 0))

			WhenMoved(tank, HoldWindow / 5, function(ticks)
				if tank.Health < tank.MaxHealth then
					TestMap.Report(case, false, "the tank was hurt")
					return
				end

				TestMap.Report(case, true, "the tank drove off unharmed " .. ticks .. " ticks after it changed hands")
				onDone()
			end, function() TestMap.Report(case, false, "the tank stayed frozen after it changed hands") end)
		end)
	end)
end

-- A building held by a beam can't be captured, which would take it out of the beam's reach as a sale would: an
-- engineer of Tester's ordered to capture a held power plant leaves it Enemy's; once the beam has let go, the engineer
-- does capture it, so the case can't pass merely because it never could.
RunHeldNotCaptured = function(onDone)
	local case = "held-not-captured"
	TestMap.Look(HeldNotCapturedLane)

	local legionnaire = CreateLegionnaire(HeldNotCapturedLane)
	local plant = CapturePlant
	local engineer = Actor.Create("engineer", true, { Owner = Tester, Location = HeldNotCapturedLane + CVec.New(2, 2) })

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(plant, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			engineer.Capture(plant)

			Trigger.AfterDelay(HoldDelay, function()
				if plant.Owner ~= Enemy then
					TestMap.Report(case, false, "the held power plant was captured")
					return
				end

				WhenReleased(legionnaire, function()
					engineer.Capture(plant)
					TestMap.WaitFor(case, function() return plant.Owner == Tester end, DateTime.Seconds(10), function()
						TestMap.Report(case, true, "the held power plant stayed Enemy's, and was captured once let go")
						onDone()
					end, "the power plant was never captured once the beam let go")
				end)
			end)
		end)
	end)
end

-- A legionnaire a beam holds can't teleport, which would take it out of the beam's reach: one the script holds,
-- ordered to teleport, stays where it stood, while a free one beside it, given the same order, is at once where it was
-- sent. Once let go, the held one walks off towards where it was sent, as its order goes on as a walk once the
-- teleport has failed. The script holds it by granting it the frozen condition, as a beam's hold does.
RunHeldNoTeleport = function(onDone)
	local case = "held-no-teleport"
	TestMap.Look(HeldNoTeleportLane)

	local held = CreateLegionnaire(HeldNoTeleportLane)
	local free = CreateLegionnaire(HeldNoTeleportLane + CVec.New(2, 2))
	local freeTo = HeldNoTeleportLane + CVec.New(6, 2)

	Trigger.AfterDelay(SettleDelay, function()
		local hold = held.GrantCondition("chronodisable")
		held.OrderTeleport(HeldNoTeleportLane + CVec.New(8, 0))
		free.OrderTeleport(freeTo)

		Trigger.AfterDelay(OrderDelay, function()
			if free.Location ~= freeTo then
				TestMap.Report(case, false, "the free legionnaire never teleported")
				return
			end

			if held.Location ~= HeldNoTeleportLane then
				TestMap.Report(case, false, "the held legionnaire teleported")
				return
			end

			held.RevokeCondition(hold)
			WhenMoved(held, DateTime.Seconds(5), function()
				TestMap.Report(case, true, "the held legionnaire stayed while the free one teleported, and walked off "
					.. "once let go")
				onDone()
			end, function() TestMap.Report(case, false, "the legionnaire never moved once let go") end)
		end)
	end)
end

-- A deploy queued before a hold waits for its end, as a held unit's other orders do: a terrorist told to wait a moment
-- and then to deploy, which blows him up, is held before the wait is over, and stays whole until the beam lets go.
-- Once it has, he goes off, so the case can't pass merely because he never could. A terrorist has no deploy facing, so
-- no turn, which a hold would stop, comes before his deploy: the case tests the deploy's own wait. The case runs last,
-- so his blast can touch no later case's lane.
RunHeldDeployWaits = function(onDone)
	local case = "held-deploy-waits"
	TestMap.Look(HeldDeployWaitsLane)

	local legionnaire = CreateLegionnaire(HeldDeployWaitsLane)
	local terrorist = CreateHoldingFire("terror", Enemy, HeldDeployWaitsLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		-- The beam holds him within OrderDelay, at least a second before his wait is over.
		terrorist.Wait(OrderDelay * 2)
		terrorist.OrderDeploy()
		legionnaire.Attack(terrorist, true, true)

		Trigger.AfterDelay(OrderDelay + HoldDelay, function()
			if terrorist.IsDead then
				TestMap.Report(case, false, "the held terrorist went off")
				return
			end

			WhenReleased(legionnaire, function()
				TestMap.WaitFor(case, function() return terrorist.IsDead end, DateTime.Seconds(5), function()
					TestMap.Report(case, true, "the held terrorist stayed whole, and went off once let go")
					onDone()
				end, "the terrorist never went off once the beam let go")
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("chrono", { "frozen", "strength-ratio", "elite-faster", "released-unharmed", "beams-add-up",
		"erased-credited", "drone-erased-with-host", "never-aircraft", "splash-harmless", "building-erased",
		"transport-frozen", "slowed-reload-erases", "killed-releases", "drone-held", "parachute-out-of-reach",
		"submerged-out-of-reach", "rocketeer-out-of-reach", "held-sub-surfaced", "ifv-erases",
		"radiation-harmless", "held-mid-leap", "held-bite-mid-leap", "held-desolator-harmless", "held-yard-stays",
		"held-not-sold", "held-not-crushed", "held-changes-hands", "held-not-captured", "held-no-teleport",
		"held-deploy-waits" })

	TestMap.RunInTurn({ RunFrozen, RunStrengthRatio, RunEliteFaster, RunReleasedUnharmed, RunBeamsAddUp,
		RunErasedCredited, RunDroneErasedWithHost, RunNeverAircraft, RunSplashHarmless, RunBuildingErased,
		RunTransportFrozen, RunSlowedReloadErases, RunKilledReleases, RunDroneHeld, RunParachuteOutOfReach,
		RunSubmergedOutOfReach, RunRocketeerOutOfReach, RunHeldSubSurfaced, RunIfvErases,
		RunRadiationHarmless, RunHeldMidLeap, RunHeldBiteMidLeap, RunHeldDesolatorHarmless, RunHeldYardStays,
		RunHeldNotSold, RunHeldNotCrushed, RunHeldChangesHands, RunHeldNotCaptured, RunHeldNoTeleport,
		RunHeldDeployWaits })
end
