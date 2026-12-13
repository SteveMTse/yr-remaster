--[[
   Regression test for the robot tank and its control center (robo and garobo): the control center gives its
   owner the prerequisite robotcontrol while the owner's power is normal, and a robot tank moves and fires only
   while its owner has it; without it its movement, turret, attack and armament pause. The cases watch its
   movement, which pauses with the rest.

   It plays itself. Run
     tools/testmaps/run_test_map.py robot
   which starts the game on this map and prints the "TEST robot" lines of the lua log.
   Tester, American, with a war factory, power plants and a control center, trains one robot tank:
     moves                with the prerequisite in place from the start: the tank drives to a cell ten
                          cells away;
     stops-without-power  every power plant destroyed: the order is queued but the tank stands still;
     moves-with-power     new power plants: the same order takes it the rest of the way;
     stops-without-center the control center destroyed: robotcontrol goes with it and the tank stands
                          still again.
   Each case orders its move from where the last left the tank, so they run one after another and a failed
   case stops the later ones. The camera looks at the war factory, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")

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

-- A robot tank covers ten cells well inside this at full speed; a paused one stands still for all of it.
MoveSeconds = 20
MoveDelay = DateTime.Seconds(MoveSeconds)

-- Long enough that a paused tank has had time to act on the order and be found out.
StopSeconds = 10
StopDelay = DateTime.Seconds(StopSeconds)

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
RunStopsWithoutCenter = function(controlCenter, tank)
	controlCenter.Destroy()

	Trigger.AfterDelay(BuildingLossDelay, function()
		RunStandsStill("stops-without-center", tank, 3)
	end)
end

WorldLoaded = function()
	TestMap.Start("robot", { "moves", "stops-without-power", "moves-with-power", "stops-without-center" })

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
						RunStopsWithoutCenter(controlCenter, tank)
					end)
				end)
			end)
		end)
	end)
end
