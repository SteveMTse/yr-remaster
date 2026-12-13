--[[
   Regression test for the robot tank and its control center (robo and garobo): the control center gives its
   owner the prerequisite robotcontrol while the owner's power is normal, and a robot tank moves and fires only
   while its owner has it; without it its movement, turret, attack and armament pause. Having no crew, it can't be
   mind controlled either.

   It plays itself. Run
     tools/testmaps/run_test_map.py robot
   which starts the game on this map and prints the "TEST robot" lines of the lua log.
   Tester, American, with a war factory, power plants and a control center, trains one robot tank; Enemy has
   only what the cases place:
     moves                with the prerequisite in place from the start: the tank drives to a cell ten
                          cells away;
     stops-without-power  every power plant destroyed: the order is queued but the tank stands still;
     moves-with-power     new power plants: the same order takes it the rest of the way;
     stops-without-center the control center destroyed: robotcontrol goes with it and the tank stands
                          still again;
     holds-fire           ordered to shoot an enemy heavy tank three cells away, the paused tank leaves it
                          unharmed;
     fires-with-center    a new control center: robotcontrol comes back and the tank hits the target;
     resists-control      Yuri, an enemy, takes a medium tank beside the robot tank but not the robot tank,
                          which lacks his weapon's target type.
   Each case orders its move from where the last left the tank, so they run one after another and a failed
   case stops the later ones. The camera looks at the war factory, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Apart from each other, so no building overlaps and none of them stands on a goal. A cell is on this
-- isometric map only where its x is well above its y.
WarFactoryCell = CPos.New(60, 10)
ControlCenterCell = CPos.New(80, 10)
PowerPlantCells = { CPos.New(60, 18), CPos.New(70, 18) }

-- Enough for the one robot tank Tester trains here.
StartingCash = 20000

-- A building removes itself on its next activity and leaves the world at the end of that tick, taking its
-- power and prerequisite with it; a second is far longer.
BuildingLossDelay = DateTime.Seconds(1)

-- Where each goal lies from where the tank stands when its move is ordered: ten cells west, then north,
-- then east, one per case but the two power cases sharing the northern one. The tank stands by its war
-- factory for the first and by a goal for the others, so no case orders a move to the cell it already
-- stands on; every goal is open ground away from the base, the nearest building to any of them being the
-- war factory the tank has just left.
GoalOffsets = { CVec.New(-10, 0), CVec.New(0, -10), CVec.New(10, 0) }

-- Where the fire cases' target stands from the tank: inside its gun's range both in these rules and in the
-- original's, so only the pause keeps the tank from shooting it.
TargetOffset = CVec.New(3, 0)

-- Where the medium tank and Yuri stand from the robot tank in the control case: both well inside his weapon's
-- seven cells, on open ground away from the base.
ControlOffset = CVec.New(0, 2)
YuriOffset = CVec.New(3, 2)

-- A robot tank covers ten cells well inside this at full speed; a paused one stands still for all of it.
MoveSeconds = 20
MoveDelay = DateTime.Seconds(MoveSeconds)

-- Long enough that a paused tank has had time to act on the order and be found out.
StopSeconds = 10
StopDelay = DateTime.Seconds(StopSeconds)

-- Actors a script creates join the world only at the end of the tick, so they are given orders a second later.
SettleDelay = DateTime.Seconds(1)

-- Long enough for the tank to turn its turret onto the target and hit it several times over.
FireDelay = DateTime.Seconds(20)

-- Yuri's weapon takes hold within a couple of seconds of his order, and reloads in eight, so ten cover his
-- first shot and the reload before his second.
ControlDelay = DateTime.Seconds(10)

-- Power plants for every building here, and enough left standing for the power cases to brown the base out
-- and light it again.
BuildPowerPlants = function()
	local plants = { }
	for _, cell in ipairs(PowerPlantCells) do
		plants[#plants + 1] = Actor.Create("gapowr", true, { Owner = Tester, Location = cell })
	end

	return plants
end

-- Runs onExpected if the power is normal or not, as the case expects; otherwise fails the case with the
-- totals that set the power state.
CheckPower = function(case, expectNormal, onExpected)
	if (Tester.PowerState == "Normal") == expectNormal then
		onExpected()
		return
	end

	TestMap.Report(case, false, "the power was " .. Tester.PowerState .. ": " .. Tester.PowerProvided
		.. " provided, " .. Tester.PowerDrained .. " drained")
end

-- The cell ten cells from where the tank stands in the direction GoalOffsets names.
GoalCell = function(tank, offset)
	return tank.Location + offset
end

-- How many cells apart two positions are; every case reports the distance it measured against what it
-- allows.
CellsApart = function(a, b)
	return (a - b).Length
end

-- The fire cases judge the target, not a distance.
DescribeTarget = function(target)
	if target.IsDead then
		return "the enemy tank is dead"
	end

	return "the enemy tank is at " .. target.Health .. " of " .. target.MaxHealth .. " health"
end

-- With robotcontrol in place from the start, the order takes the tank to its goal.
RunMoves = function(tank, onDone)
	local goal = GoalCell(tank, GoalOffsets[1])
	tank.Move(goal)

	Trigger.AfterDelay(MoveDelay, function()
		local apart = CellsApart(tank.Location, goal)

		TestMap.Report("moves", apart <= 2, apart .. " cells from the goal after " .. MoveSeconds .. " s")

		if apart <= 2 then
			onDone()
		end
	end)
end

-- Orders a move ten cells away and reports how far the tank got from where it stood when ordered: a paused
-- tank moves none of it, so one cell is allowed for the step it was already taking. A case with no onDone
-- is the last one; its verdict ends the run.
RunStandsStill = function(case, tank, offsetIndex, onDone)
	local goal = GoalCell(tank, GoalOffsets[offsetIndex])
	local stood = tank.Location

	tank.Move(goal)

	Trigger.AfterDelay(StopDelay, function()
		local apart = CellsApart(tank.Location, stood)

		TestMap.Report(case, apart <= 1, apart .. " cells from where it stood when ordered after " .. StopSeconds .. " s")

		if apart <= 1 and onDone then
			onDone()
		end
	end)
end

-- The power plants are gone, so the base browns out and robotcontrol goes with the control center's power;
-- the order is queued but nothing moves.
RunStopsWithoutPower = function(tank, powerPlants, onDone)
	for _, plant in ipairs(powerPlants) do
		plant.Destroy()
	end

	Trigger.AfterDelay(BuildingLossDelay, function()
		CheckPower("stops-without-power", false, function()
			RunStandsStill("stops-without-power", tank, 2, onDone)
		end)
	end)
end

-- The power is back, so the tank moves again: ordered to the goal the browned-out case gave it, from the
-- cell it stood still on, it reaches it.
RunMovesWithPower = function(tank, onDone)
	BuildPowerPlants()

	Trigger.AfterDelay(BuildingLossDelay, function()
		CheckPower("moves-with-power", true, function()
			local goal = GoalCell(tank, GoalOffsets[2])
			tank.Move(goal)

			Trigger.AfterDelay(MoveDelay, function()
				local apart = CellsApart(tank.Location, goal)

				TestMap.Report("moves-with-power", apart <= 2, apart .. " cells from the goal after " .. MoveSeconds .. " s")

				if apart <= 2 then
					onDone()
				end
			end)
		end)
	end)
end

-- The control center is gone, so robotcontrol goes with it however the power stands; the order is queued
-- and the tank stands still again.
RunStopsWithoutCenter = function(controlCenter, tank, onDone)
	controlCenter.Destroy()

	Trigger.AfterDelay(BuildingLossDelay, function()
		RunStandsStill("stops-without-center", tank, 3, onDone)
	end)
end

-- The pause covers the turret and the weapon too, so the tank leaves a target in its range alone even when ordered
-- to shoot it. The order would wait behind the move the last case queued, which never ends while the tank is
-- paused, so the tank is stopped first: a cancelled move ends even then, and the attack becomes its activity. The
-- target holds its fire, so it stays where it was placed and leaves the tank unharmed.
RunHoldsFire = function(tank, onDone)
	local target = Actor.Create("htnk", true, { Owner = Enemy, Location = tank.Location + TargetOffset })
	target.Stance = "HoldFire"

	Trigger.AfterDelay(SettleDelay, function()
		local health = target.Health
		tank.Stop()
		tank.Attack(target)

		Trigger.AfterDelay(StopDelay, function()
			local unharmed = not target.IsDead and target.Health == health
			TestMap.Report("holds-fire", unharmed, DescribeTarget(target))
			if unharmed then
				onDone(target, health)
			end
		end)
	end)
end

-- A new control center gives robotcontrol back at once, its power being normal, so the tank fires on the target it
-- was ordered at. The target is removed afterwards, so nothing else draws the tank's fire.
RunFiresWithCenter = function(target, health, onDone)
	Actor.Create("garobo", true, { Owner = Tester, Location = ControlCenterCell })

	Trigger.AfterDelay(FireDelay, function()
		local hurt = target.IsDead or target.Health < health
		TestMap.Report("fires-with-center", hurt, DescribeTarget(target))
		if hurt then
			if not target.IsDead then
				target.Destroy()
			end

			onDone()
		end
	end)
end

-- Yuri must first take a medium tank, which has a crew, so that a robot tank still Tester's afterwards shows its
-- immunity rather than a Yuri who took nothing. The medium tank is then removed, since under its new owner it
-- would shoot the robot tank. The robot tank holds its fire throughout, so that it leaves Yuri alone.
RunResistsControl = function(tank)
	tank.Stance = "HoldFire"
	local mediumTank = Actor.Create("mtnk", true, { Owner = Tester, Location = tank.Location + ControlOffset })
	mediumTank.Stance = "HoldFire"
	local yuri = Actor.Create("yuri", true, { Owner = Enemy, Location = tank.Location + YuriOffset })

	Trigger.AfterDelay(SettleDelay, function()
		yuri.Attack(mediumTank)

		Trigger.AfterDelay(ControlDelay, function()
			if mediumTank.Owner ~= Enemy then
				TestMap.Report("resists-control", false, "Yuri didn't take the medium tank, so the case shows nothing")
				return
			end

			mediumTank.Destroy()
			yuri.Attack(tank)

			Trigger.AfterDelay(ControlDelay, function()
				local resisted = tank.Owner == Tester
				local detail = "Yuri took the medium tank, but the robot tank is still Tester's"
				if not resisted then
					detail = "Yuri took the robot tank too"
				end

				TestMap.Report("resists-control", resisted, detail)
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("robot", { "moves", "stops-without-power", "moves-with-power", "stops-without-center",
		"holds-fire", "fires-with-center", "resists-control" })

	Tester.Cash = StartingCash

	Actor.Create("gaweap", true, { Owner = Tester, Location = WarFactoryCell })
	local powerPlants = BuildPowerPlants()
	local controlCenter = Actor.Create("garobo", true, { Owner = Tester, Location = ControlCenterCell })

	TestMap.Look(WarFactoryCell)

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(1, function()
		TestMap.Train(Tester, "robo", "moves", function(tank)
			RunMoves(tank, function()
				RunStopsWithoutPower(tank, powerPlants, function()
					RunMovesWithPower(tank, function()
						RunStopsWithoutCenter(controlCenter, tank, function()
							RunHoldsFire(tank, function(target, health)
								RunFiresWithCenter(target, health, function()
									RunResistsControl(tank)
								end)
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end
