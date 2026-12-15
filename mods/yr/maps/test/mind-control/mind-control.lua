--[[
   Regression test for mind control: the controllers, the units they hold, and what frees them.

   It plays itself. Run
     tools/testmaps/run_test_map.py mind-control
   which starts the game on this map and prints the "TEST mind-control" lines of the lua log.
   Tester owns the controllers, and Enemy the units they take, unless a case says otherwise; each case places its own
   actors in a lane of its own, but for the towers, their power plants and the power plants Yuri Prime takes, which the
   map places, since a building a script creates plays its build-up first. Every unit holds its fire, whoever owns it,
   so a case's units fire only when the case orders them to.

   The map's rules fix every number a case checks. The controllers whose capacity or overload a case checks are the
   map's own, built on the Mastermind's template, to which the rules import writes nothing: mind.swaps holds one unit
   and lets it go when it takes another, mind.pair holds two and refuses a third, and mind.overloaded holds any number
   and is hurt by holding them at the map's two levels. The map's rules let the towers hold two, as mind.pair does. Yuri
   and Yuri Prime hold one unit at most here, which any capacity allows. Every control weapon fires once a second
   and reaches six cells, and the Mastermind's and the tower's nick what they hit, so that a case can see a shot.
   The chrono map's weapons, which the map loads first, fix the legionnaire's beam and the drone's bite.

   The cases, in the order they run:
     one-switches           a controller that holds one unit takes another, and the first goes back;
     full-holds-fire        one that holds two refuses a third;
     full-takes-again       it takes the third once one of its two dies;
     overload-none          the overloaded Mastermind holding no unit takes no damage;
     overload-damages       holding one, it takes the first level's damage at that level's pace, and holding three,
                            the second's;
     overload-stops         once its unit dies, the damage stops;
     overload-dies-frees    it dies of its overload, and its units go back;
     overload-held          held by a beam, it takes no overload damage and keeps its unit;
     controller-frozen      a controller a beam holds keeps its unit and takes no other until let go;
     controller-killed      a controller that dies frees its unit;
     controller-erased      so does one a beam erases;
     tower-sold             so does a tower that is sold;
     tower-unpowered        a tower without power takes nothing and keeps its unit;
     controller-carried-off a controller aboard a transport that another side takes frees its unit;
     held-erased            a held unit a beam erases frees its controller's slot;
     held-frozen-freed      a held unit under a beam whose controller dies goes back, and the beam lets it go at once;
     held-not-retaken       another side's controller can't take a held unit;
     immune-untouched       no controller takes Tanya;
     prime-takes-building   Yuri can't take a power plant left open to control, and Yuri Prime can;
     building-freed         a taken power plant goes back with its power when Yuri Prime dies;
     mcv-deploys            a taken MCV deploys into a yard that stays Tester's once its controller dies;
     transport-passengers   a freed transport takes back its passengers, the one Tester loaded too;
     transport-unloaded     a GI a held transport unloads stays Tester's once the transport is freed;
     freed-aboard           a held GI aboard Tester's transport is Enemy's again when its controller dies;
     drone-host-taken       a tank a drone rides, taken for the drone's side, lets the drone out;
     drone-host-third-side  taken for a third side, it keeps the drone, which goes on hitting it;
     held-given-away        a held GI that the script gives to Rival goes free, and stays Rival's when its controller
                            dies;
     freed-retaken          a GI freed, and taken by another side's controller, on one tick goes back to its own side,
                            not the one that freed it, when that controller dies;
     freed-spared-by-ally   a GI freed on the tick that a tower allied with its side fires at it goes back to that
                            side, untaken;
     creator-lost           a held unit whose side has lost goes to Creeps when its controller dies.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's lane as it starts, so a run can also be watched.
]]

-- The towers and power plants the map places: see above.
-- luacheck: read globals TesterPlant TowerSold TowerUnpowered PrimePlant FreedPlant RivalPlant RetakeTower
-- luacheck: read globals FriendPlant FriendTower

Rival = Player.GetPlayer("Rival")
Doomed = Player.GetPlayer("Doomed")
Creeps = Player.GetPlayer("Creeps")

-- Every case has a lane of its own, twenty columns from the next, beyond any weapon's reach here: its controller
-- stands on the lane's cell, its first target four cells east, TargetOffset, and a second target two cells south of
-- that. A cell is on this isometric map only where its x is well above its y, so the lanes of later rows start
-- further east.
OneSwitchesLane = CPos.New(20, 6)
FullHoldsFireLane = CPos.New(40, 6)
FullTakesAgainLane = CPos.New(60, 6)
OverloadNoneLane = CPos.New(80, 6)
OverloadDamagesLane = CPos.New(100, 6)
OverloadStopsLane = CPos.New(120, 6)
OverloadDiesFreesLane = CPos.New(28, 14)
OverloadHeldLane = CPos.New(48, 14)
ControllerFrozenLane = CPos.New(68, 14)
ControllerKilledLane = CPos.New(88, 14)
ControllerErasedLane = CPos.New(108, 14)
TowerSoldLane = CPos.New(36, 22)
TowerUnpoweredLane = CPos.New(56, 22)
ControllerCarriedOffLane = CPos.New(76, 22)
HeldErasedLane = CPos.New(96, 22)
HeldFrozenFreedLane = CPos.New(116, 22)
HeldNotRetakenLane = CPos.New(44, 30)
ImmuneUntouchedLane = CPos.New(64, 30)
PrimeTakesBuildingLane = CPos.New(84, 30)
BuildingFreedLane = CPos.New(104, 30)
McvDeploysLane = CPos.New(52, 38)
TransportPassengersLane = CPos.New(72, 38)
TransportUnloadedLane = CPos.New(92, 38)
FreedAboardLane = CPos.New(60, 46)
DroneHostTakenLane = CPos.New(80, 46)
DroneHostThirdSideLane = CPos.New(68, 54)
CreatorLostLane = CPos.New(72, 62)

