--[[
   Regression test for the chrono legionnaire's hold, going on from the chrono map, which has no room left: a charge on
   a held building, a beam whose firer changes hands, and a hold that grants no condition.

   It plays itself. Run
     tools/testmaps/run_test_map.py chrono-hold
   which starts the game on this map and prints the "TEST chrono-hold" lines of the lua log.
   Tester owns the legionnaires and Tanya, Enemy the rest; each case places its own actors in a lane of its own, but
   for the two power plants the map places, as a building a script creates plays its build-up first:
     held-not-charged     Tanya, ordered to charge a held power plant, plants nothing, and once it is let go she
                          blows it up;
     held-charge-waits    a charge planted on a power plant before a beam holds it goes off only once the beam has
                          let go, though its delay ended during the hold;
     firer-changes-hands  a held tank goes free at once, unharmed, when the script hands its legionnaire to the
                          tank's own side;
     conditionless-hold   a tank whose hold grants it no condition drives on while held and is let go unharmed,
                          and a second beam erases it.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's lane as it starts, so a run can also be watched.

   The chrono map's rules and weapons, which this map loads before its own, fix the numbers the cases check, as the
   shared script says; this map's rules add Tanya's charge delay, a power plant's strength and the tank whose hold
   grants no condition.
]]

-- held-not-charged's and held-charge-waits's power plants, which the map places on their lanes' target cells.
-- luacheck: read globals UnchargedPlant ChargedPlant

-- Every case has a lane of its own, twenty columns from the next, beyond any weapon's reach here: its legionnaire
-- stands on the lane's cell, its target four cells east, and its Tanya two cells east and two south.
HeldNotChargedLane = CPos.New(20, 6)
HeldChargeWaitsLane = CPos.New(40, 6)
FirerChangesHandsLane = CPos.New(60, 6)
ConditionlessHoldLane = CPos.New(80, 6)
TanyaOffset = CVec.New(2, 2)

-- Tanya's charge goes off this long after she plants it here, as the map's rules set it: long enough that she has
-- walked off and a beam holds her target well before it would go off.
ChargeDelay = DateTime.Seconds(5)

-- Tanya of Tester's, beside the lane's target, who fires only when ordered.
CreateTanya = function(lane)
	return CreateHoldingFire("tany", Tester, lane + TanyaOffset)
end

-- A building held by a beam can't be charged, which would set off its charge once let go: Tanya, ordered to charge a
-- held power plant, plants nothing, so it stands well past a charge's delay after the beam has let go. Once let go,
-- she does blow it up, so the case can't pass merely because she never could.
RunHeldNotCharged = function(onDone)
	local case = "held-not-charged"
	TestMap.Look(HeldNotChargedLane)

	local legionnaire = CreateLegionnaire(HeldNotChargedLane)
	local tanya = CreateTanya(HeldNotChargedLane)
	local plant = UnchargedPlant
	local blown = false
	Trigger.OnKilled(plant, function(_, killer) blown = killer == tanya end)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(plant, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			tanya.Demolish(plant)

			Trigger.AfterDelay(HoldDelay, function()
				WhenReleased(legionnaire, function()
					Trigger.AfterDelay(ChargeDelay + DateTime.Seconds(2), function()
						if plant.IsDead then
							TestMap.Report(case, false, "a charge went off on the power plant once the beam let go")
							return
						end

						tanya.Demolish(plant)
						TestMap.WaitFor(case, function() return plant.IsDead end, ChargeDelay + DateTime.Seconds(10), function()
							if not blown then
								TestMap.Report(case, false, "the power plant died of something other than Tanya's charge")
								return
							end

							TestMap.Report(case, true, "Tanya charged nothing while the power plant was held, and blew it up once let go")
							onDone()
						end, "Tanya's charge never destroyed the power plant once the beam let go")
					end)
				end)
			end)
		end)
	end)
end

