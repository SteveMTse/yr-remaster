--[[
   Regression test for the psychic dominator: its blast, the units it takes for good, and those it doesn't.

   It plays itself. Run
     tools/testmaps/run_test_map.py psychic-dominator
   which starts the game on this map and prints the "TEST psychic-dominator" lines of the lua log.
   Tester owns the dominator and its power plant, which the map places, and uses the dominator as a player does
   (OrderSupportPower), through its charge, once a case. Each case places its own units around a cell of its own, the
   one it uses the dominator on, but for the buildings of dominator-takes, dominator-takes-newly-held and
   dominator-ends-repair, which the map places, as a building a script creates plays its build-up first: the first's
   power plant, the second's tower and the power plant that powers it, and the third's depot. Friend, Tester's ally,
   owns one GI of dominator-takes.

   The map loads the mind-control map's rules and weapons, for their controllers, their units that hold their fire
   whoever owns them, and their control weapons' reach and reload. Its own rules charge the dominator in ten seconds,
   and have it take the units within three cells of its cell, with a blast of the map's own that kills a GI on that
   cell and harms nothing a cell or more from it. They also set how fast the depot repairs, and lay the deck of a high
   bridge, which isn't drawn, across the cell of dominator-takes-on-bridge.

   The cases, in the order they run:
     dominator-takes        the blast kills the GI on the cell while it is Enemy's, and the take then gives Tester the
                            tank and the GI left in range, and marks the GI, but not Tanya, the power plant, the
                            Nighthawk above or the GI out of range, and leaves Friend's GI and Tester's own unmarked;
     dominator-skips-frozen it doesn't take a tank a beam holds, and the hold goes on, but takes the GI beside it;
     dominator-takes-held   it takes a GI Enemy's controller holds, whose slot frees, and the GI stays Tester's when
                            the controller dies;
     dominator-then-freed   a GI it took that Rival's controller takes goes back to Tester when that controller dies;
     dominator-takes-pair   it takes a controller and the GI it holds, and the GI, free, stays Tester's when the
                            controller dies;
     dominator-takes-own-held
                            it takes for good a GI that Tester's own controller holds, which stays Tester's when the
                            controller dies;
     dominator-takes-newly-held
                            it takes for good a GI of Tester's that Enemy's tower takes on the tick it takes, just
                            before the take;
     dominator-takes-transport
                            it takes a transport for good with the GI and Tanya aboard, and marks only the transport;
     dominator-takes-newly-freed
                            it takes for good a GI of Enemy's that Tester's controller frees on the tick it takes, just
                            before the take, and leaves a GI of Friend's that Enemy's controller frees then;
     dominator-ends-repair  it takes a tank under repair at Enemy's depot, and the repair, which Enemy pays for, ends;
     dominator-takes-on-bridge
                            it takes a tank on the deck of a high bridge as one on the ground.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's cell as it starts, so a run can also be watched.
]]

-- The buildings the map places: see above.
-- luacheck: read globals TakesPlant NewlyHeldTower Depot

Rival = Player.GetPlayer("Rival")
Friend = Player.GetPlayer("Friend")

DominatorOrder = "PsychicDominatorPowerInfoOrder"

-- The dominator's first effect plays well within this before it takes; a unit not taken by then never will be.
DominateTimeout = DateTime.Seconds(20)

-- Each case's cell, twenty cells from every other, far beyond the dominator's reach and any weapon's. A cell is on
-- this isometric map only where its x is well above its y.
DominatorTakesCell = CPos.New(30, 8)
DominatorSkipsFrozenCell = CPos.New(50, 8)
DominatorTakesHeldCell = CPos.New(70, 8)
DominatorThenFreedCell = CPos.New(90, 8)
DominatorTakesPairCell = CPos.New(110, 8)
DominatorTakesOwnHeldCell = CPos.New(50, 28)
DominatorTakesNewlyHeldCell = CPos.New(70, 28)
DominatorTakesTransportCell = CPos.New(90, 28)
DominatorTakesNewlyFreedCell = CPos.New(110, 28)
DominatorEndsRepairCell = CPos.New(50, -12)
DominatorTakesOnBridgeCell = CPos.New(70, -12)

