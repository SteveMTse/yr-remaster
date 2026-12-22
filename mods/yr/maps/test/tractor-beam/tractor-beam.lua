--[[
   Regression test for the Magnetron's tractor beam (tele, docs/design/tractor-beam.md): its beam lifts an enemy
   vehicle, draws it in and holds it, one beam at a time; let go, the vehicle falls, and lands unharmed where it could
   drive, or is killed where it can't stand. Its second beam harms buildings.
   It plays itself. Run
     tools/testmaps/run_test_map.py tractor-beam
   which starts the game on this map and prints the "TEST tractor-beam" lines of the lua log.
   Tester owns the Magnetrons and the guns; Enemy owns the vehicles they lift, the infantry, the bunkers and the other
   buildings. Every case has a lane of its own, but for the eight that use an earlier case's:
     built-at-factory       the Yuri war factory trains a Magnetron for Tester;
     lifts                  a Magnetron's beam takes a tank up to its lift height;
     air-target             lifted, the tank is a target for an anti-air gun and none for a ground gun;
     drawn-in               the beam draws it in until it hangs the hang distance from the Magnetron;
     move-refused           a click on a cell gives the lifted tank no order, and it stays held;
     fires-while-lifted     a click on the Magnetron orders the lifted tank to attack, and its gun hits;
     falls-unharmed         the Magnetron killed, the tank falls and lands unharmed;
     stop-lets-go           the Magnetron stopped, the beam lets go once its last hit's hold ends;
     dropped-in-water       let go over water, the tank is killed as it lands;
     slaves-drown           let go out at sea, a slave miner is lost with the slaves it carries;
     dropped-on-building    let go over a building, it is killed as it lands;
     vehicle-controlled     a lifted tank that changes hands is let go at once, and lands as its new owner's;
     magnetron-controlled   a Magnetron that changes hands lets go at once;
     first-beam-holds       a second Magnetron's beam hits a held tank but doesn't take it from the first;
     falling-not-taken      the first Magnetron killed, the second's beam takes the falling tank only once it is no
                            higher than a beam takes a vehicle from;
     bunkered-stays         a tank inside a tank bunker isn't lifted by the beam that hits it;
     transport-lifted       an IFV with a soldier aboard is lifted and let go, and lands with the soldier aboard;
     infantry-not-lifted    a Magnetron can't aim at a soldier, and can at a tank;
     building-harmed        its second beam harms a building;
     teleported-let-go      a lifted tank the script teleports is let go at once and stands where it was sent;
     lifted-while-driving   a tank the beam hits as it drives finishes its step, taking no order, and rises from the
                            cell it ends on;
     let-go-early           let go before it has finished that step, the tank isn't lifted, and takes orders again;
     miner-goes-back        a miner the beam takes from its harvest goes back to it once let go, but not when told to
                            stop while it hung;
     new-miner-goes-out     a miner the beam takes on its way out of its factory goes out to harvest once let go;
     lifted-off-depot       a tank the beam takes from its repair leaves the depot and rises there, instead of driving
                            to the depot's rally point;
     apart-in-the-air       two tanks drawn to the same place by two Magnetrons hang over cells of their own, and both
                            land unharmed;
     none-from-below        a tank under one that hangs stays on the ground while a second beam holds it, and rises once
                            the first is gone;
     lifted-while-entering  a tank the beam hits as it drives into a bunker, drawn away and let go, stays on the centre
                            of the cell it lands on;
     lifted-while-leaving   so does one it hits as it drives out of a bunker;
     robot-lifted           a robot tank that loses its control centre on its way, and stops there, is lifted like any
                            other vehicle, and stays where it lands;
     firer-dies-first       a tank hit by the beam of a Magnetron that dies as the beam lands drives on;
     transport-shot-down    an IFV shot down while it hangs dies there with the soldier aboard, and leaves nothing;
     miner-shot-down        a slave miner shot down while it hangs leaves its slaves free on the ground under it;
     boarding-refused       a soldier can't board an IFV that hangs in the air, and boards it once it has landed;
     hangs-in-reach         a beam that can't fire as close as a tank hangs draws its tank in only as far as it can,
                            and holds it there;
     shifted-in-its-step    a tank that a chronosphere shifts while the beam waits for the end of its step is shifted;
     stopped-miner-stays    a miner told to stop just before the beam takes it doesn't go back to its harvest;
     drone-does-not-leap    a terror drone that hangs in the beam doesn't leap at a tank it is ordered to attack;
     unloading-miner        a miner the beam takes as it unloads goes back once let go, and delivers what it still has.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each lane as its case begins, so a run can also be watched.
   The map's rules fix every number a case counts on: the test tank's lift, its gun and its strength, the beams'
   reach, reload and damage, the air gun's hit, and what a miner carries and how fast it unloads.
]]

-- The Yuri war factory, with the radar and power it needs, and Enemy's buildings: the power plant a tank is dropped
-- on, the bunker that holds a tank, the ones a tank is hit on its way into and out of, the building the second beam
-- harms, the factory a miner comes out of, the depot that repairs a tank, the centre that controls the robot tanks, the
-- refinery a miner unloads at, and the chronosphere that shifts a tank.
-- luacheck: read globals Factory Obstacle EnemyBunker ApproachedBunker LeftBunker HarmedBuilding MinerFactory Depot
-- luacheck: read globals ControlCentre Refinery Chronosphere

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- The map is flat, so a height above the ground is a centre's Z. Each lane runs west to east along a row of the
-- screen: a vehicle in the west, its Magnetron five cells east of it. The cells of one lane all have the same x + y;
-- the lanes are four cells apart. A cell east along a row, (+1, -1), is 1448 long, so the tractor beam's reach of 9c0,
-- 9216, spans six of them, and the second beam's of 6c0, 6144, four.
LiftTankCell = CPos.New(55, -35)         -- lifts to falls-unharmed share this lane's tank and Magnetron
LiftMagnetronCell = CPos.New(60, -40)
ControlTankCell = CPos.New(53, -33)      -- air-target's tank that stays on the ground, two cells west of the lifted one
GroundGunCell = CPos.New(50, -30)
AirGunCell = CPos.New(48, -28)
StopTankCell = CPos.New(59, -31)
StopMagnetronCell = CPos.New(64, -36)
TakenTankCell = CPos.New(63, -27)        -- vehicle-controlled
TakenTankMagnetronCell = CPos.New(68, -32)
TakenMagnetronTankCell = CPos.New(67, -23) -- magnetron-controlled
TakenMagnetronCell = CPos.New(72, -28)
SecondTankCell = CPos.New(71, -19)       -- first-beam-holds and falling-not-taken
FirstMagnetronCell = CPos.New(76, -24)
SecondMagnetronCell = CPos.New(75, -19)  -- two rows south of the lane, in reach of the tank wherever the first draws it
BuildingTankCell = CPos.New(74, -14)     -- dropped-on-building: six cells west of its Magnetron, past the power plant
BuildingMagnetronCell = CPos.New(80, -20)
ObstacleCells = { CPos.New(75, -15), CPos.New(76, -16) } -- the power plant's cells this lane's tank crosses (rules)
BunkerTankCell = CPos.New(76, -8)        -- bunkered-stays: three cells west of the bunker
BunkerMagnetronCell = CPos.New(84, -16)
TransportCell = CPos.New(83, -7)         -- transport-lifted: the IFV and, five cells east of it, its Magnetron
TransportMagnetronCell = CPos.New(88, -12)
InfantryCell = CPos.New(87, -3)          -- infantry-not-lifted, with a tank beside the soldier
InfantryTankCell = CPos.New(85, -1)
InfantryMagnetronCell = CPos.New(92, -8)
HarmingMagnetronCell = CPos.New(95, -3)  -- building-harmed: four cells east of the building's top-left cell, part of
                                         -- any footprint, 5792 away: in the second beam's reach
