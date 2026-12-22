--[[
   Regression test for the genetic mutator: its blast, the soldiers it kills into brutes, and what it spares.

   It plays itself. Run
     tools/testmaps/run_test_map.py genetic-mutation
   which starts the game on this map and prints the "TEST genetic-mutation" lines of the lua log.
   Tester owns the mutator and a power plant, which the map places, as a building a script creates plays its build-up
   first, and uses the mutator as a player does, through its charge (OrderSupportPower). Enemy owns a plant and the
   bunker of passenger-spared; Friend is Tester's ally, Creeps is neutral, Rival owns the controller of
   controlled-mutates-free, and Doomed loses the game in firer-lost. Each case aims the blast at a cell of its own,
   where it places its soldiers, or kills them there by the mutation's death type, which makes each its own killer. A
   patch of open water at the map's east holds swimmer-unmutated's swimmer.

   The map's rules pin what the cases count on, whatever the import gives: the mutator charges in ten seconds and draws
   less power than a plant gives; the blast kills every soldier within two cells of the cell it is aimed at and spares
   the map's vehicle armor; the map's soldiers are human, but for one of its own, and hold their fire whoever owns them.
   The cases, in the order they run:
     brute-after-animation    the brute that rises from a conscript comes only once the animation has played, not as
                              the conscript dies;
     rises-in-place           the brute stands on its conscript's own place, the last of the cell's three, and faces as
                              the conscript did;
     mutates-enemy            three Enemy conscripts on one cell rise as three of Tester's brutes on that cell;
     mutates-any-owner        Tester's own, Friend's and a neutral conscript each rise as Tester's brute;
     not-human-dies           the soldier that isn't human dies without rising, while the conscript beside it rises;
     versus-spares-vehicle    the blast leaves the tank on its cell whole and takes the conscript a cell south of it;
     outside-spread           a conscript three cells off, beyond the blast's two, is untouched;
     passenger-spared         a flak track and the bunker keep the conscripts aboard them, while one beside them rises;
     parachutist-spared       a conscript falling through the blast lands alive;
     controlled-mutates-free  the conscript a controller holds rises as a free brute of Tester's, and the controller,
                              whose one slot it filled, takes another;
     brute-mutates            an enemy brute the blast kills rises as Tester's;
     cell-taken               a tank that takes the dead conscript's cell before the animation ends leaves the brute
                              to stand on one of the four cells next to it;
     sub-cell-taken           a soldier that takes the dead conscript's place on its cell leaves the brute to rise on
                              another place of the same cell;
     no-room                  a conscript that dies with tanks on every cell within two, its own among them, leaves no
                              brute, while one that dies with it in the open does;
     swimmer-unmutated        a soldier swimming off the shore dies without rising, while the conscript on the
                              shore beside it rises;
     other-death-stays        a conscript killed by bullets dies as it does, while one killed by the mutation's death
                              type rises;
     firer-lost               a player who loses the game while the animation plays gets no brute, while one who
                              hasn't does;
     paused-without-power     the mutator's charge holds while Tester has no plant and ends once a new one stands;
     spy-resets-charge        a spy of Enemy's who enters the mutator takes its charge, which then builds up again;
     captured-power-moves     the mutator taken by Enemy takes its power from Tester, charges anew for Enemy and
                              turns Tester's conscript into Enemy's brute.
   Each case starts when the one before it has passed, so a failed case ends the run, and a break of the rules a case
   tests fails that case first: brute-after-animation, which any brute that rises at once breaks, runs first. The
   camera looks at each case's cell as it starts, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Rival = Player.GetPlayer("Rival")
Doomed = Player.GetPlayer("Doomed")
Friend = Player.GetPlayer("Friend")
Creeps = Player.GetPlayer("Creeps")

-- The map's own actors: Tester's plant and Enemy's bunker (see above), and Tester's mutator, which .luacheckrc names
-- since captured-power-moves hands it to Enemy.
-- luacheck: read globals TesterPlant Bunker

MutatorOrder = "GeneticMutation"

-- Actors a script creates join the world at the end of the tick, so a case waits this long before it acts on them.
SettleDelay = DateTime.Seconds(1)

-- The mutation animation plays well within this; a brute that hasn't risen by then never will.
MutateTimeout = DateTime.Seconds(15)

-- Long enough for any other brute the blast made to have come too, so a case counts them once they all have.
StayDelay = DateTime.Seconds(3)

-- Longer than the mutator's ten-second charge, which without power holds where it is.
NoPowerDelay = DateTime.Seconds(15)

-- A new power plant builds up and gives power well within this.
PowerTimeout = DateTime.Seconds(20)

-- A spy walks the two cells to the mutator and enters it well within this.
SpyTimeout = DateTime.Seconds(20)

-- A parachutist created this high falls 26 a tick, so five ticks later it is still well above the ground, and within
-- the blast's two cells of the cell below it.
FallHeight = 1536
FallDelay = 5

-- Each case's cell, twenty cells from every other, far beyond any weapon's reach. A cell (x, y) is on this isometric
-- map where x is at least y + 2 and x + y lies between 1 and 144.
MutatesEnemyCell = CPos.New(30, 8)
MutatesAnyOwnerCell = CPos.New(50, 8)
NotHumanCell = CPos.New(70, 8)
VersusCell = CPos.New(90, 8)
OutsideSpreadCell = CPos.New(110, 8)
PassengerCell = CPos.New(50, 28)
ParachuteCell = CPos.New(70, 28)
ControlledCell = CPos.New(90, 28)
BruteMutatesCell = CPos.New(110, 28)
AfterAnimationCell = CPos.New(70, 48)
CellTakenCell = CPos.New(90, 48)
OtherDeathCell = CPos.New(70, -12)
EmptyCell = CPos.New(90, -12)
CapturedCell = CPos.New(110, -12)
SubCellTakenCell = CPos.New(50, -12)
InPlaceCell = CPos.New(50, 48)
FirerLostCell = CPos.New(70, -32)
NoRoomCell = CPos.New(90, -32)
InTheOpenCell = CPos.New(110, -32)

-- swimmer-unmutated's swimmer, in the map's open water, which covers (130, -14) to (134, -10), and the conscript on
-- the shore west of it.
SwimmerCell = CPos.New(130, -12)
ShoreCell = CPos.New(129, -12)

-- Where the map's plant stands, on which paused-without-power places a new one.
TesterPlantCell = CPos.New(6, 2)

-- Where spy-resets-charge's spy starts: two cells east of the map's mutator.
SpyCell = CPos.New(17, 3)

-- A soldier of the type for the owner on one of the cell's three places, facing east.
CreateSoldier = function(type, owner, cell, subCell)
	return Actor.Create(type, true, { Owner = owner, Location = cell, SubCell = subCell, Facing = Angle.East })
end

-- The player's brutes alive on the cell.
BrutesOn = function(player, cell)
	local brutes = { }
	for _, brute in ipairs(player.GetActorsByType("brute")) do
		if not brute.IsDead and brute.Location == cell then
			table.insert(brutes, brute)
		end
	end

	return brutes
end

-- The player's brutes alive within the given number of cells of the cell, in X and in Y.
BrutesNear = function(player, cell, cells)
	local brutes = { }
	for _, brute in ipairs(player.GetActorsByType("brute")) do
		if not brute.IsDead then
			local offset = brute.Location - cell
			if math.abs(offset.X) <= cells and math.abs(offset.Y) <= cells then
				table.insert(brutes, brute)
			end
		end
	end

	return brutes
end

-- Uses the player's mutator on the cell once its charge is ready, and calls onUsed with the order given.
Mutate = function(case, player, cell, onUsed)
	TestMap.WhenPowerReady(player, MutatorOrder, case, function()
		player.OrderSupportPower(MutatorOrder, cell)
		onUsed()
	end)
end

-- Calls onCount once count of the player's brutes stand on the cell and StayDelay later still exactly count do: the
-- wait for more lets a blast that made too many show it. Fails the case if fewer come within MutateTimeout.
WhenBrutesOn = function(case, player, cell, count, onCount)
	TestMap.Poll(1, MutateTimeout, function() return #BrutesOn(player, cell) >= count end, function()
		Trigger.AfterDelay(StayDelay, function()
			local brutes = #BrutesOn(player, cell)
			if brutes ~= count then
				TestMap.Report(case, false, brutes .. " of " .. player.InternalName .. "'s brutes stood on the cell, "
					.. "where the case expected " .. count)
				return
			end

			onCount()
		end)
	end, function()
		TestMap.Report(case, false, #BrutesOn(player, cell) .. " of the " .. count .. " brutes of "
			.. player.InternalName .. "'s that the case expected rose on the cell")
	end)
end

-- The brute rises only once the mutation's animation has played: one standing on the cell the tick after the conscript
-- died would have risen as it died.
RunBruteAfterAnimation = function(onDone)
	local case = "brute-after-animation"
	local cell = AfterAnimationCell
	TestMap.Look(cell)
	local early = false
	local conscript = CreateSoldier("e2", Enemy, cell, 2)

	Trigger.OnKilled(conscript, function()
		Trigger.AfterDelay(1, function()
			early = #BrutesOn(Tester, cell) > 0
		end)
	end)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, cell, 1, function()
				if early then
					TestMap.Report(case, false, "a brute stood on the cell the tick after the conscript died, "
						.. "before the animation had played")
					return
				end

				TestMap.Report(case, true, "the brute rose only once the animation had played, not as the conscript "
					.. "died")
				onDone()
			end)
		end)
	end)