-- The map's depot gives a tank a hundredth of its strength a second: this much of it leaves a minute and a half of
-- repairs, far more than the dominator takes to charge and take. Enemy can pay for all of them.
DamagedHealth = 100
RepairCash = 50000

-- The tank starts beside the depot and is on it within seconds. Once taken, it would be repaired, and Enemy charged,
-- several times over in this long.
RepairTimeout = DateTime.Seconds(15)
RepairWatch = DateTime.Seconds(5)

-- Uses the dominator on the cell once it has charged, and calls onDone once check holds, looking once a second; fails
-- the case with the text failure returns if check doesn't hold within DominateTimeout.
DominateUntil = function(case, cell, check, onDone, failure)
	TestMap.WhenPowerReady(Tester, DominatorOrder, case, function()
		Tester.OrderSupportPower(DominatorOrder, cell)
		TestMap.Poll(DateTime.Seconds(1), DominateTimeout, check, onDone, function()
			TestMap.Report(case, false, failure())
		end)
	end)
end

-- Uses the dominator on the cell once it has charged, and calls onTaken once the actor is Tester's.
DominateThen = function(case, cell, actor, onTaken)
	DominateUntil(case, cell, function() return not actor.IsDead and actor.Owner == Tester end, onTaken, function()
		return "the dominator never took the " .. actor.Type .. ": " .. Whereabouts(actor)
	end)
end

-- The first of the actors that is dead or isn't the player's, or nil if none is.
FirstNotOwnedBy = function(actors, player)
	for _, actor in ipairs(actors) do
		if actor.IsDead or actor.Owner ~= player then
			return actor
		end
	end
end

-- The dominator blasts its cell before it takes, so the GI on the cell dies Enemy's, and then it takes for good every
-- enemy unit left in range that stands on the ground and can be controlled: the tank and the other GI become
-- Tester's, while Tanya, to whom upstream's rules give no MindControllable, the power plant and the Nighthawk above,
-- which a controller could take, and the GI out of range stay Enemy's. Friend's GI and Tester's own stay their owners'
-- and bear no mark, while the GI taken bears it.
RunDominatorTakes = function(onDone)
	local case = "dominator-takes"
	local cell = DominatorTakesCell
	TestMap.Look(cell)

	local blasted = CreateHoldingFire("e1", Enemy, cell)
	local tank = CreateHoldingFire("htnk", Enemy, cell + CVec.New(2, 0))
	local gi = CreateHoldingFire("e1", Enemy, cell + CVec.New(0, 2))
	local tanya = CreateHoldingFire("tany", Enemy, cell + CVec.New(-2, 0))
	local outOfRange = CreateHoldingFire("e1", Enemy, cell + CVec.New(5, 0))
	local own = CreateHoldingFire("e1", Tester, cell + CVec.New(0, -2))
	local allied = CreateHoldingFire("e1", Friend, cell + CVec.New(-1, 1))
	local above = Map.CenterOfCell(cell + CVec.New(1, -1)) + WVec.New(0, 0, Actor.CruiseAltitude("shad"))
	local nighthawk = Actor.Create("shad", true, { Owner = Enemy, CenterPosition = above, Facing = Angle.East })

	local blastedOwner
	Trigger.OnKilled(blasted, function(self) blastedOwner = self.Owner end)

	Trigger.AfterDelay(SettleDelay, function()
		DominateThen(case, cell, tank, function()
			if not blasted.IsDead then
				TestMap.Report(case, false, "the blast left the GI on the dominator's cell alive")
				return
			end

			if blastedOwner ~= Enemy then
				TestMap.Report(case, false, "the GI on the dominator's cell died " .. blastedOwner.InternalName .. "'s")
				return
			end

			if gi.IsDead or gi.Owner ~= Tester then
				TestMap.Report(case, false, "the dominator left the GI in range: " .. Whereabouts(gi))
				return
			end

			local spared = FirstNotOwnedBy({ tanya, TakesPlant, nighthawk, outOfRange }, Enemy)
			if spared then
				TestMap.Report(case, false, "the dominator touched the " .. spared.Type .. ": " .. Whereabouts(spared))
				return
			end

			if own.IsDead or own.Owner ~= Tester then
				TestMap.Report(case, false, "the dominator touched Tester's own GI: " .. Whereabouts(own))
				return
			end

			if allied.IsDead or allied.Owner ~= Friend then
				TestMap.Report(case, false, "the dominator touched Friend's GI: " .. Whereabouts(allied))
				return
			end

			-- A unit bears the mark at most once, so one that bears it accepts the mark's condition no more.
			if not own.AcceptsCondition("dominated") then
				TestMap.Report(case, false, "the dominator marked Tester's own GI")
				return
			end

			if not allied.AcceptsCondition("dominated") then
				TestMap.Report(case, false, "the dominator marked Friend's GI")
				return
			end

			if gi.AcceptsCondition("dominated") then
				TestMap.Report(case, false, "the GI the dominator took bears no mark")
				return
			end

			TestMap.Report(case, true, "the blast killed the GI on the cell, and the take gave Tester the tank and the "
				.. "GI in range, marking the GI, and nothing else: Friend's GI and Tester's own stayed theirs, unmarked")
			onDone()
		end)
	end)