TeleportTankCell = CPos.New(95, 5)
TeleportMagnetronCell = CPos.New(100, 0)
TeleportCell = CPos.New(115, -15)        -- fifteen cells east of the Magnetron, beyond its beam's reach
DrivingTankCell = CPos.New(90, 18)       -- lifted-while-driving and let-go-early: fourteen cells west of its Magnetron,
DrivingGoalCell = CPos.New(102, 6)       -- out of reach, the tank drives east to two cells short of it
DrivingMagnetronCell = CPos.New(104, 4)
MinerCell = CPos.New(101, -49)           -- miner-goes-back, far from the only ore, unloading-miner's
MinerMagnetronCell = CPos.New(106, -54)
NewMinerMagnetronCell = CPos.New(149, -55) -- new-miner-goes-out: five cells east of the factory's exit
RepairedTankCell = CPos.New(131, -63)    -- lifted-off-depot
DepotMagnetronCell = CPos.New(132, -71)  -- five cells east of the cell the depot repairs a tank on
WestTankCell = CPos.New(104, -41)        -- apart-in-the-air: one tank is drawn from the west, the other from the north,
WestMagnetronCell = CPos.New(109, -46)   -- each to a point over SharedCell, a cell short of its Magnetron
NorthTankCell = CPos.New(105, -48)
NorthMagnetronCell = CPos.New(109, -44)
SharedCell = CPos.New(108, -45)
UpperTankCell = CPos.New(112, -38)       -- none-from-below: the first Magnetron draws its tank over the second's, which
UpperMagnetronCell = CPos.New(117, -43)  -- stands one cell west of it
LowerTankCell = CPos.New(116, -42)
LowerMagnetronCell = CPos.New(121, -47)
EnteringTankCell = CPos.New(89, -61)     -- lifted-while-entering: one cell west of ApproachedBunker
EnteringMagnetronCell = CPos.New(94, -66)
LeavingTankCell = CPos.New(78, 38)       -- lifted-while-leaving: beside LeftBunker, five cells west of its Magnetron
LeavingMagnetronCell = CPos.New(85, 31)
LeavingGoalCell = CPos.New(74, 42)
RobotCell = CPos.New(80, 44)             -- robot-lifted
RobotGoalCell = CPos.New(88, 36)
RobotMagnetronCell = CPos.New(85, 39)
DrivenOnTankCell = CPos.New(82, 50)      -- firer-dies-first: the Magnetron two rows south of the lane, in reach of the
DrivenOnGoalCell = CPos.New(90, 42)      -- whole way
DyingMagnetronCell = CPos.New(87, 47)
HangingTransportCell = CPos.New(80, 60)  -- transport-shot-down
HangingTransportMagnetronCell = CPos.New(85, 55)
TransportGunCell = CPos.New(84, 58)
HangingMinerCell = CPos.New(95, 45)      -- miner-shot-down
HangingMinerMagnetronCell = CPos.New(100, 40)
MinerGunCell = CPos.New(99, 43)
BoardingCell = CPos.New(93, -57)         -- boarding-refused: the IFV, and the soldier beside the cell it is drawn over
BoardingSoldierCell = CPos.New(98, -60)
BoardingMagnetronCell = CPos.New(98, -62)
FarTankCell = CPos.New(110, -20)         -- hangs-in-reach
FarMagnetronCell = CPos.New(115, -25)
ShiftedCell = CPos.New(130, -20)         -- shifted-in-its-step, which uses the driving tank's lane
StoppedMinerCell = CPos.New(80, 57)      -- stopped-miner-stays: six cells from the map's only ore, which it drives to
StoppedMinerMagnetronCell = CPos.New(82, 52)
DroneCell = CPos.New(122, 0)             -- drone-does-not-leap: the beam draws the drone to a cell short of its
DroneMagnetronCell = CPos.New(127, -5)   -- Magnetron, two cells from the tank on the other side, which it faces
DronePreyCell = CPos.New(128, -6)
OreCell = CPos.New(74, 63)               -- unloading-miner: in the map's only ore, five cells from Refinery
RefineryMagnetronCell = CPos.New(76, 59) -- five cells out from where a miner unloads
WaterTankCell = CPos.New(49, 9)          -- dropped-in-water: six cells apart, the sea's from x 50 to 54 between them
WaterMagnetronCell = CPos.New(55, 3)
SeaCell = CPos.New(52, 6)

-- The tractor beam's reach, from the map's rules, and the length of a step east along a row.
BeamReach = 9216
CellStep = 1448
-- The test tank's lift, from the map's rules: the beam takes it up to LiftHeight, ClimbSpeed a tick; it falls twice
-- as fast, and the slow tank of falling-not-taken as fast; it is an air target from AirborneHeight up; it hangs
-- HangDistance from its Magnetron, drawn DragSpeed a tick; no beam takes it while it is higher than MaxTakeHeight and
-- no beam holds it. Each hit of the beam holds it for BeamWindow ticks, twice the beam's reload. The beam of
-- hangs-in-reach can't fire at anything within FarMinRange.
LiftHeight = 1536
ClimbSpeed = 32
AirborneHeight = 832
HangDistance = 1536
DragSpeed = 64
MaxTakeHeight = 512
BeamWindow = 36
FarMinRange = 2560

-- An owner change takes hold at the end of its tick and the trait lets go on its next, so a case that looks every tick
-- allows this many.
LetGoTicks = 3

