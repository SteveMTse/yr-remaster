--[[
   Regression test for the floating disc's drain (disk, docs/design/disc-drain.md): a disc ordered to attack a
   drainable building hovers over it and drains it, putting its owner out of power, taking his money for the disc's
   owner or leaving the building itself without power, and lets go when the disc dies or changes hands, or the building
   does.

   It plays itself. Run
     tools/testmaps/run_test_map.py disc-drain
   which starts the game on this map and prints the "TEST disc-drain" lines of the lua log.
   Tester owns the discs, Enemy the buildings they drain, and Friend, Tester's ally, the rest, unless a case says
   otherwise. Each case has a building of its own, which the map places, and its lane around it: its disc starts three
   cells west of the building's corner cell and flies over the building to drain it. Every unit holds its fire, so a
   disc fires only when ordered. The cases, in the order they run:
     drains-power                a disc drains a power plant, and its owner's power goes out;
     drains-money                a disc drains a refinery, and its owner pays the disc's;
     laser-spares-drainable      the disc's laser spares the building it drains;
     laser-hits-others           the laser burns a tank, and a building no drain takes from;
     beside-drains-nothing       a drain that hits a building from beside it takes nothing;
     yard-drains                 a disc that stops over the part of a building units drive over drains it;
     two-discs-two-drains        two discs on one refinery are each paid;
     poor-owner-pays-what-it-has an owner with less than a payment pays what he has;
     outage-ends-after-drain     the outage lasts while the disc drains, and ends within a window of its last shot;
     disc-death-stops-drain      once the disc dies, no more money moves, and the outage ends within a window;
     controlled-disc-lets-go     a disc Yuri takes lets go of the refinery;
     captured-building-lets-go   a refinery an engineer takes lets go of the disc, and its next drain is its new
                                 owner's to pay;
     spy-outage-kept             a spy's longer outage runs its course while a disc drains the plant;
     frozen-plant-not-drained    a plant a temporal beam holds can't be drained;
     ally-plant-left-alone       a disc drains an ally's plant only when forced to;
     money-and-power             a building drained for both gives both;
     frozen-mid-drain-lets-go    a refinery a temporal beam takes hold of mid-drain pays nothing more;
     defence-goes-dark           a drained Tesla coil stops striking, and strikes again once the disc lets it go;
     group-keeps-coil-dark       five discs over a coil of one cell all stay over it, and it never strikes;
     one-charger-coil-dark       a drained Tesla coil that one trooper charges strikes nothing;
     charged-coil-strikes-on     a Tesla coil that two troopers charge strikes on while a disc drains it.
   Each case runs after the last, and its verdict starts the next once every outage has ended, so a failed case stops
   the later ones. The camera looks at each case's building as it starts, so a run can also be watched.

   The map's rules and weapons fix the numbers the cases count on: what a building pays and how often, the drain's
   reload, which gives its window, the laser's reach and damage, the health and armour of what it burns, and the coil's
   reach, damage and the time it takes to charge.
]]

-- luacheck: read globals DrainsPowerPlant DrainsMoneyRefinery LaserSparesRefinery BesideRefinery
-- luacheck: read globals TwoDiscsRefinery PoorRefinery DiscDeathRefinery ControlledRefinery CapturedRefinery
-- luacheck: read globals SpyOutageRefinery OutageEndsPlant FrozenPlant AllyPlant MoneyAndPowerBarracks
-- luacheck: read globals FrozenRefinery YardDepot DarkCoil

Tester = Player.GetPlayer("Tester")
Friend = Player.GetPlayer("Friend")
Enemy = Player.GetPlayer("Enemy")

-- Where a lane's disc starts: three cells west of its building's corner cell, beyond the drain's reach.
DiscOffset = CVec.New(-3, 0)

-- Where the coil's cases create their tank, in the coil's reach and out of the disc's way.
TankOffset = CVec.New(2, 1)

-- Where the two troopers that charge the coil stand, within their charge's reach of it and clear of the tank.
TrooperOffsets = { CVec.New(-1, 1), CVec.New(1, -1) }