end

-- The brute rises on its soldier's own place and faces as the soldier did: a conscript dies alone on the last of its
-- cell's three places, where neither the cell's default place nor the first free one is, facing east.
RunRisesInPlace = function(onDone)
	local case = "rises-in-place"
	local cell = InPlaceCell
	TestMap.Look(cell)
	local conscript = CreateSoldier("e2", Enemy, cell, 3)

	Trigger.AfterDelay(SettleDelay, function()
		local place = conscript.CenterPosition
		conscript.Kill("MutationDeath")
		WhenBrutesOn(case, Enemy, cell, 1, function()
			local brute = BrutesOn(Enemy, cell)[1]
			if brute.CenterPosition ~= place then
				TestMap.Report(case, false, "the brute rose on another place of the cell than its conscript's")
				return
			end

			if brute.Facing ~= Angle.East then
				TestMap.Report(case, false, "the brute faced " .. tostring(brute.Facing) .. ", not east as its conscript "
					.. "did")
				return
			end

			TestMap.Report(case, true, "the brute stood on its conscript's own place, the last of the cell's three, "
				.. "and faced east as the conscript did")
			onDone()
		end)
	end)
end

-- The blast turns enemy soldiers into brutes of its owner, one for each: a conscript of Enemy's on each of the cell's
-- three places must die and leave three of Tester's brutes on the cell.
RunMutatesEnemy = function(onDone)
	local case = "mutates-enemy"
	local cell = MutatesEnemyCell
	TestMap.Look(cell)
	local conscripts = {
		CreateSoldier("e2", Enemy, cell, 1),
		CreateSoldier("e2", Enemy, cell, 2),
		CreateSoldier("e2", Enemy, cell, 3)
	}

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, cell, 3, function()
				for _, conscript in ipairs(conscripts) do
					if not conscript.IsDead then
						TestMap.Report(case, false, "a conscript outlived the blast: " .. Whereabouts(conscript))
						return
					end
				end

				TestMap.Report(case, true, "three Enemy conscripts on the cell's three places rose as three of "
					.. "Tester's brutes on that cell")
				onDone()
			end)
		end)
	end)