end

-- The dominator passes over a tank a beam holds, whose hold goes on, and takes the free GI beside it.
RunDominatorSkipsFrozen = function(onDone)
	local case = "dominator-skips-frozen"
	local cell = DominatorSkipsFrozenCell
	TestMap.Look(cell)

	local legionnaire = CreateLegionnaire(cell + CVec.New(-2, 0))
	local tank = CreateHoldingFire("htnk", Enemy, cell + CVec.New(2, 0))
	local gi = CreateHoldingFire("e1", Enemy, cell + CVec.New(0, 2))

	Trigger.AfterDelay(SettleDelay, function()
		legionnaire.Attack(tank, true, true)

		Trigger.AfterDelay(OrderDelay, function()
			DominateThen(case, cell, gi, function()
				if tank.IsDead or tank.Owner ~= Enemy then
					TestMap.Report(case, false, "the held tank didn't stay Enemy's: " .. Whereabouts(tank))
					return
				end

				tank.Move(cell + CVec.New(2, 2))
				WhenMoved(tank, HoldWindow, function(ticks)
					TestMap.Report(case, false, "the tank moved " .. ticks .. " ticks after its order: the hold had ended")
				end, function()
					TestMap.Report(case, true, "the dominator took the GI but not the tank the beam held, which it still "
						.. "holds")
					onDone()
				end)
			end)
		end)
	end)
end

-- The dominator takes a GI a controller holds, which frees its place: the controller takes another, and the GI
-- stays Tester's when the controller dies.
RunDominatorTakesHeld = function(onDone)
	local case = "dominator-takes-held"
	local cell = DominatorTakesHeldCell
	TestMap.Look(cell)

	local controller = CreateHoldingFire("mind.pair", Enemy, cell + CVec.New(6, 0), Angle.West)
	local first = CreateHoldingFire("e1", Rival, cell + CVec.New(2, 0))
	local second = CreateHoldingFire("e1", Rival, cell + CVec.New(8, 2))
	local third = CreateHoldingFire("e1", Rival, cell + CVec.New(8, -2))

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, first, function()
			TakeThen(case, controller, second, function()
				DominateThen(case, cell, first, function()
					TakeThen(case, controller, third, function()
						controller.Kill()
						WhileOwnedBy(case, first, Tester, function()
							TestMap.Report(case, true, "the dominator took a held GI, its controller took another in its "
								.. "place, and the GI stayed Tester's when that controller died")
							onDone()
						end, "the GI the dominator took left Tester when the controller that had held it died")
					end)
				end)
			end)
		end)
	end)
end