-- Where laser-hits-others creates its gun, which the map can't place holding its fire.
LaserLane = CPos.New(80, 8)

-- What a refinery's owner pays a disc's owner, every CashInterval ticks of the disc's hold.
CashAmount = 35
CashInterval = 15

-- Each drain shot holds the building for Window ticks: twice the drain's reload.
DrainReload = 20
Window = 2 * DrainReload

-- What Enemy has at the start of a case that counts his money, with no ore stored, so that a drain takes it from his
-- cash alone.
StartCash = 5000

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second after
-- it places them.
SettleDelay = DateTime.Seconds(1)

-- A disc takes off, flies the few cells over its building and drains it within this time, so a drain that hasn't come
-- by then isn't coming.
DrainTimeout = DateTime.Seconds(10)

-- With the disc in place: long enough for a drain that would take money or power to have taken it several times over,
-- and for a coil with power to have struck.
HoldDelay = DateTime.Seconds(4)

-- Long enough for the troopers to start charging the coil before the disc comes.
ChargeDelay = DateTime.Seconds(3)

-- Every outage has ended by then: a drain's a window after its last shot, a spy's when its time runs out.
OutageTimeout = DateTime.Seconds(20)

-- Creates a disc of Tester's at the building's lane, holding its fire.
CreateDisc = function(building)
	return CreateHoldingFire("disk", Tester, building.Location + DiscOffset)
end

-- True while the player is out of power: an outage stops every plant he has.
IsOut = function(player)
	return player.PowerProvided == 0
end

-- Gives the player the cash and no stored ore, so that what a drain takes shows in his cash alone.
SetCash = function(player, cash)
	player.Cash = cash
	player.Resources = 0
end

-- Calls onOut on the tick the player is first seen out of power, looking every tick; fails the case if he isn't
-- within DrainTimeout.
WhenOut = function(case, player, onOut)
	TestMap.Poll(1, DrainTimeout, function() return IsOut(player) end, onOut, function()
		TestMap.Report(case, false, "the drain never put " .. player.Name .. " out of power")
	end)
end

-- Calls onPaid once Tester has gained at least the amount since he had from, looking every tick; fails the case if he
-- hasn't within DrainTimeout.
WhenPaid = function(case, from, amount, onPaid)
	TestMap.Poll(1, DrainTimeout, function() return Tester.Cash - from >= amount end, onPaid, function()
		TestMap.Report(case, false, "Tester gained " .. Tester.Cash - from .. " of the " .. amount .. " the drain owed him")
	end)
end

-- Takes the case's units off the map, then reports the case passed once every outage has ended, so that the next case
-- starts with power on. The buildings stay, so that Enemy and Friend keep their plants.
Pass = function(case, detail, units, onDone)
	Utils.Do(units, Remove)

	TestMap.Poll(1, OutageTimeout, function() return not IsOut(Enemy) and not IsOut(Friend) end, function()
		TestMap.Report(case, true, detail)
		onDone()
	end, function()
		local out = IsOut(Enemy) and Enemy or Friend
		TestMap.Report(case, false, "an outage never ended after the case: " .. out.Name .. " was still out of power")
	end)
end

-- The cases follow, in the order they run.

-- A disc ordered to attack a power plant flies over it and drains it, and its owner's power goes out.
RunDrainsPower = function(onDone)
	local case = "drains-power"
	local plant = DrainsPowerPlant
	TestMap.Look(plant.Location)

	local disc = CreateDisc(plant)
	Trigger.AfterDelay(SettleDelay, function()
		if IsOut(Enemy) or IsOut(Friend) then
			local out = IsOut(Enemy) and Enemy or Friend
			TestMap.Report(case, false, out.Name .. " was out of power before the disc drained a plant")
			return
		end

		disc.Attack(plant, true, false)
		WhenOut(case, Enemy, function()
			Pass(case, "drained, the plant put Enemy out of power", { disc }, onDone)
		end)
	end)
end

