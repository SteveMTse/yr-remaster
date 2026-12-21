--[[
   Regression test for the two modules that a bot of the Yuri side has of its own, and for its base. One module sends
   what its mind controllers hold into its grinder while it is short of money, the other keeps the number of its slave
   miners up.

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-bot
   which starts the game on this map and prints the "TEST yuri-bot" lines of the lua log.
   Grinding, Mining and Building are bots of the Yuri side, and Tester, the local player, is Allied; each is the others'
   enemy. The map places the first two bots' buildings. Its rules give those two the two modules alone, which look every
   second, grind what costs a hundred or more while they have less than five thousand, and keep two slave miners. There
   is no ore, and a deployed slave miner stays as it is:
     keeps-while-rich      a bot with plenty of money keeps the tank its controller holds;
     grinds-while-poor     once its money is gone, the tank goes into the grinder, which pays the bot, and the
                           controller stays;
     keeps-its-miners      a bot without a slave miner builds two, and builds one more when one of them is destroyed;
     counts-the-deployed   with a third, deployed, it asks for none when one that drives is destroyed, but does when the
                           deployed one is;
     builds-on             while its two slave miners drive, Building, a bot as in a skirmish, has its yard build no
                           further one, but a war factory (D-148).
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at each case's
   cell as it starts, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Grinding = Player.GetPlayer("Grinding")
Mining = Player.GetPlayer("Mining")
Building = Player.GetPlayer("Building")

-- The buildings map.yaml names.
-- luacheck: read globals Grinder MiningFactory

ControllerCell = CPos.New(48, 8)
TankCell = CPos.New(52, 8)
ThirdMinerCell = CPos.New(70, 20)

-- Building's base, which stands apart from the others'.
YardCell = CPos.New(110, -20)
BaseCells = { yapowr = CPos.New(110, -12), yabrck = CPos.New(118, -20) }
DrivingCells = { CPos.New(102, -10), CPos.New(102, -7) }

PlentyOfMoney = 50000

-- Actors a script creates join the world only at the end of the tick.
SettleDelay = DateTime.Seconds(1)

-- A module that looks every second has long acted by now, or never will.
WatchDelay = DateTime.Seconds(20)

-- Both miners train, drive out and may deploy well within this.
MinersTimeout = DateTime.Minutes(3)

-- The bot builds its other buildings first, as chance has it.
FactoryTimeout = DateTime.Minutes(6)

-- The Yuri bot's controller, and the tank it takes, which the first two cases share.
local controller
local tank

-- A slave miner is one actor while it drives and another once it is deployed.
Miners = function(player)
	return player.GetActorsByTypes({ "smin", "yarefn" })
end

RunKeepsWhileRich = function(onDone)
	local case = "keeps-while-rich"
	TestMap.Look(ControllerCell)
	Grinding.Cash = PlentyOfMoney
	controller = Actor.Create("yuri", true, { Owner = Grinding, Location = ControllerCell })
	tank = Actor.Create("mtnk", true, { Owner = Tester, Location = TankCell })
	tank.Stance = "HoldFire"

	Trigger.AfterDelay(SettleDelay, function()
		controller.Attack(tank, true, true)
		TestMap.WaitFor(case, function() return tank.Owner == Grinding end, DateTime.Seconds(30), function()
			Trigger.AfterDelay(WatchDelay, function()
				local kept = not tank.IsDead and tank.IsInWorld
				TestMap.Report(case, kept, kept and "the rich bot kept the tank" or "the rich bot ground the tank")
				if kept then
					onDone()
				end
			end)
		end, "the controller never took the tank")
	end)
end

RunGrindsWhilePoor = function(onDone)
	local case = "grinds-while-poor"
	TestMap.Look(Grinder.Location)
	Grinding.Cash = 0
	TestMap.WaitFor(case, function() return tank.IsDead or not tank.IsInWorld end, DateTime.Minutes(1), function()
		Trigger.AfterDelay(SettleDelay, function()
			local paid = Grinding.Cash > 0 and not controller.IsDead
			TestMap.Report(case, paid, "the tank is gone; the bot has " .. Grinding.Cash
				.. ", and its controller is " .. (controller.IsDead and "dead" or "alive"))
			if paid then
				onDone()
			end
		end)
	end, "the poor bot never ground the tank")
end

RunKeepsItsMiners = function(onDone)
	local case = "keeps-its-miners"
	TestMap.Look(MiningFactory.Location)
	Mining.Cash = PlentyOfMoney
	local bothThere = function() return #Miners(Mining) == 2 end
	TestMap.WaitFor(case, bothThere, MinersTimeout, function()
		Miners(Mining)[1].Kill()
		TestMap.WaitFor(case, function() return #Miners(Mining) < 2 end, SettleDelay * 2, function()
			TestMap.WaitFor(case, bothThere, MinersTimeout, function()
				TestMap.Report(case, true, "the bot built two slave miners, and one more for the one destroyed")
				onDone()
			end, "the bot never replaced the slave miner that was destroyed")
		end, "the slave miner outlived its destruction")
	end, "the bot never had two slave miners")
end

-- One of the two that drive is destroyed while a third is deployed, which leaves the bot its two. A bot that counted
-- only the ones that drive would order another, which takes longer to build than the case waits.
RunCountsTheDeployed = function(onDone)
	local case = "counts-the-deployed"
	TestMap.Look(ThirdMinerCell)
	local third = Actor.Create("yarefn", true, { Owner = Mining, Location = ThirdMinerCell })
	Trigger.AfterDelay(WatchDelay, function()
		local withThird = #Miners(Mining)
		Mining.GetActorsByType("smin")[1].Kill()
		TestMap.Poll(1, WatchDelay, function() return Mining.IsProducing("smin") end, function()
			TestMap.Report(case, false, "the bot ordered a slave miner though it had two, one of them deployed")
		end, function()
			local withoutFirst = #Miners(Mining)
			if withThird ~= 3 or withoutFirst ~= 2 then
				TestMap.Report(case, false, "with a third deployed the bot had " .. withThird
					.. " slave miners, and once one that drove was destroyed " .. withoutFirst)
				return
			end

			third.Kill()
			TestMap.WaitFor(case, function() return #Mining.GetActorsByType("smin") == 2 end, MinersTimeout, function()
				TestMap.Report(case, true, "the bot asked for none while its third was deployed, and for one once that was "
					.. "destroyed")
				onDone()
			end, "the bot never replaced the deployed slave miner that was destroyed")
		end)
	end)
end

-- A bot that took itself to have no refinery would order one before anything else.
RunBuildsOn = function()
	local case = "builds-on"
	TestMap.Look(YardCell)
	Actor.Create("yacnst", true, { Owner = Building, Location = YardCell })
	for type, cell in pairs(BaseCells) do
		Actor.Create(type, true, { Owner = Building, Location = cell })
	end

	for _, cell in ipairs(DrivingCells) do
		Actor.Create("smin", true, { Owner = Building, Location = cell })
	end

	Building.Cash = PlentyOfMoney
	local HasAnother = function() return #Miners(Building) > #DrivingCells end
	TestMap.Poll(1, FactoryTimeout, function()
		return HasAnother() or #Building.GetActorsByType("yaweap") > 0
	end, function()
		TestMap.Report(case, not HasAnother(), HasAnother() and "the bot's yard built a slave miner though it had two"
			or "the bot built a war factory while its two slave miners drove")
	end, function()
		TestMap.Report(case, false, "the bot never built a war factory")
	end)
end

WorldLoaded = function()
	TestMap.Start("yuri-bot", {
		"keeps-while-rich",
		"grinds-while-poor",
		"keeps-its-miners",
		"counts-the-deployed",
		"builds-on"
	})

	TestMap.RunInTurn({
		RunKeepsWhileRich,
		RunGrindsWhilePoor,
		RunKeepsItsMiners,
		RunCountsTheDeployed,
		RunBuildsOn
	})
end