-- What an IFV or a miner has left for the air gun, one of whose hits (the map's rules) takes twice as much; the beam
-- takes 3 a hit.
ShotDownHealth = 500

-- What Tester trains built-at-factory's Magnetron with, and Enemy pays lifted-off-depot's repair with.
StartingCash = 100000

-- Times in ticks. An actor a script creates joins the world only at the end of the tick, so a case waits a second
-- before ordering it. The beam takes a tank within seconds and lifts it in 48 ticks; ten seconds leave no doubt. It
-- draws a tank at most eight cells, 128 ticks, and the slowest fall takes 48. A hit lands within seconds of an order.
-- A miner is full, at its refinery and unloading its first ore in twenty seconds, of the minute it is given.
SettleDelay = DateTime.Seconds(1)
LiftTimeout = DateTime.Seconds(10)
DrawTimeout = DateTime.Seconds(15)
FallTimeout = DateTime.Seconds(5)
HitTimeout = DateTime.Seconds(10)
HoldWatch = DateTime.Seconds(2)
StayWatch = DateTime.Seconds(5)
MoveTimeout = DateTime.Seconds(30)
HarvestTimeout = DateTime.Seconds(60)

-- Shared between cases, nil until lifts sets them: the tank and the Magnetron that lifts it, which the cases up to
-- falls-unharmed go on with, and air-target's tank on the ground and its two guns.
LiftTank = nil
LiftMagnetron = nil
ControlTank = nil
GroundGun = nil
AirGun = nil

-- Shared between first-beam-holds and falling-not-taken, nil until the first sets them: the tank, its two Magnetrons,
-- and the height the tank was at as each of the second Magnetron's hits landed, in the order they landed.
SecondTank = nil
FirstMagnetron = nil
SecondMagnetron = nil
SecondHitHeights = nil

-- The vehicle's height above the ground.
Height = function(actor)
	return actor.CenterPosition.Z
end

-- True while the actor's centre is over the centre of its cell.
IsOnCellCentre = function(actor)
	local pos = actor.CenterPosition
	local centre = Map.CenterOfCell(actor.Location)
	return pos.X == centre.X and pos.Y == centre.Y
end

-- True while the Magnetron's beam holds the vehicle.
IsHeldBy = function(vehicle, magnetron)
	return not vehicle.IsDead and vehicle.LiftedBy == magnetron
end

-- True once the vehicle stands on the ground again, lifted no more.
HasLanded = function(vehicle)
	return not vehicle.IsDead and not vehicle.IsLifted and Height(vehicle) == 0
end

-- The square of the distance across the ground between two actors' centres.
GroundDistanceSquared = function(a, b)
	local offset = a.CenterPosition - b.CenterPosition
	return offset.X * offset.X + offset.Y * offset.Y
end

-- Orders the Magnetron to fire at the vehicle without moving, and calls onLifted() once its beam holds the vehicle at
-- the lift height; fails the case after LiftTimeout.
Lift = function(case, magnetron, vehicle, onLifted)
	magnetron.Attack(vehicle, false)
	WhenHighUp(case, vehicle, magnetron, onLifted)
end

-- Calls onHighUp() once the Magnetron's beam holds the vehicle at the lift height; fails the case after LiftTimeout.
WhenHighUp = function(case, vehicle, magnetron, onHighUp)
	TestMap.Poll(1, LiftTimeout, function() return IsHeldBy(vehicle, magnetron) and Height(vehicle) >= LiftHeight end,
		onHighUp, function() TestMap.Report(case, false, "the beam never lifted the vehicle to its lift height") end)
end

-- Calls onHeld() once the Magnetron's beam holds the vehicle, lifted or not; fails the case after HitTimeout.
WhenHeldBy = function(case, vehicle, magnetron, onHeld)
	TestMap.Poll(1, HitTimeout, function() return IsHeldBy(vehicle, magnetron) end, onHeld,
		function() TestMap.Report(case, false, "the beam never held the vehicle") end)
end

-- Waits until the beam has drawn the vehicle in to the hang distance, and calls onDrawn(); fails the case after
-- DrawTimeout.
WhenDrawnIn = function(case, vehicle, magnetron, onDrawn)
	local near = HangDistance + DragSpeed
	TestMap.Poll(1, DrawTimeout, function() return GroundDistanceSquared(vehicle, magnetron) <= near * near end,
		onDrawn, function() TestMap.Report(case, false, "the beam never drew the vehicle in") end)
end

-- Waits until the beam has drawn the vehicle in to the distance, and watches that it hangs there for longer than the
-- beam's last hit would hold it; then calls onHangs() with how far from the Magnetron it hangs.
WhenHangsAt = function(case, vehicle, magnetron, distance, onHangs)
	local near = distance + DragSpeed
	local close = distance - DragSpeed
	local isTooClose = function() return GroundDistanceSquared(vehicle, magnetron) < close * close end

	TestMap.Poll(1, DrawTimeout, function() return GroundDistanceSquared(vehicle, magnetron) <= near * near end,
		function()
			TestMap.Poll(1, HoldWatch, function() return isTooClose() or not IsHeldBy(vehicle, magnetron) end,
				function()
					TestMap.Report(case, false, isTooClose() and "the beam drew the vehicle in closer than "
						.. tostring(distance) or "the beam let go of the vehicle while it hung")
				end,
				function() onHangs(math.floor(math.sqrt(GroundDistanceSquared(vehicle, magnetron)))) end)
		end,
		function() TestMap.Report(case, false, "the beam never drew the vehicle in") end)
end

-- Calls onLetGo() once no beam holds the vehicle, looking every tick; fails the case with failure after ticks.
WhenLetGo = function(case, vehicle, ticks, onLetGo, failure)
	TestMap.Poll(1, ticks, function() return vehicle.IsDead or vehicle.LiftedBy == nil end, onLetGo,
		function() TestMap.Report(case, false, failure) end)
end

-- Calls onLanded() once the vehicle stands on the ground again; fails the case with failure after FallTimeout.
WhenLanded = function(case, vehicle, onLanded, failure)
	TestMap.Poll(1, FallTimeout, function() return HasLanded(vehicle) end, onLanded,
		function() TestMap.Report(case, false, failure) end)
end

-- Calls onOver() once the beam has drawn the vehicle over the middle of the sea; fails the case after DrawTimeout.
WhenOutAtSea = function(case, vehicle, onOver)
	if Map.TerrainType(SeaCell) ~= "Water" then
		TestMap.Report(case, false, "the sea's cell is no water")
		return
	end

	TestMap.Poll(1, DrawTimeout, function()
		return not vehicle.IsDead and vehicle.Location == SeaCell
	end, onOver, function() TestMap.Report(case, false, "the beam never drew the vehicle out over the sea") end)
end

-- Once the Magnetron's beam holds the miner at the lift height, does whileLifted() to it, has the Magnetron stop, and
-- calls onLanded() once the miner is down.
DropMiner = function(case, magnetron, miner, whileLifted, onLanded)
	WhenHighUp(case, miner, magnetron, function()
		if not miner.IsIdle then
			TestMap.Report(case, false, "the miner went on harvesting in the air")
			return
		end

		whileLifted()
		magnetron.PressStop()
		WhenLetGo(case, miner, BeamWindow + LetGoTicks, function()
			WhenLanded(case, miner, onLanded, "let go, the miner never landed")
		end, "stopped, the Magnetron never let the miner go")
	end)
end

-- Calls onDead() once the actor is dead; fails the case with failure after FallTimeout.
WhenDead = function(case, actor, onDead, failure)
	TestMap.Poll(1, FallTimeout, function() return actor.IsDead end, onDead,
		function() TestMap.Report(case, false, failure) end)
end

-- Fails the case with failure the moment the Magnetron's beam no longer holds the vehicle; calls onHeld() once ticks
-- have gone by without that.
StaysHeldBy = function(case, vehicle, magnetron, ticks, onHeld, failure)
	TestMap.Poll(1, ticks, function() return not IsHeldBy(vehicle, magnetron) end,
		function() TestMap.Report(case, false, failure) end, onHeld)
end

-- A Magnetron's beam takes the tank, on the ground until it fires, up to its lift height.
RunLifts = function(onDone)
	local case = "lifts"
	TestMap.Look(LiftTankCell)
	LiftTank = CreateHoldingFire("beamtest", Enemy, LiftTankCell, Angle.East)
	LiftMagnetron = CreateHoldingFire("tele", Tester, LiftMagnetronCell, Angle.West)
	ControlTank = CreateHoldingFire("beamtest", Enemy, ControlTankCell, Angle.East)
	GroundGun = CreateHoldingFire("beamgroundgun", Tester, GroundGunCell, Angle.East)
	AirGun = CreateHoldingFire("beamairgun", Tester, AirGunCell, Angle.East)

	Trigger.AfterDelay(SettleDelay, function()
		if LiftTank.IsLifted then
			TestMap.Report(case, false, "the tank was lifted before the Magnetron fired")
			return
		end

		Lift(case, LiftMagnetron, LiftTank, function()
			TestMap.Report(case, true, "the beam held the tank at height " .. tostring(Height(LiftTank)))
			onDone()
		end)
	end)
end

-- Lifted, the tank is a target for the anti-air gun and none for the ground gun; a tank on the ground is the reverse.
RunAirTarget = function(onDone)
	local case = "air-target"
	TestMap.Look(LiftTankCell)

	-- A click asks the guns' weapons, where CanTarget asks only whether the tank may be targeted at all.
	if AirGun.ClickOrderFor(LiftTank) ~= "Attack" then
		TestMap.Report(case, false, "a click on the lifted tank gives the anti-air gun no attack")
	elseif GroundGun.ClickOrderFor(LiftTank) == "Attack" then
		TestMap.Report(case, false, "a click on the lifted tank orders the ground gun to attack")
	elseif GroundGun.ClickOrderFor(ControlTank) ~= "Attack" then
		TestMap.Report(case, false, "a click on the tank on the ground gives the ground gun no attack")
	elseif AirGun.ClickOrderFor(ControlTank) == "Attack" then
		TestMap.Report(case, false, "a click on the tank on the ground orders the anti-air gun to attack")
	else
		TestMap.Report(case, true, "lifted to " .. tostring(Height(LiftTank)) .. ", above the air target's "
			.. tostring(AirborneHeight) .. ", the tank is a target for the anti-air gun only, and the tank on the "
			.. "ground for the ground gun only")
		onDone()
	end
end

-- The beam draws the tank in until it hangs the hang distance from the Magnetron, and holds it there.
RunDrawnIn = function(onDone)
	local case = "drawn-in"
	TestMap.Look(LiftMagnetronCell)
	WhenHangsAt(case, LiftTank, LiftMagnetron, HangDistance, function(distance)
		TestMap.Report(case, true, "the tank hangs " .. tostring(distance) .. " from the Magnetron, of a hang distance "
			.. "of " .. tostring(HangDistance))
		onDone()
	end)
end

-- A click on a cell gives the lifted tank no order, and it stays held where it hangs.
RunMoveRefused = function(onDone)
	local case = "move-refused"
	TestMap.Look(LiftTankCell)

	if LiftTank.AcceptsOrder("Move") then
		TestMap.Report(case, false, "the lifted tank takes a move from a player")
		return
	end

	if not LiftTank.AcceptsOrder("Stop") then
		TestMap.Report(case, false, "the lifted tank refuses a stop from a player")
		return
	end

	local order = LiftTank.ClickAt(LiftTank.Location + CVec.New(-3, 3))
	if order ~= nil then
		TestMap.Report(case, false, "a click three cells away gave the tank the order " .. tostring(order))
		return
	end

	local before = LiftTank.Location
	StaysHeldBy(case, LiftTank, LiftMagnetron, HoldWatch, function()
		if LiftTank.Location ~= before then
			TestMap.Report(case, false, "the click moved the tank to " .. tostring(LiftTank.Location))
			return
		end
		TestMap.Report(case, true, "a click three cells away gave no order, and the tank stayed held at "
			.. tostring(before))
		onDone()
	end, "the click let the tank go")
end

-- A click on the Magnetron orders the lifted tank to attack it, and its gun hits from the air.
RunFiresWhileLifted = function(onDone)
	local case = "fires-while-lifted"
	TestMap.Look(LiftMagnetronCell)

	local health = LiftMagnetron.Health
	local order = LiftTank.ClickOn(LiftMagnetron)
	if order ~= "Attack" then
		TestMap.Report(case, false, "a click on the Magnetron gave the lifted tank the order " .. tostring(order))
		return
	end

	TestMap.Poll(1, HitTimeout, function() return LiftMagnetron.Health < health end,
		function()
			LiftTank.PressStop()
			if not IsHeldBy(LiftTank, LiftMagnetron) then
				TestMap.Report(case, false, "the tank's gun hit the Magnetron only once the beam had let the tank go")
				return
			end

			local damage = health - LiftMagnetron.Health
			TestMap.Report(case, true, "the lifted tank's gun hit the Magnetron for " .. tostring(damage)
				.. " of its " .. tostring(health) .. " health")
			onDone()
		end,
		function() TestMap.Report(case, false, "the lifted tank never hit the Magnetron") end)
end

-- The Magnetron killed, its beam lets go, and the tank falls and lands unharmed.
RunFallsUnharmed = function(onDone)
	local case = "falls-unharmed"
	TestMap.Look(LiftTankCell)

	-- The stopped gun's last hit is in by then.
	Trigger.AfterDelay(SettleDelay, function()
		LiftMagnetron.Kill()

		-- A beam fired in the tick of the kill may still land in it.
		Trigger.AfterDelay(1, function()
			local health = LiftTank.Health
			WhenLanded(case, LiftTank, function()
				if LiftTank.Health ~= health then
					TestMap.Report(case, false, "the fall harmed the tank: it landed with " .. tostring(LiftTank.Health)
						.. " of its " .. tostring(health))
					return
				end

				TestMap.Report(case, true, "let go at a height of " .. tostring(LiftHeight) .. ", the tank landed at "
					.. tostring(LiftTank.Location) .. " with its health of " .. tostring(health))
				onDone()
			end, "the tank never landed")
		end)
	end)
end

-- The Magnetron stopped, its beam holds the tank until its last hit's hold ends, then lets it fall.
RunStopLetsGo = function(onDone)
	local case = "stop-lets-go"
	TestMap.Look(StopTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, StopTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, StopMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, tank, function()
			magnetron.PressStop()
			StaysHeldBy(case, tank, magnetron, 5, function()
				WhenLetGo(case, tank, BeamWindow, function()
					WhenLanded(case, tank, function()
						TestMap.Report(case, true, "stopped, the Magnetron let go once its hold ended, and the "
							.. "tank landed at " .. tostring(tank.Location))
						onDone()
					end, "the tank never landed")
				end, "the beam still held the tank after its hold ended")
			end, "the beam let go before its hold ended")
		end)
	end)
