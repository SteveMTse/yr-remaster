--[[
   Regression test for the chaos drone's berserk gas (caos, docs/design/berserk-gas.md): the units it reaches take no
   orders and attack whatever is nearest, their own side's units among them, for as long as the gas gives them.

   It plays itself. Run
     tools/testmaps/run_test_map.py berserk-gas
   which starts the game on this map and prints the "TEST berserk-gas" lines of the lua log.
   Tester owns the drones, Yuri and the Magnetrons, Enemy the units they gas, and Friend, Tester's ally, one tank,
   unless a case says otherwise. Each case places its own actors in a lane of its own, but for the sentry guns of
   building-unaffected and spares-what-gas-spares, which the map places, since a building a script creates plays its
   build-up first. Every unit holds its fire, so that it fires only when berserk or ordered, but for the drones of
   spares-what-gas-spares and lifted-spared, which a case leaves to themselves. A lane's drone stands on its cell,
   facing east: a tank one cell east of it, Near, is gassed for NearTime, one two cells east, Far, for half as long,
   and one Aside, three rows south of Near, is beyond the gas but within a berserk tank's reach. The cases, in the
   order they run:
     turns-on-own-side               a gassed tank fires on its own side's tank Aside;
     own-units-unaffected            a tank of the drone's own side in the gas obeys on, as an enemy tank goes berserk;
     ally-affected                   an ally's tank in the gas goes berserk;
     immune-unaffected               a tank immune to the gas obeys on;
     building-unaffected             a sentry gun in the gas takes orders on;
     berserk-ends                    a gassed tank obeys again once NearTime has run out, and fires no more;
     longer-hit-extends              one gassed again, for longer, stays berserk until the second gassing runs out;
     shorter-hit-keeps-time          one gassed again, for less, stays berserk until the first runs out;
     berserk-friendly-spared         a berserk tank passes over a nearer tank that berserk units spare, and fires on a
                                     farther one;
     unarmed-stands                  a berserk bus, unarmed, stands still and harms nothing;
     drone-death-keeps-berserk       a tank whose drone dies as it bursts stays berserk for its whole time;
     controlled-stays-berserk        a berserk tank that Yuri takes stays berserk, and fires on its new side's tank;
     controlled-by-firer-unaffected  a tank that Yuri holds for the drone's side obeys on in the gas;
     frozen-unaffected               a tank a temporal beam holds takes no gas;
     frozen-berserk-pauses           a berserk tank that a beam holds fires on nothing while held, and its time runs on;
     passengers-untouched            a bus goes berserk, and the soldiers aboard it take no gas;
     deploy-releases-gas             the drone's deploy sends the tank Near it berserk, as its attack does;
     harvester-back-to-work          a harvester goes back to work once it comes to its senses;
     no-time-no-berserk              a tank whose armour the gas gives no time obeys on;
     iron-curtain-no-berserk         a tank under the iron curtain obeys on, as the tank beside it goes berserk;
     spares-what-gas-spares          a drone left to itself bursts its gas beside neither a tank immune to it nor a
                                     sentry gun, but at once for a tank farther off that the gas can send berserk;
     lifted-spared                   a drone left to itself bursts no gas under a tank that a tractor beam holds in the
                                     air, but at once when the tank comes down, and the gas another drone bursts
                                     there for a tank on the ground spares the one in the air;
     lifted-stays-berserk            a berserk tank that a beam lifts fires on the Magnetron from the air and takes no
                                     order, not even one to attack, which it takes there once it comes to its senses;
     picks-without-priorities        a gassed tank that never picks a target by itself, having no target priorities,
                                     fires on its own side's tank Aside all the same;
     on-high-bridge                  a drone on a high bridge gasses the tank beside it there, and not one under it.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's lane as it starts, so a run can also be watched, and a case that passes takes its actors off
   the map, so that no berserk unit lingers.

   The map's rules and weapons fix the numbers the cases check: the gas's time, reach and falloff, the armour of the
   units it reaches, and their health, which outlasts every shot here, the tractor beam's reach and how it lifts the
   tank. They also mark a tank immune to the gas and one that berserk units spare, as the rules import marks the types
   the game's rules name, give the Apocalypse tank an armour that the gas gives no time, and lay the deck of a high
   bridge, which isn't drawn, along the lane of on-high-bridge.
]]

-- The sentry guns the map places: see above.
-- luacheck: read globals BuildingUnaffectedGun SparesWhatGasSparesGun

Tester = Player.GetPlayer("Tester")
Friend = Player.GetPlayer("Friend")
Enemy = Player.GetPlayer("Enemy")

-- Every case has a lane of its own, eight rows or twenty columns from the next, far beyond the gas's two cells and a
-- berserk tank's reach. A cell is on this isometric map only where its x is well above its y.
TurnsOnOwnSideLane = CPos.New(20, 6)
OwnUnitsUnaffectedLane = CPos.New(40, 6)
AllyAffectedLane = CPos.New(60, 6)
ImmuneUnaffectedLane = CPos.New(80, 6)
BuildingUnaffectedLane = CPos.New(100, 6)
BerserkEndsLane = CPos.New(28, 14)
LongerHitExtendsLane = CPos.New(48, 14)
ShorterHitKeepsTimeLane = CPos.New(68, 14)
BerserkFriendlySparedLane = CPos.New(88, 14)
UnarmedStandsLane = CPos.New(108, 14)
DroneDeathKeepsBerserkLane = CPos.New(36, 22)
ControlledStaysBerserkLane = CPos.New(56, 22)
ControlledByFirerUnaffectedLane = CPos.New(76, 22)
FrozenUnaffectedLane = CPos.New(96, 22)
FrozenBerserkPausesLane = CPos.New(44, 30)
PassengersUntouchedLane = CPos.New(64, 30)
DeployReleasesGasLane = CPos.New(84, 30)
HarvesterBackToWorkLane = CPos.New(104, 30)
NoTimeNoBerserkLane = CPos.New(52, 38)
IronCurtainNoBerserkLane = CPos.New(72, 38)
SparesWhatGasSparesLane = CPos.New(92, 38)
LiftedSparedLane = CPos.New(60, 46)
LiftedStaysBerserkLane = CPos.New(80, 46)
PicksWithoutPrioritiesLane = CPos.New(40, -2)
OnHighBridgeLane = CPos.New(60, -2)