-- The rows fill the map's west half, and the later cases have their lanes in the east half, where y runs below zero.
-- The towers of freed-retaken and freed-spared-by-ally, which the map places, stand on their lanes' cells.
HeldGivenAwayLane = CPos.New(120, -20)
FreedRetakenLane = CPos.New(120, -40)
FreedSparedByAllyLane = CPos.New(120, -60)
SecondOffset = CVec.New(4, 2)

-- A transport unloads a passenger, or takes one in, within a few seconds of its order.
CargoTimeout = DateTime.Seconds(10)

-- A controller that holds one unit takes another when ordered: the first goes back to Enemy, and the second is
-- Tester's.
RunOneSwitches = function(onDone)
	local case = "one-switches"
	TestMap.Look(OneSwitchesLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, OneSwitchesLane)
	local first = CreateHoldingFire("e1", Enemy, OneSwitchesLane + TargetOffset)
	local second = CreateHoldingFire("e1", Enemy, OneSwitchesLane + SecondOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, first, function()
			TakeThen(case, controller, second, function()
				WhenOwnedBy(case, first, Enemy, function()
					TestMap.Report(case, true, "the first GI went back to Enemy as the second was taken")
					onDone()
				end, "the first GI stayed Tester's after the second was taken")
			end)
		end)
	end)
end

-- A full controller that refuses a unit holds its fire at a third GI, and keeps the two it holds (D-056). Its shots
-- nick their targets here, so the first GI's mark shows that a shot would have left one on the third.
RunFullHoldsFire = function(onDone)
	local case = "full-holds-fire"
	TestMap.Look(FullHoldsFireLane)

	local controller = CreateHoldingFire("mind.pair", Tester, FullHoldsFireLane)
	local first = CreateHoldingFire("e1", Enemy, FullHoldsFireLane + TargetOffset)
	local second = CreateHoldingFire("e1", Enemy, FullHoldsFireLane + SecondOffset)
	local third = CreateHoldingFire("e1", Enemy, FullHoldsFireLane + CVec.New(4, -2))

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, first, function()
			TakeThen(case, controller, second, function()
				if first.Health == first.MaxHealth then
					TestMap.Report(case, false, "the shot that took the first GI left no mark")
					return
				end

				controller.Attack(third, true, true)
				WhileOwnedBy(case, third, Enemy, function()
					if third.Health < third.MaxHealth then
						TestMap.Report(case, false, "the full controller fired at a third GI")
						return
					end

					if first.Owner ~= Tester or second.Owner ~= Tester then
						TestMap.Report(case, false, "the full controller let a GI go")
						return
					end

					TestMap.Report(case, true, "the full controller held its fire at a third GI and kept its two")
					onDone()
				end, "the full controller took a third GI")
			end)
		end)
	end)
end

-- A full controller takes a third GI once one of its two dies, which frees its place.
RunFullTakesAgain = function(onDone)
	local case = "full-takes-again"
	TestMap.Look(FullTakesAgainLane)

	local controller = CreateHoldingFire("mind.pair", Tester, FullTakesAgainLane)
	local first = CreateHoldingFire("e1", Enemy, FullTakesAgainLane + TargetOffset)
	local second = CreateHoldingFire("e1", Enemy, FullTakesAgainLane + SecondOffset)
	local third = CreateHoldingFire("e1", Enemy, FullTakesAgainLane + CVec.New(4, -2))

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, first, function()
			TakeThen(case, controller, second, function()
				first.Kill()
				Trigger.AfterDelay(DateTime.Seconds(1), function()
					TakeThen(case, controller, third, function()
						TestMap.Report(case, true, "once one of its two GIs died, the full controller took a third")
						onDone()
					end)
				end)
			end)
		end)
	end)
end

-- A Mastermind that holds no unit takes no overload damage.
RunOverloadNone = function(onDone)
	local case = "overload-none"
	TestMap.Look(OverloadNoneLane)

	local controller = CreateHoldingFire("mind.overloaded", Tester, OverloadNoneLane)

	Trigger.AfterDelay(SettleDelay, function()
		local health = controller.Health
		Trigger.AfterDelay(RefuseDelay, function()
			if controller.Health ~= health then
				local lost = health - controller.Health
				TestMap.Report(case, false, "holding no unit, the Mastermind lost " .. lost .. " hit points")
				return
			end

			TestMap.Report(case, true, "holding no unit, the Mastermind took no damage")
			onDone()
		end)
	end)
end

