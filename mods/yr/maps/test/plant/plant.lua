--[[
   Regression test for the industrial plant's discount (naindp and every vehicle's
   ProductionCostMultiplier@industrialplant): the plant gives its owner the industrialplant
   prerequisite, with power or without, as the original does (D-158), and a vehicle queued while the
   owner has it costs less and, since the engine's build time follows the price, trains faster by the
   same ratio.

   It plays itself. Run
     tools/testmaps/run_test_map.py plant
   which starts the game on this map and prints the "TEST plant" lines of the lua log.
   Tester, Russian, with a war factory, barracks and power plants, buys a Rhino tank three times and a
   conscript twice:
     full-price          with no industrial plant: what the tank cost is the full price;
     infantry-full-price nor does the conscript cost less;
     discount            with a powered industrial plant: the tank costs less than the full price, and its
                         training time is the full one scaled by the price;
     infantry-discount   the plant takes the soldiers' share off the conscript's price too;
     low-power           with the plant but no power plant left: the tank still costs the discounted
                         price.
   No tank's price or time is written here: each price is what the tank took from Tester's cash, as the
   game's own files set it, and each time is measured. The conscript's share is the map's own. The cases
   run one after another. A failed case ends the run and the later ones fail as not run. The camera looks
   at the war factory, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")

-- Apart from each other, so no building overlaps and no tank leaves into another. A cell is on this
-- isometric map only where its x is well above its y.
WarFactoryCell = CPos.New(60, 10)
BarracksCell = CPos.New(80, 18)
IndustrialPlantCell = CPos.New(70, 10)
PowerPlantCells = { CPos.New(80, 10), CPos.New(60, 18), CPos.New(70, 18) }

-- The share of the conscript's price that the map's rules leave him with the plant.
InfantryShare = 50

-- Enough for every unit Tester buys here.
StartingCash = 20000

-- A building removes itself on its next activity and leaves the world, taking its power with it, at
-- the end of that tick; this is far longer.
PowerLossDelay = DateTime.Seconds(1)

-- Power plants for every building here.
BuildPowerPlants = function()
	local plants = { }
	for _, cell in ipairs(PowerPlantCells) do
		plants[#plants + 1] = Actor.Create("napowr", true, { Owner = Tester, Location = cell })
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

-- The tank appears at the end of a tick and the case hears of it a tick later, so each measured time is a
-- few ticks longer than the queue's, and the queue's times are whole ticks; the discounted time may differ
-- this many ticks from the full time scaled by the price.
TimeTolerance = 5

-- Buys a tank and hands its price and the ticks it took to onBought. The queue fixes the price when it
-- takes the order and takes it from the cash as the tank trains, and nothing else here spends or earns
-- money, so the price is what the cash lost.
BuyTank = function(case, onBought)
	local cash = Tester.Cash
	local started = DateTime.GameTime
	TestMap.Train(Tester, "htnk", case, function()
		onBought(cash - Tester.Cash, DateTime.GameTime - started)
	end)
end

-- Buys a conscript and hands its price to onBought.
BuyConscript = function(case, onBought)
	local cash = Tester.Cash
	TestMap.Train(Tester, "e2", case, function()
		onBought(cash - Tester.Cash)
	end)
end

RunInfantryFullPrice = function(onDone)
	BuyConscript("infantry-full-price", function(price)
		TestMap.Report("infantry-full-price", price > 0, "paid " .. price)
		if price > 0 then
			onDone(price)
		end
	end)
end

RunInfantryDiscount = function(fullPrice, onDone)
	BuyConscript("infantry-discount", function(price)
		local expected = math.floor(fullPrice * InfantryShare / 100)
		TestMap.Report("infantry-discount", price == expected, "paid " .. price .. ", expected " .. expected)
		if price == expected then
			onDone()
		end
	end)
end

RunFullPrice = function(onDone)
	CheckPower("full-price", true, function()
		BuyTank("full-price", function(fullPrice, fullTicks)
			TestMap.Report("full-price", true, "paid " .. fullPrice .. " in " .. fullTicks .. " ticks")
			onDone(fullPrice, fullTicks)
		end)
	end)
end

-- The plant's prerequisite reaches the tech tree as the plant enters the world, so the tank is queued a
-- tick later.
RunDiscount = function(fullPrice, fullTicks, onDone)
	Actor.Create("naindp", true, { Owner = Tester, Location = IndustrialPlantCell })

	Trigger.AfterDelay(1, function()
		CheckPower("discount", true, function()
			BuyTank("discount", function(price, ticks)
				if price >= fullPrice then
					TestMap.Report("discount", false, "paid " .. price .. ", full price " .. fullPrice)
					return
				end

				-- The queue's time follows the price, so the plant shortens it by the same ratio.
				local expected = fullTicks * price / fullPrice
				if math.abs(ticks - expected) > TimeTolerance then
					local rounded = math.floor(expected + 0.5)
					TestMap.Report("discount", false, "took " .. ticks .. " ticks, expected about " .. rounded)
					return
				end

				local detail = "paid " .. price .. " of " .. fullPrice .. ", took " .. ticks .. " ticks"
				TestMap.Report("discount", true, detail)
				onDone(price)
			end)
		end)
	end)
end

-- With its power plants gone the base browns out, but the plant's discount stays, as the original's
-- does. The price is fixed once the tank is queued, so new power plants then let it train at full speed.
RunLowPower = function(powerPlants, discountedPrice)
	for _, plant in ipairs(powerPlants) do
		plant.Destroy()
	end

	Trigger.AfterDelay(PowerLossDelay, function()
		CheckPower("low-power", false, function()
			BuyTank("low-power", function(price)
				local detail = "paid " .. price .. ", discounted price " .. discountedPrice
				TestMap.Report("low-power", price == discountedPrice, detail)
			end)

			BuildPowerPlants()
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("plant", {
		"full-price", "infantry-full-price", "discount", "infantry-discount", "low-power"
	})

	Tester.Cash = StartingCash

	Actor.Create("naweap", true, { Owner = Tester, Location = WarFactoryCell })
	Actor.Create("nahand", true, { Owner = Tester, Location = BarracksCell })
	local powerPlants = BuildPowerPlants()

	TestMap.Look(WarFactoryCell)

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(1, function()
		RunFullPrice(function(fullPrice, fullTicks)
			RunInfantryFullPrice(function(infantryPrice)
				RunDiscount(fullPrice, fullTicks, function(discountedPrice)
					RunInfantryDiscount(infantryPrice, function()
						RunLowPower(powerPlants, discountedPrice)
					end)
				end)
			end)
		end)
	end)
end