end

-- The blast mutates every soldier it kills, whoever owns it: the firer's own, an ally's and a neutral's rise as the
-- firer's brutes alike.
RunMutatesAnyOwner = function(onDone)
	local case = "mutates-any-owner"
	local cell = MutatesAnyOwnerCell
	TestMap.Look(cell)
	CreateSoldier("e2", Tester, cell, 1)
	CreateSoldier("e2", Friend, cell, 2)
	CreateSoldier("e2", Creeps, cell, 3)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, cell, 3, function()
				TestMap.Report(case, true, "Tester's own, Friend's and a neutral conscript each rose as Tester's brute")
				onDone()
			end)
		end)
	end)
end

-- A soldier that isn't human dies in the blast by its own death, with no brute after it, while the conscript beside it
-- rises.
RunNotHumanDies = function(onDone)
	local case = "not-human-dies"
	local cell = NotHumanCell
	TestMap.Look(cell)
	local nothuman = CreateSoldier("nothuman", Enemy, cell, 1)
	CreateSoldier("e2", Enemy, cell, 2)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, cell, 1, function()
				if not nothuman.IsDead then
					TestMap.Report(case, false, "the blast left the soldier that isn't human alive")
					return
				end

				TestMap.Report(case, true, "the soldier that isn't human died without rising, while the conscript "
					.. "beside it rose")
				onDone()
			end)
		end)
	end)