-- A unit the dominator took is Tester's like any other: taken by Rival's controller, it goes back to Tester when
-- that controller dies (D-059).
RunDominatorThenFreed = function(onDone)
	local case = "dominator-then-freed"
	local cell = DominatorThenFreedCell
	TestMap.Look(cell)

	local gi = CreateHoldingFire("e1", Enemy, cell + CVec.New(2, 0))
	local controller = CreateHoldingFire("mind.swaps", Rival, cell + CVec.New(6, 0), Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		DominateThen(case, cell, gi, function()
			TakeThen(case, controller, gi, function()
				controller.Kill()
				WhenOwnedBy(case, gi, Tester, function()
					TestMap.Report(case, true, "freed when Rival's controller died, the GI the dominator had taken went "
						.. "back to Tester")
					onDone()
				end, "the GI didn't go back to Tester when Rival's controller died")
			end)
		end)
	end)
end

-- The dominator takes a controller and the GI it holds: both are Tester's, and the GI, free, stays Tester's when
-- the controller dies (D-058, D-059). The controller's change of owner frees its units at the frame's end, before
-- the GI's, only if the take reaches the controller first, and only then must the controller pass over the GI the
-- take has unlinked. The take finds the units in the actor map, whose bins list them in the order they entered the
-- world: the two cells share a bin, and the GI enters the world again, after the controller, when it is taken.
RunDominatorTakesPair = function(onDone)
	local case = "dominator-takes-pair"
	local cell = DominatorTakesPairCell
	TestMap.Look(cell)

	local controller = CreateHoldingFire("mind.swaps", Enemy, cell + CVec.New(2, 0))
	local gi = CreateHoldingFire("e1", Rival, cell + CVec.New(0, 2))

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			DominateThen(case, cell, controller, function()
				if gi.IsDead or gi.Owner ~= Tester then
					TestMap.Report(case, false, "the dominator left the held GI: " .. Whereabouts(gi))
					return
				end

				controller.Kill()
				WhileOwnedBy(case, gi, Tester, function()
					TestMap.Report(case, true, "the dominator took the controller and the GI it held, which stayed "
						.. "Tester's when the controller died")
					onDone()
				end, "the GI left Tester when the controller that had held it died")
			end)
		end)
	end)
end

-- The dominator takes for good a unit one of Tester's own controllers holds, so the unit stays Tester's when that
-- controller dies (D-059).
RunDominatorTakesOwnHeld = function(onDone)
	local case = "dominator-takes-own-held"
	local cell = DominatorTakesOwnHeldCell
	TestMap.Look(cell)

	local controller = CreateHoldingFire("mind.swaps", Tester, cell + CVec.New(6, 0), Angle.West)
	local gi = CreateHoldingFire("e1", Enemy, cell + CVec.New(2, 0))
	local witness = CreateHoldingFire("e1", Enemy, cell + CVec.New(0, 2))

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, gi, function()
			DominateThen(case, cell, witness, function()
				if gi.IsDead or gi.Owner ~= Tester then
					TestMap.Report(case, false, "the dominator's take lost the held GI: " .. Whereabouts(gi))
					return
				end

				controller.Kill()
				WhileOwnedBy(case, gi, Tester, function()
					TestMap.Report(case, true, "the dominator took the GI Tester's controller held for good: it stayed "
						.. "Tester's when the controller died")
					onDone()
				end, "the GI went back to Enemy when the controller that had held it died")
			end)
		end)
	end)
end

-- Enemy's tower takes a GI of Tester's on the tick the dominator takes, before the take: ordered as the blast kills
-- the GI on the cell, it fires on the next tick, ahead of the dominator's effect, which ticks after every actor. The
-- GI becomes Enemy's only at that tick's end, yet the take gives it to Tester for good: it is Tester's, bears the
-- mark, and stays Tester's. Destroying the tower would prove nothing, as a tower's death gives the GI back to Tester.
RunDominatorTakesNewlyHeld = function(onDone)
	local case = "dominator-takes-newly-held"
	local cell = DominatorTakesNewlyHeldCell
	TestMap.Look(cell)

	local victim = CreateHoldingFire("e1", Enemy, cell)
	local gi = CreateHoldingFire("e1", Tester, cell + CVec.New(0, 2))
	Trigger.OnKilled(victim, function()
		NewlyHeldTower.Attack(gi, false, true)
	end)

	Trigger.AfterDelay(SettleDelay, function()
		DominateUntil(case, cell, function() return gi.IsDead or not gi.AcceptsCondition("dominated") end, function()
			if gi.IsDead or gi.Owner ~= Tester then
				TestMap.Report(case, false, "the dominator lost the GI Enemy's tower took as it took: " .. Whereabouts(gi))
				return
			end

			WhileOwnedBy(case, gi, Tester, function()
				TestMap.Report(case, true, "the dominator took for good, and marked, the GI Enemy's tower took on the "
					.. "tick it took")
				onDone()
			end, "the GI left Tester after the dominator took it")
		end, function()
			return "the dominator never marked the GI: " .. Whereabouts(gi)
		end)
	end)