end

-- A lifted tank that changes hands is let go at once, and lands as its new owner's.
RunVehicleControlled = function(onDone)
	local case = "vehicle-controlled"
	TestMap.Look(TakenTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, TakenTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, TakenTankMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, tank, function()
			tank.Owner = Tester
			WhenLetGo(case, tank, LetGoTicks, function()
				WhenLanded(case, tank, function()
					if tank.Owner ~= Tester then
						TestMap.Report(case, false, "the tank landed as " .. tank.Owner.Name .. "'s")
						return
					end

					TestMap.Report(case, true, "handed to Tester, the tank was let go at once and landed at "
						.. tostring(tank.Location))

					-- Tester's now, the tank would fire at will at what comes into its reach.
					magnetron.Destroy()
					tank.Destroy()
					onDone()
				end, "the tank never landed")
			end, "the beam still held the tank once it changed hands")
		end)
	end)
end

-- A Magnetron that changes hands lets go at once, though its last hit's hold hasn't ended.
RunMagnetronControlled = function(onDone)
	local case = "magnetron-controlled"
	TestMap.Look(TakenMagnetronTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, TakenMagnetronTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, TakenMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, tank, function()
			magnetron.Owner = Enemy
			magnetron.PressStop()

			-- A change of hands gives the Magnetron Enemy's stance, in which it would pick targets in other lanes.
			Trigger.AfterDelay(1, function()
				magnetron.Stance = "HoldFire"
				magnetron.PressStop()
			end)

			WhenLetGo(case, tank, LetGoTicks, function()
				WhenLanded(case, tank, function()
					TestMap.Report(case, true, "its Magnetron handed to Enemy, the tank was let go at once and "
						.. "landed at " .. tostring(tank.Location))
					magnetron.Destroy()
					tank.Destroy()
					onDone()
				end, "the tank never landed")
			end, "the beam still held the tank once its Magnetron changed hands")
		end)
	end)
end

-- A lifted tank the script teleports is let go at once, and stands where it was sent.
RunTeleportedLetGo = function(onDone)
	local case = "teleported-let-go"
	TestMap.Look(TeleportTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, TeleportTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, TeleportMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, tank, function()
			tank.Teleport(TeleportCell)
			magnetron.PressStop()
			WhenLetGo(case, tank, LetGoTicks + 1, function()
				WhenLanded(case, tank, function()
					if tank.Location ~= TeleportCell then
						TestMap.Report(case, false, "the tank stands at " .. tostring(tank.Location) .. ", not at "
							.. tostring(TeleportCell))
						return
					end

					TestMap.Report(case, true, "teleported, the tank was let go at once and stands at "
						.. tostring(TeleportCell))
					onDone()
				end, "the tank never landed")
			end, "the beam still held the tank once it was teleported")
		end)
	end)
end

-- The first beam to hold a vehicle keeps it: a second Magnetron's beam hits it but can't take it.
RunFirstBeamHolds = function(onDone)
	local case = "first-beam-holds"
	TestMap.Look(SecondTankCell)
	SecondTank = CreateHoldingFire("beamslow", Enemy, SecondTankCell, Angle.East)
	FirstMagnetron = CreateHoldingFire("tele", Tester, FirstMagnetronCell, Angle.West)
	SecondMagnetron = CreateHoldingFire("tele", Tester, SecondMagnetronCell, Angle.NorthWest)
	SecondHitHeights = { }
	Trigger.OnDamaged(SecondTank, function(_, attacker)
		if attacker == SecondMagnetron then
			table.insert(SecondHitHeights, Height(SecondTank))
		end
	end)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, FirstMagnetron, SecondTank, function()
			SecondMagnetron.Attack(SecondTank, false)
			StaysHeldBy(case, SecondTank, FirstMagnetron, StayWatch, function()
				if #SecondHitHeights == 0 then
					TestMap.Report(case, false, "the second beam never hit the tank")
					return
				end

				TestMap.Report(case, true, "the first beam held the tank through " .. tostring(#SecondHitHeights)
					.. " hits of the second")
				onDone()
			end, "the second beam took the tank from the first")
		end)
	end)
end

-- Once the first Magnetron is killed, the second beam takes the falling tank, but only below the take height.
RunFallingNotTaken = function(onDone)
	local case = "falling-not-taken"
	TestMap.Look(SecondTankCell)
	local before = #SecondHitHeights
	FirstMagnetron.Kill()

	TestMap.Poll(1, FallTimeout + BeamWindow, function() return IsHeldBy(SecondTank, SecondMagnetron) end, function()
		local height = Height(SecondTank)
		if height > MaxTakeHeight + ClimbSpeed then
			TestMap.Report(case, false, "taken at a height of " .. tostring(height) .. ", above the take height")
			return
		end

		local above = 0
		for i = before + 1, #SecondHitHeights do
			if SecondHitHeights[i] > MaxTakeHeight then
				above = above + 1
			end
		end

		if above == 0 then
			TestMap.Report(case, false, "no hit landed while the tank was above the take height")
			return
		end

		TestMap.Report(case, true, tostring(above) .. " hits above the take height left the falling tank; the second "
			.. "beam took it at a height of " .. tostring(height))

		-- The second beam would hold the tank for good.
		SecondMagnetron.Destroy()
		SecondTank.Destroy()
		onDone()
	end, function() TestMap.Report(case, false, "the second beam never took the falling tank") end)
end

-- A tank let go over the sea falls into the water and is lost.
RunDroppedInWater = function(onDone)
	local case = "dropped-in-water"
	TestMap.Look(SeaCell)
	local tank = CreateHoldingFire("beamtest", Enemy, WaterTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, WaterMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, tank, function()
			WhenOutAtSea(case, tank, function()
				magnetron.Kill()
				WhenDead(case, tank, function()
					TestMap.Report(case, true, "let go over the water at " .. tostring(SeaCell) .. ", the tank was lost")
					onDone()
				end, "the tank survived its fall into the water")
			end)
		end)
	end)
end