end

-- The blast's Versus spares the map's vehicle armor: a tank in its middle comes through whole, while the brute that
-- rises from a conscript a cell from it shows that the blast went off.
RunVersusSparesVehicle = function(onDone)
	local case = "versus-spares-vehicle"
	local cell = VersusCell
	TestMap.Look(cell)
	local south = cell + CVec.New(0, 1)
	local tank = CreateHoldingFire("htnk", Enemy, cell)
	CreateSoldier("e2", Enemy, south, 2)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, south, 1, function()
				if tank.IsDead or tank.Owner ~= Enemy or tank.Health ~= tank.MaxHealth then
					local detail = "the blast harmed the tank: " .. Whereabouts(tank)
					if not tank.IsDead then
						detail = detail .. " at " .. tank.Health .. " of " .. tank.MaxHealth .. " health"
					end

					TestMap.Report(case, false, detail)
					return
				end

				TestMap.Report(case, true, "the blast left the tank on its cell whole and took the conscript a cell "
					.. "south of it")
				onDone()
			end)
		end)
	end)
end

-- The blast reaches two cells: a conscript three cells off stays whole, while the one on the cell rises, which shows
-- the blast went off.
RunOutsideSpread = function(onDone)
	local case = "outside-spread"
	local cell = OutsideSpreadCell
	TestMap.Look(cell)
	CreateSoldier("e2", Enemy, cell, 2)
	local far = CreateSoldier("e2", Enemy, cell + CVec.New(3, 0), 2)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, cell, 1, function()
				if far.IsDead or far.Owner ~= Enemy or far.Health ~= far.MaxHealth then
					TestMap.Report(case, false, "the blast reached the conscript three cells off: " .. Whereabouts(far))
					return
				end

				TestMap.Report(case, true, "the conscript three cells off, beyond the blast's two, was untouched")
				onDone()
			end)
		end)
	end)
end

-- The blast kills the soldiers on the ground and spares those it can't reach: a conscript riding in a flak track and
-- one in the map's bunker live on, while the one beside them dies and rises.
RunPassengerSpared = function(onDone)
	local case = "passenger-spared"
	local cell = PassengerCell
	TestMap.Look(cell)
	local transport = CreateHoldingFire("htk", Enemy, cell)
	local rider = Actor.Create("e2", false, { Owner = Enemy })
	local garrison = Actor.Create("e2", false, { Owner = Enemy })
	transport.LoadPassenger(rider)
	Bunker.LoadPassenger(garrison)

	local south = cell + CVec.New(0, 1)
	CreateSoldier("e2", Enemy, south, 2)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, south, 1, function()
				if transport.IsDead or transport.Owner ~= Enemy or transport.PassengerCount ~= 1 then
					TestMap.Report(case, false, "the flak track didn't keep its rider aboard: "
						.. Whereabouts(transport))
					return
				end

				if Bunker.IsDead or Bunker.Owner ~= Enemy or Bunker.PassengerCount ~= 1 then
					TestMap.Report(case, false, "the bunker didn't keep its garrison aboard: " .. Whereabouts(Bunker))
					return
				end

				if rider.IsDead or rider.Owner ~= Enemy then
					TestMap.Report(case, false, "the flak track's rider: " .. Whereabouts(rider))
					return
				end

				if garrison.IsDead or garrison.Owner ~= Enemy then
					TestMap.Report(case, false, "the bunker's garrison: " .. Whereabouts(garrison))
					return
				end

				TestMap.Report(case, true, "the flak track and the bunker kept the conscripts aboard them, "
					.. "while the one beside them rose")
				onDone()
			end)
		end)
	end)