-- A disc that drains a refinery moves money from its owner to the disc's, a payment at a time: what one loses, the
-- other gains.
RunDrainsMoney = function(onDone)
	local case = "drains-money"
	local refinery = DrainsMoneyRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateDisc(refinery)
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local from = Tester.Cash
		disc.Attack(refinery, true, false)
		WhenPaid(case, from, 2 * CashAmount, function()
			local gained = Tester.Cash - from
			local paid = StartCash - Enemy.Cash
			if paid ~= gained then
				TestMap.Report(case, false, "Enemy paid " .. paid .. " where Tester gained " .. gained)
				return
			end

			if gained % CashAmount ~= 0 then
				TestMap.Report(case, false, "Tester gained " .. gained .. ", not whole payments of " .. CashAmount)
				return
			end

			Pass(case, "drained, the refinery's owner paid the disc's " .. CashAmount .. " at a time", { disc }, onDone)
		end)
	end)
end

-- The disc's laser spares the building it drains: a building a drain can take from is no target for it.
RunLaserSparesDrainable = function(onDone)
	local case = "laser-spares-drainable"
	local refinery = LaserSparesRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateDisc(refinery)
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local from = Tester.Cash
		disc.Attack(refinery, true, false)
		WhenPaid(case, from, 3 * CashAmount, function()
			if refinery.Health < refinery.MaxHealth then
				TestMap.Report(case, false, "the laser burned the refinery the disc drained")
				return
			end

			Pass(case, "the disc drained the refinery, and its laser left it whole", { disc }, onDone)
		end)
	end)
end

-- The laser burns what the drain can't take from: a tank, and a building no drain takes from.
RunLaserHitsOthers = function(onDone)
	local case = "laser-hits-others"
	-- Created holding its fire, whatever the game's files let it shoot, so that it shoots no disc.
	local gun = CreateHoldingFire("nalasr", Enemy, LaserLane)
	TestMap.Look(gun.Location)

	local disc = CreateDisc(gun)
	local tank = CreateHoldingFire("htnk", Enemy, gun.Location + CVec.New(1, 4))
	Trigger.AfterDelay(SettleDelay, function()
		disc.Attack(tank, true, false)
		TestMap.WaitFor(case, function() return tank.Health < tank.MaxHealth end, DrainTimeout, function()
			-- An attack the script orders waits behind the one under way, which lasts while the tank lives.
			disc.Stop()
			disc.Attack(gun, true, false)
			TestMap.WaitFor(case, function() return gun.Health < gun.MaxHealth end, DrainTimeout, function()
				Pass(case, "the laser burned the tank, and the building no drain takes from", { disc, tank }, onDone)
			end, "the laser never burned the building no drain takes from")
		end, "the laser never burned the tank")
	end)
end

-- A drain that hits a building from beside it takes nothing: a disc drains only from over the building.
RunBesideDrainsNothing = function(onDone)
	local case = "beside-drains-nothing"
	local refinery = BesideRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateHoldingFire("disk.reach", Tester, refinery.Location + CVec.New(-2, 0))
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local from = Tester.Cash
		disc.Attack(refinery, false, false)
		TestMap.WaitFor(case, function() return refinery.Health < refinery.MaxHealth end, DrainTimeout, function()
			Trigger.AfterDelay(HoldDelay, function()
				if Tester.Cash ~= from or Enemy.Cash ~= StartCash then
					TestMap.Report(case, false, "the disc drained the refinery from beside it")
					return
				end

				Pass(case, "the drain hit the refinery from beside it, and took nothing", { disc }, onDone)
			end)
		end, "the drain never hit the refinery from beside it")
	end)
end

-- A disc stops as soon as it is in reach of the building, and units drive over most of a service depot: one that comes
-- from the east stops over the depot's yard, and drains the depot from there.
RunYardDrains = function(onDone)
	local case = "yard-drains"
	local depot = YardDepot
	TestMap.Look(depot.Location)

	local disc = CreateHoldingFire("disk", Tester, depot.Location + CVec.New(7, 1))
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local from = Tester.Cash
		disc.Attack(depot, true, false)
		WhenPaid(case, from, CashAmount, function()
			if disc.Location.X <= depot.Location.X then
				TestMap.Report(case, false, "the disc drained the depot from over its western column, not its yard")
				return
			end

			Pass(case, "the disc drained the depot from over its yard", { disc }, onDone)
		end)
	end)