-- Where a lane's units stand, from its drone. The map's gas reaches two cells: a unit Near the drone, or Beside it,
-- one cell south, takes its whole time, and one Far from it half. One Aside, three rows south of Near, is beyond the
-- gas but within a berserk tank's reach. A second drone BesideNear, one cell from both, reaches a unit Beside the first
-- and one Near it, even one a tractor beam holds in the air there.
Near = CVec.New(1, 0)
Far = CVec.New(2, 0)
Beside = CVec.New(0, 1)
Aside = CVec.New(1, 3)
BesideNear = CVec.New(1, 1)

-- What the map's gas gives a heavy tank Near the drone, in ticks: its damage at the heavy armour's share. A tank Far
-- from it takes half as long.
NearTime = 160

-- A berserk unit is seen obeying again within a tick or two of its time's end.
EndSlack = 3

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second after
-- it places them.
SettleDelay = DateTime.Seconds(1)

-- A drone turns to a target within its reach and bursts its gas within a second or two.
GasTimeout = DateTime.Seconds(5)

-- A berserk tank turns its turret to the unit it picks and fires within a few seconds, well inside NearTime.
FireTimeout = DateTime.Seconds(5)

-- Long enough for a unit that would go berserk, move or fire to have done it.
HoldDelay = DateTime.Seconds(4)

-- A shell fired just before its tank stops being berserk, or is held, lands this many ticks later at the most.
ShellFlight = 10

-- Yuri takes a tank four cells from him within a few seconds of his order.
ControlTimeout = DateTime.Seconds(5)

-- A Magnetron Far from its lane's drone, beside the tank Near it, lifts the tank straight up, as that hangs no closer
-- to it: the beam takes the tank within a few seconds and lifts it in two, to where it is an air target alone, from
-- AirborneHeight up, as the map's rules say.
AirborneHeight = 832
LiftTimeout = DateTime.Seconds(10)

-- A unit is berserk while it refuses every order. The gas's refusal is the only one that a unit here has, so whether
-- the unit takes a Stop tells.
IsBerserk = function(actor)
	return not actor.AcceptsOrder("Stop")
end

-- Orders the drone to fire its gas at the target and calls onBurst with the tick on which the marker, a unit the gas
-- reaches, is first seen berserk, looking every tick; fails the case if it isn't within GasTimeout.
Gas = function(case, drone, target, marker, onBurst)
	drone.Attack(target, false, true)
	TestMap.Poll(1, GasTimeout, function() return IsBerserk(marker) end, function()
		onBurst(DateTime.GameTime)
	end, function()
		TestMap.Report(case, false, "the gas never sent the " .. marker.Type .. " berserk")
	end)
end

-- Calls onObeys with the tick on which the unit is first seen taking orders again, looking every tick; fails the case
-- if it is still berserk well after the longest time a case gives.
WhenObeys = function(case, actor, onObeys)
	TestMap.Poll(1, 2 * NearTime, function() return not IsBerserk(actor) end, function()
		onObeys(DateTime.GameTime)
	end, function()
		TestMap.Report(case, false, "the " .. actor.Type .. " was still berserk " .. 2 * NearTime .. " ticks on")
	end)
end

-- True if the unit stopped being berserk `expected` ticks after `from`, give or take EndSlack; fails the case with the
-- time it was berserk otherwise.
EndedAfter = function(case, ended, from, expected)
	local took = ended - from
	if math.abs(took - expected) > EndSlack then
		TestMap.Report(case, false, "berserk for " .. took .. " ticks, where " .. expected .. " were expected")
		return false
	end

	return true
end

-- Orders the Magnetron to lift the tank and calls onAirborne once its beam holds the tank as an air target, looking
-- every tick; fails the case if it doesn't within LiftTimeout.
LiftIntoAir = function(case, magnetron, tank, onAirborne)
	magnetron.Attack(tank, false)
	TestMap.Poll(1, LiftTimeout, function()
		return tank.LiftedBy == magnetron and tank.CenterPosition.Z >= AirborneHeight
	end, onAirborne, function()
		TestMap.Report(case, false, "the beam never lifted the tank into the air")
	end)
end

-- The first of the recorded hits that landed from tick `from` to tick `to`, or nil.
HitBetween = function(hits, from, to)
	for _, hit in ipairs(hits) do
		if hit.Tick >= from and hit.Tick <= to then
			return hit
		end
	end

	return nil
end

-- Passes the case, takes its actors off the map so that none of them reaches a later case's, and starts the next case.
Pass = function(case, detail, actors, onDone)
	TestMap.Report(case, true, detail)
	Utils.Do(actors, Remove)

	onDone()
end

-- The cases follow, in the order they run.