-- A charge planted on a building before a beam holds it waits with the building: Tanya charges a power plant and a
-- beam holds it at once, for longer than the charge's delay; the plant still stands a second after the beam lets go,
-- and the charge blows it up after that.
RunHeldChargeWaits = function(onDone)
	local case = "held-charge-waits"
	TestMap.Look(HeldChargeWaitsLane)

	local legionnaire = CreateLegionnaire(HeldChargeWaitsLane)
	local tanya = CreateTanya(HeldChargeWaitsLane)
	local plant = ChargedPlant
	local blown = false
	Trigger.OnKilled(plant, function(_, killer) blown = killer == tanya end)

	Trigger.AfterDelay(SettleDelay, function()
		tanya.Demolish(plant)

		-- She is idle again once she has planted her charge and walked off.
		TestMap.Poll(1, DateTime.Seconds(10), function() return tanya.IsIdle end, function()
			legionnaire.Attack(plant, true, true)

			Trigger.AfterDelay(ChargeDelay + DateTime.Seconds(1), function()
				WhenReleased(legionnaire, function()
					if plant.IsDead then
						TestMap.Report(case, false, "the charge went off as soon as the beam let go")
						return
					end

					TestMap.WaitFor(case, function() return plant.IsDead end, ChargeDelay + DateTime.Seconds(2), function()
						if not blown then
							TestMap.Report(case, false, "the power plant died of something other than Tanya's charge")
							return
						end

						TestMap.Report(case, true, "the charge waited for the hold to end, and blew up the power plant after it")
						onDone()
					end, "the charge never went off once the beam let go")
				end)
			end)
		end, function() TestMap.Report(case, false, "Tanya never planted her charge") end)
	end)
end

-- A beam whose firer changes hands lets go at once, as one whose target changes hands does: a tank held by a
-- legionnaire the script stops and hands to the tank's own side, as a unit is stopped when it is taken over, drives
-- off within a few ticks, though the legionnaire's last shot would have held it for at least another reload.
RunFirerChangesHands = function(onDone)
	local case = "firer-changes-hands"
	TestMap.Look(FirerChangesHandsLane)

	local legionnaire = CreateLegionnaire(FirerChangesHandsLane)
	local tank = CreateHoldingFire("htnk", Enemy, FirerChangesHandsLane + TargetOffset, Angle.SouthEast)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(tank, true, true)

		Trigger.AfterDelay(HoldDelay, function()
			legionnaire.Stop()
			legionnaire.Owner = Enemy
			tank.Move(FirerChangesHandsLane + CVec.New(6, 0))

			WhenMoved(tank, HoldWindow / 5, function(ticks)
				if tank.Health < tank.MaxHealth then
					TestMap.Report(case, false, "the tank was hurt")
					return
				end

				TestMap.Report(case, true, "the tank drove off unharmed " .. ticks .. " ticks after its legionnaire changed hands")
				onDone()
			end, function() TestMap.Report(case, false, "the tank stayed frozen after its legionnaire changed hands") end)
		end)
	end)
end

-- A unit whose Erasable names no frozen condition is let go without trouble: a tank of that kind drives on while a
-- beam holds it, and is there a second after its legionnaire is killed, unharmed. A second legionnaire's beam then
-- erases it, which shows that a beam can hold a tank of this kind. A hold that grants nothing leaves nothing to see,
-- so what catches a release that revokes a condition never granted is the engine's exception, which stops the game.
RunConditionlessHold = function(onDone)
	local case = "conditionless-hold"
	TestMap.Look(ConditionlessHoldLane)

	local legionnaire = CreateLegionnaire(ConditionlessHoldLane)
	local eraser = CreateLegionnaire(ConditionlessHoldLane + CVec.New(0, 2))
	local tank = CreateHoldingFire("htnk.conditionless", Enemy, ConditionlessHoldLane + TargetOffset)

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(tank, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			tank.Move(ConditionlessHoldLane + TargetOffset + CVec.New(0, 1))

			WhenMoved(tank, HoldWindow, function()
				Trigger.AfterDelay(HoldDelay, function()
					WhenReleased(legionnaire, function()
						if tank.IsDead or tank.Health < tank.MaxHealth then
							TestMap.Report(case, false, "the tank was harmed as its legionnaire let go")
							return
						end

						eraser.Attack(tank, true, true)
						TestMap.WaitFor(case, function() return tank.IsDead end, EraseTicks + DateTime.Seconds(10), function()
							TestMap.Report(case, true, "the tank drove on held, went free unharmed, and a second beam erased it")
							onDone()
						end, "the second legionnaire never erased the tank")
					end)
				end)
			end, function() TestMap.Report(case, false, "the held tank stayed put, so its hold granted a condition") end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("chrono-hold", { "held-not-charged", "held-charge-waits", "firer-changes-hands",
		"conditionless-hold" })

	TestMap.RunInTurn({ RunHeldNotCharged, RunHeldChargeWaits, RunFirerChangesHands, RunConditionlessHold })
end