end

-- Each disc that drains a refinery holds it on its own: two discs draw twice the payments one does. The limits lie
-- halfway between the 6 payments one disc draws, the 12 of two, and the 18 of three.
RunTwoDiscsTwoDrains = function(onDone)
	local case = "two-discs-two-drains"
	local refinery = TwoDiscsRefinery
	TestMap.Look(refinery.Location)

	local first = CreateDisc(refinery)
	local second = CreateHoldingFire("disk", Tester, refinery.Location + CVec.New(0, -3))
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local start = Tester.Cash
		first.Attack(refinery, true, false)
		second.Attack(refinery, true, false)
		WhenPaid(case, start, CashAmount, function()
			local from = Tester.Cash
			local span = 6 * CashInterval
			Trigger.AfterDelay(span, function()
				local payments = math.floor((Tester.Cash - from) / CashAmount)
				local drew = "two discs drew " .. payments .. " payments in " .. span .. " ticks"
				if payments < 9 or payments > 15 then
					TestMap.Report(case, false, drew .. ", where each of two draws 6")
					return
				end

				Pass(case, drew .. ", each its own", { first, second }, onDone)
			end)
		end)
	end)
end

-- An owner with less than a payment pays what he has: a drain never takes more than his cash and stored ore.
RunPoorOwnerPaysWhatItHas = function(onDone)
	local case = "poor-owner-pays-what-it-has"
	local refinery = PoorRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateDisc(refinery)
	local poorCash = 20 -- Less than a payment.
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, poorCash)
		local from = Tester.Cash
		disc.Attack(refinery, true, false)
		TestMap.Poll(1, DrainTimeout, function() return Enemy.Cash == 0 end, function()
			Trigger.AfterDelay(HoldDelay, function()
				local gained = Tester.Cash - from
				if gained ~= poorCash then
					TestMap.Report(case, false, "Tester gained " .. gained .. " from an owner who had " .. poorCash)
					return
				end

				Pass(case, "an owner with less than a payment paid what he had, " .. poorCash, { disc }, onDone)
			end)
		end, function()
			TestMap.Report(case, false, "Enemy still had " .. Enemy.Cash .. " after the drain")
		end)
	end)
end

-- Each drain shot puts the plant's owner out of power for a window, so the outage lasts while the disc drains, and
-- ends within a window of its last shot.
RunOutageEndsAfterDrain = function(onDone)
	local case = "outage-ends-after-drain"
	local plant = OutageEndsPlant
	TestMap.Look(plant.Location)

	local disc = CreateDisc(plant)
	Trigger.AfterDelay(SettleDelay, function()
		disc.Attack(plant, true, false)
		WhenOut(case, Enemy, function()
			TestMap.Poll(1, 3 * Window, function() return not IsOut(Enemy) end, function()
				TestMap.Report(case, false, "Enemy's power came back while the disc drained")
			end, function()
				disc.Stop()
				local stopped = DateTime.GameTime

				TestMap.Poll(1, Window + 5, function() return not IsOut(Enemy) end, function()
					local ended = DateTime.GameTime - stopped
					Pass(case, "the outage lasted while the disc drained, and ended " .. ended .. " ticks after it stopped",
						{ disc }, onDone)
				end, function()
					TestMap.Report(case, false, "Enemy's power stayed out over a window after the drain stopped")
				end)
			end)
		end)
	end)
end

-- A drain lets go the moment its disc dies: no money moves after, and the outage ends within the window of its
-- last shot.
RunDiscDeathStopsDrain = function(onDone)
	local case = "disc-death-stops-drain"
	local refinery = DiscDeathRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateDisc(refinery)
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local from = Tester.Cash
		disc.Attack(refinery, true, false)
		WhenPaid(case, from, CashAmount, function()
			if not IsOut(Enemy) then
				TestMap.Report(case, false, "the drain took money and left Enemy's power on")
				return
			end

			disc.Kill()
			local cash = Tester.Cash
			TestMap.Poll(1, Window + 5, function() return not IsOut(Enemy) end, function()
				Trigger.AfterDelay(HoldDelay, function()
					if Tester.Cash ~= cash then
						TestMap.Report(case, false, "Tester was paid after his disc died")
						return
					end

					Pass(case, "once the disc died, no more money moved, and the outage ended within a window", {}, onDone)
				end)
			end, function()
				TestMap.Report(case, false, "Enemy's power stayed out over a window after the disc died")
			end)
		end)
	end)