-- A Mastermind takes its overload's damage at the pace of the level its count is in: holding one GI, the first
-- level's 10 every 25 ticks, and holding three, the second's 50 every 10 (D-057).
RunOverloadDamages = function(onDone)
	local case = "overload-damages"
	TestMap.Look(OverloadDamagesLane)

	local controller = CreateHoldingFire("mind.overloaded", Tester, OverloadDamagesLane)
	local first = CreateHoldingFire("e1", Enemy, OverloadDamagesLane + TargetOffset)
	local second = CreateHoldingFire("e1", Enemy, OverloadDamagesLane + SecondOffset)
	local third = CreateHoldingFire("e1", Enemy, OverloadDamagesLane + CVec.New(4, -2))

	local losses = {}
	Trigger.OnDamaged(controller, function(_, attacker, damage)
		if attacker == controller then
			losses[#losses + 1] = { Tick = DateTime.GameTime, Damage = damage }
		end
	end)

	-- What is wrong with the losses recorded after the first from of them, while the Mastermind holds what holding
	-- names: fewer than three, one not of damage, or one that doesn't follow the one before by interval; else nil.
	local function LossFault(from, damage, interval, holding)
		if #losses - from < 3 then
			return "holding " .. holding .. ", the Mastermind lost only " .. #losses - from .. " times"
		end

		for i = from + 1, #losses do
			if losses[i].Damage ~= damage then
				return "holding " .. holding .. ", a loss was " .. losses[i].Damage .. ", not " .. damage
			end
		end

		for i = from + 2, #losses do
			local gap = losses[i].Tick - losses[i - 1].Tick
			if gap ~= interval then
				return "holding " .. holding .. ", a loss came " .. gap .. " ticks after the one before"
			end
		end
	end

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, first, function()
			local holdingOne = #losses
			Trigger.AfterDelay(80, function()
				local fault = LossFault(holdingOne, 10, 25, "one GI")
				if fault then
					TestMap.Report(case, false, fault)
					return
				end

				TakeThen(case, controller, second, function()
					TakeThen(case, controller, third, function()
						local holdingThree = #losses
						Trigger.AfterDelay(40, function()
							fault = LossFault(holdingThree, 50, 10, "three GIs")
							if fault then
								TestMap.Report(case, false, fault)
								return
							end

							TestMap.Report(case, true, "holding one GI, the Mastermind lost 10 every 25 ticks, and holding "
								.. "three, 50 every 10")
							onDone()
						end)
					end)
				end)
			end)
		end)
	end)
end

-- A Mastermind whose only unit dies takes no more overload damage.
RunOverloadStops = function(onDone)
	local case = "overload-stops"
	TestMap.Look(OverloadStopsLane)

	local controller = CreateHoldingFire("mind.overloaded", Tester, OverloadStopsLane)
	local gi = CreateHoldingFire("e1", Enemy, OverloadStopsLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			TestMap.Poll(1, 50, function() return controller.Health < controller.MaxHealth end, function()
				gi.Kill()
				Trigger.AfterDelay(DateTime.Seconds(1), function()
					local health = controller.Health
					Trigger.AfterDelay(RefuseDelay, function()
						if controller.Health ~= health then
							local lost = health - controller.Health
							TestMap.Report(case, false, "the Mastermind lost " .. lost .. " hit points after its GI died")
							return
						end

						TestMap.Report(case, true, "once its GI died, the Mastermind took no more damage")
						onDone()
					end)
				end)
			end, function()
				TestMap.Report(case, false, "the Mastermind took no overload damage holding a GI")
			end)
		end)
	end)
end

-- A Mastermind that dies of its overload frees the units it holds, which go back to Enemy.
RunOverloadDiesFrees = function(onDone)
	local case = "overload-dies-frees"
	TestMap.Look(OverloadDiesFreesLane)

	local controller = CreateHoldingFire("mind.overloaded", Tester, OverloadDiesFreesLane)
	local first = CreateHoldingFire("e1", Enemy, OverloadDiesFreesLane + TargetOffset)
	local second = CreateHoldingFire("e1", Enemy, OverloadDiesFreesLane + SecondOffset)

	Trigger.AfterDelay(SettleDelay, function()
		controller.Health = 60
		TakeThen(case, controller, first, function()
			TakeThen(case, controller, second, function()
				TestMap.WaitFor(case, function() return controller.IsDead end, DateTime.Seconds(15), function()
					WhenOwnedBy(case, first, Enemy, function()
						WhenOwnedBy(case, second, Enemy, function()
							TestMap.Report(case, true, "the Mastermind died of its overload, and both GIs went back to Enemy")
							onDone()
						end, "a GI stayed Tester's after its Mastermind died")
					end, "a GI stayed Tester's after its Mastermind died")
				end, "the Mastermind outlived its overload")
			end)
		end)
	end)
end

-- A Mastermind a beam holds takes no overload damage, and keeps the unit it holds (D-052).
RunOverloadHeld = function(onDone)
	local case = "overload-held"
	TestMap.Look(OverloadHeldLane)

	local legionnaire = CreateLegionnaire(OverloadHeldLane)
	local controller = CreateHoldingFire("mind.overloaded", Enemy, OverloadHeldLane + TargetOffset)
	local gi = CreateHoldingFire("e1", Tester, OverloadHeldLane + TargetOffset + CVec.New(4, 0))

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			legionnaire.Attack(controller, true, true)
			Trigger.AfterDelay(OrderDelay, function()
				local health = controller.Health
				Trigger.AfterDelay(HoldDelay, function()
					if controller.Health < health then
						local lost = health - controller.Health
						TestMap.Report(case, false, "the held Mastermind lost " .. lost .. " hit points")
						return
					end

					if gi.Owner ~= Enemy then
						TestMap.Report(case, false, "the held Mastermind lost its GI")
						return
					end

					TestMap.Report(case, true, "held, the overloaded Mastermind took no overload damage and kept its GI")
					onDone()
				end)
			end)
		end)
	end)
end

