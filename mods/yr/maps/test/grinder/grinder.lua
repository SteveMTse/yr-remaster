--[[
   Regression test for what a grinder pays (yagrnd): a unit of the grinder's owner ordered into it walks
   to it, goes in and is removed, and the owner's cash goes up by the payment in the tick it goes in.
   Nothing else on this map earns or spends money, so each case measures a payment as the cash the
   grinder's owner gained.

   It plays itself. Run
     tools/testmaps/run_test_map.py grinder
   which starts the game on this map and prints the "TEST grinder" lines of the lua log.
   Tester is a human player, Enemy is its enemy and Computer an idle bot that does nothing; every case has
   a lane of its own with a grinder at its head and its units eight cells east of it:
     share         Tester's e2 is paid the refund percent of what it costs;
     valued        a unit whose rules give it a value of its own is paid exactly that, whatever it costs;
     damage        a tank half damaged is paid what an undamaged one is;
     passengers    a transport ordered in puts its passengers out beside the grinder, alive and their
                   owner's, and is paid for itself alone;
     controlled    a mind-controlled tank is ground once it has changed hands, which frees its controller
                   to take another;
     bot           a bot is paid the whole worth of its unit rather than a human player's share;
     plant         with the industrial plant's multiplier in force the tank costs less and so is paid
                   less, while the valued tank still brings exactly its value.
   No price is written here: each is what Actor.Cost says the type takes. The cases run one after another
   through TestMap.RunInTurn, the camera looking at a case's lane as it starts; a failed case ends the run
   and the later ones fail as not run. The waits for a grinder and the share are grinder-test.lua's.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Computer = Player.GetPlayer("Computer")

-- Apart from each other, so no grinder overlaps another's units and no unit walks into another lane. A cell
-- is on this isometric map only where its x is above its y and the two add up to less than the map's height,
-- 146: a building placed past that edge fails to be created.
ShareCell = CPos.New(20, 6)
ValuedCell = CPos.New(40, 6)
DamageCell = CPos.New(60, 6)
PassengersCell = CPos.New(80, 6)
ControlledCell = CPos.New(100, 6)
BotCell = CPos.New(60, 30)
PlantCell = CPos.New(90, 30)

-- Where a case's units stand: eight cells east of its grinder, close enough to walk in at once and far
-- enough that the grinder is not built on top of them.
UnitOffset = CVec.New(8, 0)

-- The industrial plant and the power plants of the last case, away from every lane so that none of them
-- stands where a unit walks.
IndustrialPlantCell = CPos.New(64, 46)
PowerPlantCells = { CPos.New(72, 46), CPos.New(80, 46) }

-- The industrial plant's multiplier, and the value of grind.valued, which it is paid whatever it costs: this
-- map's rules set both.
PlantMultiplier = 80
ValuedPayment = 700

-- How long the plant case waits for the industrial plant's prerequisite, which needs the power plants built.
PlantReadyTimeout = DateTime.Seconds(10)

RunShare = function(onDone)
	TestMap.Look(ShareCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = ShareCell })
	local unit = Actor.Create("e2", true, { Owner = Tester, Location = ShareCell + UnitOffset })
	local expected = HumanShare(Actor.Cost("e2"))

	GrindThen("share", unit, grinder, function(payment)
		local detail = "paid " .. payment .. ", the share of " .. Actor.Cost("e2") .. " being " .. expected
		TestMap.Report("share", payment == expected, detail)
		if payment == expected then
			onDone()
		end
	end)
end

RunValued = function(onDone)
	TestMap.Look(ValuedCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = ValuedCell })
	local unit = Actor.Create("grind.valued", true, { Owner = Tester, Location = ValuedCell + UnitOffset })

	GrindThen("valued", unit, grinder, function(payment)
		TestMap.Report("valued", payment == ValuedPayment, "paid " .. payment .. ", its value being " .. ValuedPayment)
		if payment == ValuedPayment then
			onDone()
		end
	end)
end

-- The tanks go in one after another, so that each payment is measured on its own.
RunDamage = function(onDone)
	TestMap.Look(DamageCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = DamageCell })
	local whole = Actor.Create("htnk", true, { Owner = Tester, Location = DamageCell + UnitOffset })
	local hurt = Actor.Create("htnk", true, { Owner = Tester, Location = DamageCell + UnitOffset + CVec.New(0, 3) })
	hurt.Health = math.floor(hurt.MaxHealth / 2)
	local expected = HumanShare(Actor.Cost("htnk"))

	GrindThen("damage", whole, grinder, function(payment)
		if payment ~= expected then
			TestMap.Report("damage", false, "an undamaged tank was paid " .. payment .. ", not " .. expected)
			return
		end

		GrindThen("damage", hurt, grinder, function(damagedPayment)
			TestMap.Report("damage", damagedPayment == expected, "paid " .. payment .. " for an undamaged tank and "
				.. damagedPayment .. " for a half-damaged one, the share of " .. Actor.Cost("htnk") .. " being " .. expected)
			if damagedPayment == expected then
				onDone()
			end
		end)
	end)