-- A tank the gas reaches attacks the nearest unit it can hit, whoever owns it: once the drone is gone, its own side's
-- tank Aside.
RunTurnsOnOwnSide = function(onDone)
	local case = "turns-on-own-side"
	TestMap.Look(TurnsOnOwnSideLane)

	local drone = CreateHoldingFire("caos", Tester, TurnsOnOwnSideLane)
	local tank = CreateHoldingFire("htnk", Enemy, TurnsOnOwnSideLane + Near)
	local own = CreateHoldingFire("htnk", Enemy, TurnsOnOwnSideLane + Aside)
	local hits = RecordHits(own, tank)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function()
			Remove(drone)
			TestMap.WaitFor(case, function() return #hits > 0 end, FireTimeout, function()
				Pass(case, "the gassed tank fired on its own side's tank", { tank, own }, onDone)
			end, "the gassed tank never fired on its own side's tank")
		end)
	end)
end

-- The gas spares the drone's own side: its tank beside the drone obeys on, while the enemy's beside it goes berserk.
RunOwnUnitsUnaffected = function(onDone)
	local case = "own-units-unaffected"
	TestMap.Look(OwnUnitsUnaffectedLane)

	local drone = CreateHoldingFire("caos", Tester, OwnUnitsUnaffectedLane)
	local enemy = CreateHoldingFire("htnk", Enemy, OwnUnitsUnaffectedLane + Near)
	local own = CreateHoldingFire("htnk", Tester, OwnUnitsUnaffectedLane + Beside)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, enemy, enemy, function()
			if IsBerserk(own) then
				TestMap.Report(case, false, "the drone's own side's tank went berserk")
				return
			end

			Trigger.AfterDelay(HoldDelay, function()
				if IsBerserk(own) then
					TestMap.Report(case, false, "the drone's own side's tank went berserk")
					return
				end

				Pass(case, "the drone's own side's tank obeyed on, beside an enemy tank the gas sent berserk",
					{ drone, enemy, own }, onDone)
			end)
		end)
	end)
end

-- The gas spares only the drone's own side: an ally's tank in it goes berserk, as an enemy's does.
RunAllyAffected = function(onDone)
	local case = "ally-affected"
	TestMap.Look(AllyAffectedLane)

	local drone = CreateHoldingFire("caos", Tester, AllyAffectedLane)
	local enemy = CreateHoldingFire("htnk", Enemy, AllyAffectedLane + Near)
	local ally = CreateHoldingFire("htnk", Friend, AllyAffectedLane + Beside)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, enemy, enemy, function()
			if not IsBerserk(ally) then
				TestMap.Report(case, false, "the ally's tank in the gas obeyed on")
				return
			end

			Pass(case, "the ally's tank in the gas went berserk", { drone, enemy, ally }, onDone)
		end)
	end)
end

-- A unit immune to the gas obeys on in it: the map's rules make the tank immune, as the import makes the types immune
-- to psionics.
RunImmuneUnaffected = function(onDone)
	local case = "immune-unaffected"
	TestMap.Look(ImmuneUnaffectedLane)

	local drone = CreateHoldingFire("caos", Tester, ImmuneUnaffectedLane)
	local enemy = CreateHoldingFire("htnk", Enemy, ImmuneUnaffectedLane + Near)
	local immune = CreateHoldingFire("ttnk", Enemy, ImmuneUnaffectedLane + Beside)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, enemy, enemy, function()
			if IsBerserk(immune) then
				TestMap.Report(case, false, "the tank immune to the gas went berserk")
				return
			end

			Pass(case, "the tank immune to the gas obeyed on, beside a tank the gas sent berserk",
				{ drone, enemy, immune }, onDone)
		end)
	end)
end

-- Buildings take no gas: the sentry gun in it takes orders on. The gun must live for its orders to say anything.
RunBuildingUnaffected = function(onDone)
	local case = "building-unaffected"
	TestMap.Look(BuildingUnaffectedLane)

	local drone = CreateHoldingFire("caos", Tester, BuildingUnaffectedLane)
	local enemy = CreateHoldingFire("htnk", Enemy, BuildingUnaffectedLane + Near)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, enemy, enemy, function()
			if BuildingUnaffectedGun.IsDead then
				TestMap.Report(case, false, "the sentry gun died, so the case shows nothing")
				return
			end

			if IsBerserk(BuildingUnaffectedGun) then
				TestMap.Report(case, false, "the sentry gun in the gas refused orders")
				return
			end

			Trigger.AfterDelay(HoldDelay, function()
				if BuildingUnaffectedGun.IsDead then
					TestMap.Report(case, false, "the sentry gun died, so the case shows nothing")
					return
				end

				if IsBerserk(BuildingUnaffectedGun) then
					TestMap.Report(case, false, "the sentry gun in the gas refused orders")
					return
				end

				Pass(case, "the sentry gun in the gas took orders on, beside a tank the gas sent berserk",
					{ drone, enemy, BuildingUnaffectedGun }, onDone)
			end)
		end)
	end)
end