-- A controller a beam holds keeps the unit it holds and takes no other, and takes one once the beam lets it go (D-052).
RunControllerFrozen = function(onDone)
	local case = "controller-frozen"
	TestMap.Look(ControllerFrozenLane)

	local legionnaire = CreateLegionnaire(ControllerFrozenLane)
	local controller = CreateHoldingFire("mind.pair", Enemy, ControllerFrozenLane + TargetOffset)
	local first = CreateHoldingFire("e1", Tester, ControllerFrozenLane + TargetOffset + CVec.New(4, 0))
	local second = CreateHoldingFire("e1", Tester, ControllerFrozenLane + TargetOffset + CVec.New(4, 2))

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, first, function()
			legionnaire.Attack(controller, true, true)
			Trigger.AfterDelay(OrderDelay, function()
				controller.Attack(second, true, true)
				WhileOwnedBy(case, second, Tester, function()
					if first.IsDead or first.Owner ~= Enemy then
						TestMap.Report(case, false, "the held controller lost its GI: " .. Whereabouts(first))
						return
					end

					WhenReleased(legionnaire, function()
						TakeThen(case, controller, second, function()
							TestMap.Report(case, true, "held, the controller kept its GI and took no other; let go, it "
								.. "took the second")
							onDone()
						end)
					end)
				end, "the held controller took a second GI")
			end)
		end)
	end)
end

-- A controller that dies frees its unit, which goes back to Enemy.
RunControllerKilled = function(onDone)
	local case = "controller-killed"
	TestMap.Look(ControllerKilledLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, ControllerKilledLane)
	local gi = CreateHoldingFire("e1", Enemy, ControllerKilledLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			controller.Kill()
			WhenOwnedBy(case, gi, Enemy, function()
				TestMap.Report(case, true, "the GI went back to Enemy when its controller died")
				onDone()
			end, "the GI stayed Tester's after its controller died")
		end)
	end)
end

-- A controller a beam erases frees the unit it holds (D-049).
RunControllerErased = function(onDone)
	local case = "controller-erased"
	TestMap.Look(ControllerErasedLane)

	local legionnaire = CreateLegionnaire(ControllerErasedLane)
	local controller = CreateHoldingFire("mind.swaps", Enemy, ControllerErasedLane + TargetOffset)
	local gi = CreateHoldingFire("e1", Tester, ControllerErasedLane + TargetOffset + CVec.New(4, 0))

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			legionnaire.Attack(controller, true, true)
			TestMap.WaitFor(case, function() return controller.IsDead end, EraseTicks + DateTime.Seconds(10), function()
				WhenOwnedBy(case, gi, Tester, function()
					TestMap.Report(case, true, "the beam erased the controller, and its GI went back to Tester")
					onDone()
				end, "the GI stayed Enemy's after its controller was erased")
			end, "the beam never erased the controller")
		end)
	end)
end

-- A tower sold while it holds a unit frees it: the sale disposes of the tower, and the GI goes back to Enemy.
RunTowerSold = function(onDone)
	local case = "tower-sold"
	TestMap.Look(TowerSoldLane)

	local gi = CreateHoldingFire("e1", Enemy, TowerSoldLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, TowerSold, gi, function()
			TowerSold.Sell()
			WhenOwnedBy(case, gi, Enemy, function()
				TestMap.Report(case, true, "the GI went back to Enemy when its tower was sold")
				onDone()
			end, "the GI stayed Tester's after its tower was sold")
		end)
	end)
end

-- A tower without power takes no unit and keeps the one it holds: its armament pauses. Its shots nick their targets
-- here, so an unharmed second GI shows that it didn't fire.
RunTowerUnpowered = function(onDone)
	local case = "tower-unpowered"
	TestMap.Look(TowerUnpoweredLane)

	local first = CreateHoldingFire("e1", Enemy, TowerUnpoweredLane + TargetOffset)
	local second = CreateHoldingFire("e1", Enemy, TowerUnpoweredLane + SecondOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, TowerUnpowered, first, function()
			TesterPlant.Kill()
			TestMap.WaitFor(case, function() return Tester.PowerState ~= "Normal" end, DateTime.Seconds(5), function()
				TowerUnpowered.Attack(second, true, true)
				WhileOwnedBy(case, second, Enemy, function()
					if second.Health < second.MaxHealth then
						TestMap.Report(case, false, "the tower fired without power")
						return
					end

					if first.Owner ~= Tester then
						TestMap.Report(case, false, "the tower let its GI go without power")
						return
					end

					TestMap.Report(case, true, "without power the tower held its fire and kept its GI")
					onDone()
				end, "the tower took a GI without power")
			end, "Tester's power stayed normal without its plant")
		end)
	end)
end

-- Yuri holds Rival's GI and boards a transport; when Enemy's controller takes the transport, Yuri changes hands with
-- it and frees the GI, which goes back to Rival rather than to Yuri's new side (D-058).
RunControllerCarriedOff = function(onDone)
	local case = "controller-carried-off"
	TestMap.Look(ControllerCarriedOffLane)

	local yuri = CreateHoldingFire("yuri", Tester, ControllerCarriedOffLane)
	local gi = CreateHoldingFire("e1", Rival, ControllerCarriedOffLane + TargetOffset)
	local transport = CreateHoldingFire("htk", Tester, ControllerCarriedOffLane + CVec.New(0, 2))
	local captor = CreateHoldingFire("mind.swaps", Enemy, ControllerCarriedOffLane + CVec.New(4, 4), Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, yuri, gi, function()
			yuri.EnterTransport(transport)
			TestMap.WaitFor(case, function() return not yuri.IsInWorld and transport.PassengerCount == 1 end,
				CargoTimeout, function()
					if gi.Owner ~= Tester then
						TestMap.Report(case, false, "Yuri let his GI go as he boarded")
						return
					end

					TakeThen(case, captor, transport, function()
						if yuri.Owner ~= Enemy then
							TestMap.Report(case, false, "Yuri didn't change hands with his transport: " .. Whereabouts(yuri))
							return
						end

						WhenOwnedBy(case, gi, Rival, function()
							TestMap.Report(case, true, "the transport Yuri rode was taken, and his GI went back to Rival")
							onDone()
						end, "Yuri's GI didn't go back to Rival when his transport was taken")
					end)
				end, "Yuri never boarded the transport")
		end)
	end)
