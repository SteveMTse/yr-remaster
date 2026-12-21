--[[
   Regression test for the three bots and for the support powers that they fire (docs/design/bots.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py bots
   which starts the game on this map and prints the "TEST bots" lines of the lua log.
   The bots are Easy, Normal, Brutal, Earner, who is a normal one too, and one of each side that has the powers:
   Allied, Soviet and Yurian, enemies of Prey, the local player, who has a base and soldiers for them to aim at. The
   map's rules take away the modules that build and attack. The cases run at the same time:
     easy-builds-slower   the same tank takes Easy longer than Normal;
     brutal-earns-more    the same ore pays Brutal more than Earner;
     takes-tech-building  Normal's engineer takes a neutral derrick;
     and one case for each power, which passes once the bot has fired it.
]]

-- The buildings map.yaml names.
-- luacheck: read globals Derrick EarnerRefinery BrutalRefinery Storm Silo

Prey = Player.GetPlayer("Prey")
Easy = Player.GetPlayer("Easy")
Normal = Player.GetPlayer("Normal")
Earner = Player.GetPlayer("Earner")
Brutal = Player.GetPlayer("Brutal")
Allied = Player.GetPlayer("Allied")
Soviet = Player.GetPlayer("Soviet")
Yurian = Player.GetPlayer("Yurian")

-- The powers, by the names of their orders. A strike's building goes once it has fired, or it would flatten every base.
Powers = {
	{ Name = "weather-storm", Player = Allied, Order = "WeatherControlDevice" },
	{ Name = "allied-drop", Player = Allied, Order = "AlliedParatroopers" },
	{ Name = "american-drop", Player = Allied, Order = "AmericanParatroopers" },
	{ Name = "missile", Player = Soviet, Order = "NukePowerInfoOrder" },
	{ Name = "iron-curtain", Player = Soviet, Order = "GrantExternalConditionPowerInfoOrder" },
	{ Name = "soviet-drop", Player = Soviet, Order = "SovietParatroopers" },
	{ Name = "spy-plane", Player = Soviet, Order = "SovietSpyPlane" },
	{ Name = "dominator", Player = Yurian, Order = "PsychicDominatorPowerInfoOrder" },
	{ Name = "genetic-mutator", Player = Yurian, Order = "GeneticMutation" },
	{ Name = "yuri-drop", Player = Yurian, Order = "YuriParatroopers" },
	{ Name = "psychic-reveal", Player = Yurian, Order = "PsychicReveal" },
}

-- Prey's three bases stand apart, and its soldiers farther still, so that no power takes another's targets.
BaseCells = { CPos.New(108, -14), CPos.New(108, 10), CPos.New(88, -10) }
CrowdCells = { CPos.New(70, 40), CPos.New(84, 40), CPos.New(98, 34) }

-- The bot's first, coarse look finds the tanks here in a square of map coordinates that a square of cells from the same
-- corner doesn't cover, so it fires at them only if its second look goes through the first one's square (D-146).
CurtainCell = CPos.New(56, 30)

StartingCash = 20000

-- The easy bot's time is half as long again, and the brutal bot's pay half as much again: well above what a tick or a
-- rounding makes of two equal ones, and well below the whole of it.
LeastRatio = 1.3

-- The powers take up to a minute and a half to charge, and a bot looks at them every so often.
PowerTimeout = DateTime.Minutes(5)
CaptureTimeout = DateTime.Minutes(3)
MinerTimeout = DateTime.Minutes(4)

RunEasyBuildsSlower = function()
	local case = "easy-builds-slower"
	local times = { }
	local Time = function(player)
		player.Cash = StartingCash
		local start = DateTime.GameTime
		player.Build({ "mtnk" }, function()
			times[player.InternalName] = DateTime.GameTime - start
			if times.Easy and times.Normal then
				TestMap.Report(case, times.Easy > LeastRatio * times.Normal,
					"the tank took Easy " .. times.Easy .. " ticks and Normal " .. times.Normal)
			end
		end)
	end

	Time(Easy)
	Time(Normal)
end

-- Both have a miner by an ore field of the same kind, so the first of the loads' many payments is the same.
RunBrutalEarnsMore = function()
	local case = "brutal-earns-more"
	local pay = { }
	local Watch = function(player, refinery)
		player.Cash = 0
		Actor.Create("cmin", true, { Owner = player, Location = refinery.Location + CVec.New(-4, 1) })
		TestMap.Poll(1, MinerTimeout, function() return player.Cash + player.Resources > 0 end, function()
			pay[player.InternalName] = player.Cash + player.Resources
			if pay.Earner and pay.Brutal then
				TestMap.Report(case, pay.Brutal > LeastRatio * pay.Earner,
					"the first of the ore paid Brutal " .. pay.Brutal .. " and Earner " .. pay.Earner)
			end
		end, function()
			TestMap.Report(case, false, player.InternalName .. "'s miner never brought any ore")
		end)
	end

	Watch(Earner, EarnerRefinery)
	Watch(Brutal, BrutalRefinery)
end

RunTakesTechBuilding = function()
	Actor.Create("engineer", true, { Owner = Normal, Location = Derrick.Location + CVec.New(10, 0) })
	TestMap.WaitFor("takes-tech-building", function() return Derrick.Owner == Normal end, CaptureTimeout, function()
		TestMap.Report("takes-tech-building", true, "the derrick is Normal's")
	end, "the derrick never became Normal's")
end

-- A power that was ready and is no longer has been fired: its building stands, with power to spare.
RunPower = function(power, building)
	local IsReady = function() return power.Player.IsSupportPowerReady(power.Order) end
	TestMap.Poll(1, PowerTimeout, IsReady, function()
		TestMap.Poll(1, PowerTimeout, function() return not IsReady() end, function()
			TestMap.Report(power.Name, true, power.Player.InternalName .. " fired it")
			if building then
				building.Destroy()
			end
		end, function()
			TestMap.Report(power.Name, false, power.Player.InternalName .. " never fired it")
		end)
	end, function()
		TestMap.Report(power.Name, false, "it was never charged")
	end)
end

CreateAll = function(type, owner, cell, columns, rows, step)
	for x = 0, columns - 1 do
		for y = 0, rows - 1 do
			local actor = Actor.Create(type, true, { Owner = owner, Location = cell + CVec.New(x * step, y * step) })
			if actor.HasProperty("Stance") then
				actor.Stance = "HoldFire"
			end
		end
	end
end

WorldLoaded = function()
	local names = { "easy-builds-slower", "brutal-earns-more", "takes-tech-building" }
	for _, power in ipairs(Powers) do
		names[#names + 1] = power.Name
	end

	TestMap.Start("bots", names)
	TestMap.Look(BaseCells[1])

	for _, cell in ipairs(BaseCells) do
		CreateAll("gapowr", Prey, cell, 3, 3, 3)
	end

	for _, cell in ipairs(CrowdCells) do
		CreateAll("e2", Prey, cell, 3, 4, 1)
	end

	CreateAll("htnk", Soviet, CurtainCell, 3, 2, 1)

	RunEasyBuildsSlower()
	RunBrutalEarnsMore()
	RunTakesTechBuilding()
	local strikes = { ["weather-storm"] = Storm, missile = Silo }
	for _, power in ipairs(Powers) do
		RunPower(power, strikes[power.Name])
	end
end