end

-- A disc that changes hands lets go of the building it drains. Tester's disc drains a refinery of Friend's, his ally,
-- as a forced attack does, so that once Yuri takes it for Enemy, a hold that outlived the change would make Friend pay
-- Enemy; a refinery of Enemy's would pay its own owner, which no one could see.
RunControlledDiscLetsGo = function(onDone)
	local case = "controlled-disc-lets-go"
	local refinery = ControlledRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateDisc(refinery)
	local yuri = CreateHoldingFire("yuri", Enemy, refinery.Location + CVec.New(1, 4))
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Friend, StartCash)
		local from = Tester.Cash
		disc.Attack(refinery, true, true)
		WhenPaid(case, from, CashAmount, function()
			yuri.Attack(disc, true, true)
			TestMap.Poll(1, DrainTimeout, function() return disc.Owner == Enemy end, function()
				local cash = Friend.Cash
				Trigger.AfterDelay(HoldDelay, function()
					if Friend.Cash ~= cash then
						TestMap.Report(case, false, "Friend paid " .. cash - Friend.Cash .. " for the disc Yuri took")
						return
					end

					Pass(case, "taken by Yuri, the disc let the refinery go", { disc, yuri }, onDone)
				end)
			end, function()
				TestMap.Report(case, false, "Yuri never took the disc")
			end)
		end)
	end)
end

-- A building that changes hands lets every disc go: once an engineer takes the refinery, nobody pays for it. Drained
-- again, it is its new owner who pays, not its old one.
RunCapturedBuildingLetsGo = function(onDone)
	local case = "captured-building-lets-go"
	local refinery = CapturedRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateDisc(refinery)
	local engineer = CreateHoldingFire("engineer", Friend, refinery.Location + CVec.New(0, -2))
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		SetCash(Friend, StartCash)
		local from = Tester.Cash
		disc.Attack(refinery, true, false)
		WhenPaid(case, from, CashAmount, function()
			engineer.Capture(refinery)
			TestMap.Poll(1, DrainTimeout, function() return refinery.Owner == Friend end, function()
				local cash = Tester.Cash
				local friendCash = Friend.Cash
				Trigger.AfterDelay(HoldDelay, function()
					if Tester.Cash ~= cash then
						TestMap.Report(case, false, "the disc still drained the refinery Friend took")
						return
					end

					if Friend.Cash ~= friendCash then
						TestMap.Report(case, false, "Friend paid for the refinery he took")
						return
					end

					-- Forced, as the refinery is now an ally's.
					local enemyCash = Enemy.Cash
					disc.Stop()
					disc.Attack(refinery, true, true)
					WhenPaid(case, cash, CashAmount, function()
						if Enemy.Cash ~= enemyCash then
							TestMap.Report(case, false, "drained again, the refinery Friend took was paid for by Enemy")
							return
						end

						if Friend.Cash >= friendCash then
							TestMap.Report(case, false, "drained again, the refinery Friend took cost him nothing")
							return
						end

						Pass(case, "taken by Friend's engineer, the refinery let the disc go, and Friend paid its next drain",
							{ disc, engineer }, onDone)
					end)
				end)
			end, function()
				TestMap.Report(case, false, "the engineer never took the refinery")
			end)
		end)
	end)
end