-- Berserk ends when the gas's time runs out: the tank obeys again NearTime ticks after the burst, and fires on its own
-- side no more.
RunBerserkEnds = function(onDone)
	local case = "berserk-ends"
	TestMap.Look(BerserkEndsLane)

	local drone = CreateHoldingFire("caos", Tester, BerserkEndsLane)
	local tank = CreateHoldingFire("htnk", Enemy, BerserkEndsLane + Near)
	local own = CreateHoldingFire("htnk", Enemy, BerserkEndsLane + Aside)
	local hits = RecordHits(own, tank)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function(burst)
			Remove(drone)
			WhenObeys(case, tank, function(ended)
				if not EndedAfter(case, ended, burst, NearTime) then
					return
				end

				if #hits == 0 then
					TestMap.Report(case, false, "the gassed tank never fired on its own side's tank while berserk")
					return
				end

				Trigger.AfterDelay(HoldDelay, function()
					local late = HitBetween(hits, ended + ShellFlight, DateTime.GameTime)
					if late then
						TestMap.Report(case, false, "the tank fired on its own side's tank on tick " .. late.Tick ..
							", after it came to its senses on tick " .. ended)
						return
					end

					Pass(case, "berserk for " .. NearTime .. " ticks, the tank then obeyed and fired no more", { tank, own },
						onDone)
				end)
			end)
		end)
	end)
end

-- A second gassing that gives a berserk tank longer than it has left extends its time: the tank, Far from the first
-- drone and Near the second, stays berserk until the second gassing's time runs out.
RunLongerHitExtends = function(onDone)
	local case = "longer-hit-extends"
	TestMap.Look(LongerHitExtendsLane)

	local first = CreateHoldingFire("caos", Tester, LongerHitExtendsLane)
	local second = CreateHoldingFire("caos", Tester, LongerHitExtendsLane + CVec.New(2, 1))
	local tank = CreateHoldingFire("htnk", Enemy, LongerHitExtendsLane + Far)
	local marker = CreateHoldingFire("htnk", Enemy, LongerHitExtendsLane + CVec.New(2, 2))

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, first, tank, tank, function()
			if IsBerserk(marker) then
				TestMap.Report(case, false, "the first gas reached the marker, so the second can't be seen")
				return
			end

			Remove(first)
			Trigger.AfterDelay(20, function()
				Gas(case, second, marker, marker, function(secondBurst)
					Remove(second)
					WhenObeys(case, tank, function(ended)
						if EndedAfter(case, ended, secondBurst, NearTime) then
							Pass(case, "gassed again for longer, the tank stayed berserk until the second gassing ran out",
								{ tank, marker }, onDone)
						end
					end)
				end)
			end)
		end)
	end)
end

-- A second gassing that gives a berserk tank less than it has left changes nothing: the tank, Near the first drone and
-- Far from the second, keeps the first gassing's time.
RunShorterHitKeepsTime = function(onDone)
	local case = "shorter-hit-keeps-time"
	TestMap.Look(ShorterHitKeepsTimeLane)

	local first = CreateHoldingFire("caos", Tester, ShorterHitKeepsTimeLane)
	local second = CreateHoldingFire("caos", Tester, ShorterHitKeepsTimeLane + CVec.New(1, 2))
	local tank = CreateHoldingFire("htnk", Enemy, ShorterHitKeepsTimeLane + Near)
	local marker = CreateHoldingFire("htnk", Enemy, ShorterHitKeepsTimeLane + Aside)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, first, tank, tank, function(firstBurst)
			if IsBerserk(marker) then
				TestMap.Report(case, false, "the first gas reached the marker, so the second can't be seen")
				return
			end

			Remove(first)
			Trigger.AfterDelay(20, function()
				Gas(case, second, marker, marker, function()
					Remove(second)
					WhenObeys(case, tank, function(ended)
						if EndedAfter(case, ended, firstBurst, NearTime) then
							Pass(case, "gassed again for less, the tank stayed berserk until the first gassing ran out",
								{ tank, marker }, onDone)
						end
					end)
				end)
			end)
		end)
	end)
end

-- A berserk tank spares what berserk units spare: it passes over the nearer tank, which the map's rules make one, and
-- fires on the farther.
RunBerserkFriendlySpared = function(onDone)
	local case = "berserk-friendly-spared"
	TestMap.Look(BerserkFriendlySparedLane)

	local drone = CreateHoldingFire("caos", Tester, BerserkFriendlySparedLane)
	local tank = CreateHoldingFire("htnk", Enemy, BerserkFriendlySparedLane + Near)
	local friendly = CreateHoldingFire("mtnk", Enemy, BerserkFriendlySparedLane + Aside)
	local farther = CreateHoldingFire("htnk", Enemy, BerserkFriendlySparedLane + CVec.New(5, 0))

	local friendlyHits = RecordHits(friendly, tank)
	local fartherHits = RecordHits(farther, tank)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function()
			Remove(drone)
			TestMap.WaitFor(case, function() return #friendlyHits > 0 or #fartherHits > 0 end, FireTimeout, function()
				if #friendlyHits > 0 then
					TestMap.Report(case, false, "the berserk tank fired on the tank that berserk units spare")
					return
				end

				Pass(case, "the berserk tank passed over the nearer tank that berserk units spare, and fired on the farther one",
					{ tank, friendly, farther }, onDone)
			end, "the berserk tank fired on neither tank")
		end)
	end)
end

-- A berserk unit with no weapon stands where the gas left it and harms nothing.
RunUnarmedStands = function(onDone)
	local case = "unarmed-stands"
	TestMap.Look(UnarmedStandsLane)

	local drone = CreateHoldingFire("caos", Tester, UnarmedStandsLane)
	local bus = CreateHoldingFire("bus", Enemy, UnarmedStandsLane + Near)
	local tank = CreateHoldingFire("htnk", Enemy, UnarmedStandsLane + Aside)

	local hits = RecordHits(tank, bus)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, bus, bus, function()
			Remove(drone)
			local cell = bus.Location
			Trigger.AfterDelay(HoldDelay, function()
				if not IsBerserk(bus) then
					TestMap.Report(case, false, "the bus came to its senses too soon")
					return
				end

				if bus.Location ~= cell then
					TestMap.Report(case, false, "the berserk bus moved")
					return
				end

				if #hits > 0 then
					TestMap.Report(case, false, "the berserk bus harmed the tank")
					return
				end

				Pass(case, "the berserk bus, unarmed, stood still and harmed nothing", { bus, tank }, onDone)
			end)
		end)
	end)