-- A miner that is lost puts its slaves out free, on the shore too if it goes down beside one. Out at sea, more than a
-- cell from any shore, there is nowhere for them to stand, so they are lost with it.
RunSlavesDrown = function(onDone)
	local case = "slaves-drown"
	TestMap.Look(SeaCell)
	local miner = CreateHoldingFire("smin", Enemy, WaterTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, WaterMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		local slaves = miner.Slaves
		if #slaves == 0 then
			TestMap.Report(case, false, "the slave miner carries no slave, which shows nothing")
			return
		end

		Lift(case, magnetron, miner, function()
			WhenOutAtSea(case, miner, function()
				magnetron.Kill()
				WhenDead(case, miner, function()
					-- A slave put out comes out at the end of the tick its miner dies in.
					Trigger.AfterDelay(SettleDelay, function()
						local alive = Utils.Where(slaves, function(slave) return not slave.IsDead end)
						if #alive > 0 then
							TestMap.Report(case, false, tostring(#alive) .. " of the " .. tostring(#slaves)
								.. " slaves of a miner lost at sea live on")
							return
						end

						TestMap.Report(case, true, "let go out at sea, the miner was lost with its "
							.. tostring(#slaves) .. " slaves")
						onDone()
					end)
				end, "the miner survived its fall into the water")
			end)
		end)
	end)
end

-- A tank let go over the power plant falls onto it and is lost.
RunDroppedOnBuilding = function(onDone)
	local case = "dropped-on-building"
	TestMap.Look(BuildingTankCell)
	if Obstacle.IsDead then
		TestMap.Report(case, false, "the power plant is gone")
		return
	end

	local tank = CreateHoldingFire("beamtest", Enemy, BuildingTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, BuildingMagnetronCell, Angle.West)
	local overObstacle = function()
		for _, cell in ipairs(ObstacleCells) do
			if tank.Location == cell then
				return true
			end
		end

		return false
	end

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, tank, function()
			TestMap.Poll(1, DrawTimeout, function() return not tank.IsDead and overObstacle() end, function()
				local cell = tank.Location
				magnetron.Kill()
				WhenDead(case, tank, function()
					TestMap.Report(case, true, "let go over the power plant at " .. tostring(cell)
						.. ", the tank was lost")
					onDone()
				end, "the tank survived its fall onto the power plant")
			end, function() TestMap.Report(case, false, "the beam never drew the tank over the power plant") end)
		end)
	end)
end

-- Tester's Yuri war factory trains the Magnetron.
RunBuiltAtFactory = function(onDone)
	local case = "built-at-factory"
	TestMap.Look(Factory.Location)
	TestMap.Train(Tester, "tele", case, function(unit)
		unit.Destroy()
		TestMap.Report(case, true, "Tester's Yuri war factory trained a Magnetron")
		onDone()
	end)
end

-- A beam hits a tank inside a tank bunker, but takes it neither up nor out.
RunBunkeredStays = function(onDone)
	local case = "bunkered-stays"
	TestMap.Look(BunkerTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, BunkerTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, BunkerMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		tank.EnterBunker(EnemyBunker)
		TestMap.Poll(1, MoveTimeout, function() return tank.Bunker == EnemyBunker end, function()
			local health = tank.Health
			magnetron.Attack(tank, false)
			TestMap.Poll(1, StayWatch, function() return tank.IsLifted or tank.Bunker ~= EnemyBunker end,
				function() TestMap.Report(case, false, "the beam lifted the tank out of the bunker") end,
				function()
					if tank.Health >= health then
						TestMap.Report(case, false, "the beam never hit the tank")
						return
					end

					TestMap.Report(case, true, "the beam hit the tank inside for " .. tostring(health - tank.Health)
						.. " in " .. tostring(StayWatch) .. " ticks, and it stayed inside, on the ground")
					onDone()
				end)
		end, function() TestMap.Report(case, false, "the tank never went into the bunker") end)
	end)
end

-- A lifted IFV keeps its passenger, and lands with it aboard.
RunTransportLifted = function(onDone)
	local case = "transport-lifted"
	TestMap.Look(TransportCell)
	local transport = CreateHoldingFire("fv", Enemy, TransportCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, TransportMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		-- The soldier goes aboard without ever standing in the world, as the scripting API's loading expects.
		transport.LoadPassenger(Actor.Create("e1", false, { Owner = Enemy }))
		if transport.PassengerCount ~= 1 then
			TestMap.Report(case, false, "the soldier never went aboard")
			return
		end

		Lift(case, magnetron, transport, function()
			magnetron.Kill()
			WhenLanded(case, transport, function()
				if transport.PassengerCount ~= 1 then
					TestMap.Report(case, false, "the IFV landed with " .. tostring(transport.PassengerCount) .. " aboard")
					return
				end

				TestMap.Report(case, true, "lifted to " .. tostring(LiftHeight) .. " with a soldier aboard, the IFV "
					.. "landed with the soldier still aboard")
				onDone()
			end, "the IFV never landed")
		end)
	end)
end

-- The Magnetron may aim at a tank, but at no soldier.
RunInfantryNotLifted = function(onDone)
	local case = "infantry-not-lifted"
	TestMap.Look(InfantryCell)
	local soldier = CreateHoldingFire("e1", Enemy, InfantryCell, Angle.East)
	local tank = CreateHoldingFire("beamtest", Enemy, InfantryTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, InfantryMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		if magnetron.ClickOrderFor(soldier) == "Attack" then
			TestMap.Report(case, false, "a click on a soldier orders the Magnetron to attack")
			return
		end

		if magnetron.ClickOrderFor(tank) ~= "Attack" then
			TestMap.Report(case, false, "a click on a tank gives the Magnetron no attack")
			return
		end

		TestMap.Report(case, true, "the Magnetron may aim at the tank, but not at the soldier beside it")
		onDone()
	end)
end

-- The Magnetron's second beam harms a building.
RunBuildingHarmed = function(onDone)
	local case = "building-harmed"
	TestMap.Look(HarmedBuilding.Location)
	local magnetron = CreateHoldingFire("tele", Tester, HarmingMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		local health = HarmedBuilding.Health
		magnetron.Attack(HarmedBuilding, false)
		TestMap.Poll(1, HitTimeout, function() return HarmedBuilding.Health < health end, function()
			TestMap.Report(case, true, "the second beam harmed the building for "
				.. tostring(health - HarmedBuilding.Health))
			onDone()
		end, function() TestMap.Report(case, false, "the second beam never harmed the building") end)
	end)
end

-- Has a tank drive towards a Magnetron, and calls onHit(tank, magnetron) on the tick the beam first holds it, between
-- two cells.
WhenHitWhileDriving = function(case, onHit)
	TestMap.Look(DrivingTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, DrivingTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, DrivingMagnetronCell, Angle.West)
	local inReach = function() return GroundDistanceSquared(tank, magnetron) <= BeamReach * BeamReach end

	Trigger.AfterDelay(SettleDelay, function()
		tank.Move(DrivingGoalCell)
		TestMap.Poll(1, MoveTimeout, inReach, function()
			magnetron.Attack(tank, false)
			WhenHeldBy(case, tank, magnetron, function()
				if IsOnCellCentre(tank) then
					TestMap.Report(case, false, "the beam took the tank as it stood on a cell's centre, which shows "
						.. "nothing: the lane needs moving")
				else
					onHit(tank, magnetron)
				end
			end)
		end, function() TestMap.Report(case, false, "the tank never came into the beam's reach") end)
	end)
end

-- A tank the beam first hits as it drives finishes the step it is in, taking no order, and only then rises, from the
-- centre of the cell it ends on.
RunLiftedWhileDriving = function(onDone)
	local case = "lifted-while-driving"
	WhenHitWhileDriving(case, function(tank, magnetron)
		local hit = tank.CenterPosition
		if tank.AcceptsOrder("Attack") or tank.AcceptsOrder("Stop") then
			TestMap.Report(case, false, "held but not lifted yet, the tank takes an order")
			return
		end

		TestMap.Poll(1, LiftTimeout, function() return Height(tank) > 0 end, function()
			local rise = tank.CenterPosition
			if not IsOnCellCentre(tank) then
				TestMap.Report(case, false, "it rose between cells, at " .. tostring(rise))
				return
			end

			local offset = rise - hit
			if offset.X * offset.X + offset.Y * offset.Y > CellStep * CellStep then
				TestMap.Report(case, false, "it drove on past the end of its step, to " .. tostring(tank.Location))
				return
			end

			TestMap.Report(case, true, "hit between cells at " .. tostring(hit) .. ", it finished its step and rose "
				.. "from the centre of " .. tostring(tank.Location))

			-- The beam would hold the tank for good.
			magnetron.Destroy()
			tank.Destroy()
			onDone()
		end, function() TestMap.Report(case, false, "the tank never rose") end)
	end)
end

-- Let go between two cells, a tank is never lifted: it finishes its step and takes orders again.
RunLetGoEarly = function(onDone)
	local case = "let-go-early"
	WhenHitWhileDriving(case, function(tank, magnetron)
		magnetron.Kill()

		-- A step takes about a second, and the beam lifts a vehicle as its step ends.
		TestMap.Poll(1, HoldWatch, function() return tank.IsLifted end,
			function() TestMap.Report(case, false, "let go before it had stopped, the tank was lifted") end,
			function()
				if not IsOnCellCentre(tank) then
					TestMap.Report(case, false, "let go, the tank stands between cells, at "
						.. tostring(tank.CenterPosition))
				elseif not tank.AcceptsOrder("Move") then
					TestMap.Report(case, false, "let go, the tank takes no orders")
				else
					TestMap.Report(case, true, "let go between two cells, the tank finished its step, and takes orders "
						.. "again")
					tank.Destroy()
					onDone()
				end
			end)
	end)
end

-- A miner harvests from the moment it is made, here in vain, as the only ore is far away. Nothing but the beam that
-- ended its harvest can start it again, and a stop from its owner while it hangs ends it for good.
RunMinerGoesBack = function(onDone)
	local case = "miner-goes-back"
	TestMap.Look(MinerCell)
	local miner = CreateHoldingFire("harv", Enemy, MinerCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, MinerMagnetronCell, Angle.West)

	local liftAndDrop = function(whileLifted, onLanded)
		magnetron.Attack(miner, false)
		DropMiner(case, magnetron, miner, whileLifted, onLanded)
	end

	Trigger.AfterDelay(SettleDelay, function()
		if miner.IsIdle then
			TestMap.Report(case, false, "the miner wasn't harvesting before the beam took it, which shows nothing")
			return
		end

		liftAndDrop(function() end, function()
			-- It lands, and the harvest starts, in the trait's tick, which comes after its activities'.
			if miner.IsIdle then
				TestMap.Report(case, false, "let go, the miner stayed idle")
				return
			end

			liftAndDrop(function() miner.PressStop() end, function()
				if not miner.IsIdle then
					TestMap.Report(case, false, "told to stop while it hung, the miner went back to its harvest")
					return
				end

				TestMap.Report(case, true, "let go, the miner went back to its harvest, and told to stop while it hung "
					.. "it stayed idle")
				onDone()
			end)
		end)
	end)
end

-- A new miner's first harvest waits behind its drive out of the factory and on to the rally point. The beam ends both,
-- and once let go the miner goes out to harvest all the same.
RunNewMinerGoesOut = function(onDone)
	local case = "new-miner-goes-out"
	TestMap.Look(NewMinerMagnetronCell)
	local magnetron = CreateHoldingFire("tele", Tester, NewMinerMagnetronCell, Angle.West)

	Trigger.OnProduction(MinerFactory, function(_, miner)
		-- Idle in the air, it would fire at the Magnetron.
		miner.Stance = "HoldFire"
		magnetron.Attack(miner, false)
		WhenHeldBy(case, miner, magnetron, function()
			local taken = miner.Location
			if (MinerFactory.RallyPoint - taken).Length < 2 then
				TestMap.Report(case, false, "the miner had reached its rally point, which shows nothing")
				return
			end

			DropMiner(case, magnetron, miner, function() end, function()
				if miner.IsIdle then
					TestMap.Report(case, false, "taken on its way out and let go, the new miner stayed idle")
					return
				end

				TestMap.Report(case, true, "taken at " .. tostring(taken) .. " on its way out of the factory and let "
					.. "go, the new miner went out to harvest")
				onDone()
			end)
		end)
	end)

	Trigger.AfterDelay(SettleDelay, function() MinerFactory.Produce("harv") end)
end

-- A repair sends the vehicle to the depot's rally point as it ends, and one that is cancelled does too. The beam ends
-- that drive as well: the tank only leaves the depot, where no vehicle may stay, and rises there, in the beam's reach.
RunLiftedOffDepot = function(onDone)
	local case = "lifted-off-depot"
	TestMap.Look(RepairedTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, RepairedTankCell, Angle.West)
	local magnetron = CreateHoldingFire("tele", Tester, DepotMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		local hurt = math.floor(tank.MaxHealth / 2)
		tank.Health = hurt
		if tank.ClickOn(Depot) ~= "Repair" then
			TestMap.Report(case, false, "the tank took no order to the depot")
			return
		end

		TestMap.Poll(1, MoveTimeout, function() return tank.Health > hurt end, function()
			local repairedAt = tank.Location
			magnetron.Attack(tank, false)
			TestMap.Poll(1, LiftTimeout, function() return Height(tank) > 0 end, function()
				TestMap.Report(case, true, "taken from its repair at " .. tostring(repairedAt) .. ", the tank rose from "
					.. tostring(tank.Location))

				-- The beam would hold the tank for good.
				magnetron.Destroy()
				tank.Destroy()
				onDone()
			end, function()
				TestMap.Report(case, false, "taken from its repair, the tank was never lifted, and is at "
					.. tostring(tank.Location))
			end)
		end, function() TestMap.Report(case, false, "the depot never repaired the tank") end)
	end)
end

-- Two Magnetrons each draw a tank to a point over SharedCell. One gets there, the other stops over the cell before, and
-- both land unharmed, where over one cell the first to come down would be killed by the other above it.
RunApartInTheAir = function(onDone)
	local case = "apart-in-the-air"
	TestMap.Look(SharedCell)
	local westTank = CreateHoldingFire("beamtest", Enemy, WestTankCell, Angle.East)
	local northTank = CreateHoldingFire("beamtest", Enemy, NorthTankCell, Angle.East)
	local westMagnetron = CreateHoldingFire("tele", Tester, WestMagnetronCell, Angle.West)
	local northMagnetron = CreateHoldingFire("tele", Tester, NorthMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, westMagnetron, westTank, function()
			WhenDrawnIn(case, westTank, westMagnetron, function()
				if westTank.Location ~= SharedCell then
					TestMap.Report(case, false, "the first tank hangs over " .. tostring(westTank.Location)
						.. ", not the cell the second is drawn to, which shows nothing")
					return
				end

				Lift(case, northMagnetron, northTank, function()
					-- The second tank would be over the same cell well before this ends.
					local sharing = function() return northTank.Location == westTank.Location end
					TestMap.Poll(1, HoldWatch + StayWatch, sharing,
						function() TestMap.Report(case, false, "both tanks hang over " .. tostring(SharedCell)) end,
						function()
							local over = northTank.Location
							if not (IsHeldBy(westTank, westMagnetron) and IsHeldBy(northTank, northMagnetron)) then
								TestMap.Report(case, false, "a beam let its tank go")
								return
							end

							westMagnetron.Kill()
							northMagnetron.Kill()
							WhenLanded(case, westTank, function()
								WhenLanded(case, northTank, function()
									TestMap.Report(case, true, "the tanks hung over " .. tostring(SharedCell) .. " and "
										.. tostring(over) .. ", and both landed unharmed")
									onDone()
								end, "let go, the second tank never landed")
							end, "let go, the first tank never landed")
						end)
				end)
			end)
		end)
	end)
