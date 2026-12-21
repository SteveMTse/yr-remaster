--[[
   Regression test for the virus's poison cloud (virus, docs/design/virus-cloud.md): a soldier its poison kills leaves
   a cloud of gas where he fell, whose puffs hurt whatever stands in their cell, whoever owns it, drift with the wind,
   and leave late puffs when they end.

   It plays itself. Run
     tools/testmaps/run_test_map.py virus-cloud
   which starts the game on this map and prints the "TEST virus-cloud" lines of the lua log.
   Tester owns the virus and Enemy the soldiers and vehicles, unless a case says otherwise. Each case places its own
   actors in a lane of its own: its virus stands four cells west of the lane's cell, where the soldier he shoots stands,
   and the units the cloud should reach or spare stand on that cell or around it. Soldiers of one side share a cell, as
   they do in a game, each on a spot of its own, so a cloud's first pulse finds those beside its soldier; a vehicle
   drives into the cloud once it has formed. Every unit holds its fire, so the virus fires only when ordered. The
   cases, in the order they run:
     kill-leaves-cloud     a soldier the virus kills leaves a cloud, which hurts the soldier beside him;
     other-death-no-cloud  one killed otherwise leaves none;
     cloud-hurts-own-side  the cloud hurts the virus's own side's soldiers;
     cloud-chains          a soldier the cloud kills leaves a cloud of his own;
     vehicle-no-cloud      a tank the poison kills leaves none;
     vehicle-takes-versus  a tank in the cloud takes its armour's share of each pulse;
     neighbour-cell-spared the cloud spares the soldier in the next cell;
     drifts-downwind       a cloud the wind blows reaches a soldier downwind, and never the one upwind;
     cloud-runs-out        the late puffs take over when the cloud's puffs end, and once they end, nothing is hurt;
     passengers-untouched  a bus in the cloud is hurt, and the soldiers aboard it are not;
     immune-spared         the cloud hurts a soldier, and spares the one beside him who is immune to poison;
     on-high-bridge        a soldier killed on a high bridge leaves his cloud on its deck, and one killed under it, on
                           the ground: each cloud hurts the soldier beside, and neither those at the other height;
     off-high-bridge       a cloud the wind blows off the end of a high bridge sinks to the ground, where it hurts.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The camera
   looks at each case's lane as it starts, so a run can also be watched.

   The map's rules and weapons fix the numbers the cases check, since a script sees a cloud only by what it hurts: the
   virus's shot, which kills, the cloud's puffs, their lives, pulses and damage, the armour and health of what they
   hurt, and the wind, which blows only the clouds of drifts-downwind and off-high-bridge. They also lay the deck of a
   high bridge, which isn't drawn, along the lane of the last two cases.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- Every case has a lane of its own, eight rows or twenty columns from the next, beyond any cloud's reach. A cell is on
-- this isometric map only where its x is well above its y.
KillLeavesCloudLane = CPos.New(24, 6)
OtherDeathNoCloudLane = CPos.New(44, 6)
CloudHurtsOwnSideLane = CPos.New(64, 6)
CloudChainsLane = CPos.New(84, 6)
VehicleNoCloudLane = CPos.New(104, 6)
VehicleTakesVersusLane = CPos.New(32, 14)
NeighbourCellSparedLane = CPos.New(52, 14)
DriftsDownwindLane = CPos.New(72, 14)
CloudRunsOutLane = CPos.New(92, 14)
PassengersUntouchedLane = CPos.New(112, 14)
ImmuneSparedLane = CPos.New(40, 22)

-- The last two cases share the high bridge, on cells beyond the reach of each other's clouds: two on and under it, and
-- its deck's last cell, from which the wind blows a cloud to the cell two cells on.
OnBridgeCell = CPos.New(62, 22)
UnderBridgeCell = CPos.New(65, 22)
BridgeEndCell = CPos.New(68, 22)
BeyondBridgeCell = CPos.New(70, 22)

-- Where a lane's virus stands, four cells west of its lane's cell, within his reach.
VirusOffset = CVec.New(-4, 0)

-- Where a vehicle that drives into the cloud waits: two cells south of the lane's cell.
Parking = CVec.New(0, 2)

-- What the map's weapons make a cloud: Puffs puffs, each pulsing every PulseInterval ticks, which hurt a soldier by
-- SoldierPuffHit and a tank by TankPuffHit; the late puffs hurt a soldier by SoldierLateHit. Nothing of a cloud is
-- left CloudLife ticks after it forms: an early puff's longest life, then a late one's.
Puffs = 2
PulseInterval = 10
SoldierPuffHit = 9
TankPuffHit = 4
SoldierLateHit = 5
CloudLife = 320

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second after
-- it places them.
SettleDelay = DateTime.Seconds(1)

-- The virus turns to his target and fires within a second or two.
KillTimeout = DateTime.Seconds(5)

-- A cloud's first pulse comes PulseInterval ticks after it forms; two seconds leave no doubt.
CloudTimeout = DateTime.Seconds(2)

-- A vehicle drives the two cells into the cloud within a few seconds.
MoveTimeout = DateTime.Seconds(10)

-- The wind blows a cloud two cells in some fifty ticks.
DriftTimeout = DateTime.Seconds(4)

-- Long enough for a cloud that would hurt a unit to have hurt it several times over.
HoldDelay = DateTime.Seconds(4)

-- A soldier that holds his fire, an e1 if no type is given, on the spot of the cell given: a script that places
-- soldiers in one cell without one stands them all on its default spot, where a shot at one hits them all, while
-- soldiers that walk into a cell each take a spot of their own. The spots a case gives are the cell's corners, 1, 2,
-- 4 and 5.
CreateSoldier = function(owner, cell, spot, type)
	local soldier = Actor.Create(type or "e1", true,
		{ Owner = owner, Location = cell, SubCell = spot, Facing = Angle.East })
	soldier.Stance = "HoldFire"

	return soldier
end

-- The damage the victim takes from anything but the virus, each with the tick it landed on and its damage, in the
-- order they land: in these cases nothing but a cloud hurts a unit that the virus doesn't shoot.
RecordGas = function(victim, virus)
	local hits = { }
	Trigger.OnDamaged(victim, function(_, attacker, damage)
		if virus == nil or attacker ~= virus then
			hits[#hits + 1] = { Tick = DateTime.GameTime, Damage = damage }
		end
	end)

	return hits
end

-- Orders the virus to shoot the soldier and calls onKilled with the tick on which the soldier is first seen dead,
-- looking every tick; fails the case if he isn't within KillTimeout.
Snipe = function(case, virus, victim, onKilled)
	virus.Attack(victim, false, true)
	TestMap.Poll(1, KillTimeout, function() return victim.IsDead end, function()
		onKilled(DateTime.GameTime)
	end, function()
		TestMap.Report(case, false, "the virus never killed the " .. victim.Type)
	end)
end

-- The cases follow, in the order they run.

-- The virus's poison kills with a death that leaves a cloud where the soldier fell, and on the cloud's first pulse each
-- of its puffs hurts the soldier who shared his cell, by a puff's damage.
RunKillLeavesCloud = function(onDone)
	local case = "kill-leaves-cloud"
	TestMap.Look(KillLeavesCloudLane)

	local virus = CreateHoldingFire("virus", Tester, KillLeavesCloudLane + VirusOffset)
	local victim = CreateSoldier(Enemy, KillLeavesCloudLane, 1)
	local beside = CreateSoldier(Enemy, KillLeavesCloudLane, 2)
	local gas = RecordGas(beside, virus)

	Trigger.AfterDelay(SettleDelay, function()
		Snipe(case, virus, victim, function()
			TestMap.WaitFor(case, function() return #gas > 0 end, CloudTimeout, function()
				local first = gas[1]
				if first.Damage ~= SoldierPuffHit then
					TestMap.Report(case, false, "the soldier beside took " .. first.Damage .. ", not a puff's " .. SoldierPuffHit)
					return
				end

				local hits = 0
				for _, hit in ipairs(gas) do
					if hit.Tick == first.Tick then
						hits = hits + 1
					end
				end

				if hits ~= Puffs then
					local text = "the cloud's first pulse hit the soldier beside " .. hits .. " times"
					TestMap.Report(case, false, text .. ", not once for each of its " .. Puffs .. " puffs")
					return
				end

				TestMap.Report(case, true, "the soldier the virus killed left a cloud, which hurt the soldier beside him")
				onDone()
			end, "nothing hurt the soldier beside the one the virus killed")
		end)
	end)
end

-- A soldier killed by anything but the poison leaves no cloud: the cloud comes with the poison's death, not with
-- every death.
RunOtherDeathNoCloud = function(onDone)
	local case = "other-death-no-cloud"
	TestMap.Look(OtherDeathNoCloudLane)

	local victim = CreateSoldier(Enemy, OtherDeathNoCloudLane, 1)
	local beside = CreateSoldier(Enemy, OtherDeathNoCloudLane, 2)
	local gas = RecordGas(beside, nil)

	Trigger.AfterDelay(SettleDelay, function()
		victim.Kill()
		Trigger.AfterDelay(HoldDelay, function()
			if #gas > 0 then
				TestMap.Report(case, false, "a soldier killed by no poison left a cloud")
				return
			end

			TestMap.Report(case, true, "a soldier killed otherwise left no cloud")
			onDone()
		end)
	end)
end

-- The cloud hurts whoever stands in it, the virus's own side too: when the virus is made to kill a soldier of his
-- own side, the soldier beside him takes a puff's pulse.
RunCloudHurtsOwnSide = function(onDone)
	local case = "cloud-hurts-own-side"
	TestMap.Look(CloudHurtsOwnSideLane)

	local virus = CreateHoldingFire("virus", Tester, CloudHurtsOwnSideLane + VirusOffset)
	local victim = CreateSoldier(Tester, CloudHurtsOwnSideLane, 1)
	local own = CreateSoldier(Tester, CloudHurtsOwnSideLane, 2)
	local gas = RecordGas(own, virus)

	Trigger.AfterDelay(SettleDelay, function()
		Snipe(case, virus, victim, function()
			TestMap.WaitFor(case, function() return #gas > 0 end, CloudTimeout, function()
				if gas[1].Damage ~= SoldierPuffHit then
					TestMap.Report(case, false, "the soldier took " .. gas[1].Damage .. ", not a puff's " .. SoldierPuffHit)
					return
				end

				TestMap.Report(case, true, "the cloud hurt a soldier of the virus's own side")
				onDone()
			end, "the cloud never hurt the virus's own side's soldier")
		end)
	end)
end

-- A soldier the cloud kills dies of the poison too, so he leaves a cloud of his own: in the two pulses after he
-- dies, the soldier beside him takes the hits of two clouds.
RunCloudChains = function(onDone)
	local case = "cloud-chains"
	TestMap.Look(CloudChainsLane)

	local virus = CreateHoldingFire("virus", Tester, CloudChainsLane + VirusOffset)
	local victim = CreateSoldier(Enemy, CloudChainsLane, 1)
	local weak = CreateSoldier(Enemy, CloudChainsLane, 2)
	local watcher = CreateSoldier(Enemy, CloudChainsLane, 4)
	local shot = RecordHits(weak, virus)
	local gas = RecordGas(watcher, virus)

	Trigger.AfterDelay(SettleDelay, function()
		weak.Health = SoldierPuffHit + 1
		Snipe(case, virus, victim, function()
			TestMap.Poll(1, CloudTimeout, function() return weak.IsDead end, function()
				if #shot > 0 then
					TestMap.Report(case, false, "the virus's shot hit the weakened soldier, so the case shows nothing")
					return
				end

				local died = DateTime.GameTime
				Trigger.AfterDelay(2 * PulseInterval, function()
					local count = 0
					for _, hit in ipairs(gas) do
						if hit.Tick > died then
							count = count + 1
						end
					end

					if count <= 2 * Puffs then
						local text = "in two pulses after the cloud killed a soldier, the soldier beside took " .. count
						TestMap.Report(case, false, text .. " hits, as from one cloud")
						return
					end

					TestMap.Report(case, true, "the soldier the cloud killed left a cloud of his own")
					onDone()
				end)
			end, function()
				TestMap.Report(case, false, "the cloud never killed the weakened soldier")
			end)
		end)
	end)
end

-- A tank the poison kills leaves no cloud, since only a soldier's death weapon makes one: the soldier who walks
-- into the tank's cell takes nothing, while the soldier beside one killed the same way takes a puff's pulses.
RunVehicleNoCloud = function(onDone)
	local case = "vehicle-no-cloud"
	TestMap.Look(VehicleNoCloudLane)

	local tank = CreateHoldingFire("mtnk", Enemy, VehicleNoCloudLane)
	local walker = CreateHoldingFire("e1", Enemy, VehicleNoCloudLane + Parking)
	local soldier = CreateSoldier(Enemy, VehicleNoCloudLane + CVec.New(3, 0), 1)
	local companion = CreateSoldier(Enemy, VehicleNoCloudLane + CVec.New(3, 0), 2)
	local walkerGas
	local companionGas = RecordGas(companion, nil)

	Trigger.AfterDelay(SettleDelay, function()
		soldier.Kill("VirusDeath")
		tank.Kill("VirusDeath")
		walker.Move(VehicleNoCloudLane)
		TestMap.WaitFor(case, function() return walker.Location == VehicleNoCloudLane end, MoveTimeout, function()
			walkerGas = RecordGas(walker, nil)
			Trigger.AfterDelay(HoldDelay, function()
				local puffed = false
				for _, hit in ipairs(companionGas) do
					if hit.Damage == SoldierPuffHit then
						puffed = true
					end
				end

				if not puffed then
					TestMap.Report(case, false, "a soldier killed by the poison left no cloud, so the case shows nothing")
					return
				end

				if #walkerGas > 0 then
					TestMap.Report(case, false, "the tank killed by the poison left a cloud")
					return
				end

				TestMap.Report(case, true, "a tank killed by the poison left no cloud")
				onDone()
			end)
		end, "the soldier never reached the tank's cell")
	end)
end

-- A tank in the cloud takes its armour's share of each pulse: the puffs' damage goes by the armour of what they hurt,
-- as any warhead's does.
RunVehicleTakesVersus = function(onDone)
	local case = "vehicle-takes-versus"
	TestMap.Look(VehicleTakesVersusLane)

	local virus = CreateHoldingFire("virus", Tester, VehicleTakesVersusLane + VirusOffset)
	local victim = CreateHoldingFire("e1", Enemy, VehicleTakesVersusLane)
	local tank = CreateHoldingFire("htnk", Enemy, VehicleTakesVersusLane + Parking)
	local gas = RecordGas(tank, virus)

	Trigger.AfterDelay(SettleDelay, function()
		Snipe(case, virus, victim, function()
			tank.Move(VehicleTakesVersusLane)
			TestMap.WaitFor(case, function() return #gas >= 3 end, MoveTimeout, function()
				local wrong = false
				local damage = 0
				for i = 1, 3 do
					if gas[i].Damage ~= TankPuffHit then
						wrong = true
						damage = gas[i].Damage
					end
				end

				if wrong then
					local text = "a pulse hurt the tank by " .. damage .. ", not its armour's share, " .. TankPuffHit
					TestMap.Report(case, false, text)
					return
				end

				TestMap.Report(case, true, "in the cloud, the tank took its armour's share of each pulse")
				onDone()
			end, "the tank took fewer than three pulses in the cloud")
		end)
	end)
end

-- A puff hurts only what stands in its own cell: the soldier in the next cell is spared, though he stands a cell from
-- the cloud.
RunNeighbourCellSpared = function(onDone)
	local case = "neighbour-cell-spared"
	TestMap.Look(NeighbourCellSparedLane)

	local virus = CreateHoldingFire("virus", Tester, NeighbourCellSparedLane + VirusOffset)
	local victim = CreateSoldier(Enemy, NeighbourCellSparedLane, 1)
	local inside = CreateSoldier(Enemy, NeighbourCellSparedLane, 2)
	local neighbour = CreateHoldingFire("e1", Enemy, NeighbourCellSparedLane + CVec.New(1, 0))
	local insideGas = RecordGas(inside, virus)
	local neighbourGas = RecordGas(neighbour, virus)

	Trigger.AfterDelay(SettleDelay, function()
		Snipe(case, virus, victim, function()
			TestMap.WaitFor(case, function() return #insideGas > 0 end, CloudTimeout, function()
				Trigger.AfterDelay(HoldDelay, function()
					if #neighbourGas > 0 then
						TestMap.Report(case, false, "the cloud hurt the soldier in the next cell")
						return
					end

					TestMap.Report(case, true, "the cloud hurt the soldier in its cell, and spared the one in the next")
					onDone()
				end)
			end, "the cloud never hurt the soldier in its cell")
		end)
	end)
end

-- A cloud the wind blows drifts downwind: it reaches the soldier two cells downwind, and never the one two cells
-- upwind.
RunDriftsDownwind = function(onDone)
	local case = "drifts-downwind"
	TestMap.Look(DriftsDownwindLane)

	local virus = CreateHoldingFire("virus", Tester, DriftsDownwindLane + VirusOffset)
	local victim = CreateHoldingFire("e2", Enemy, DriftsDownwindLane)
	local down = CreateHoldingFire("e1", Enemy, DriftsDownwindLane + CVec.New(2, 0))
	local up = CreateHoldingFire("e1", Enemy, DriftsDownwindLane + CVec.New(-2, 0))
	local downGas = RecordGas(down, virus)
	local upGas = RecordGas(up, virus)

	Trigger.AfterDelay(SettleDelay, function()
		Snipe(case, virus, victim, function()
			TestMap.WaitFor(case, function() return #downGas > 0 end, DriftTimeout, function()
				Trigger.AfterDelay(HoldDelay, function()
					if #upGas > 0 then
						TestMap.Report(case, false, "the cloud hurt the soldier upwind")
						return
					end

					TestMap.Report(case, true, "the cloud drifted downwind to the soldier there, and never upwind")
					onDone()
				end)
			end, "the cloud never reached the soldier downwind")
		end)
	end)
end

-- When the cloud's puffs end, late puffs take their place, and once those end nothing is left: no pulse lands later
-- than CloudLife ticks after the cloud formed.
RunCloudRunsOut = function(onDone)
	local case = "cloud-runs-out"
	TestMap.Look(CloudRunsOutLane)

	local virus = CreateHoldingFire("virus", Tester, CloudRunsOutLane + VirusOffset)
	local victim = CreateSoldier(Enemy, CloudRunsOutLane, 1)
	local watcher = CreateSoldier(Enemy, CloudRunsOutLane, 2)
	local gas = RecordGas(watcher, virus)

	Trigger.AfterDelay(SettleDelay, function()
		Snipe(case, virus, victim, function(killed)
			Trigger.AfterDelay(CloudLife + DateTime.Seconds(3), function()
				local late = false
				local last = 0
				for i = 1, #gas do
					if gas[i].Damage == SoldierLateHit then
						late = true
					end

					if gas[i].Tick > last then
						last = gas[i].Tick
					end
				end

				if not late then
					TestMap.Report(case, false, "no late puff ever hurt the soldier")
					return
				end

				if last > killed + CloudLife then
					TestMap.Report(case, false, "the cloud hurt the soldier " .. last - killed .. " ticks after it formed")
					return
				end

				TestMap.Report(case, true, "the late puffs took over from the cloud's, and after them nothing hurt the soldier")
				onDone()
			end)
		end)
	end)
end

-- A bus in the cloud is hurt, and the soldiers aboard it are not: they are out of the world, where no puff reaches.
RunPassengersUntouched = function(onDone)
	local case = "passengers-untouched"
	TestMap.Look(PassengersUntouchedLane)

	local virus = CreateHoldingFire("virus", Tester, PassengersUntouchedLane + VirusOffset)
	local victim = CreateHoldingFire("e1", Enemy, PassengersUntouchedLane)
	local bus = CreateHoldingFire("bus", Enemy, PassengersUntouchedLane + Parking)
	local busGas = RecordGas(bus, virus)
	local soldierGas = { }
	for i = 1, 2 do
		local soldier = Actor.Create("e1", false, { Owner = Enemy })
		bus.LoadPassenger(soldier)
		soldierGas[i] = RecordGas(soldier, virus)
	end

	Trigger.AfterDelay(SettleDelay, function()
		Snipe(case, virus, victim, function()
			bus.Move(PassengersUntouchedLane)
			TestMap.WaitFor(case, function() return #busGas > 0 end, MoveTimeout, function()
				Trigger.AfterDelay(HoldDelay, function()
					local hurt = false
					for i = 1, #soldierGas do
						if #soldierGas[i] > 0 then
							hurt = true
						end
					end

					if hurt then
						TestMap.Report(case, false, "a soldier aboard the bus in the cloud was hurt")
						return
					end

					TestMap.Report(case, true, "the bus in the cloud was hurt, and the soldiers aboard it were not")
					onDone()
				end)
			end, "the cloud never hurt the bus")
		end)
	end)
end

-- The gas leaves a soldier immune to poison alone, as it hurts the one beside him in the same cell.
RunImmuneSpared = function(onDone)
	local case = "immune-spared"
	TestMap.Look(ImmuneSparedLane)

	local virus = CreateHoldingFire("virus", Tester, ImmuneSparedLane + VirusOffset)
	local victim = CreateSoldier(Enemy, ImmuneSparedLane, 1)
	local beside = CreateSoldier(Enemy, ImmuneSparedLane, 2)
	local immune = CreateSoldier(Enemy, ImmuneSparedLane, 4, "flakt")
	local besideGas = RecordGas(beside, virus)
	local immuneGas = RecordGas(immune, virus)

	Trigger.AfterDelay(SettleDelay, function()
		Snipe(case, virus, victim, function()
			TestMap.WaitFor(case, function() return #besideGas > 0 end, CloudTimeout, function()
				Trigger.AfterDelay(HoldDelay, function()
					if #immuneGas > 0 then
						TestMap.Report(case, false, "the cloud hurt the soldier immune to poison")
						return
					end

					TestMap.Report(case, true, "the cloud hurt one soldier, and spared the one beside him immune to poison")
					onDone()
				end)
			end, "the cloud never hurt the soldier beside the one the virus killed")
		end)
	end)
end

-- Stands two soldiers on the high bridge's cell above the one given and two under it, kills one of the pair that
-- `where` names, "on" or "under" the bridge, with the poison, and calls onSpared once his cloud has hurt the soldier
-- beside him and, long after that, neither of the other pair; fails the case if it does otherwise.
CloudKeepsTo = function(case, cell, where, onSpared)
	local soldiers = {
		on = { CreateOnDeck("e1", Enemy, cell), CreateOnDeck("e1", Enemy, cell) },
		under = { CreateSoldier(Enemy, cell, 1), CreateSoldier(Enemy, cell, 2) }
	}
	local others = where == "on" and soldiers.under or soldiers.on
	local besideGas = RecordGas(soldiers[where][2], nil)
	local othersGas = { RecordGas(others[1], nil), RecordGas(others[2], nil) }

	Trigger.AfterDelay(SettleDelay, function()
		soldiers[where][1].Kill("VirusDeath")
		TestMap.WaitFor(case, function() return #besideGas > 0 end, CloudTimeout, function()
			Trigger.AfterDelay(HoldDelay, function()
				if #othersGas[1] + #othersGas[2] > 0 then
					TestMap.Report(case, false, "the cloud " .. where .. " the bridge hurt a soldier at the other height")
					return
				end

				onSpared()
			end)
		end, "the cloud " .. where .. " the bridge never hurt the soldier beside the one killed there")
	end)
end

-- The engine measures heights from the ground, so the deck of a high bridge counts as high in the air. A cloud forms on
-- what its soldier stood on, the deck or the ground under it, and hurts those who stand there too.
RunOnHighBridge = function(onDone)
	local case = "on-high-bridge"
	TestMap.Look(OnBridgeCell)

	CloudKeepsTo(case, OnBridgeCell, "on", function()
		CloudKeepsTo(case, UnderBridgeCell, "under", function()
			TestMap.Report(case, true, "a cloud on the bridge hurt no one under it, and one under it no one on it")
			onDone()
		end)
	end)
end

-- Blown off the end of the deck, where nothing is left to hold it up, a cloud goes on along the ground.
RunOffHighBridge = function(onDone)
	local case = "off-high-bridge"
	TestMap.Look(BridgeEndCell)

	local victim = CreateOnDeck("e2", Enemy, BridgeEndCell)
	local beyond = CreateHoldingFire("e1", Enemy, BeyondBridgeCell)
	local gas = RecordGas(beyond, nil)

	Trigger.AfterDelay(SettleDelay, function()
		victim.Kill("VirusDeath")
		TestMap.WaitFor(case, function() return #gas > 0 end, DriftTimeout, function()
			TestMap.Report(case, true, "the wind blew a cloud off the bridge, and it hurt the soldier on the ground there")
			onDone()
		end, "the cloud never reached the soldier on the ground beyond the bridge")
	end)
end

WorldLoaded = function()
	TestMap.Start("virus-cloud", { "kill-leaves-cloud", "other-death-no-cloud", "cloud-hurts-own-side", "cloud-chains",
		"vehicle-no-cloud", "vehicle-takes-versus", "neighbour-cell-spared", "drifts-downwind", "cloud-runs-out",
		"passengers-untouched", "immune-spared", "on-high-bridge", "off-high-bridge" })

	TestMap.RunInTurn({ RunKillLeavesCloud, RunOtherDeathNoCloud, RunCloudHurtsOwnSide, RunCloudChains,
		RunVehicleNoCloud, RunVehicleTakesVersus, RunNeighbourCellSpared, RunDriftsDownwind, RunCloudRunsOut,
		RunPassengersUntouched, RunImmuneSpared, RunOnHighBridge, RunOffHighBridge })
end