end

-- Berserk outlives the drone: a tank whose drone is killed as its gas bursts stays berserk for its whole time.
RunDroneDeathKeepsBerserk = function(onDone)
	local case = "drone-death-keeps-berserk"
	TestMap.Look(DroneDeathKeepsBerserkLane)

	local drone = CreateHoldingFire("caos", Tester, DroneDeathKeepsBerserkLane)
	local tank = CreateHoldingFire("htnk", Enemy, DroneDeathKeepsBerserkLane + Near)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function(burst)
			drone.Kill()
			WhenObeys(case, tank, function(ended)
				if EndedAfter(case, ended, burst, NearTime) then
					Pass(case, "berserk for its whole time, though its drone died as it burst", { tank }, onDone)
				end
			end)
		end)
	end)
end

-- A berserk tank Yuri takes stays berserk: it keeps the gas's time, and fires on its new side's tank, the nearest unit
-- once the drone is gone.
RunControlledStaysBerserk = function(onDone)
	local case = "controlled-stays-berserk"
	TestMap.Look(ControlledStaysBerserkLane)

	local drone = CreateHoldingFire("caos", Tester, ControlledStaysBerserkLane)
	local tank = CreateHoldingFire("htnk", Enemy, ControlledStaysBerserkLane + Near)
	local yuri = CreateHoldingFire("yuri", Tester, ControlledStaysBerserkLane + CVec.New(-3, 0))
	local own = CreateHoldingFire("htnk", Tester, ControlledStaysBerserkLane + CVec.New(1, 2))
	local hits = RecordHits(own, tank)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function()
			Remove(drone)
			yuri.Attack(tank, true, true)
			TestMap.Poll(1, ControlTimeout, function() return tank.Owner == Tester end, function()
				local taken = DateTime.GameTime
				if not IsBerserk(tank) then
					TestMap.Report(case, false, "the tank came to its senses when Yuri took it")
					return
				end

				local fired = function() return HitBetween(hits, taken, DateTime.GameTime) ~= nil end
				TestMap.WaitFor(case, fired, FireTimeout, function()
					Pass(case, "taken by Yuri, the berserk tank stayed berserk and fired on its new side's tank",
						{ tank, yuri, own }, onDone)
				end, "the tank Yuri took never fired on its new side's tank")
			end, function()
				TestMap.Report(case, false, "Yuri never took the berserk tank")
			end)
		end)
	end)
end

-- A tank Yuri holds for the drone's side is that side's while he holds it, so the gas that sends the tank beside it
-- berserk spares it.
RunControlledByFirerUnaffected = function(onDone)
	local case = "controlled-by-firer-unaffected"
	TestMap.Look(ControlledByFirerUnaffectedLane)

	local drone = CreateHoldingFire("caos", Tester, ControlledByFirerUnaffectedLane)
	local enemy = CreateHoldingFire("htnk", Enemy, ControlledByFirerUnaffectedLane + Near)
	local held = CreateHoldingFire("htnk", Enemy, ControlledByFirerUnaffectedLane + Beside)
	local yuri = CreateHoldingFire("yuri", Tester, ControlledByFirerUnaffectedLane + CVec.New(-3, 1))

	Trigger.AfterDelay(SettleDelay, function()
		yuri.Attack(held, true, true)
		TestMap.Poll(1, ControlTimeout, function() return held.Owner == Tester end, function()
			Gas(case, drone, enemy, enemy, function()
				if IsBerserk(held) then
					TestMap.Report(case, false, "the tank Yuri holds for the drone's side went berserk")
					return
				end

				Trigger.AfterDelay(HoldDelay, function()
					if IsBerserk(held) then
						TestMap.Report(case, false, "the tank Yuri holds for the drone's side went berserk")
						return
					end

					Pass(case, "the tank Yuri holds for the drone's side obeyed on, beside a tank the gas sent berserk",
						{ drone, enemy, held, yuri }, onDone)
				end)
			end)
		end, function()
			TestMap.Report(case, false, "Yuri never took the tank")
		end)
	end)
end

-- A tank a temporal beam holds is no target for the gas: let go, it obeys as before. Held, it takes no orders, so the
-- check comes two ticks after it is let go.
RunFrozenUnaffected = function(onDone)
	local case = "frozen-unaffected"
	TestMap.Look(FrozenUnaffectedLane)

	local drone = CreateHoldingFire("caos", Tester, FrozenUnaffectedLane)
	local enemy = CreateHoldingFire("htnk", Enemy, FrozenUnaffectedLane + Near)
	local held = CreateHoldingFire("htnk", Enemy, FrozenUnaffectedLane + Beside)

	Trigger.AfterDelay(SettleDelay, function()
		-- Held as a temporal beam holds a unit.
		local hold = held.GrantCondition("chronodisable")
		Gas(case, drone, enemy, enemy, function()
			held.RevokeCondition(hold)
			Trigger.AfterDelay(2, function()
				if IsBerserk(held) then
					TestMap.Report(case, false, "the tank held during the gas was berserk once let go")
					return
				end

				Pass(case, "the tank a temporal beam held took no gas", { drone, enemy, held }, onDone)
			end)
		end)
	end)