end

-- A held unit a beam erases frees its slot: the full controller that held it takes another (D-049).
RunHeldErased = function(onDone)
	local case = "held-erased"
	TestMap.Look(HeldErasedLane)

	local controller = CreateHoldingFire("mind.pair", Tester, HeldErasedLane)
	local first = CreateHoldingFire("e1", Enemy, HeldErasedLane + TargetOffset)
	local second = CreateHoldingFire("e1", Enemy, HeldErasedLane + SecondOffset)
	local third = CreateHoldingFire("e1", Enemy, HeldErasedLane + CVec.New(4, -2))
	local legionnaire = CreateHoldingFire("cleg", Enemy, HeldErasedLane + CVec.New(8, 0), Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, first, function()
			TakeThen(case, controller, second, function()
				legionnaire.Attack(first, true, true)
				TestMap.WaitFor(case, function() return first.IsDead end, EraseTicks + DateTime.Seconds(10), function()
					Trigger.AfterDelay(DateTime.Seconds(1), function()
						TakeThen(case, controller, third, function()
							TestMap.Report(case, true, "a beam erased one of the full controller's GIs, and the controller "
								.. "took a third")
							onDone()
						end)
					end)
				end, "the beam never erased the held GI")
			end)
		end)
	end)
end

-- A held unit a beam holds goes back to its side when its controller dies, and the change of hands ends the hold at
-- once (D-052), while the beam's window would hold it for up to two reloads more: the GI is watched every tick, so
-- that it is ordered away as soon as it is Enemy's, and it moves within a fifth of that window.
RunHeldFrozenFreed = function(onDone)
	local case = "held-frozen-freed"
	TestMap.Look(HeldFrozenFreedLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, HeldFrozenFreedLane)
	local gi = CreateHoldingFire("e1", Enemy, HeldFrozenFreedLane + TargetOffset)
	local legionnaire = CreateHoldingFire("cleg", Enemy, HeldFrozenFreedLane + CVec.New(8, 0), Angle.West)
	local away = HeldFrozenFreedLane + TargetOffset + CVec.New(0, 2)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			legionnaire.Attack(gi, true, true)
			Trigger.AfterDelay(OrderDelay, function()
				-- Held, the GI stays where it is when ordered away; its controller's death cancels the order.
				gi.Move(away)
				WhenMoved(gi, HoldWindow / 5, function()
					TestMap.Report(case, false, "the beam never held the GI")
				end, function()
					controller.Kill()
					TestMap.Poll(1, TakeTimeout, function() return not gi.IsDead and gi.Owner == Enemy end, function()
						gi.Move(away)
						WhenMoved(gi, HoldWindow / 5, function(ticks)
							TestMap.Report(case, true, "the held GI went back to Enemy when its controller died, and moved "
								.. ticks .. " ticks after its order")
							onDone()
						end, function()
							TestMap.Report(case, false, "the GI stayed held after it went back to Enemy")
						end)
					end, function()
						TestMap.Report(case, false, "the held GI stayed Tester's after its controller died: " .. Whereabouts(gi))
					end)
				end)
			end)
		end)
	end)
end

-- No controller can take a unit another holds: upstream's target type for control needs a unit no one holds.
RunHeldNotRetaken = function(onDone)
	local case = "held-not-retaken"
	TestMap.Look(HeldNotRetakenLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, HeldNotRetakenLane)
	local gi = CreateHoldingFire("e1", Enemy, HeldNotRetakenLane + TargetOffset)
	local rival = CreateHoldingFire("mind.swaps", Rival, HeldNotRetakenLane + CVec.New(8, 0), Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			local health = gi.Health
			rival.Attack(gi, true, true)
			WhileOwnedBy(case, gi, Tester, function()
				if gi.Health < health then
					TestMap.Report(case, false, "a second controller fired at the held GI")
					return
				end

				TestMap.Report(case, true, "no second controller could take the held GI")
				onDone()
			end, "a second controller took the held GI")
		end)
	end)
end

-- Upstream's rules give Tanya no MindControllable, so no controller can aim at her: neither the Mastermind nor Yuri
-- fires at her, and she stays Enemy's.
RunImmuneUntouched = function(onDone)
	local case = "immune-untouched"
	TestMap.Look(ImmuneUntouchedLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, ImmuneUntouchedLane)
	local yuri = CreateHoldingFire("yuri", Tester, ImmuneUntouchedLane + CVec.New(0, 2))
	local tanya = CreateHoldingFire("tany", Enemy, ImmuneUntouchedLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		controller.Attack(tanya, true, true)
		yuri.Attack(tanya, true, true)
		WhileOwnedBy(case, tanya, Enemy, function()
			if tanya.Health < tanya.MaxHealth then
				TestMap.Report(case, false, "a controller fired at Tanya")
				return
			end

			TestMap.Report(case, true, "neither controller could take Tanya")
			onDone()
		end, "a controller took Tanya")
	end)
end

-- Only Yuri Prime's control weapon aims at a building left open to control: Yuri can't take the power plant, and
-- Yuri Prime takes it.
RunPrimeTakesBuilding = function(onDone)
	local case = "prime-takes-building"
	TestMap.Look(PrimeTakesBuildingLane)

	local yuri = CreateHoldingFire("yuri", Tester, PrimeTakesBuildingLane)
	local prime = CreateHoldingFire("yuripr", Tester, PrimeTakesBuildingLane + CVec.New(0, 2))

	Trigger.AfterDelay(SettleDelay, function()
		yuri.Attack(PrimePlant, true, true)
		WhileOwnedBy(case, PrimePlant, Enemy, function()
			TakeThen(case, prime, PrimePlant, function()
				TestMap.Report(case, true, "Yuri couldn't take the power plant, and Yuri Prime took it")
				onDone()
			end)
		end, "Yuri took a building")
	end)