end

-- The second beam holds the tank under the one that hangs, but lifts it only once the cell above is clear. The tank
-- that hung there comes down on it when its Magnetron dies, and is killed, as it can't crush the one below.
RunNoneFromBelow = function(onDone)
	local case = "none-from-below"
	TestMap.Look(LowerTankCell)
	local upper = CreateHoldingFire("beamtest", Enemy, UpperTankCell, Angle.East)
	local lower = CreateHoldingFire("beamtest", Enemy, LowerTankCell, Angle.East)
	local upperMagnetron = CreateHoldingFire("tele", Tester, UpperMagnetronCell, Angle.West)
	local lowerMagnetron = CreateHoldingFire("tele", Tester, LowerMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, upperMagnetron, upper, function()
			WhenDrawnIn(case, upper, upperMagnetron, function()
				if upper.Location ~= lower.Location then
					TestMap.Report(case, false, "the first tank hangs over " .. tostring(upper.Location)
						.. ", not over the second, which shows nothing")
					return
				end

				lowerMagnetron.Attack(lower, false)
				WhenHeldBy(case, lower, lowerMagnetron, function()
					TestMap.Poll(1, StayWatch, function() return lower.IsLifted end,
						function() TestMap.Report(case, false, "the tank below was lifted into the one above") end,
						function()
							if not IsHeldBy(lower, lowerMagnetron) then
								TestMap.Report(case, false, "the second beam let go of the tank below")
								return
							end

							upperMagnetron.Kill()
							WhenDead(case, upper, function()
								WhenHighUp(case, lower, lowerMagnetron, function()
									TestMap.Report(case, true, "held on the ground while another hung above it, the "
										.. "tank below rose once that one had come down on it and died")

									-- The beam would hold the tank for good.
									lowerMagnetron.Destroy()
									lower.Destroy()
									onDone()
								end)
							end, "let go over the tank below, the tank above wasn't killed")
						end)
				end)
			end)
		end)
	end)
end

-- Once the beam has lifted the tank and drawn it in, kills the Magnetron, and passes the case if the tank stays on the
-- centre of the cell it lands on. A drive that outlasted the lift would carry the tank off again after its landing, so
-- this waits until it is idle. `before` tells what the tank was doing when the beam took it.
DropWhereItStays = function(case, magnetron, tank, before, onDone)
	local takenAt = tank.Location
	local checkStaysWhereItLands = function()
		local landed = tank.Location
		if landed == takenAt then
			TestMap.Report(case, false, "the beam never drew the tank off its cell, which shows nothing")
			return
		end

		TestMap.Poll(1, MoveTimeout, function() return tank.IsIdle end, function()
			if tank.Location ~= landed or not IsOnCellCentre(tank) then
				TestMap.Report(case, false, "landed on " .. tostring(landed) .. ", the tank came to rest at "
					.. tostring(tank.CenterPosition) .. ", in " .. tostring(tank.Location))
				return
			end

			TestMap.Report(case, true, before .. ", then drawn away and let go, the tank stayed on the centre of "
				.. tostring(landed) .. ", where it landed")
			onDone()
		end, function() TestMap.Report(case, false, "landed, the tank never came to rest") end)
	end

	WhenHighUp(case, tank, magnetron, function()
		WhenDrawnIn(case, tank, magnetron, function()
			magnetron.Kill()
			WhenLanded(case, tank, checkStaysWhereItLands, "let go, the tank never landed")
		end)
	end)
end

-- Driving into a bunker, a tank is between two cells, and the beam that hits it there sends it back to its own.
RunLiftedWhileEntering = function(onDone)
	local case = "lifted-while-entering"
	TestMap.Look(EnteringTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, EnteringTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, EnteringMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		tank.EnterBunker(ApproachedBunker)
		TestMap.Poll(1, MoveTimeout, function() return not IsOnCellCentre(tank) end, function()
			magnetron.Attack(tank, false)
			DropWhereItStays(case, magnetron, tank, "hit on its way into the bunker", onDone)
		end, function() TestMap.Report(case, false, "the tank never started into the bunker") end)
	end)
end