end

-- A berserk tank a temporal beam holds fires on nothing while held, and its gas's time runs on through the hold: it
-- obeys again NearTime ticks after the burst.
RunFrozenBerserkPauses = function(onDone)
	local case = "frozen-berserk-pauses"
	TestMap.Look(FrozenBerserkPausesLane)

	local drone = CreateHoldingFire("caos", Tester, FrozenBerserkPausesLane)
	local tank = CreateHoldingFire("htnk", Enemy, FrozenBerserkPausesLane + Near)
	local own = CreateHoldingFire("htnk", Enemy, FrozenBerserkPausesLane + Aside)
	local hits = RecordHits(own, tank)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function(burst)
			Remove(drone)
			Trigger.AfterDelay(25, function()
				local hold = tank.GrantCondition("chronodisable")
				local held = DateTime.GameTime
				Trigger.AfterDelay(75, function()
					local hit = HitBetween(hits, held + ShellFlight, DateTime.GameTime)
					if hit then
						TestMap.Report(case, false, "the held tank fired on its own side's tank " .. hit.Tick - held ..
							" ticks into its hold")
						return
					end

					tank.RevokeCondition(hold)
					WhenObeys(case, tank, function(ended)
						if EndedAfter(case, ended, burst, NearTime) then
							Pass(case, "held, the berserk tank fired on nothing, and its time ran on", { tank, own }, onDone)
						end
					end)
				end)
			end)
		end)
	end)
end

-- The gas sends a bus berserk and spares the two soldiers riding in it: passengers are out of the world, where no gas
-- reaches, and they stay aboard.
RunPassengersUntouched = function(onDone)
	local case = "passengers-untouched"
	TestMap.Look(PassengersUntouchedLane)

	local drone = CreateHoldingFire("caos", Tester, PassengersUntouchedLane)
	local bus = CreateHoldingFire("bus", Enemy, PassengersUntouchedLane + Near)
	local soldiers = {}
	for i = 1, 2 do
		local soldier = Actor.Create("e1", false, { Owner = Enemy })
		bus.LoadPassenger(soldier)
		soldiers[i] = soldier
	end

	-- True if both soldiers are still aboard and obey; else reports why the case failed.
	local function soldiersUntouched()
		for _, soldier in ipairs(soldiers) do
			if soldier.IsInWorld then
				TestMap.Report(case, false, "a soldier left the bus")
				return false
			end

			if IsBerserk(soldier) then
				TestMap.Report(case, false, "a soldier aboard the berserk bus went berserk")
				return false
			end
		end

		return true
	end

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, bus, bus, function()
			if not soldiersUntouched() then
				return
			end

			Trigger.AfterDelay(HoldDelay, function()
				if not soldiersUntouched() then
					return
				end

				Pass(case, "the bus went berserk, and the soldiers aboard it took no gas", { drone, bus }, onDone)
			end)
		end)
	end)
end

-- The drone's deploy bursts the gas its attack does: the tank Near it goes berserk, though nothing ordered the drone
-- to fire.
RunDeployReleasesGas = function(onDone)
	local case = "deploy-releases-gas"
	TestMap.Look(DeployReleasesGasLane)

	local drone = CreateHoldingFire("caos", Tester, DeployReleasesGasLane)
	local tank = CreateHoldingFire("htnk", Enemy, DeployReleasesGasLane + Near)

	Trigger.AfterDelay(SettleDelay, function()
		drone.OrderTimedDeploy()
		TestMap.Poll(1, GasTimeout, function() return IsBerserk(tank) end, function()
			Pass(case, "the drone's deploy sent the tank Near it berserk", { drone, tank }, onDone)
		end, function()
			TestMap.Report(case, false, "the drone deployed, but the tank Near it never went berserk")
		end)
	end)
end

-- The gas cancels a harvester's harvest, and once it comes to its senses it goes back to work, as it does when made.
-- The map has no ore, so a harvester at work goes on looking for some, and is never idle.
RunHarvesterBackToWork = function(onDone)
	local case = "harvester-back-to-work"
	TestMap.Look(HarvesterBackToWorkLane)

	local drone = CreateHoldingFire("caos", Tester, HarvesterBackToWorkLane)

	-- Not CreateHoldingFire: the miner has no weapon, and so no stance to set.
	local miner = Actor.Create("cmin", true,
		{ Owner = Enemy, Location = HarvesterBackToWorkLane + Near, Facing = Angle.East })

	Trigger.AfterDelay(SettleDelay, function()
		-- At work from the start, as a harvester is once made: else the case would have no work to see it go back to.
		if miner.IsIdle then
			TestMap.Report(case, false, "the harvester stood idle before the gas")
			return
		end

		Gas(case, drone, miner, miner, function()
			WhenObeys(case, miner, function()
				Trigger.AfterDelay(SettleDelay, function()
					if miner.IsIdle then
						TestMap.Report(case, false, "the harvester stood idle once it came to its senses")
						return
					end

					Pass(case, "the harvester went back to work once it came to its senses", { drone, miner }, onDone)
				end)
			end)
		end)
	end)
end