end

-- A soldier under its parachute can be hit only as something in the air, which the blast doesn't reach: one still
-- falling onto the cell when the blast goes off comes through it, while a conscript on the ground beside it rises.
RunParachutistSpared = function(onDone)
	local case = "parachutist-spared"
	local cell = ParachuteCell
	local east = cell + CVec.New(1, 0)
	TestMap.Look(cell)
	CreateSoldier("e2", Enemy, east, 2)

	Trigger.AfterDelay(SettleDelay, function()
		TestMap.WhenPowerReady(Tester, MutatorOrder, case, function()
			local falling = Actor.Create("e2", true, { Owner = Enemy, Location = cell,
				CenterPosition = Map.CenterOfCell(cell) + WVec.New(0, 0, FallHeight) })

			Trigger.AfterDelay(FallDelay, function()
				if not falling.IsDead and falling.CenterPosition.Z <= Map.CenterOfCell(cell).Z then
					TestMap.Report(case, false, "the parachutist landed before the blast: " .. Whereabouts(falling))
					return
				end

				Tester.OrderSupportPower(MutatorOrder, cell)
				WhenBrutesOn(case, Tester, east, 1, function()
					if falling.IsDead or falling.Owner ~= Enemy then
						TestMap.Report(case, false, "the blast hit the falling conscript: " .. Whereabouts(falling))
						return
					end

					TestMap.Report(case, true, "the conscript still falling when the blast went off came through it "
						.. "alive")
					onDone()
				end)
			end)
		end)
	end)
end

-- A soldier under mind control dies in the blast like any other and rises as a free brute of the firer's, not of its
-- controller's; its death frees the controller's one slot, which a second take shows.
RunControlledMutatesFree = function(onDone)
	local case = "controlled-mutates-free"
	local cell = ControlledCell
	TestMap.Look(cell)
	local held = CreateSoldier("e2", Enemy, cell, 2)
	local controller = CreateHoldingFire("mind.single", Rival, cell + CVec.New(6, 0), Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		TakeThen(case, controller, held, function()
			Mutate(case, Tester, cell, function()
				WhenBrutesOn(case, Tester, cell, 1, function()
					if #BrutesOn(Rival, cell) > 0 then
						TestMap.Report(case, false, "the conscript Rival held rose as Rival's brute")
						return
					end

					local second = CreateSoldier("e2", Enemy, cell + CVec.New(3, 0), 2)
					Trigger.AfterDelay(SettleDelay, function()
						TakeThen(case, controller, second, function()
							TestMap.Report(case, true, "the conscript the controller held rose as a free brute of "
								.. "Tester's, and the controller, whose one slot it had filled, took another")
							onDone()
						end)
					end)
				end)
			end)
		end)
	end)
end

-- A brute is a human soldier to the blast like any other: an enemy brute it kills rises as the blast owner's brute.
RunBruteMutates = function(onDone)
	local case = "brute-mutates"
	local cell = BruteMutatesCell
	TestMap.Look(cell)
	local enemyBrute = CreateSoldier("brute", Enemy, cell, 2)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, cell, 1, function()
				if not enemyBrute.IsDead then
					TestMap.Report(case, false, "the enemy brute outlived the blast: " .. Whereabouts(enemyBrute))
					return
				end

				TestMap.Report(case, true, "an enemy brute the blast killed rose as Tester's")
				onDone()
			end)
		end)
	end)