-- A spy's longer outage runs its course: a drain shot puts the owner out for a window only when less is left.
RunSpyOutageKept = function(onDone)
	local case = "spy-outage-kept"
	local refinery = SpyOutageRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateDisc(refinery)
	local spyOutage = 500 -- A spy's outage, far longer than the drain's window.
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local from = Tester.Cash
		Enemy.TriggerPowerOutage(spyOutage)
		local sabotaged = DateTime.GameTime
		disc.Attack(refinery, true, false)
		WhenPaid(case, from, 3 * CashAmount, function()
			Remove(disc)
			local check = sabotaged + spyOutage - 10
			if DateTime.GameTime >= check then
				TestMap.Report(case, false, "the disc took too long to drain to show anything")
				return
			end

			Trigger.AfterDelay(check - DateTime.GameTime, function()
				if not IsOut(Enemy) then
					TestMap.Report(case, false, "the drain cut the spy's outage short")
					return
				end

				TestMap.Poll(1, 20, function() return not IsOut(Enemy) end, function()
					Pass(case, "a spy's longer outage ran its course while the disc drained", {}, onDone)
				end, function()
					TestMap.Report(case, false, "the spy's outage outlasted its time")
				end)
			end)
		end)
	end)
end

-- A plant a temporal beam holds can't be drained: no weapon can target it. Let go, it can, which shows the disc was
-- in reach.
RunFrozenPlantNotDrained = function(onDone)
	local case = "frozen-plant-not-drained"
	local plant = FrozenPlant
	TestMap.Look(plant.Location)

	local disc = CreateDisc(plant)
	Trigger.AfterDelay(SettleDelay, function()
		-- Held as a temporal beam holds it: the order below finds no target, and the game's log says so.
		local hold = plant.GrantCondition("chronodisable")
		disc.Attack(plant, true, false)
		Trigger.AfterDelay(DrainTimeout, function()
			if IsOut(Enemy) then
				TestMap.Report(case, false, "the drain took the power of a plant a temporal beam held")
				return
			end

			plant.RevokeCondition(hold)
			disc.Attack(plant, true, false)
			WhenOut(case, Enemy, function()
				Pass(case, "held, the plant couldn't be drained, and let go, it could", { disc }, onDone)
			end)
		end)
	end)
end

-- A disc drains an ally's plant only when forced to: its drain, like a weapon, takes an ally for a target only on a
-- forced order.
RunAllyPlantLeftAlone = function(onDone)
	local case = "ally-plant-left-alone"
	local plant = AllyPlant
	TestMap.Look(plant.Location)

	local disc = CreateDisc(plant)
	Trigger.AfterDelay(SettleDelay, function()
		if IsOut(Friend) then
			TestMap.Report(case, false, "Friend was out of power before the disc came")
			return
		end

		disc.Attack(plant, true, false)
		Trigger.AfterDelay(DrainTimeout, function()
			if IsOut(Friend) then
				TestMap.Report(case, false, "the disc drained an ally's plant unforced")
				return
			end

			-- In place of the unforced attack, which may still be under way: an attack the script orders waits
			-- behind it.
			disc.Stop()
			disc.Attack(plant, true, true)
			WhenOut(case, Friend, function()
				Pass(case, "the disc left an ally's plant alone until forced to drain it", { disc }, onDone)
			end)
		end)
	end)
end

-- A building drained for both money and power gives both: the map's barracks pays as its refineries do, and puts its
-- owner out of power as his plants do.
RunMoneyAndPower = function(onDone)
	local case = "money-and-power"
	local barracks = MoneyAndPowerBarracks
	TestMap.Look(barracks.Location)

	local disc = CreateDisc(barracks)
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local from = Tester.Cash

		disc.Attack(barracks, true, false)
		WhenOut(case, Enemy, function()
			WhenPaid(case, from, CashAmount, function()
				Pass(case, "drained for both, the barracks put Enemy out of power and paid Tester", { disc }, onDone)
			end)
		end)
	end)
end