-- A gassing that gives a unit no time sends it berserk neither for no time nor for good: the tank whose armour the gas
-- gives no time obeys on, as the tank beside it goes berserk. The gas reaches both on one tick, so the case looks at
-- once.
RunNoTimeNoBerserk = function(onDone)
	local case = "no-time-no-berserk"
	TestMap.Look(NoTimeNoBerserkLane)

	local drone = CreateHoldingFire("caos", Tester, NoTimeNoBerserkLane)
	local tank = CreateHoldingFire("htnk", Enemy, NoTimeNoBerserkLane + Near)
	local apoc = CreateHoldingFire("apoc", Enemy, NoTimeNoBerserkLane + Beside)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function()
			if IsBerserk(apoc) then
				TestMap.Report(case, false, "the tank the gas gives no time went berserk")
				return
			end

			Pass(case, "the tank whose armour the gas gives no time obeyed on, as the tank beside it went berserk",
				{ drone, tank, apoc }, onDone)
		end)
	end)
end

-- The iron curtain keeps the gas off as it keeps damage off.
RunIronCurtainNoBerserk = function(onDone)
	local case = "iron-curtain-no-berserk"
	TestMap.Look(IronCurtainNoBerserkLane)

	local drone = CreateHoldingFire("caos", Tester, IronCurtainNoBerserkLane)
	local tank = CreateHoldingFire("htnk", Enemy, IronCurtainNoBerserkLane + Near)
	local curtained = CreateHoldingFire("htnk", Enemy, IronCurtainNoBerserkLane + Beside)

	Trigger.AfterDelay(SettleDelay, function()
		-- Covered as the iron curtain covers it, until the case ends.
		local curtain = curtained.GrantCondition("invulnerability")
		Gas(case, drone, tank, tank, function()
			if IsBerserk(curtained) then
				TestMap.Report(case, false, "the tank under the iron curtain went berserk")
				return
			end

			curtained.RevokeCondition(curtain)
			Pass(case, "the tank under the iron curtain obeyed on, as the tank beside it went berserk",
				{ drone, tank, curtained }, onDone)
		end)
	end)
end

-- A drone left to itself aims only at what its gas can send berserk: beside a tank immune to the gas and a sentry gun
-- it bursts nothing, which the ally's tank Beside it shows, since the gas would reach that and the drone aims at no
-- ally. Once there is an enemy tank the gas can take, farther off than both, the drone bursts its gas for that one.
RunSparesWhatGasSpares = function(onDone)
	local case = "spares-what-gas-spares"
	TestMap.Look(SparesWhatGasSparesLane)

	local drone = CreateHoldingFire("caos", Tester, SparesWhatGasSparesLane)
	local immune = CreateHoldingFire("ttnk", Enemy, SparesWhatGasSparesLane + Near)
	local ally = CreateHoldingFire("htnk", Friend, SparesWhatGasSparesLane + Beside)
	drone.Stance = "AttackAnything"

	-- Berserk lasts longer than SettleDelay, so a burst before the first look still shows.
	Trigger.AfterDelay(SettleDelay, function()
		TestMap.Poll(1, HoldDelay, function() return IsBerserk(ally) end, function()
			TestMap.Report(case, false, "the drone burst its gas beside units the gas can't send berserk")
		end, function()
			if immune.IsDead or SparesWhatGasSparesGun.IsDead then
				TestMap.Report(case, false, "the immune tank or the sentry gun died, so the case shows nothing")
				return
			end

			local tank = CreateHoldingFire("htnk", Enemy, SparesWhatGasSparesLane + Far)
			TestMap.Poll(1, GasTimeout, function() return IsBerserk(tank) end, function()
				Pass(case, "the drone held its gas beside an immune tank and a sentry gun, and burst it for a tank farther off",
					{ drone, immune, ally, tank, SparesWhatGasSparesGun }, onDone)
			end, function()
				TestMap.Report(case, false, "the drone never burst its gas for the tank it can send berserk")
			end)
		end)
	end)
end

-- The drone, which aims only at what its gas can send berserk, holds its gas under a tank that a tractor beam holds in
-- the air, which the ally's tank Beside it shows. The gas of another drone, ordered to burst it for the ally's tank,
-- spares the tank above. Once the beam lets go and the tank comes down, the first drone bursts its gas for it.
RunLiftedSpared = function(onDone)
	local case = "lifted-spared"
	TestMap.Look(LiftedSparedLane)

	local drone = CreateHoldingFire("caos", Tester, LiftedSparedLane)
	local orderedDrone = CreateHoldingFire("caos", Tester, LiftedSparedLane + BesideNear)
	local tank = CreateHoldingFire("htnk", Enemy, LiftedSparedLane + Near)
	local magnetron = CreateHoldingFire("tele", Tester, LiftedSparedLane + Far)
	local ally = CreateHoldingFire("htnk", Friend, LiftedSparedLane + Beside)

	local takesGasOnceDown = function()
		magnetron.PressStop()
		TestMap.Poll(1, GasTimeout, function() return IsBerserk(tank) end, function()
			Pass(case, "the drone held its gas under a tank in the air, which another's gas spared, and burst it as the "
				.. "tank came down", { drone, orderedDrone, tank, magnetron, ally }, onDone)
		end, function()
			TestMap.Report(case, false, "the drone never burst its gas for the tank that came down")
		end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		LiftIntoAir(case, magnetron, tank, function()
			drone.Stance = "AttackAnything"
			TestMap.Poll(1, HoldDelay, function() return IsBerserk(ally) end, function()
				TestMap.Report(case, false, "the drone burst its gas under a tank in the air")
			end, function()
				Gas(case, orderedDrone, ally, ally, function()
					if IsBerserk(tank) then
						TestMap.Report(case, false, "the gas sent the tank in the air berserk")
					elseif tank.LiftedBy ~= magnetron then
						TestMap.Report(case, false, "the beam let go of the tank, so the case shows nothing")
					else
						takesGasOnceDown()
					end
				end)
			end)
		end)
	end)