end

-- The dominator takes a transport for good with its passengers, as any change of a transport's owner changes theirs
-- (Cargo.cs:473): the GI aboard and Tanya, to whom upstream's rules give no MindControllable, are Tester's with it.
-- Only the transport bears the mark, since the take marks the units it finds in the field.
RunDominatorTakesTransport = function(onDone)
	local case = "dominator-takes-transport"
	local cell = DominatorTakesTransportCell
	TestMap.Look(cell)

	local transport = CreateHoldingFire("htk", Enemy, cell + CVec.New(0, 2))
	local gi = Actor.Create("e1", false, { Owner = Enemy })
	local tanya = Actor.Create("tany", false, { Owner = Enemy })
	transport.LoadPassenger(gi)
	transport.LoadPassenger(tanya)

	Trigger.AfterDelay(SettleDelay, function()
		DominateThen(case, cell, transport, function()
			local left = FirstNotOwnedBy({ gi, tanya }, Tester)
			if left then
				TestMap.Report(case, false, "the " .. left.Type .. " aboard didn't change hands with its transport: "
					.. Whereabouts(left))
				return
			end

			if transport.AcceptsCondition("dominated") or not gi.AcceptsCondition("dominated") then
				TestMap.Report(case, false, "the take didn't mark the transport alone")
				return
			end

			WhileOwnedBy(case, transport, Tester, function()
				TestMap.Report(case, true, "the dominator took the transport for good with the GI and Tanya aboard, and "
					.. "marked only the transport")
				onDone()
			end, "the transport left Tester after the dominator took it")
		end)
	end)
end

-- Two controllers free a GI each on the tick the dominator takes, before the take: as the blast kills the GI on the
-- cell, a bystander's next idle tick is set to kill both, and actors tick ahead of the dominator's effect. Each GI goes
-- back to its own side only at that tick's end, yet the take judges it by that side, as it would had its controller
-- died a tick before: Friend's GI, which Enemy's controller held, is left alone and bears no mark, while Enemy's GI,
-- which Tester's controller held, is Tester's for good, bears the mark, and stays Tester's.
RunDominatorTakesNewlyFreed = function(onDone)
	local case = "dominator-takes-newly-freed"
	local cell = DominatorTakesNewlyFreedCell
	TestMap.Look(cell)

	local ownController = CreateHoldingFire("mind.swaps", Tester, cell + CVec.New(6, 0), Angle.West)
	local enemyGi = CreateHoldingFire("e1", Enemy, cell + CVec.New(2, 0))
	local enemyController = CreateHoldingFire("mind.swaps", Enemy, cell + CVec.New(-6, 0), Angle.East)
	local friendGi = CreateHoldingFire("e1", Friend, cell + CVec.New(-2, 0))
	local bystander = CreateHoldingFire("e1", Tester, cell + CVec.New(6, -3))
	local victim = CreateHoldingFire("e1", Enemy, cell)
	Trigger.OnKilled(victim, function()
		Trigger.OnIdle(bystander, function()
			for _, controller in ipairs({ ownController, enemyController }) do
				if not controller.IsDead then
					controller.Kill()
				end
			end
		end)
	end)

	local bothDead = function() return ownController.IsDead and enemyController.IsDead end
	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, enemyController, friendGi, function()
			TakeThen(case, ownController, enemyGi, function()
				DominateUntil(case, cell, bothDead, function()
					if friendGi.IsDead or friendGi.Owner ~= Friend or not friendGi.AcceptsCondition("dominated") then
						TestMap.Report(case, false, "Friend's GI, which Enemy's controller freed as the dominator took, didn't "
							.. "go back to Friend unmarked: " .. Whereabouts(friendGi))
						return
					end

					if enemyGi.IsDead or enemyGi.Owner ~= Tester or enemyGi.AcceptsCondition("dominated") then
						TestMap.Report(case, false, "the dominator lost the GI Tester's controller freed as it took: "
							.. Whereabouts(enemyGi))
						return
					end

					WhileOwnedBy(case, enemyGi, Tester, function()
						TestMap.Report(case, true, "the dominator took for good, and marked, the GI Tester's controller "
							.. "freed on the tick it took, and left Friend's GI that Enemy's controller freed then")
						onDone()
					end, "the GI left Tester after the dominator took it")
				end, function()
					return "the controllers weren't killed as the dominator took: " .. Whereabouts(ownController) .. "; "
						.. Whereabouts(enemyController)
				end)
			end)
		end)
	end)