-- A bunker of two cells by two holds a tank over the corner its cells share, and the tank drives from there to the
-- centre of its own cell as it leaves: the beam that hits it on that way waits until it is there.
RunLiftedWhileLeaving = function(onDone)
	local case = "lifted-while-leaving"
	TestMap.Look(LeavingTankCell)
	local tank = CreateHoldingFire("beamslow", Enemy, LeavingTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, LeavingMagnetronCell, Angle.West)

	local leave = function()
		if tank.ClickAt(LeavingGoalCell) ~= "Move" then
			TestMap.Report(case, false, "a click on a cell gave the tank in the bunker no move")
			return
		end

		TestMap.Poll(1, MoveTimeout, function() return tank.Bunker == nil end, function()
			magnetron.Attack(tank, false)
			WhenHeldBy(case, tank, magnetron, function()
				if IsOnCellCentre(tank) then
					TestMap.Report(case, false, "the beam took the tank once it was out, which shows nothing")
					return
				end

				DropWhereItStays(case, magnetron, tank, "hit on its way out of the bunker", onDone)
			end)
		end, function() TestMap.Report(case, false, "the tank never left the bunker") end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		tank.EnterBunker(LeftBunker)
		TestMap.Poll(1, MoveTimeout, function() return tank.Bunker == LeftBunker end, leave,
			function() TestMap.Report(case, false, "the tank never got into the bunker") end)
	end)
end

-- Without its control centre a robot tank ends the step it is in, then stands there with the rest of its drive before
-- it. The beam ends that drive and lifts the robot tank, which stays where it lands.
RunRobotLifted = function(onDone)
	local case = "robot-lifted"
	TestMap.Look(RobotCell)
	local robot = CreateHoldingFire("robo", Enemy, RobotCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, RobotMagnetronCell, Angle.West)

	-- How long the step takes depends on the robot tank's speed, so the case waits until it stands where it was a
	-- second before, which has to be no more than a cell on from where it lost its control centre.
	local liftOnceItStands = function(lostAt)
		local before = nil
		local standsStill = function()
			local now = robot.CenterPosition
			local still = before ~= nil and now == before
			before = now
			return still
		end

		TestMap.Poll(SettleDelay, MoveTimeout, standsStill, function()
			if robot.IsIdle then
				TestMap.Report(case, false, "without its control centre the robot tank gave up its drive")
				return
			end

			if math.abs(robot.Location.X - lostAt.X) > 1 or math.abs(robot.Location.Y - lostAt.Y) > 1 then
				TestMap.Report(case, false, "without its control centre the robot tank drove on past the step it was in")
				return
			end

			magnetron.Attack(robot, false)
			DropWhereItStays(case, magnetron, robot, "stopped on its way for want of its control centre", onDone)
		end, function()
			TestMap.Report(case, false, "without its control centre the robot tank never stood still on its way")
		end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		robot.Move(RobotGoalCell)
		TestMap.Poll(1, MoveTimeout, function() return not IsOnCellCentre(robot) end, function()
			local lostAt = robot.Location
			ControlCentre.Kill()
			liftOnceItStands(lostAt)
		end, function() TestMap.Report(case, false, "the robot tank never drove, so it was never controlled") end)
	end)
end

-- The beam's own damage lands before its hold, so a Magnetron can die of what its hit sets off, as a Magnetron the
-- script kills for it does here: its beam then holds nothing.
RunFirerDiesFirst = function(onDone)
	local case = "firer-dies-first"
	TestMap.Look(DrivenOnTankCell)
	local tank = CreateHoldingFire("beamtest", Enemy, DrivenOnTankCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, DyingMagnetronCell, Angle.West)

	local hitAt = nil
	Trigger.OnDamaged(tank, function(_, attacker)
		if attacker == magnetron and not magnetron.IsDead then
			hitAt = tank.CenterPosition
			magnetron.Kill()
		end
	end)

	Trigger.AfterDelay(SettleDelay, function()
		tank.Move(DrivenOnGoalCell)
		magnetron.Attack(tank, false)
		TestMap.Poll(1, MoveTimeout, function() return tank.IsIdle end, function()
			if hitAt == nil then
				TestMap.Report(case, false, "the beam never hit the tank on its way, which shows nothing")
			elseif tank.Location ~= DrivenOnGoalCell then
				TestMap.Report(case, false, "hit at " .. tostring(hitAt) .. ", the tank stopped at "
					.. tostring(tank.Location))
			else
				TestMap.Report(case, true, "hit at " .. tostring(hitAt) .. " by a beam whose Magnetron died as it landed, "
					.. "the tank drove on to " .. tostring(DrivenOnGoalCell))
				onDone()
			end
		end, function() TestMap.Report(case, false, "the tank never came to rest") end)
	end)
end

-- Has the beam lift the vehicle, and the gun kill it with one hit while it hangs; calls onShotDown() with where that
-- was, a second later, when everything its death puts into the world is there.
ShootDown = function(case, magnetron, gun, vehicle, onShotDown)
	local diedAt = nil
	local killer = nil
	Trigger.OnKilled(vehicle, function(_, attacker)
		diedAt = vehicle.CenterPosition
		killer = attacker
	end)

	Lift(case, magnetron, vehicle, function()
		vehicle.Health = ShotDownHealth
		gun.Attack(vehicle, false)
		WhenDead(case, vehicle, function()
			if killer ~= gun or diedAt.Z < AirborneHeight then
				TestMap.Report(case, false, "it died at " .. tostring(diedAt) .. ", not of the gun's hit in the air")
				return
			end

			Trigger.AfterDelay(SettleDelay, function() onShotDown(diedAt) end)
		end, "the gun never shot the vehicle down")
	end)
end

-- An IFV shot down while it hangs takes the soldier aboard with it, and nothing comes down under it.
RunTransportShotDown = function(onDone)
	local case = "transport-shot-down"
	TestMap.Look(HangingTransportCell)
	local transport = CreateHoldingFire("fv", Enemy, HangingTransportCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, HangingTransportMagnetronCell, Angle.West)
	local gun = CreateHoldingFire("beamairgun", Tester, TransportGunCell, Angle.West)
	local soldier = Actor.Create("e1", false, { Owner = Enemy })

	Trigger.AfterDelay(SettleDelay, function()
		transport.LoadPassenger(soldier)
		ShootDown(case, magnetron, gun, transport, function(diedAt)
			local under = WPos.New(diedAt.X, diedAt.Y, 0)
			local left = Map.ActorsInCircle(under, WDist.New(CellStep), function(actor) return actor.Owner == Enemy end)
			if not soldier.IsDead then
				TestMap.Report(case, false, "the soldier aboard lived on")
			elseif #left > 0 then
				TestMap.Report(case, false, "a " .. left[1].Type .. " of Enemy's is left where the IFV was shot down")
			else
				TestMap.Report(case, true, "shot down at a height of " .. tostring(diedAt.Z) .. ", the IFV was lost with "
					.. "the soldier aboard")
				onDone()
			end
		end)
	end)
end

-- A slave miner shot down while it hangs lets out the slaves it carries, who come down on the ground under it, free:
-- they go over to the gun's owner, as they do when it is lost on the ground.
RunMinerShotDown = function(onDone)
	local case = "miner-shot-down"
	TestMap.Look(HangingMinerCell)
	local miner = CreateHoldingFire("smin", Enemy, HangingMinerCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, HangingMinerMagnetronCell, Angle.West)
	local gun = CreateHoldingFire("beamairgun", Tester, MinerGunCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		local slaves = miner.Slaves
		if #slaves == 0 then
			TestMap.Report(case, false, "the slave miner carries no slave, which shows nothing")
			return
		end

		ShootDown(case, magnetron, gun, miner, function(diedAt)
			local under = WPos.New(diedAt.X, diedAt.Y, 0)
			local countFree = function()
				return #Utils.Where(Map.ActorsInCircle(under, WDist.New(2 * CellStep)), function(actor)
					return actor.Type == "slav" and actor.Owner == Tester and actor.SlaveMiner == nil
						and Height(actor) == 0
				end)
			end

			TestMap.Poll(1, FallTimeout, function() return countFree() == #slaves end, function()
				TestMap.Report(case, true, "shot down at a height of " .. tostring(diedAt.Z) .. ", the miner left its "
					.. tostring(#slaves) .. " slaves free on the ground under it")
				onDone()
			end, function()
				TestMap.Report(case, false, tostring(countFree()) .. " of the " .. tostring(#slaves)
					.. " slaves stand free on the ground under it")
			end)
		end)
	end)
end

-- The same order takes the soldier aboard once the IFV stands on the ground, so only the lift kept them out.
RunBoardingRefused = function(onDone)
	local case = "boarding-refused"
	TestMap.Look(BoardingCell)
	local transport = CreateHoldingFire("fv", Enemy, BoardingCell, Angle.East)
	local soldier = CreateHoldingFire("e1", Enemy, BoardingSoldierCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, BoardingMagnetronCell, Angle.West)

	local boardOnTheGround = function()
		soldier.EnterTransport(transport)
		TestMap.Poll(1, MoveTimeout, function() return transport.PassengerCount == 1 end, function()
			TestMap.Report(case, true, "the soldier stayed out of the IFV in the air, and boarded it once it was down")
			onDone()
		end, function() TestMap.Report(case, false, "once the IFV had landed, the soldier never boarded it") end)
	end

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, transport, function()
			WhenDrawnIn(case, transport, magnetron, function()
				soldier.EnterTransport(transport)
				TestMap.Poll(1, StayWatch, function() return transport.PassengerCount > 0 end,
					function() TestMap.Report(case, false, "the soldier boarded the IFV in the air") end,
					function()
						if not IsHeldBy(transport, magnetron) then
							TestMap.Report(case, false, "the beam let go of the IFV, which shows nothing")
							return
						end

						magnetron.Kill()
						WhenLanded(case, transport, boardOnTheGround, "let go, the IFV never landed")
					end)
			end)
		end)
	end)