end

-- When a vehicle takes the dead soldier's cell before the animation ends, the brute rises on the nearest free cell
-- within two instead, one of the four next to it: a tank of Tester's comes onto the cell the moment the conscript dies.
RunCellTaken = function(onDone)
	local case = "cell-taken"
	local cell = CellTakenCell
	TestMap.Look(cell)
	local conscript = CreateSoldier("e2", Enemy, cell, 2)

	Trigger.OnKilled(conscript, function()
		CreateHoldingFire("htnk", Tester, cell)
	end)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			TestMap.Poll(1, MutateTimeout, function() return #BrutesNear(Tester, cell, 2) > 0 end, function()
				local offset = BrutesNear(Tester, cell, 2)[1].Location - cell
				if math.abs(offset.X) + math.abs(offset.Y) ~= 1 then
					TestMap.Report(case, false, "the brute stood " .. offset.X .. "," .. offset.Y
						.. " from the cell the tank had taken, not on one of the four next to it")
					return
				end

				TestMap.Report(case, true, "the brute stood " .. offset.X .. "," .. offset.Y
					.. " from the conscript's cell, next to the tank that had taken it")
				onDone()
			end, function()
				TestMap.Report(case, false, "no brute of Tester's rose within two cells of the cell")
			end)
		end)
	end)
end

-- A brute rises on its soldier's own place only while that place is free: a soldier of Tester's takes it the moment
-- the conscript dies, so the brute must rise on another place of the same cell.
RunSubCellTaken = function(onDone)
	local case = "sub-cell-taken"
	local cell = SubCellTakenCell
	TestMap.Look(cell)
	local conscript = CreateSoldier("e2", Enemy, cell, 2)
	local occupier

	Trigger.OnKilled(conscript, function()
		occupier = CreateSoldier("e2", Tester, cell, 2)
	end)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, cell, function()
			WhenBrutesOn(case, Tester, cell, 1, function()
				if occupier.IsDead or occupier.Location ~= cell then
					TestMap.Report(case, false, "the soldier on the conscript's place was moved or killed: "
						.. Whereabouts(occupier))
					return
				end

				local brute = BrutesOn(Tester, cell)[1]
				if brute.CenterPosition == occupier.CenterPosition then
					TestMap.Report(case, false, "the brute rose on the place the soldier had taken")
					return
				end

				TestMap.Report(case, true, "the brute rose on another place of the conscript's cell, "
					.. "whose own the soldier had taken")
				onDone()
			end)
		end)
	end)
end

-- A brute that finds no free cell within two of its soldier's never rises: Enemy's tanks hold every cell that near, the
-- soldier's own from the moment it dies, while the conscript that dies with it in the open rises.
RunNoRoom = function(onDone)
	local case = "no-room"
	local cell = NoRoomCell
	TestMap.Look(cell)
	local crowded = CreateSoldier("e2", Enemy, cell, 2)
	local open = CreateSoldier("e2", Enemy, InTheOpenCell, 2)
	for x = -2, 2 do
		for y = -2, 2 do
			if x ~= 0 or y ~= 0 then
				CreateHoldingFire("htnk", Enemy, cell + CVec.New(x, y))
			end
		end
	end

	Trigger.OnKilled(crowded, function()
		CreateHoldingFire("htnk", Enemy, cell)
	end)

	Trigger.AfterDelay(SettleDelay, function()
		crowded.Kill("MutationDeath")
		open.Kill("MutationDeath")
		WhenBrutesOn(case, Enemy, InTheOpenCell, 1, function()
			if #BrutesNear(Enemy, cell, 4) > 0 then
				TestMap.Report(case, false, "a brute rose beyond the tanks on every cell within two of its soldier's")
				return
			end

			TestMap.Report(case, true, "the conscript with tanks on every cell within two of it left no brute, "
				.. "while the one that died in the open did")
			onDone()
		end)
	end)
end

