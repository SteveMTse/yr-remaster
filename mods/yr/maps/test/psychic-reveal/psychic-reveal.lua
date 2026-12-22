--[[
   Regression test for the psychic sensor and the psychic reveal: the sensor is the Yuri side's radar, and while it
   has power it shows its owner the attack orders of enemy units near it; its power, the reveal, lifts the shroud from
   an area for a while.

   It plays itself. Run
     tools/testmaps/run_test_map.py psychic-reveal
   which starts the game on this map and prints the "TEST psychic-reveal" lines of the lua log.
   Tester, of the Yuri side, has a construction yard, a refinery, a war factory and a plant; Enemy, Soviet, a
   construction yard, a refinery and a plant, and another plant far from everyone; Friend is Tester's ally, and
   Creeps is neutral. A patch of ore lies west of the sensor, within its reach. The units are the map's gunners,
   tanks no case's fire wears down whose guns reach two cells, which hold their fire unless ordered, and its hunter,
   a gunner that fires at will:
     sensor-unlocks-lab      without radar Tester's queue refuses the battle lab; it builds a sensor and places it,
                             which gives it radar, and then the queue takes the lab;
     soviet-refused          Enemy, with a refinery and a construction yard of its own side, may not build a sensor;
     superweapon-shown       Tester sees where an iron curtain of Enemy's stands, far from everyone, until a gap
                             generator hides it, and never a plant of Enemy's, as far from everyone;
     reveals-orders          the sensor shows Tester the attack order of an enemy gunner within its reach, but not one
                             out of it, an ally's or Tester's own, and no more once that enemy gunner is dead;
     ignores-own-targets     an enemy hunter that takes up a target on its own isn't shown, while an ordered gunner is;
     ignores-harvesting      an enemy war miner harvesting ore beside the sensor isn't shown, while an ordered gunner
                             is;
     ignores-charges         an enemy SEAL on its way to plant a charge on Tester's yard isn't shown, while an ordered
                             gunner is;
     ignores-captures        an enemy raider on its way to capture Tester's yard isn't shown, while an ordered gunner
                             is;
     reveals-unseen          an enemy gunner that Tester can't see, within the reach of a sensor of the case's own,
                             is shown as it attacks a neutral gunner;
     needs-power             with its plant gone, the sensor shows nothing; with a new plant, it shows again;
     captured-sensor         the sensor taken by Enemy gives Enemy the radar, its reveal charging afresh, and shows it
                             the attack orders of Tester's and Friend's gunners, not of its own;
     reveal-outlives-sensor  a second sensor of Tester's, its only one, killed once its reveal's camera stands, leaves
                             the camera its time;
     reveal-lifts-shroud     the reveal of a third, aimed at Enemy's far plant, lets Tester discover it with the
                             reveal's camera on its cell, and the camera goes after a while;
     spy-resets-map          a spy of Enemy's who enters that sensor takes from Tester the ground it has explored and
                             doesn't see, and shows it to Enemy.
   Each case starts when the one before it has passed, so a failed case ends the run, and a break of the rules a case
   tests fails that case first: the reveal's two cases come after the sensor's own, the one that needs the camera only
   to stand before the one that needs it to see, and last the spy's, which needs ground that the reveal has shown. The
   camera looks at each case's place as it starts, so a run can also be watched.

   Unlike most test maps, this one keeps the fog and the shroud, so the script can tell what Tester sees. Its rules
   shorten the reveal's charge to ten seconds, pin the sensor's reach and sight and the reveal's radius, make the
   engine report when Tester first sees the far plant or reveals-unseen's gunner (Trigger.OnDiscovered), and keep the
   slaves of Tester's refinery to gems, which the map has none of, so that they leave the ore to ignores-harvesting's
   war miner. The units take their orders as a player's clicks give them (ClickOn), since the sensor shows only those.
   No unit of the game both attacks and captures, so the rules also make a raider for ignores-captures, a gunner that
   does.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Friend = Player.GetPlayer("Friend")
Creeps = Player.GetPlayer("Creeps")

-- The map's actors: Tester's plant, which needs-power kills, its yard, on which ignores-charges' SEAL would plant its
-- charge and which ignores-captures' raider would capture, and Enemy's far plant, which the reveal uncovers.
-- luacheck: read globals TesterPlant TesterYard HiddenPlant

RevealOrder = "PsychicReveal"
CameraType = "camera.psychicreveal"

-- Enough for the sensor and the battle lab.
StartingCash = 50000

-- Actors a script creates join the world only at the end of the tick, and a gunner's order follows a second later.
SettleDelay = DateTime.Seconds(1)

-- The sensor builds in seconds at the map's pace, and gives radar as soon as it stands.
BuildTimeout = DateTime.Seconds(60)
GrantTimeout = DateTime.Seconds(10)

-- The sensor looks again each time it is asked, so what it shows changes within a second or two of a change of power,
-- of owner or of a unit's life.
LookTimeout = DateTime.Seconds(5)

-- A gunner shoots within a second of seeing a target. The reveal's camera stands six seconds, and the engine looks for
-- discoveries once a second.
FireTimeout = DateTime.Seconds(10)
RevealTimeout = DateTime.Seconds(10)
CameraTimeout = DateTime.Seconds(30)
StayDelay = DateTime.Seconds(2)

-- A war miner two cells from ore holds a tenth of its load within seconds.
HarvestTimeout = DateTime.Seconds(15)
HarvestedFullness = 10

-- A gunner fires within seconds of its order: its turret turns to its target first.
UnseenTimeout = DateTime.Seconds(20)

-- A soldier leaves its cell within a second of an order, a tank soon after, as it turns first, and a spy enters the
-- sensor two cells from it within a few.
SetOutTimeout = DateTime.Seconds(5)
SpyTimeout = DateTime.Seconds(20)

-- Tester's base stands around (80, 20); the sensor is placed north of its construction yard, within the yard's
-- building area, and the gunners stand north and east of it, within its reach of seven cells or, for the case
-- that needs one out of it, well beyond. Enemy's far plant stands more than forty cells from anything of Tester's. A
-- cell (x, y) is on this isometric map where x is at least y + 2 and x + y lies between 1 and 144.
SensorCell = CPos.New(80, 17)
EnemyYardCell = CPos.New(104, 24)
NewPlantCell = CPos.New(68, 20)
SecondSensorCell = CPos.New(96, 4)
ThirdSensorCell = CPos.New(104, 4)
HiddenCell = CPos.New(110, -40)
OutlivesCell = CPos.New(64, 48)

-- superweapon-shown's buildings of Enemy's, more than thirty cells from each other and from anything else.
SuperweaponCell = CPos.New(30, -20)
PlainCell = CPos.New(60, -50)

-- Where ignores-harvesting's war miner starts: two cells east of the map's ore, which covers (75, 15) to (76, 16).
MinerCell = CPos.New(78, 16)

-- Where ignores-charges' SEAL starts and, once that is gone, ignores-captures' raider: within the sensor's reach, three
-- cells from Tester's yard.
ErrandCell = CPos.New(86, 21)

-- Where spy-resets-map's spy starts: two cells east of the third sensor.
SpyCell = CPos.New(107, 5)

-- reveals-unseen's sensor, forty cells from Tester's base and from Enemy's, and its gunners five cells north of it:
-- within its reach of seven cells, and beyond its sight, which the map's rules pin at two.
UnseenSensorCell = CPos.New(40, 10)
UnseenCell = CPos.New(41, 5)
UnseenTargetCell = CPos.New(42, 5)

-- The sensor Tester builds in the first case, which the later cases watch, and two gunners whose attack orders it
-- must not show Tester, Tester's own and Friend's, which reveals-orders creates and captured-sensor watches after
-- Enemy has taken the sensor.
Sensor = nil
OwnGunner = nil
AllyGunner = nil

-- Tester may discover the far plant at any time, so the discovery trigger records it, with whether a camera of the
-- reveal stood on the plant's cell at that moment, for the case to read.
PlantSeen = false
CameraOnPlantWhenSeen = false

-- A gunner that fires only when ordered.
CreateGunner = function(owner, cell)
	return CreateHoldingFire("gunner", owner, cell)
end

-- True while the sensor shows the gunner's attack order to the sensor's owner.
Shows = function(sensor, gunner)
	for _, attacker in ipairs(sensor.RevealedAttackers) do
		if attacker == gunner then
			return true
		end
	end

	return false
end

-- Gives each attacker the order of a player's click on its target, to attack it: each attack is an { attacker, target,
-- ... } table.
OrderAttacks = function(attacks)
	for _, attack in ipairs(attacks) do
		attack[1].ClickOn(attack[2])
	end
end

-- The names of the attacks, each { attacker, target, name }, whose target is still whole.
Unfired = function(attacks)
	local names = { }
	for _, attack in ipairs(attacks) do
		if attack[2].Health == attack[2].MaxHealth then
			names[#names + 1] = attack[3]
		end
	end

	return names
end

-- True while one of the player's reveal cameras stands on the cell.
CameraOn = function(player, cell)
	for _, camera in ipairs(player.GetActorsByType(CameraType)) do
		if camera.Location == cell then
			return true
		end
	end

	return false
end

WatchForDiscovery = function()
	Trigger.OnDiscovered(HiddenPlant, function(_, discoverer)
		if discoverer == Tester then
			PlantSeen = true
			CameraOnPlantWhenSeen = CameraOn(Tester, HiddenCell)
		end
	end)
end

-- The battle lab asks for radar, which the sensor gives the Yuri side: the queue refuses the lab until Tester has built
-- and placed a sensor as a player does, and takes it after.
RunSensorUnlocksLab = function(onDone)
	local case = "sensor-unlocks-lab"
	TestMap.Look(SensorCell)
	Tester.Cash = StartingCash

	if Tester.HasPrerequisites({ "radar" }) then
		TestMap.Report(case, false, "Tester had radar before it had a sensor")
		return
	end

	TestMap.CheckRefused(Tester, "yatech", case, function()
		if not Tester.Build({ "napsis" }) then
			TestMap.Report(case, false, "the queue was busy before the sensor was tried")
			return
		end

		TestMap.WaitFor(case, function() return Tester.IsBuildingReady("napsis") end, BuildTimeout, function()
			if not Tester.PlaceBuilding("napsis", SensorCell) then
				TestMap.Report(case, false, "the sensor can't be placed at " .. tostring(SensorCell))
				return
			end

			TestMap.WaitFor(case, function() return Tester.HasPrerequisites({ "radar" }) end, GrantTimeout, function()
				Sensor = Tester.GetActorsByType("napsis")[1]
				if not Tester.Build({ "yatech" }) then
					TestMap.Report(case, false, "the queue was busy before the battle lab was tried")
					return
				end

				Trigger.AfterDelay(1, function()
					if not Tester.IsProducing("yatech") then
						TestMap.Report(case, false, "the queue refused the battle lab with a sensor standing")
						return
					end

					TestMap.Report(case, true, "the queue refused the battle lab without radar, built and placed a "
						.. "sensor, which gave radar, and then took the lab")
					onDone()
				end)
			end, "the sensor never gave Tester radar")
		end, "the sensor was never ready to place")
	end)
end

-- The sensor is the Yuri side's alone: Enemy, a Soviet player with its side's construction yard and refinery, may not
-- build one.
RunSovietRefused = function(onDone)
	local case = "soviet-refused"
	TestMap.Look(EnemyYardCell)
	Enemy.Cash = StartingCash

	TestMap.CheckRefused(Enemy, "napsis", case, function()
		TestMap.Report(case, true, "Enemy, with a refinery and a construction yard of the Soviet side, can't build a "
			.. "sensor")
		onDone()
	end)
end

-- Everybody sees where a superweapon stands, and nobody but its owner and the owner's friends any other building. A
-- gap generator hides it like the rest: the plant powers it.
RunSuperweaponShown = function(onDone)
	local case = "superweapon-shown"
	TestMap.Look(SuperweaponCell)
	if Tester.HasExplored(SuperweaponCell) then
		TestMap.Report(case, false, "Tester had seen the ground before anything stood there")
		return
	end

	Actor.Create("nairon", true, { Owner = Enemy, Location = SuperweaponCell })
	Actor.Create("napowr", true, { Owner = Enemy, Location = PlainCell })
	TestMap.WaitFor(case, function() return Tester.HasExplored(SuperweaponCell) end, LookTimeout, function()
		if Tester.HasExplored(PlainCell) then
			TestMap.Report(case, false, "Tester saw Enemy's plant too")
			return
		end

		Actor.Create("gagap", true, { Owner = Enemy, Location = SuperweaponCell + CVec.New(4, 0) })
		TestMap.WaitFor(case, function() return not Tester.HasExplored(SuperweaponCell) end, LookTimeout, function()
			TestMap.Report(case, true, "Tester saw where Enemy's iron curtain stands until a gap generator hid it, and "
				.. "not where its plant does")
			onDone()
		end, "Tester still saw where Enemy's iron curtain stands beside a gap generator")
	end, "Tester never saw where Enemy's iron curtain stands")
end

-- The sensor shows its owner the attack orders of enemy units within its reach and no others: not those of an enemy
-- beyond it, nor of an ally's or of its owner's own units within it; and a unit's no more once it is dead.
RunRevealsOrders = function(onDone)
	local case = "reveals-orders"
	TestMap.Look(SensorCell)
	local near = CreateGunner(Enemy, CPos.New(84, 16))
	local nearTarget = CreateGunner(Tester, CPos.New(85, 16))
	local far = CreateGunner(Enemy, CPos.New(93, 16))
	local farTarget = CreateGunner(Tester, CPos.New(94, 16))
	AllyGunner = CreateGunner(Friend, CPos.New(84, 13))
	local allyTarget = CreateGunner(Enemy, CPos.New(85, 13))
	OwnGunner = CreateGunner(Tester, CPos.New(83, 14))
	local ownTarget = CreateGunner(Enemy, CPos.New(82, 13))

	Trigger.AfterDelay(SettleDelay, function()
		local attacks = {
			{ near, nearTarget, "the enemy gunner within its reach" },
			{ far, farTarget, "the enemy gunner beyond its reach" },
			{ AllyGunner, allyTarget, "Friend's gunner" },
			{ OwnGunner, ownTarget, "Tester's own gunner" }
		}
		OrderAttacks(attacks)
		TestMap.Poll(DateTime.Seconds(1), FireTimeout, function() return #Unfired(attacks) == 0 end, function()
			if not Shows(Sensor, near) then
				TestMap.Report(case, false, "the sensor didn't show the attack order of the enemy gunner within its "
					.. "reach")
				return
			end

			if Shows(Sensor, far) then
				TestMap.Report(case, false, "the sensor showed the attack order of the enemy gunner beyond its reach")
				return
			end

			if Shows(Sensor, AllyGunner) then
				TestMap.Report(case, false, "the sensor showed the attack order of Friend's gunner")
				return
			end

			if Shows(Sensor, OwnGunner) then
				TestMap.Report(case, false, "the sensor showed the attack order of Tester's own gunner")
				return
			end

			near.Kill()
			TestMap.WaitFor(case, function() return not Shows(Sensor, near) end, LookTimeout, function()
				TestMap.Report(case, true, "the sensor showed the attack order of the enemy gunner within its reach, "
					.. "not those of one beyond it, of Friend's or of Tester's own, and no more once that enemy gunner "
					.. "was dead")
				onDone()
			end, "the sensor still showed the dead gunner's attack order")
		end, function()
			TestMap.Report(case, false, table.concat(Unfired(attacks), " and ") .. " never fired on its target")
		end)
	end)
end

-- The sensor shows attack orders only: an enemy hunter that takes up a target on its own has none to show, while a
-- gunner ordered to attack beside it, within the sensor's reach too, has one. Both must have fired before the look.
RunIgnoresOwnTargets = function(onDone)
	local case = "ignores-own-targets"
	TestMap.Look(SensorCell)
	local hunter = Actor.Create("hunter", true, { Owner = Enemy, Location = CPos.New(77, 12) })
	local prey = CreateGunner(Tester, CPos.New(76, 11))
	local ordered = CreateGunner(Enemy, CPos.New(79, 14))
	local target = CreateGunner(Tester, CPos.New(80, 14))
	local hunted = false
	Trigger.OnDamaged(prey, function(_, attacker)
		if attacker == hunter then
			hunted = true
		end
	end)

	Trigger.AfterDelay(SettleDelay, function()
		OrderAttacks({ { ordered, target } })
		TestMap.WaitFor(case, function()
			return hunted and target.Health < target.MaxHealth
		end, FireTimeout, function()
			if Shows(Sensor, hunter) then
				TestMap.Report(case, false, "the sensor showed the hunter, which took up its target on its own")
				return
			end

			if not Shows(Sensor, ordered) then
				TestMap.Report(case, false, "the sensor didn't show the ordered gunner's attack order")
				return
			end

			TestMap.Report(case, true, "the sensor showed the ordered gunner's attack order, "
				.. "not the hunter firing on a target it took up on its own")
			onDone()
		end, "the hunter and the ordered gunner never both fired")
	end)
end

-- A harvester's order line shares an attack's colour, but it carries out no attack. While an enemy war miner moves
-- to the ore beside the sensor and gathers a tenth of its load, the sensor never shows the miner but does show the
-- attack order of an enemy gunner nearby. The miner goes once the case is decided, so that it doesn't drive through
-- the later cases on its way to its refinery.
RunIgnoresHarvesting = function(onDone)
	local case = "ignores-harvesting"
	TestMap.Look(SensorCell)
	local miner = CreateHoldingFire("harv", Enemy, MinerCell)
	local ordered = CreateGunner(Enemy, CPos.New(77, 19))
	local target = CreateGunner(Tester, CPos.New(76, 19))
	local shown = false

	Trigger.AfterDelay(SettleDelay, function()
		OrderAttacks({ { ordered, target } })
	end)

	TestMap.Poll(1, HarvestTimeout, function()
		shown = shown or Shows(Sensor, miner)
		return miner.Fullness >= HarvestedFullness and target.Health < target.MaxHealth
	end, function()
		miner.Destroy()
		if shown then
			TestMap.Report(case, false, "the sensor showed the war miner as it harvested")
			return
		end

		if not Shows(Sensor, ordered) then
			TestMap.Report(case, false, "the sensor didn't show the ordered gunner's attack order")
			return
		end

		TestMap.Report(case, true, "the sensor showed the ordered gunner's attack order, not the war miner as it "
			.. "harvested")
		onDone()
	end, function()
		if miner.Fullness < HarvestedFullness then
			TestMap.Report(case, false, "the war miner never held a tenth of its load")
		else
			TestMap.Report(case, false, "the ordered gunner never fired")
		end
	end)
end

-- A unit sent to plant a charge on a building or to capture it goes up to its target under an order whose line shares
-- an attack's colour, but it carries out no attack: once an enemy unit has set out for Tester's yard on such an errand,
-- the sensor must not show it, while it shows the attack order of an enemy gunner nearby. The unit goes once the case
-- is decided, before it reaches the yard.
RunIgnoresErrand = function(errand, onDone)
	TestMap.Look(SensorCell)
	local unit = CreateHoldingFire(errand.Type, Enemy, ErrandCell)
	local ordered = CreateGunner(Enemy, errand.GunnerCell)
	local target = CreateGunner(Tester, errand.TargetCell)

	Trigger.AfterDelay(SettleDelay, function()
		OrderAttacks({ { ordered, target } })
		local order = unit.ClickOn(TesterYard)
		if order ~= errand.Order then
			TestMap.Report(errand.Case, false, "a click on Tester's yard gave the " .. errand.Name .. " the order "
				.. tostring(order) .. ", not the one to " .. errand.Purpose)
			return
		end

		TestMap.Poll(1, SetOutTimeout, function()
			return unit.Location ~= ErrandCell and Shows(Sensor, ordered)
		end, function()
			local shown = Shows(Sensor, unit)
			unit.Kill()
			if shown then
				TestMap.Report(errand.Case, false, "the sensor showed the " .. errand.Name .. " on its way to "
					.. errand.Purpose)
				return
			end

			TestMap.Report(errand.Case, true, "the sensor showed the ordered gunner's attack order, not the "
				.. errand.Name .. " on its way to " .. errand.Purpose)
			onDone()
		end, function()
			TestMap.Report(errand.Case, false, "the " .. errand.Name .. " never set out for the yard while the sensor "
				.. "showed the ordered gunner's attack order")
		end)
	end)
end

RunIgnoresCharges = function(onDone)
	RunIgnoresErrand({
		Case = "ignores-charges",
		Type = "ghost",
		Name = "SEAL",
		Order = "C4",
		Purpose = "plant its charge",
		GunnerCell = CPos.New(78, 20),
		TargetCell = CPos.New(78, 21)
	}, onDone)
end

RunIgnoresCaptures = function(onDone)
	RunIgnoresErrand({
		Case = "ignores-captures",
		Type = "raider",
		Name = "raider",
		Order = "CaptureActor",
		Purpose = "capture the yard",
		GunnerCell = CPos.New(86, 16),
		TargetCell = CPos.New(87, 16)
	}, onDone)
end

-- The sensor shows the attack orders of the enemy units within its reach, seen or not: a gunner under the shroud,
-- within the reach of a sensor of the case's own, attacks a neutral gunner beside it, and the sensor shows that order
-- to Tester, which never sees the attacker. The case's sensor goes once the case is decided, so that the later cases'
-- sensors are Tester's only ones.
RunRevealsUnseen = function(onDone)
	local case = "reveals-unseen"
	TestMap.Look(UnseenSensorCell)
	local sensor = Actor.Create("napsis", true, { Owner = Tester, Location = UnseenSensorCell })
	local attacker = CreateHoldingFire("unseen.gunner", Enemy, UnseenCell)
	local target = CreateHoldingFire("unseen.gunner", Creeps, UnseenTargetCell)
	local attackerSeen = false
	Trigger.OnDiscovered(attacker, function(_, discoverer)
		if discoverer == Tester then
			attackerSeen = true
		end
	end)

	Trigger.AfterDelay(SettleDelay, function()
		OrderAttacks({ { attacker, target } })
		TestMap.Poll(1, UnseenTimeout, function()
			return Shows(sensor, attacker) and target.Health < target.MaxHealth
		end, function()
			-- The engine looks for discoveries once a second: a sight of the attacker has been reported by now.
			Trigger.AfterDelay(StayDelay, function()
				sensor.Destroy()
				attacker.Destroy()
				target.Destroy()
				if attackerSeen then
					TestMap.Report(case, false, "Tester saw the enemy gunner, which the case needs unseen")
					return
				end

				TestMap.Report(case, true, "the sensor showed the attack order of an enemy gunner that Tester "
					.. "couldn't see")
				onDone()
			end)
		end, function()
			if target.Health == target.MaxHealth then
				TestMap.Report(case, false, "the enemy gunner never fired")
				return
			end

			TestMap.Report(case, false, "the sensor never showed the unseen gunner's attack order")
		end)
	end)
end

-- The sensor shows attack orders only while it has power: the case kills Tester's only plant, then builds a new one.
RunNeedsPower = function(onDone)
	local case = "needs-power"
	TestMap.Look(SensorCell)
	local attacker = CreateGunner(Enemy, CPos.New(86, 18))
	local target = CreateGunner(Tester, CPos.New(87, 18))

	Trigger.AfterDelay(SettleDelay, function()
		OrderAttacks({ { attacker, target } })
		TestMap.WaitFor(case, function() return Shows(Sensor, attacker) end, LookTimeout, function()
			TesterPlant.Kill()
			TestMap.WaitFor(case, function() return not Shows(Sensor, attacker) end, LookTimeout, function()
				Actor.Create("yapowr", true, { Owner = Tester, Location = NewPlantCell })
				TestMap.WaitFor(case, function() return Shows(Sensor, attacker) end, LookTimeout, function()
					TestMap.Report(case, true, "the sensor showed the attack order with power, not with Tester's plant "
						.. "gone, and again once a new plant stood")
					onDone()
				end, "the sensor never showed the attack order again once a new plant stood")
			end, "the sensor still showed the attack order with Tester's plant gone")
		end, "the sensor never showed the attack order while it had power")
	end)
end

-- Enemy takes Tester's sensor, which must then serve Enemy as it served Tester: radar; the attack orders of Enemy's
-- enemies, whose gunners still carry out the orders reveals-orders gave them, but not those of Enemy's own gunner; and
-- a reveal that charges afresh.
RunCapturedSensor = function(onDone)
	local case = "captured-sensor"
	TestMap.Look(SensorCell)
	local own = CreateGunner(Enemy, CPos.New(86, 14))
	local target = CreateGunner(Tester, CPos.New(87, 14))

	Trigger.AfterDelay(SettleDelay, function()
		OrderAttacks({ { own, target } })
		Sensor.Owner = Enemy

		Trigger.AfterDelay(SettleDelay, function()
			if Tester.HasPrerequisites({ "radar" }) then
				TestMap.Report(case, false, "Tester kept radar after losing its sensor")
				return
			end

			if not Enemy.HasPrerequisites({ "radar" }) then
				TestMap.Report(case, false, "Enemy got no radar with the sensor")
				return
			end

			if Enemy.IsSupportPowerReady(RevealOrder) then
				TestMap.Report(case, false, "Enemy's reveal was ready at once rather than charging afresh")
				return
			end

			local shown = function() return Shows(Sensor, OwnGunner) and Shows(Sensor, AllyGunner) end
			TestMap.WaitFor(case, shown, LookTimeout, function()
				if Shows(Sensor, own) then
					TestMap.Report(case, false, "the taken sensor showed Enemy its own gunner's attack order")
					return
				end

				TestMap.WhenPowerReady(Enemy, RevealOrder, case, function()
					TestMap.Report(case, true, "the taken sensor gave Enemy radar and showed it the attack orders of "
						.. "Tester's and Friend's gunners, not of its own, and its reveal charged afresh for Enemy")
					onDone()
				end)
			end, "the taken sensor never showed Enemy the attack orders of Tester's and Friend's gunners")
		end)
	end)
end

-- The reveal's camera is an actor of its own, which the power leaves at its target for the power's time: killing the
-- sensor that called it, Tester's only one, which takes the power away, leaves the camera standing.
RunRevealOutlivesSensor = function(onDone)
	local case = "reveal-outlives-sensor"
	TestMap.Look(OutlivesCell)
	local sensor = Actor.Create("napsis", true, { Owner = Tester, Location = SecondSensorCell })

	TestMap.WhenPowerReady(Tester, RevealOrder, case, function()
		Tester.OrderSupportPower(RevealOrder, OutlivesCell)
		TestMap.WaitFor(case, function() return CameraOn(Tester, OutlivesCell) end, LookTimeout, function()
			sensor.Kill()
			Trigger.AfterDelay(StayDelay, function()
				if not CameraOn(Tester, OutlivesCell) then
					TestMap.Report(case, false, "the reveal's camera went with the sensor")
					return
				end

				local gone = function() return not CameraOn(Tester, OutlivesCell) end
				TestMap.WaitFor(case, gone, CameraTimeout, function()
					TestMap.Report(case, true, "the reveal's camera stood its time after the sensor that called it "
						.. "died, and then went")
					onDone()
				end, "the reveal's camera never went")
			end)
		end, "no camera of the reveal stood where it was aimed")
	end)
end

-- The far plant stands where nothing of Tester's sees: only the reveal, aimed at it from a third sensor, lets Tester
-- discover it, and the discovery must come while the reveal's camera stands on the plant's cell.
RunRevealLiftsShroud = function(onDone)
	local case = "reveal-lifts-shroud"
	TestMap.Look(HiddenCell)
	if PlantSeen then
		TestMap.Report(case, false, "Tester saw the far plant before the reveal")
		return
	end

	Actor.Create("napsis", true, { Owner = Tester, Location = ThirdSensorCell })
	TestMap.WhenPowerReady(Tester, RevealOrder, case, function()
		Tester.OrderSupportPower(RevealOrder, HiddenCell)
		TestMap.WaitFor(case, function() return PlantSeen end, RevealTimeout, function()
			if not CameraOnPlantWhenSeen then
				TestMap.Report(case, false, "Tester saw the far plant with no camera of the reveal on its cell")
				return
			end

			local gone = function() return not CameraOn(Tester, HiddenCell) end
			TestMap.WaitFor(case, gone, CameraTimeout, function()
				TestMap.Report(case, true, "the reveal let Tester see the far plant, with its camera on the plant's "
					.. "cell, and the camera went")
				onDone()
			end, "the reveal's camera never went")
		end, "Tester never saw the far plant after the reveal")
	end)
end

-- A spy who enters the sensor resets its owner's map, as one who enters the Soviet radar tower does: Tester loses the
-- ground it has explored but doesn't see, such as where reveal-outlives-sensor's camera stood, and Enemy gains it.
RunSpyResetsMap = function(onDone)
	local case = "spy-resets-map"
	TestMap.Look(ThirdSensorCell)
	local spy = Actor.Create("spy", true, { Owner = Enemy, Location = SpyCell })

	Trigger.AfterDelay(SettleDelay, function()
		if not Tester.HasExplored(OutlivesCell) or Enemy.HasExplored(OutlivesCell) then
			TestMap.Report(case, false, "the ground of the second sensor's reveal isn't explored by Tester alone")
			return
		end

		spy.Infiltrate(Tester.GetActorsByType("napsis")[1])
		TestMap.WaitFor(case, function() return not Tester.HasExplored(OutlivesCell) end, SpyTimeout, function()
			if not Enemy.HasExplored(OutlivesCell) then
				TestMap.Report(case, false, "Enemy didn't gain the ground that Tester had explored")
				return
			end

			TestMap.Report(case, true, "the spy who entered the sensor took from Tester the ground it had explored "
				.. "and no longer saw, and showed it to Enemy")
			onDone()
		end, "Tester kept the ground it had explored long after the spy had set out for its sensor")
	end)
end

WorldLoaded = function()
	TestMap.Start("psychic-reveal", {
		"sensor-unlocks-lab",
		"soviet-refused",
		"superweapon-shown",
		"reveals-orders",
		"ignores-own-targets",
		"ignores-harvesting",
		"ignores-charges",
		"ignores-captures",
		"reveals-unseen",
		"needs-power",
		"captured-sensor",
		"reveal-outlives-sensor",
		"reveal-lifts-shroud",
		"spy-resets-map"
	})
	WatchForDiscovery()

	-- A queue takes no order in the first tick, so the cases start after SettleDelay.
	Trigger.AfterDelay(SettleDelay, function()
		TestMap.RunInTurn({
			RunSensorUnlocksLab,
			RunSovietRefused,
			RunSuperweaponShown,
			RunRevealsOrders,
			RunIgnoresOwnTargets,
			RunIgnoresHarvesting,
			RunIgnoresCharges,
			RunIgnoresCaptures,
			RunRevealsUnseen,
			RunNeedsPower,
			RunCapturedSensor,
			RunRevealOutlivesSensor,
			RunRevealLiftsShroud,
			RunSpyResetsMap
		})
	end)
end