end

RunPassengers = function(onDone)
	TestMap.Look(PassengersCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = PassengersCell })
	local transport = Actor.Create("htk", true, { Owner = Tester, Location = PassengersCell + UnitOffset })
	local passengers = { Actor.Create("e2", false, { Owner = Tester }), Actor.Create("e2", false, { Owner = Tester }) }
	for _, passenger in ipairs(passengers) do
		transport.LoadPassenger(passenger)
	end

	local expected = HumanShare(Actor.Cost("htk"))

	GrindThen("passengers", transport, grinder, function(payment)
		for _, passenger in ipairs(passengers) do
			if passenger.IsDead or not passenger.IsInWorld or passenger.Owner ~= Tester then
				TestMap.Report("passengers", false, "a passenger was not put out alive and Tester's: "
					.. Whereabouts(passenger))
				return
			end
		end

		TestMap.Report("passengers", payment == expected, "both passengers put out; the transport paid " .. payment
			.. ", the share of " .. Actor.Cost("htk") .. " being " .. expected)
		if payment == expected then
			onDone()
		end
	end)
end

-- The controller holds one unit and refuses a second, so it takes the second only once grinding the first has
-- freed it.
RunControlled = function(onDone)
	TestMap.Look(ControlledCell)

	local controllerCell = ControlledCell + UnitOffset + CVec.New(0, 4)
	local controller = Actor.Create("mind.one", true, { Owner = Tester, Location = controllerCell })
	local first = Actor.Create("htnk", true, { Owner = Enemy, Location = controllerCell + CVec.New(4, 0) })
	local second = Actor.Create("htnk", true, { Owner = Enemy, Location = controllerCell + CVec.New(4, 2) })
	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = ControlledCell })
	local expected = HumanShare(Actor.Cost("htnk"))

	Trigger.AfterDelay(OrderDelay, function()
		TakeThen("controlled", controller, first, function()
			GrindThen("controlled", first, grinder, function(payment)
				if payment ~= expected then
					TestMap.Report("controlled", false, "the controlled tank was paid " .. payment .. ", not " .. expected)
					return
				end

				TakeThen("controlled", controller, second, function()
					TestMap.Report("controlled", true, "the controlled tank was paid " .. payment
						.. ", the share of its cost, and the controller then took another")
					onDone()
				end)
			end)
		end)
	end)
end

-- Computer does nothing here, so what it is paid is the grinder's doing and not an AI's.
RunBot = function(onDone)
	TestMap.Look(BotCell)

	local grinder = Actor.Create("yagrnd", true, { Owner = Computer, Location = BotCell })
	local unit = Actor.Create("htnk", true, { Owner = Computer, Location = BotCell + UnitOffset })
	local expected = Actor.Cost("htnk")

	GrindThen("bot", unit, grinder, function(payment)
		TestMap.Report("bot", payment == expected, "paid " .. payment .. ", the tank's whole cost being " .. expected)
		if payment == expected then
			onDone()
		end
	end)
end

-- The grinder is created with the plants, so that its build-up runs while Tester waits for the prerequisite.
RunPlant = function(onDone)
	TestMap.Look(PlantCell)

	Actor.Create("naindp", true, { Owner = Tester, Location = IndustrialPlantCell })
	for _, cell in ipairs(PowerPlantCells) do
		Actor.Create("napowr", true, { Owner = Tester, Location = cell })
	end

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = PlantCell })

	TestMap.WaitFor("plant", function() return Tester.HasPrerequisites({ "industrialplant" }) end, PlantReadyTimeout,
		function()
			local unit = Actor.Create("htnk", true, { Owner = Tester, Location = PlantCell + UnitOffset })
			local discounted = math.floor(Actor.Cost("htnk") * PlantMultiplier / 100)

			GrindThen("plant", unit, grinder, function(payment)
				if payment ~= HumanShare(discounted) then
					TestMap.Report("plant", false, "paid " .. payment .. ", not the share of " .. discounted)
					return
				end

				local valued = Actor.Create("grind.valued", true,
					{ Owner = Tester, Location = PlantCell + UnitOffset + CVec.New(0, 3) })

				GrindThen("plant", valued, grinder, function(valuedPayment)
					TestMap.Report("plant", valuedPayment == ValuedPayment, "paid " .. payment .. ", the share of "
						.. discounted .. ", and " .. valuedPayment .. " for the valued tank, its value being " .. ValuedPayment)
					if valuedPayment == ValuedPayment then
						onDone()
					end
				end)
			end)
		end, "Tester never had the industrial plant's prerequisite")
end

WorldLoaded = function()
	TestMap.Start("grinder", { "share", "valued", "damage", "passengers", "controlled", "bot", "plant" })
	TestMap.RunInTurn({ RunShare, RunValued, RunDamage, RunPassengers, RunControlled, RunBot, RunPlant })
end