-- A soldier swimming in the water dies in the blast by its swim death, with no brute after it, while the conscript on
-- the shore beside it rises.
RunSwimmerUnmutated = function(onDone)
	local case = "swimmer-unmutated"
	TestMap.Look(SwimmerCell)
	local swimmer = CreateSoldier("ghost", Enemy, SwimmerCell, 1)
	CreateSoldier("e2", Enemy, ShoreCell, 1)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, SwimmerCell, function()
			WhenBrutesOn(case, Tester, ShoreCell, 1, function()
				if not swimmer.IsDead then
					TestMap.Report(case, false, "the blast left the swimmer alive")
					return
				end

				local brutes = #BrutesNear(Tester, SwimmerCell, 3)
				if brutes ~= 1 then
					TestMap.Report(case, false, brutes .. " of " .. Tester.InternalName .. "'s brutes stood near the "
						.. "swimmer's cell, where the case expected only the conscript's")
					return
				end

				TestMap.Report(case, true, "the swimmer died without rising, while the conscript on the shore beside it "
					.. "rose")
				onDone()
			end)
		end)
	end)
end

-- Only the mutation's death type raises a brute: of two conscripts the script kills, one by bullets and one by that
-- death type, only the second rises, and as Enemy's, since a soldier a script kills is its own killer.
RunOtherDeathStays = function(onDone)
	local case = "other-death-stays"
	local cell = OtherDeathCell
	TestMap.Look(cell)
	local shot = CreateSoldier("e2", Enemy, cell, 1)
	local mutated = CreateSoldier("e2", Enemy, cell, 2)

	Trigger.AfterDelay(SettleDelay, function()
		shot.Kill("BulletDeath")
		mutated.Kill("MutationDeath")
		WhenBrutesOn(case, Enemy, cell, 1, function()
			TestMap.Report(case, true, "the conscript killed by bullets died as it does, while the one killed by the "
				.. "mutation's death type rose")
			onDone()
		end)
	end)
end

-- A player who has lost the game gets no brute from an animation still playing: a conscript of Doomed's and one of
-- Enemy's on one cell die by the mutation's death type, each its own killer, and Doomed loses in the same tick.
RunFirerLost = function(onDone)
	local case = "firer-lost"
	local cell = FirerLostCell
	TestMap.Look(cell)
	local lost = CreateSoldier("e2", Doomed, cell, 1)
	local other = CreateSoldier("e2", Enemy, cell, 2)

	Trigger.AfterDelay(SettleDelay, function()
		lost.Kill("MutationDeath")
		other.Kill("MutationDeath")

		-- The engine ends the game once every side has lost, won or has no objectives, and pauses the world, so
		-- Tester gets one before Doomed loses.
		Tester.AddSecondaryObjective("Finish the mutator's test.")
		Doomed.MarkFailedObjective(Doomed.AddPrimaryObjective("Survive the mutator's test."))
		WhenBrutesOn(case, Enemy, cell, 1, function()
			if #BrutesNear(Doomed, cell, 2) > 0 then
				TestMap.Report(case, false, "Doomed got a brute after it had lost the game")
				return
			end

			TestMap.Report(case, true, "Doomed, who lost the game while the animation played, got no brute, while "
				.. "Enemy got one")
			onDone()
		end)
	end)
end

-- Without power the mutator's charge holds: used on an empty cell, so that its charge starts afresh, and then left
-- without Tester's only plant for longer than a charge takes, it must have hardly charged when a new plant gives power,
-- and must charge then. A power is never ready while it is held, so only that moment tells whether it charged on.
RunPausedWithoutPower = function(onDone)
	local case = "paused-without-power"
	TestMap.Look(TesterPlantCell)

	Trigger.AfterDelay(SettleDelay, function()
		Mutate(case, Tester, EmptyCell, function()
			TesterPlant.Kill()
			Trigger.AfterDelay(NoPowerDelay, function()
				if Tester.PowerState == "Normal" then
					TestMap.Report(case, false, "Tester had power without its plant")
					return
				end

				Actor.Create("gapowr", true, { Owner = Tester, Location = TesterPlantCell })
				TestMap.Poll(1, PowerTimeout, function() return Tester.PowerState == "Normal" end, function()
					Trigger.AfterDelay(2, function()
						if Tester.IsSupportPowerReady(MutatorOrder) then
							TestMap.Report(case, false, "the mutator charged without power")
							return
						end

						TestMap.WhenPowerReady(Tester, MutatorOrder, case, function()
							TestMap.Report(case, true, "the mutator's charge held while Tester had no plant and ended once a "
								.. "new one stood")
							onDone()
						end)
					end)
				end, function()
					TestMap.Report(case, false, "the new plant never gave Tester power")
				end)
			end)
		end)
	end)
