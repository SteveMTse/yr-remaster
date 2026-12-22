--[[
   Regression test for the battle fortress (bfrt): soldiers board it, a full one turns the next away, its
   passengers fire out of it while it drives, it crushes a tank in its way but not a construction vehicle the
   original makes resistant, nor does it spare a soldier whom other vehicles can't crush, and its soldiers come back
   out when it unloads.

   It plays itself. Run
     tools/testmaps/run_test_map.py fortress
   which starts the game on this map and prints the "TEST fortress" lines of the lua log.
   Tester, Allied, with a battle fortress and six GIs four cells west of it:
     board             five GIs are ordered in and all five are aboard;
     full              a sixth GI ordered in is turned away and stays on the field;
     fires-moving      an enemy engineer beside the fortress's road dies while the fortress is still on its way;
     crushes-vehicle   an enemy Rhino tank on its road dies under it;
     resists-crushing  an enemy construction vehicle on its road survives, the control for crushes-vehicle;
     unload            the fortress unloads and all five GIs are back on the field;
     psi-holds-fire    a psi commando, whose attack is mind control, boards it alone and leaves an enemy engineer
                       beside it unharmed and the enemy's;
     boris-fires-out   Boris, who holds his fire on the way in, boards beside the psi commando, and the engineer dies
                       while he is aboard.
   Each case follows from where the last left the fortress, so they run one after another and a failed case ends
   the run. The camera follows the fortress's road, so a run can also be watched. Meanwhile, on a road of their own:
     crushes-any-soldier  a tank drives past a soldier whom vehicles can't crush and one whom nothing can, and
                       harms neither; a fortress that takes the same way crushes the first and spares the second.

   Every soldier is ordered in as a player orders it (OrderEnterTransport), which the fortress refuses when it is
   full; the engine's EnterTransport would let anyone in. The construction vehicle resists crushing only once the
   rules import has made it resistant, as the original does; without that resists-crushing fails.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- A cell is on this isometric map only where its x is well above its y. The fortress drives east along row 10,
-- one stretch per case; every GI stands on its own cell four cells west of it.
FortressCell = CPos.New(70, 10)
GICells = { CPos.New(66, 8), CPos.New(66, 9), CPos.New(66, 10), CPos.New(66, 11), CPos.New(66, 12), CPos.New(66, 13) }

-- The seats this map's rules give the fortress: one GI more than these is turned away.
Seats = 5

-- The engineer stands two cells off the road, thirteen cells from both ends of the fortress's drive: out of reach
-- from where the fortress starts and from where it stops, so it can only be shot from the road in between.
DriveEnd = CPos.New(96, 10)
EngineerCell = CPos.New(83, 12)

-- Each crush case drives the fortress eight cells, through the cell of the vehicle it tests.
TankCell = CPos.New(100, 10)
CrushEnd = CPos.New(104, 10)
ConstructionVehicleCell = CPos.New(108, 10)
ResistEnd = CPos.New(112, 10)

-- The road of crushes-any-soldier, twenty rows from the fortress's: the two soldiers stand on it, six cells apart.
SoldierRoadStart = CPos.New(60, 30)
UncrushableCell = CPos.New(64, 30)
ResistantCell = CPos.New(70, 30)
SoldierRoadEnd = CPos.New(74, 30)

-- Where the fortress stopped: the psi commando waits three cells west of it, and the engineer stands two cells east,
-- in reach of any soldier's gun.
PsiCell = CPos.New(109, 11)
TargetCell = CPos.New(114, 10)

-- Actors a script creates join the world only at the end of the tick, so the soldiers are ordered in a second
-- later. Ten seconds is long enough for five soldiers to board and a full fortress to empty; thirty for a drive along
-- one stretch of the road at a heavy vehicle's pace.
SettleDelay = DateTime.Seconds(1)
EnterDelay = DateTime.Seconds(10)
DriveDelay = DateTime.Seconds(30)

-- Long enough for a gun to have fired many times.
HoldDelay = DateTime.Seconds(10)

local function DescribeHealth(actor)
	if actor.IsDead then
		return "dead"
	end

	return "at " .. actor.Health .. " of " .. actor.MaxHealth .. " health"
end

-- Five GIs board the fortress, which stands still while they do.
local function RunBoard(fortress, gis, onDone)
	for i = 1, Seats do
		gis[i].OrderEnterTransport(fortress)
	end

	Trigger.AfterDelay(EnterDelay, function()
		local count = fortress.PassengerCount
		TestMap.Report("board", count == Seats, count .. " of " .. Seats .. " GIs aboard")
		if count == Seats then
			onDone()
		end
	end)
end

-- A sixth GI ordered into the full fortress has nowhere to sit, so it stays on the field. It is removed
-- afterwards, so that only the passengers can shoot in the next case.
local function RunFull(fortress, gis, onDone)
	local extra = gis[Seats + 1]
	extra.OrderEnterTransport(fortress)

	Trigger.AfterDelay(EnterDelay, function()
		local count = fortress.PassengerCount
		local refused = count == Seats and extra.IsInWorld
		local where = extra.IsInWorld and "still on the field" or "gone"
		TestMap.Report("full", refused, count .. " aboard with the sixth GI " .. where)
		if refused then
			extra.Destroy()
			onDone()
		end
	end)
end

-- The fortress has no gun of its own, so only its passengers can shoot the unarmed engineer; where the fortress
-- was when the engineer died tells whether they shot while it drove.
local function RunFiresMoving(fortress, onDone)
	local engineer = Actor.Create("engineer", true, { Owner = Enemy, Location = EngineerCell })
	local killedFrom = nil
	Trigger.OnKilled(engineer, function()
		killedFrom = fortress.Location
	end)

	fortress.Move(DriveEnd)

	Trigger.AfterDelay(DriveDelay, function()
		local onTheWay = killedFrom ~= nil and killedFrom.X > FortressCell.X and killedFrom.X < DriveEnd.X
		local seen = "the engineer is " .. DescribeHealth(engineer)
		if killedFrom ~= nil then
			seen = seen .. ", killed while the fortress was at " .. killedFrom.X .. "," .. killedFrom.Y
		end

		TestMap.Report("fires-moving", onTheWay, seen)
		if onTheWay then
			onDone()
		end
	end)
end

-- Drives the fortress, which holds its passengers' fire, through an enemy vehicle that holds its fire too.
local function DriveThrough(fortress, vehicleType, cell, destination)
	fortress.Stance = "HoldFire"
	local vehicle = Actor.Create(vehicleType, true, { Owner = Enemy, Location = cell })
	vehicle.Stance = "HoldFire"
	fortress.Move(destination)
	return vehicle
end

local function RunCrushesVehicle(fortress, onDone)
	local tank = DriveThrough(fortress, "htnk", TankCell, CrushEnd)

	Trigger.AfterDelay(DriveDelay, function()
		TestMap.Report("crushes-vehicle", tank.IsDead, "the Rhino tank is " .. DescribeHealth(tank))
		if tank.IsDead then
			onDone()
		end
	end)
end

-- The control for crushes-vehicle: the same drive through a vehicle the original makes resistant leaves it be.
local function RunResistsCrushing(fortress, onDone)
	local vehicle = DriveThrough(fortress, "smcv", ConstructionVehicleCell, ResistEnd)

	Trigger.AfterDelay(DriveDelay, function()
		local spared = not vehicle.IsDead
		TestMap.Report("resists-crushing", spared, "the construction vehicle is " .. DescribeHealth(vehicle))
		if spared then
			onDone(vehicle)
		end
	end)
end

-- Other vehicles go round a soldier whom they can't crush, so the tank's drive shows that the rules make him one.
local function RunCrushesAnySoldier()
	local case = "crushes-any-soldier"
	local function Stand(type, owner, cell)
		local actor = Actor.Create(type, true, { Owner = owner, Location = cell })
		actor.Stance = "HoldFire"
		return actor
	end

	local uncrushable = Stand("uncrushable", Enemy, UncrushableCell)
	local resistant = Stand("resistant", Enemy, ResistantCell)
	local tank = Stand("htnk", Tester, SoldierRoadStart)
	tank.Move(SoldierRoadEnd)

	Trigger.AfterDelay(DriveDelay, function()
		if tank.Location ~= SoldierRoadEnd or uncrushable.IsDead or resistant.IsDead then
			TestMap.Report(case, false, "the tank didn't get past both soldiers without harming them")
			return
		end

		tank.Destroy()
		local fortress = Stand("bfrt", Tester, SoldierRoadStart)
		fortress.Move(SoldierRoadEnd)
		TestMap.WaitFor(case, function() return fortress.Location == SoldierRoadEnd end, DriveDelay, function()
			TestMap.Report(case, uncrushable.IsDead and not resistant.IsDead, "after the fortress passed, the soldier "
				.. "whom a tank can't crush is " .. DescribeHealth(uncrushable) .. " and the resistant one "
				.. DescribeHealth(resistant))
		end, "the fortress didn't get past both soldiers")
	end)
end

local function RunUnload(fortress, gis, onDone)
	fortress.UnloadPassengers()

	Trigger.AfterDelay(EnterDelay, function()
		local count = fortress.PassengerCount
		local out = 0
		for i = 1, Seats do
			if gis[i].IsInWorld then
				out = out + 1
			end
		end

		local unloaded = count == 0 and out == Seats
		local detail = count .. " aboard and " .. out .. " of " .. Seats .. " GIs back on the field"
		TestMap.Report("unload", unloaded, detail)
		if unloaded then
			onDone()
		end
	end)
end

-- Only soldiers with a gun fire out of the fortress. The GIs and the construction vehicle are removed first, so that
-- nothing but the fortress could shoot the engineer and the psi commando has no one to take on its way in; the
-- crush cases left the fortress holding its fire, so it is told to fire at anything again.
local function RunPsiHoldsFire(fortress, gis, constructionVehicle, onDone)
	for i = 1, Seats do
		gis[i].Destroy()
	end

	constructionVehicle.Destroy()
	fortress.Stance = "AttackAnything"
	local psi = Actor.Create("ptroop", true, { Owner = Tester, Location = PsiCell })

	Trigger.AfterDelay(SettleDelay, function()
		psi.OrderEnterTransport(fortress)

		Trigger.AfterDelay(EnterDelay, function()
			if fortress.PassengerCount ~= 1 then
				TestMap.Report("psi-holds-fire", false, "the psi commando didn't board, so the case shows nothing")
				return
			end

			local engineer = Actor.Create("engineer", true, { Owner = Enemy, Location = TargetCell })

			Trigger.AfterDelay(HoldDelay, function()
				local spared = not engineer.IsDead and engineer.Health == engineer.MaxHealth and engineer.Owner == Enemy
				local owner = engineer.Owner == Enemy and "the enemy's" or "taken"
				local detail = "the engineer is " .. DescribeHealth(engineer) .. " and " .. owner
				TestMap.Report("psi-holds-fire", spared, detail)
				if spared then
					onDone(engineer)
				end
			end)
		end)
	end)
end

-- Boris fires his rifle out of the fortress, as Tanya fires her pistols. A passenger's shot counts as his own, so
-- only where he was tells a shot from inside from one on his way in: he holds his fire until he is aboard, and the
-- engineer must die while he is out of the world, inside the fortress.
local function RunBorisFiresOut(fortress, engineer)
	local boris = Actor.Create("boris", true, { Owner = Tester, Location = PsiCell })
	boris.Stance = "HoldFire"

	local killedAboard = nil
	Trigger.OnKilled(engineer, function()
		killedAboard = not boris.IsInWorld
	end)

	Trigger.AfterDelay(SettleDelay, function()
		boris.OrderEnterTransport(fortress)

		Trigger.AfterDelay(EnterDelay, function()
			if fortress.PassengerCount ~= 2 then
				TestMap.Report("boris-fires-out", false, "Boris didn't board, so the case shows nothing")
				return
			end

			TestMap.WaitFor("boris-fires-out", function() return killedAboard ~= nil end, HoldDelay, function()
				local detail = killedAboard and "a shot from inside killed the engineer"
					or "the engineer died before Boris was aboard"
				TestMap.Report("boris-fires-out", killedAboard, detail)
			end, "nothing fired out of the fortress at the engineer")
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("fortress", { "board", "full", "fires-moving", "crushes-vehicle", "resists-crushing", "unload",
		"psi-holds-fire", "boris-fires-out", "crushes-any-soldier" })

	local fortress = Actor.Create("bfrt", true, { Owner = Tester, Location = FortressCell })
	local gis = { }
	for _, cell in ipairs(GICells) do
		gis[#gis + 1] = Actor.Create("e1", true, { Owner = Tester, Location = cell })
	end

	TestMap.Look(EngineerCell)
	RunCrushesAnySoldier()

	Trigger.AfterDelay(SettleDelay, function()
		RunBoard(fortress, gis, function()
			RunFull(fortress, gis, function()
				RunFiresMoving(fortress, function()
					TestMap.Look(ConstructionVehicleCell)
					RunCrushesVehicle(fortress, function()
						RunResistsCrushing(fortress, function(constructionVehicle)
							RunUnload(fortress, gis, function()
								RunPsiHoldsFire(fortress, gis, constructionVehicle, function(engineer)
									RunBorisFiresOut(fortress, engineer)
								end)
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end