end

-- What a unit was doing for its former owner ends as the dominator takes it: a tank on Enemy's depot is repaired no
-- more, and Enemy pays no more for it.
RunDominatorEndsRepair = function(onDone)
	local case = "dominator-ends-repair"
	local cell = DominatorEndsRepairCell
	TestMap.Look(cell)

	Enemy.Cash = RepairCash
	local tank = CreateHoldingFire("htnk", Enemy, cell + CVec.New(3, 0), Angle.West)
	tank.Health = DamagedHealth

	Trigger.AfterDelay(SettleDelay, function()
		local order = tank.ClickOn(Depot)
		if order ~= "Repair" then
			TestMap.Report(case, false, "a click on the depot gave " .. tostring(order))
			return
		end

		TestMap.WaitFor(case, function() return tank.Health > DamagedHealth end, RepairTimeout, function()
			DominateThen(case, cell, tank, function()
				local health = tank.Health
				local cash = Enemy.Cash
				TestMap.Poll(1, RepairWatch, function() return tank.Health ~= health or Enemy.Cash ~= cash end, function()
					TestMap.Report(case, false, "Enemy's depot went on repairing the tank the dominator had taken")
				end, function()
					TestMap.Report(case, true, "the dominator took the tank off Enemy's depot: it was repaired no more, and "
						.. "Enemy paid no more")
					onDone()
				end)
			end)
		end, "Enemy's depot never began to repair the tank")
	end)
end

-- The engine measures heights from the ground, so a tank on a high bridge stands as high above it as an aircraft
-- flies. The dominator takes it all the same.
RunDominatorTakesOnBridge = function(onDone)
	local case = "dominator-takes-on-bridge"
	local cell = DominatorTakesOnBridgeCell
	TestMap.Look(cell)

	local tank = CreateOnDeck("htnk", Enemy, cell + CVec.New(2, 0))
	Trigger.AfterDelay(SettleDelay, function()
		DominateThen(case, cell, tank, function()
			TestMap.Report(case, true, "the dominator took a tank on a high bridge")
			onDone()
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("psychic-dominator", {
		"dominator-takes", "dominator-skips-frozen", "dominator-takes-held", "dominator-then-freed", "dominator-takes-pair",
		"dominator-takes-own-held", "dominator-takes-newly-held", "dominator-takes-transport", "dominator-takes-newly-freed",
		"dominator-ends-repair", "dominator-takes-on-bridge"
	})

	TestMap.RunInTurn({
		RunDominatorTakes, RunDominatorSkipsFrozen, RunDominatorTakesHeld, RunDominatorThenFreed, RunDominatorTakesPair,
		RunDominatorTakesOwnHeld, RunDominatorTakesNewlyHeld, RunDominatorTakesTransport, RunDominatorTakesNewlyFreed,
		RunDominatorEndsRepair, RunDominatorTakesOnBridge
	})
end