end

-- A lifted vehicle takes an order to attack, but a berserk one takes none, in the air as on the ground. The berserk
-- tank fires at what is nearest from where it hangs, the Magnetron that holds it, and takes an order to attack, while
-- it still hangs there, only once it has come to its senses.
RunLiftedStaysBerserk = function(onDone)
	local case = "lifted-stays-berserk"
	TestMap.Look(LiftedStaysBerserkLane)

	local drone = CreateHoldingFire("caos", Tester, LiftedStaysBerserkLane)
	local tank = CreateHoldingFire("htnk", Enemy, LiftedStaysBerserkLane + Near)
	local magnetron = CreateHoldingFire("tele", Tester, LiftedStaysBerserkLane + Far)
	local hits = RecordHits(magnetron, tank)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function()
			Remove(drone)
			LiftIntoAir(case, magnetron, tank, function()
				local airborne = DateTime.GameTime
				if tank.AcceptsOrder("Attack") then
					TestMap.Report(case, false, "the berserk tank took an order to attack in the air")
					return
				end

				WhenObeys(case, tank, function(obeys)
					if HitBetween(hits, airborne + ShellFlight + 1, obeys) == nil then
						TestMap.Report(case, false, "the berserk tank never fired from the air")
					elseif tank.LiftedBy ~= magnetron or not tank.AcceptsOrder("Attack") or tank.AcceptsOrder("Move") then
						TestMap.Report(case, false, "the tank that came to its senses in the air didn't take an order to "
							.. "attack there, or took one to move")
					else
						Pass(case, "the berserk tank fired from the air and took no order until it came to its senses",
							{ tank, magnetron }, onDone)
					end
				end)
			end)
		end)
	end)
end

-- A unit that never picks a target by itself has no target priorities for the gas to go by. Berserk, it picks the
-- nearest unit it can hit all the same.
RunPicksWithoutPriorities = function(onDone)
	local case = "picks-without-priorities"
	TestMap.Look(PicksWithoutPrioritiesLane)

	local drone = CreateHoldingFire("caos", Tester, PicksWithoutPrioritiesLane)
	local tank = Actor.Create("htnk.passive", true,
		{ Owner = Enemy, Location = PicksWithoutPrioritiesLane + Near, Facing = Angle.East })
	local own = CreateHoldingFire("htnk", Enemy, PicksWithoutPrioritiesLane + Aside)
	local hits = RecordHits(own, tank)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function()
			Remove(drone)
			TestMap.WaitFor(case, function() return #hits > 0 end, FireTimeout, function()
				Pass(case, "the gassed tank without target priorities fired on its own side's tank", { tank, own }, onDone)
			end, "the gassed tank without target priorities never fired on its own side's tank")
		end)
	end)
end

-- The engine measures heights from the ground, so the deck of a high bridge counts as high in the air. The drone's gas
-- spreads over what the drone stands on, the deck, far above the tank on the ground beneath.
RunOnHighBridge = function(onDone)
	local case = "on-high-bridge"
	TestMap.Look(OnHighBridgeLane)

	local drone = CreateOnDeck("caos", Tester, OnHighBridgeLane)
	local tank = CreateOnDeck("htnk", Enemy, OnHighBridgeLane + Near)
	local under = CreateHoldingFire("htnk", Enemy, OnHighBridgeLane + Near)

	Trigger.AfterDelay(SettleDelay, function()
		Gas(case, drone, tank, tank, function()
			if IsBerserk(under) then
				TestMap.Report(case, false, "the gas on the bridge sent the tank under it berserk")
				return
			end

			Pass(case, "the gas sent the tank on the bridge berserk, and not the one under it", { drone, tank, under }, onDone)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("berserk-gas", { "turns-on-own-side", "own-units-unaffected", "ally-affected", "immune-unaffected",
		"building-unaffected", "berserk-ends", "longer-hit-extends", "shorter-hit-keeps-time", "berserk-friendly-spared",
		"unarmed-stands", "drone-death-keeps-berserk", "controlled-stays-berserk", "controlled-by-firer-unaffected",
		"frozen-unaffected", "frozen-berserk-pauses", "passengers-untouched", "deploy-releases-gas",
		"harvester-back-to-work", "no-time-no-berserk", "iron-curtain-no-berserk", "spares-what-gas-spares",
		"lifted-spared", "lifted-stays-berserk", "picks-without-priorities", "on-high-bridge" })

	TestMap.RunInTurn({ RunTurnsOnOwnSide, RunOwnUnitsUnaffected, RunAllyAffected, RunImmuneUnaffected,
		RunBuildingUnaffected, RunBerserkEnds, RunLongerHitExtends, RunShorterHitKeepsTime, RunBerserkFriendlySpared,
		RunUnarmedStands, RunDroneDeathKeepsBerserk, RunControlledStaysBerserk, RunControlledByFirerUnaffected,
		RunFrozenUnaffected, RunFrozenBerserkPauses, RunPassengersUntouched, RunDeployReleasesGas,
		RunHarvesterBackToWork, RunNoTimeNoBerserk, RunIronCurtainNoBerserk, RunSparesWhatGasSpares,
		RunLiftedSpared, RunLiftedStaysBerserk, RunPicksWithoutPriorities, RunOnHighBridge })
end