-- A refinery that a temporal beam takes hold of while a disc drains it pays nothing more: the drain lets it go at once,
-- though the window of the disc's last shot would have run on, and a held refinery is no target for another shot.
RunFrozenMidDrainLetsGo = function(onDone)
	local case = "frozen-mid-drain-lets-go"
	local refinery = FrozenRefinery
	TestMap.Look(refinery.Location)

	local disc = CreateDisc(refinery)
	Trigger.AfterDelay(SettleDelay, function()
		SetCash(Enemy, StartCash)
		local from = Tester.Cash
		disc.Attack(refinery, true, false)
		WhenPaid(case, from, CashAmount, function()
			-- Held as a temporal beam holds it.
			local hold = refinery.GrantCondition("chronodisable")
			local cash = Tester.Cash

			-- A hold that outlived the beam would pay at least once more within a window of the disc's last shot.
			Trigger.AfterDelay(Window + CashInterval, function()
				if Tester.Cash ~= cash then
					TestMap.Report(case, false, "Tester was paid by a refinery a temporal beam held")
					return
				end

				refinery.RevokeCondition(hold)
				Pass(case, "held mid-drain, the refinery paid nothing more", { disc }, onDone)
			end)
		end)
	end)
end

-- Orders the disc to drain the coil, and calls onDrained once it has held the coil for a window: the first hit of a
-- drain comes within its reload of the disc's reaching its building. Fails the case if the disc never reaches it.
WhenCoilDrained = function(case, disc, coil, onDrained)
	disc.Attack(coil, true, false)
	TestMap.Poll(1, DrainTimeout, function() return disc.Location == coil.Location end, function()
		Trigger.AfterDelay(Window, onDrained)
	end, function()
		TestMap.Report(case, false, "the disc never reached the coil")
	end)
end

-- True once the coil has struck the tank since it was last whole.
IsStruck = function(tank)
	return tank.Health < tank.MaxHealth
end

-- A drained building that gives neither money nor power goes without power itself: the coil, which strikes the tank
-- beside it until the disc comes, stops for as long as the disc drains it, and strikes again once the disc lets go.
RunDefenceGoesDark = function(onDone)
	local case = "defence-goes-dark"
	local coil = DarkCoil
	TestMap.Look(coil.Location)

	local disc = CreateDisc(coil)
	local tank = CreateHoldingFire("htnk", Tester, coil.Location + TankOffset)
	TestMap.Poll(1, DrainTimeout, function() return IsStruck(tank) end, function()
		WhenCoilDrained(case, disc, coil, function()
			tank.Health = tank.MaxHealth
			Trigger.AfterDelay(HoldDelay, function()
				if IsStruck(tank) then
					TestMap.Report(case, false, "the coil struck the tank while the disc drained it")
					return
				end

				disc.Stop()
				TestMap.Poll(1, DrainTimeout, function() return IsStruck(tank) end, function()
					Pass(case, "drained, the coil stopped striking, and struck again once the disc let it go", { disc, tank },
						onDone)
				end, function()
					TestMap.Report(case, false, "the coil never struck again after the drain")
				end)
			end)
		end)
	end, function()
		TestMap.Report(case, false, "the coil never struck the tank")
	end)
end