end

-- A beam holds a tank only while it hits it, so one drawn in to where the beam can't fire would be let go.
RunHangsInReach = function(onDone)
	local case = "hangs-in-reach"
	TestMap.Look(FarMagnetronCell)
	local tank = CreateHoldingFire("beamtest", Enemy, FarTankCell, Angle.East)
	local magnetron = CreateHoldingFire("farbeam", Tester, FarMagnetronCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, tank, function()
			WhenHangsAt(case, tank, magnetron, FarMinRange, function(distance)
				TestMap.Report(case, true, "the tank hangs " .. tostring(distance) .. " from a Magnetron whose beam "
					.. "can't fire at it within " .. tostring(FarMinRange))
				onDone()
			end)
		end)
	end)
end

-- A chronosphere moves a tank that the beam has hit between two cells as soon as its step is over: the beam stops what
-- the tank was doing, but not that.
RunShiftedInItsStep = function(onDone)
	local case = "shifted-in-its-step"
	WhenHitWhileDriving(case, function(tank, magnetron)
		Chronosphere.Chronoshift({ [tank] = ShiftedCell })
		TestMap.Poll(1, MoveTimeout, function() return tank.Location == ShiftedCell end, function()
			Trigger.AfterDelay(SettleDelay, function()
				if not HasLanded(tank) or tank.LiftedBy ~= nil or not IsOnCellCentre(tank) then
					TestMap.Report(case, false, "shifted out of the beam, the tank doesn't stand free on its cell")
					return
				end

				TestMap.Report(case, true, "hit between two cells and shifted, the tank stands free on "
					.. tostring(ShiftedCell))
				magnetron.Destroy()
				tank.Destroy()
				onDone()
			end)
		end, function()
			TestMap.Report(case, false, "hit between two cells, the tank was never shifted, and is at "
				.. tostring(tank.Location))
		end)
	end)
end

-- A miner that its owner has told to stop ends the step it is in, and the beam takes it before that. Its harvest ended
-- with the stop and not with the beam, so once let go it stays where it is.
RunStoppedMinerStays = function(onDone)
	local case = "stopped-miner-stays"
	TestMap.Look(StoppedMinerCell)
	local miner = CreateHoldingFire("beamslowminer", Enemy, StoppedMinerCell, Angle.West)
	local magnetron = CreateHoldingFire("tele", Tester, StoppedMinerMagnetronCell, Angle.South)
	local isInStep = function() return not miner.IsIdle and not IsOnCellCentre(miner) end

	TestMap.Poll(1, MoveTimeout, isInStep, function()
		miner.PressStop()
		magnetron.Attack(miner, false)
		WhenHeldBy(case, miner, magnetron, function()
			if not isInStep() then
				TestMap.Report(case, false, "the beam took the miner once its step was over, which shows nothing")
				return
			end

			DropMiner(case, magnetron, miner, function() end, function()
				if not miner.IsIdle then
					TestMap.Report(case, false, "told to stop before the beam took it, the miner went back to harvest")
					return
				end

				TestMap.Report(case, true, "told to stop before the beam took it, the miner stayed where it landed")
				magnetron.Destroy()
				miner.Destroy()
				onDone()
			end)
		end)
	end, function() TestMap.Report(case, false, "the miner never set out for the ore") end)
end

-- A terror drone leaps at its prey instead of driving there. Hanging in the beam it leaps at nothing, not even at a
-- tank in its reach that it is ordered to attack and faces.
RunDroneDoesNotLeap = function(onDone)
	local case = "drone-does-not-leap"
	TestMap.Look(DroneCell)
	local drone = CreateHoldingFire("dron", Enemy, DroneCell, Angle.East)
	local magnetron = CreateHoldingFire("tele", Tester, DroneMagnetronCell, Angle.West)
	local prey = CreateHoldingFire("beamtest", Tester, DronePreyCell, Angle.West)

	Trigger.AfterDelay(SettleDelay, function()
		Lift(case, magnetron, drone, function()
			WhenDrawnIn(case, drone, magnetron, function()
				local order = drone.ClickOn(prey)
				if order ~= "Attack" then
					TestMap.Report(case, false, "a click on the tank gave the lifted drone " .. tostring(order))
					return
				end

				StaysHeldBy(case, drone, magnetron, StayWatch, function()
					if prey.Health < prey.MaxHealth then
						TestMap.Report(case, false, "the drone harmed the tank from the beam")
						return
					end

					TestMap.Report(case, true, "ordered to attack a tank in its reach, the drone hung in the beam and "
						.. "harmed nothing")
					magnetron.Destroy()
					drone.Destroy()
					prey.Destroy()
					onDone()
				end, "ordered to attack a tank in its reach, the drone leapt out of the beam")
			end)
		end)
	end)
end

-- The beam ends the unloading, and the miner drives clear of the refinery before it rises. Once let go it goes back to
-- its harvest, and from there to the refinery with what it still had and what it added.
RunUnloadingMiner = function(onDone)
	local case = "unloading-miner"
	TestMap.Look(Refinery.Location)
	local miner = CreateHoldingFire("harv", Enemy, OreCell, Angle.West)
	local magnetron = CreateHoldingFire("tele", Tester, RefineryMagnetronCell, Angle.West)
	local cash = Enemy.Cash

	TestMap.Poll(1, HarvestTimeout, function() return Enemy.Cash > cash end, function()
		magnetron.Attack(miner, false)
		WhenHeldBy(case, miner, magnetron, function()
			local left = miner.Fullness
			if left == 0 then
				TestMap.Report(case, false, "the miner had unloaded everything, which shows nothing")
				return
			end

			DropMiner(case, magnetron, miner, function() end, function()
				if miner.IsIdle then
					TestMap.Report(case, false, "taken as it unloaded and let go, the miner stayed idle")
					return
				end

				cash = Enemy.Cash
				TestMap.Poll(1, HarvestTimeout, function() return Enemy.Cash > cash end, function()
					TestMap.Report(case, true, "taken as it unloaded, still " .. tostring(left) .. " percent full, and let "
						.. "go, the miner went back and unloaded again")
					onDone()
				end, function() TestMap.Report(case, false, "let go, the miner never unloaded again") end)
			end)
		end)
	end, function() TestMap.Report(case, false, "the miner never unloaded at the refinery") end)
end

WorldLoaded = function()
	Tester.Cash = StartingCash
	Enemy.Cash = StartingCash

	TestMap.Start("tractor-beam", { "built-at-factory", "lifts", "air-target", "drawn-in", "move-refused",
		"fires-while-lifted", "falls-unharmed", "stop-lets-go", "dropped-in-water", "slaves-drown",
		"dropped-on-building", "vehicle-controlled", "magnetron-controlled", "first-beam-holds", "falling-not-taken",
		"bunkered-stays", "transport-lifted", "infantry-not-lifted", "building-harmed", "teleported-let-go",
		"lifted-while-driving", "let-go-early", "miner-goes-back", "new-miner-goes-out", "lifted-off-depot",
		"apart-in-the-air", "none-from-below", "lifted-while-entering", "lifted-while-leaving", "robot-lifted",
		"firer-dies-first", "transport-shot-down", "miner-shot-down", "boarding-refused", "hangs-in-reach",
		"shifted-in-its-step", "stopped-miner-stays", "drone-does-not-leap", "unloading-miner" })
	TestMap.RunInTurn({ RunBuiltAtFactory, RunLifts, RunAirTarget, RunDrawnIn, RunMoveRefused, RunFiresWhileLifted,
		RunFallsUnharmed, RunStopLetsGo, RunDroppedInWater, RunSlavesDrown, RunDroppedOnBuilding, RunVehicleControlled,
		RunMagnetronControlled, RunFirstBeamHolds, RunFallingNotTaken, RunBunkeredStays, RunTransportLifted,
		RunInfantryNotLifted, RunBuildingHarmed, RunTeleportedLetGo, RunLiftedWhileDriving, RunLetGoEarly,
		RunMinerGoesBack, RunNewMinerGoesOut, RunLiftedOffDepot, RunApartInTheAir, RunNoneFromBelow,
		RunLiftedWhileEntering, RunLiftedWhileLeaving, RunRobotLifted, RunFirerDiesFirst, RunTransportShotDown,
		RunMinerShotDown, RunBoardingRefused, RunHangsInReach, RunShiftedInItsStep, RunStoppedMinerStays,
		RunDroneDoesNotLeap, RunUnloadingMiner })
end