end

-- A taken building is freed like a unit, and a power plant goes back to its side with its power.
RunBuildingFreed = function(onDone)
	local case = "building-freed"
	TestMap.Look(BuildingFreedLane)

	local prime = CreateHoldingFire("yuripr", Tester, BuildingFreedLane)

	Trigger.AfterDelay(SettleDelay, function()
		local enemyPower = Enemy.PowerProvided
		local testerPower = Tester.PowerProvided
		TakeThen(case, prime, FreedPlant, function()
			if Tester.PowerProvided <= testerPower then
				TestMap.Report(case, false, "the taken power plant gave Tester no power")
				return
			end

			prime.Kill()
			WhenOwnedBy(case, FreedPlant, Enemy, function()
				if Enemy.PowerProvided ~= enemyPower then
					TestMap.Report(case, false, "Enemy's power came back as " .. Enemy.PowerProvided .. ", not " .. enemyPower)
					return
				end

				TestMap.Report(case, true, "the freed power plant went back to Enemy with its power")
				onDone()
			end, "the power plant stayed Tester's after Yuri Prime died")
		end)
	end)
end

-- A taken MCV deploys into a yard that is its controller's side's for good: the link stays on the MCV, so the yard
-- stays Tester's when the controller dies.
RunMcvDeploys = function(onDone)
	local case = "mcv-deploys"
	TestMap.Look(McvDeploysLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, McvDeploysLane)
	local mcv = CreateHoldingFire("smcv", Enemy, McvDeploysLane + TargetOffset)

	-- The yard the MCV deployed into, or nil while there is none.
	local function Yard()
		local center = Map.CenterOfCell(McvDeploysLane + TargetOffset)
		return Map.ActorsInCircle(center, WDist.FromCells(3), function(actor) return actor.Type == "nacnst" end)[1]
	end

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, mcv, function()
			mcv.Deploy()
			TestMap.WaitFor(case, function() return mcv.IsDead and Yard() ~= nil end, DateTime.Seconds(10), function()
				local yard = Yard()
				if yard.Owner ~= Tester then
					TestMap.Report(case, false, "the yard is " .. yard.Owner.InternalName .. "'s")
					return
				end

				controller.Kill()
				WhileOwnedBy(case, yard, Tester, function()
					TestMap.Report(case, true, "the taken MCV's yard stayed Tester's after its controller died")
					onDone()
				end, "the yard left Tester when the MCV's controller died")
			end, "the taken MCV never deployed")
		end)
	end)
end

-- A freed transport takes its passengers back with it, the one its controller's side loaded too (Cargo.cs:473).
RunTransportPassengers = function(onDone)
	local case = "transport-passengers"
	TestMap.Look(TransportPassengersLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, TransportPassengersLane)
	local transport = CreateHoldingFire("htk", Enemy, TransportPassengersLane + TargetOffset)
	local enemyGi = Actor.Create("e1", false, { Owner = Enemy })
	transport.LoadPassenger(enemyGi)
	local testerGi = CreateHoldingFire("e1", Tester, TransportPassengersLane + SecondOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, transport, function()
			if enemyGi.Owner ~= Tester then
				TestMap.Report(case, false, "the GI aboard didn't change hands with its transport")
				return
			end

			testerGi.EnterTransport(transport)
			TestMap.WaitFor(case, function() return transport.PassengerCount == 2 end, CargoTimeout, function()
				controller.Kill()
				WhenOwnedBy(case, transport, Enemy, function()
					if enemyGi.Owner ~= Enemy or testerGi.Owner ~= Enemy then
						TestMap.Report(case, false, "a GI aboard the freed transport stayed Tester's")
						return
					end

					TestMap.Report(case, true, "the freed transport went back to Enemy with both its GIs, the one Tester "
						.. "loaded too")
					onDone()
				end, "the transport stayed Tester's after its controller died")
			end, "Tester's GI never boarded the taken transport")
		end)
	end)
end

-- A passenger unloaded from a transport a controller holds is the controller's side's for good: freed, the transport
-- goes back to Enemy, and the GI it unloaded stays Tester's.
RunTransportUnloaded = function(onDone)
	local case = "transport-unloaded"
	TestMap.Look(TransportUnloadedLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, TransportUnloadedLane)
	local transport = CreateHoldingFire("htk", Enemy, TransportUnloadedLane + TargetOffset)
	local gi = Actor.Create("e1", false, { Owner = Enemy })
	transport.LoadPassenger(gi)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, transport, function()
			if gi.Owner ~= Tester then
				TestMap.Report(case, false, "the GI aboard didn't change hands with its transport")
				return
			end

			transport.UnloadPassengers()
			TestMap.WaitFor(case, function() return gi.IsInWorld and not transport.HasPassengers end, CargoTimeout,
				function()
					controller.Kill()
					WhenOwnedBy(case, transport, Enemy, function()
						WhileOwnedBy(case, gi, Tester, function()
							TestMap.Report(case, true, "the freed transport went back to Enemy, and the GI it unloaded stayed Tester's")
							onDone()
						end, "the unloaded GI left Tester when its transport was freed")
					end, "the transport stayed Tester's after its controller died")
				end, "the transport never unloaded its GI")
		end)
	end)
end