-- Aircraft push each other apart, yet the discs of a group that drains the smallest of buildings all stay over it.
RunGroupKeepsCoilDark = function(onDone)
	local case = "group-keeps-coil-dark"
	local coil = DarkCoil
	TestMap.Look(coil.Location)

	local discs = { }
	for row = -2, 2 do
		discs[#discs + 1] = CreateHoldingFire("disk", Tester, coil.Location + CVec.New(-3, row))
	end

	local function CountOver()
		return #Utils.Where(discs, function(disc) return disc.Location == coil.Location end)
	end

	local tank = CreateHoldingFire("htnk", Tester, coil.Location + TankOffset)
	Trigger.AfterDelay(SettleDelay, function()
		Utils.Do(discs, function(disc) disc.Attack(coil, true, false) end)
		local most = 0
		TestMap.Poll(1, DrainTimeout, function()
			most = math.max(most, CountOver())
			return most == #discs
		end, function()
			-- Until each has fired its first shot.
			Trigger.AfterDelay(Window, function()
				tank.Health = tank.MaxHealth
				TestMap.Poll(1, HoldDelay, function() return IsStruck(tank) or CountOver() < #discs end, function()
					TestMap.Report(case, false, IsStruck(tank) and "the coil struck the tank while the discs drained it"
						or "only " .. CountOver() .. " of the " .. #discs .. " discs stayed over the coil")
				end, function()
					discs[#discs + 1] = tank
					Pass(case, "five discs stayed over the coil, and it never struck", discs, onDone)
				end)
			end)
		end, function()
			TestMap.Report(case, false, "of " .. #discs .. " discs, at most " .. most .. " were over the coil at a time")
		end)
	end)
end

-- The coil's owner's Tesla troopers, as many as asked, each set to charge it.
CreateChargers = function(coil, count)
	local troopers = { }
	for i = 1, count do
		troopers[i] = Actor.Create("shk", true, { Owner = coil.Owner, Location = coil.Location + TrooperOffsets[i] })
		troopers[i].Attack(coil, true, false)
	end

	return troopers
end

-- One Tesla trooper doesn't keep a drained coil working (D-154): charged by it, the coil strikes nothing while the
-- disc drains it.
RunOneChargerCoilDark = function(onDone)
	local case = "one-charger-coil-dark"
	local coil = DarkCoil
	TestMap.Look(coil.Location)

	local troopers = CreateChargers(coil, 1)
	local disc = CreateDisc(coil)
	local tank = CreateHoldingFire("htnk", Tester, coil.Location + TankOffset)
	Trigger.AfterDelay(ChargeDelay, function()
		WhenCoilDrained(case, disc, coil, function()
			tank.Health = tank.MaxHealth
			Trigger.AfterDelay(HoldDelay, function()
				if IsStruck(tank) then
					TestMap.Report(case, false, "one trooper kept a drained coil striking")
					return
				end

				if not coil.Owner.HasPrerequisites({ "test-coil-charged" }) then
					TestMap.Report(case, false, "the trooper never charged the coil")
					return
				end

				Pass(case, "charged by one trooper, the drained coil struck nothing", { disc, tank, troopers[1] }, onDone)
			end)
		end)
	end)
end

-- Two Tesla troopers keep a coil working without power, its base's or its own (D-154): charged by them, the coil
-- strikes on while the disc drains it.
RunChargedCoilStrikesOn = function(onDone)
	local case = "charged-coil-strikes-on"
	local coil = DarkCoil
	TestMap.Look(coil.Location)

	local troopers = CreateChargers(coil, 2)
	local disc = CreateDisc(coil)
	local tank = CreateHoldingFire("htnk", Tester, coil.Location + TankOffset)
	Trigger.AfterDelay(ChargeDelay, function()
		WhenCoilDrained(case, disc, coil, function()
			tank.Health = tank.MaxHealth
			TestMap.Poll(1, HoldDelay, function() return IsStruck(tank) end, function()
				Pass(case, "charged by two troopers, the coil struck the tank while the disc drained it",
					{ disc, tank, troopers[1], troopers[2] }, onDone)
			end, function()
				TestMap.Report(case, false, "the drain stopped a coil that two troopers charge")
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("disc-drain", { "drains-power", "drains-money", "laser-spares-drainable", "laser-hits-others",
		"beside-drains-nothing", "yard-drains", "two-discs-two-drains", "poor-owner-pays-what-it-has",
		"outage-ends-after-drain", "disc-death-stops-drain", "controlled-disc-lets-go", "captured-building-lets-go",
		"spy-outage-kept", "frozen-plant-not-drained", "ally-plant-left-alone", "money-and-power",
		"frozen-mid-drain-lets-go", "defence-goes-dark", "group-keeps-coil-dark", "one-charger-coil-dark",
		"charged-coil-strikes-on" })
	TestMap.RunInTurn({ RunDrainsPower, RunDrainsMoney, RunLaserSparesDrainable, RunLaserHitsOthers,
		RunBesideDrainsNothing, RunYardDrains, RunTwoDiscsTwoDrains, RunPoorOwnerPaysWhatItHas,
		RunOutageEndsAfterDrain, RunDiscDeathStopsDrain, RunControlledDiscLetsGo, RunCapturedBuildingLetsGo,
		RunSpyOutageKept, RunFrozenPlantNotDrained, RunAllyPlantLeftAlone, RunMoneyAndPower, RunFrozenMidDrainLetsGo,
		RunDefenceGoesDark, RunGroupKeepsCoilDark, RunOneChargerCoilDark, RunChargedCoilStrikesOn })
end