end

-- A spy who enters the mutator takes its charge: a power that was ready no longer is, and charges again.
RunSpyResetsCharge = function(onDone)
	local case = "spy-resets-charge"
	TestMap.Look(SpyCell)
	local spy = Actor.Create("spy", true, { Owner = Enemy, Location = SpyCell })

	Trigger.AfterDelay(SettleDelay, function()
		TestMap.WhenPowerReady(Tester, MutatorOrder, case, function()
			spy.Infiltrate(Mutator)
			TestMap.WaitFor(case, function() return not Tester.IsSupportPowerReady(MutatorOrder) end, SpyTimeout, function()
				TestMap.WhenPowerReady(Tester, MutatorOrder, case, function()
					TestMap.Report(case, true, "the spy who entered the mutator took its full charge, which then built "
						.. "up again")
					onDone()
				end)
			end, "the mutator's power was still ready long after the spy had set out for it")
		end)
	end)
end

-- A mutator that changes hands takes its power to its new owner, where it charges afresh, even from a full charge; the
-- blast then works for that owner, and Tester's own conscript rises as Enemy's brute.
RunCapturedPowerMoves = function(onDone)
	local case = "captured-power-moves"
	local cell = CapturedCell
	TestMap.Look(cell)
	CreateSoldier("e2", Tester, cell, 2)
	Mutator.Owner = Enemy

	Trigger.AfterDelay(SettleDelay, function()
		if Tester.IsSupportPowerReady(MutatorOrder) then
			TestMap.Report(case, false, "Tester kept the mutator's power")
			return
		end

		if Enemy.IsSupportPowerReady(MutatorOrder) then
			TestMap.Report(case, false, "the mutator's charge was ready at once for Enemy rather than starting afresh")
			return
		end

		Mutate(case, Enemy, cell, function()
			WhenBrutesOn(case, Enemy, cell, 1, function()
				TestMap.Report(case, true, "the taken mutator's power left Tester, charged anew for Enemy and turned "
					.. "Tester's conscript into Enemy's brute")
				onDone()
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("genetic-mutation", {
		"brute-after-animation",
		"rises-in-place",
		"mutates-enemy",
		"mutates-any-owner",
		"not-human-dies",
		"versus-spares-vehicle",
		"outside-spread",
		"passenger-spared",
		"parachutist-spared",
		"controlled-mutates-free",
		"brute-mutates",
		"cell-taken",
		"sub-cell-taken",
		"no-room",
		"swimmer-unmutated",
		"other-death-stays",
		"firer-lost",
		"paused-without-power",
		"spy-resets-charge",
		"captured-power-moves"
	})

	TestMap.RunInTurn({
		RunBruteAfterAnimation,
		RunRisesInPlace,
		RunMutatesEnemy,
		RunMutatesAnyOwner,
		RunNotHumanDies,
		RunVersusSparesVehicle,
		RunOutsideSpread,
		RunPassengerSpared,
		RunParachutistSpared,
		RunControlledMutatesFree,
		RunBruteMutates,
		RunCellTaken,
		RunSubCellTaken,
		RunNoRoom,
		RunSwimmerUnmutated,
		RunOtherDeathStays,
		RunFirerLost,
		RunPausedWithoutPower,
		RunSpyResetsCharge,
		RunCapturedPowerMoves
	})
end