-- A held unit aboard a transport of its controller's side is its creator's again when its controller dies, and
-- comes out so.
RunFreedAboard = function(onDone)
	local case = "freed-aboard"
	TestMap.Look(FreedAboardLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, FreedAboardLane)
	local gi = CreateHoldingFire("e1", Enemy, FreedAboardLane + TargetOffset)
	local transport = CreateHoldingFire("htk", Tester, FreedAboardLane + SecondOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			gi.EnterTransport(transport)
			TestMap.WaitFor(case, function() return not gi.IsInWorld and transport.PassengerCount == 1 end,
				CargoTimeout, function()
					controller.Kill()
					WhenOwnedBy(case, gi, Enemy, function()
						transport.UnloadPassengers()
						TestMap.WaitFor(case, function() return gi.IsInWorld end, CargoTimeout, function()
							if gi.Owner ~= Enemy then
								TestMap.Report(case, false, "the GI came out " .. gi.Owner.InternalName .. "'s")
								return
							end

							TestMap.Report(case, true, "freed aboard, the GI was Enemy's again and came out so")
							onDone()
						end, "the transport never unloaded the GI")
					end, "the GI aboard stayed Tester's after its controller died")
				end, "the GI never boarded the transport")
		end)
	end)
end

-- A drone riding in a tank comes out once the tank is taken for the drone's side (D-047).
RunDroneHostTaken = function(onDone)
	local case = "drone-host-taken"
	TestMap.Look(DroneHostTakenLane)

	local drone = CreateHoldingFire("dron", Enemy, DroneHostTakenLane)
	local tank = CreateHoldingFire("htnk", Tester, DroneHostTakenLane + CVec.New(2, 0))
	local controller = CreateHoldingFire("mind.swaps", Enemy, DroneHostTakenLane + CVec.New(6, 0), Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)
		WhenInside(case, drone, function()
			TakeThen(case, controller, tank, function()
				TestMap.WaitFor(case, function() return not drone.IsDead and drone.IsInWorld end, DateTime.Seconds(5), function()
					TestMap.Report(case, true, "the tank the drone rode was taken for the drone's side, and the drone came out")
					onDone()
				end, "the drone stayed inside a tank of its own side")
			end)
		end, "the drone never got inside the tank")
	end)
end

-- A drone riding in a tank that a third side takes stays in and goes on hitting it (D-047).
RunDroneHostThirdSide = function(onDone)
	local case = "drone-host-third-side"
	TestMap.Look(DroneHostThirdSideLane)

	local drone = CreateHoldingFire("dron", Enemy, DroneHostThirdSideLane)
	local tank = CreateHoldingFire("htnk", Tester, DroneHostThirdSideLane + CVec.New(2, 0))
	local controller = CreateHoldingFire("mind.swaps", Rival, DroneHostThirdSideLane + CVec.New(6, 0), Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		drone.Attack(tank, true, true)
		WhenInside(case, drone, function()
			TakeThen(case, controller, tank, function()
				local hits = RecordHits(tank, drone)
				Trigger.AfterDelay(RefuseDelay, function()
					if not IsInside(drone) then
						TestMap.Report(case, false, "the drone left the tank a third side took")
						return
					end

					if #hits == 0 then
						TestMap.Report(case, false, "the drone stopped hitting the tank a third side took")
						return
					end

					TestMap.Report(case, true, "taken for a third side, the tank kept its drone, which hit it " .. #hits .. " times")
					onDone()
				end)
			end)
		end, "the drone never got inside the tank")
	end)
end

-- A held GI that changes hands but not by control, here by the script, goes free of its controller: a change of owner
-- once its take has ended ends its link, so the controller's death leaves it with Rival.
RunHeldGivenAway = function(onDone)
	local case = "held-given-away"
	TestMap.Look(HeldGivenAwayLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, HeldGivenAwayLane)
	local gi = CreateHoldingFire("e1", Enemy, HeldGivenAwayLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			gi.Owner = Rival
			WhenOwnedBy(case, gi, Rival, function()
				controller.Kill()
				WhileOwnedBy(case, gi, Rival, function()
					TestMap.Report(case, true, "given to Rival, the held GI went free, and stayed Rival's when its "
						.. "controller died")
					onDone()
				end, "the GI given to Rival went back when its controller died")
			end, "the held GI never became Rival's")
		end)
	end)
end

-- Tester's controller frees a GI of Enemy's, and Rival's tower takes it, on one tick: the controller dies in the idle
-- tick of Rival's power plant, which the map places before the tower, so that the plant ticks first. The GI goes back
-- to Enemy only at that tick's end, yet the tower records Enemy as the GI's side, not Tester, its owner until then. The
-- tower keeps the GI through both changes of owner at the tick's end, and gives it back to Enemy when the tower dies.
-- Taken a tick later, the GI would be Enemy's already and the case would test nothing, so it watches the GI every tick
-- and fails if the GI is Enemy's again before Rival's.
RunFreedRetaken = function(onDone)
	local case = "freed-retaken"
	TestMap.Look(FreedRetakenLane)

	local gi = CreateHoldingFire("e1", Enemy, FreedRetakenLane + TargetOffset)
	local controller = CreateHoldingFire("mind.swaps", Tester, FreedRetakenLane + TargetOffset + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			RetakeTower.Attack(gi, false, true)
			Trigger.OnIdle(RivalPlant, function()
				if not controller.IsDead then
					controller.Kill()
				end

				Trigger.Clear(RivalPlant, "OnIdle")
			end)

			local wentBack = false
			TestMap.Poll(1, TakeTimeout, function()
				wentBack = wentBack or gi.Owner == Enemy
				return gi.IsDead or gi.Owner == Rival
			end, function()
				if wentBack or gi.IsDead then
					TestMap.Report(case, false, "Rival's tower didn't take the GI on the tick Tester's controller freed it, "
						.. "before the GI was Enemy's again: " .. Whereabouts(gi))
					return
				end

				RetakeTower.Kill()
				WhenOwnedBy(case, gi, Enemy, function()
					TestMap.Report(case, true, "freed and taken on one tick, the GI went back to Enemy, not Tester, when "
						.. "the tower that took it died")
					onDone()
				end, "the GI didn't go back to Enemy when the tower that took it died")
			end, function()
				TestMap.Report(case, false, "Rival's tower never took the GI Tester's controller freed: " .. Whereabouts(gi))
			end)
		end)
	end)
end

-- Tester's controller frees a GI of Enemy's on the tick that a tower of Friend's, Enemy's ally, fires at it: as in
-- freed-retaken, the controller dies in the idle tick of a power plant the map places before the tower. The GI is
-- Tester's until that tick's end but already on Enemy's side, and a controller takes no unit of its ally's side
-- (D-063), so the GI goes back to Enemy. A shot a tick later would meet a GI of Enemy's and test nothing, so the case
-- fails unless the shot lands on the tick the GI is freed.
RunFreedSparedByAlly = function(onDone)
	local case = "freed-spared-by-ally"
	TestMap.Look(FreedSparedByAllyLane)

	local gi = CreateHoldingFire("e1", Enemy, FreedSparedByAllyLane + TargetOffset)
	local controller = CreateHoldingFire("mind.swaps", Tester, FreedSparedByAllyLane + TargetOffset + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			local shotAt
			Trigger.OnDamaged(gi, function()
				shotAt = shotAt or DateTime.GameTime
			end)

			FriendTower.Attack(gi, false, true)
			Trigger.OnIdle(FriendPlant, function()
				if not controller.IsDead then
					controller.Kill()
				end

				Trigger.Clear(FriendPlant, "OnIdle")
			end)

			TestMap.Poll(1, TakeTimeout, function() return gi.IsDead or gi.Owner ~= Tester end, function()
				if gi.IsDead or gi.Owner ~= Enemy then
					TestMap.Report(case, false, "the GI freed for Enemy didn't go back to Enemy: " .. Whereabouts(gi))
					return
				end

				if shotAt ~= DateTime.GameTime then
					TestMap.Report(case, false, "Friend's tower didn't fire on tick " .. DateTime.GameTime .. ", when Tester's "
						.. "controller freed the GI: " .. (shotAt and "it fired on tick " .. shotAt or "it hadn't fired"))
					return
				end

				WhileOwnedBy(case, gi, Enemy, function()
					FriendTower.Kill()
					TestMap.Report(case, true, "freed on the tick a tower of its side's ally fired at it, the GI went "
						.. "back to Enemy")
					onDone()
				end, "the GI left Enemy after it went back")
			end, function()
				TestMap.Report(case, false, "Tester's controller never freed the GI: " .. Whereabouts(gi))
			end)
		end)
	end)
end

-- A held GI whose side has lost goes, once freed, to Creeps, the fallback player, rather than back to its side.
RunCreatorLost = function(onDone)
	local case = "creator-lost"
	TestMap.Look(CreatorLostLane)

	local controller = CreateHoldingFire("mind.swaps", Tester, CreatorLostLane)
	local gi = CreateHoldingFire("e1", Doomed, CreatorLostLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			-- The engine ends the game once every side has lost, won or has no objectives, and pauses the world, so
			-- Tester gets one before Doomed loses.
			Tester.AddSecondaryObjective("Finish the mind-control test.")
			Doomed.MarkFailedObjective(Doomed.AddPrimaryObjective("Survive the mind-control test."))
			Trigger.AfterDelay(DateTime.Seconds(1), function()
				controller.Kill()
				WhenOwnedBy(case, gi, Creeps, function()
					TestMap.Report(case, true, "freed after its side had lost, the GI went to Creeps")
					onDone()
				end, "the freed GI of a side that had lost didn't go to Creeps")
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("mind-control", {
		"one-switches", "full-holds-fire", "full-takes-again", "overload-none", "overload-damages", "overload-stops",
		"overload-dies-frees", "overload-held", "controller-frozen", "controller-killed", "controller-erased", "tower-sold",
		"tower-unpowered", "controller-carried-off", "held-erased", "held-frozen-freed", "held-not-retaken",
		"immune-untouched", "prime-takes-building", "building-freed", "mcv-deploys", "transport-passengers",
		"transport-unloaded", "freed-aboard", "drone-host-taken", "drone-host-third-side", "held-given-away",
		"freed-retaken", "freed-spared-by-ally", "creator-lost"
	})

	TestMap.RunInTurn({
		RunOneSwitches, RunFullHoldsFire, RunFullTakesAgain, RunOverloadNone, RunOverloadDamages, RunOverloadStops,
		RunOverloadDiesFrees, RunOverloadHeld, RunControllerFrozen, RunControllerKilled, RunControllerErased, RunTowerSold,
		RunTowerUnpowered, RunControllerCarriedOff, RunHeldErased, RunHeldFrozenFreed, RunHeldNotRetaken, RunImmuneUntouched,
		RunPrimeTakesBuilding, RunBuildingFreed, RunMcvDeploys, RunTransportPassengers, RunTransportUnloaded, RunFreedAboard,
		RunDroneHostTaken, RunDroneHostThirdSide, RunHeldGivenAway, RunFreedRetaken, RunFreedSparedByAlly,
		RunCreatorLost
	})
end
