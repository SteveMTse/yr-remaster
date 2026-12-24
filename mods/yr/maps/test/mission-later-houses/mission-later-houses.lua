--[[
   Regression test for what the triggers of the later campaigns do to houses and to the countdown
   (docs/design/mission-player.md): the actions ExtendTimer, MakeAlly, TurnOffBuilding and PreferTarget.

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-later-houses
   which starts the game on this map and prints the "TEST mission-later-houses" lines of the lua log.
   triggers.yaml holds the triggers, which this script springs. The cases all run at once, each at a place of its own:
     extends-countdown   time added to the countdown while it runs puts its end off by as much, and time added once it
                         ran out waits until the countdown is started again, when it runs out once more;
     makes-allies        two houses whose soldiers fight each other stop, are allies both ways, and each sees what
                         the other sees;
     turns-off           of two Tesla coils that strike a vehicle each, the one that a trigger turns off stops, though
                         its house has all the power that it needs, and stays off once it changes hands to a house
                         that is the vehicle's enemy too; the other goes on;
     aims-at-kind        a house that prefers its enemy's power plants fires its missile at the dearest of them, not at
                         the nearest nor at the dearest of all the enemy's buildings; and once it prefers a kind that
                         the enemy has none of, at the dearest of all.
]]

-- The actors that the map places.
-- luacheck: read globals RedRifle BlueRifle RedHall BlueHall TurnedOffCoil PreyOfTurnedOff PreyOfOther
-- luacheck: read globals CheapPlant DearPlant DearWorks

local Red, Blue, Amp = Player.GetPlayer("Red"), Player.GetPlayer("Blue"), Player.GetPlayer("Amp")

-- What the countdown is set to, how far it runs before time is added, and how much time is added, in ticks.
CountdownTicks = 60
ExtendsAfter = 30
AddedTicks = 60

-- Long enough for the soldiers and a coil to strike several times, had they gone on.
StillTicks = 60

Watch("timer-over")
ExtendsCountdown = function()
	local began
	local overAfter = function(ticks) return Springs["timer-over"][#Springs["timer-over"]] - began == ticks end
	PlaySteps("extends-countdown", {
		{
			After = "time was added to it before it ran out",
			Act = function()
				began = DateTime.GameTime
				Mission.Force("timer-set")
				Trigger.AfterDelay(ExtendsAfter, function() Mission.Force("timer-extend") end)
			end,
			Until = function() return #Springs["timer-over"] == 1 end,
			Holds = function() return overAfter(CountdownTicks + AddedTicks) end
		},
		{
			After = "time was added to it after it ran out",
			Act = function()
				began = DateTime.GameTime
				Mission.Force("timer-extend")
			end,
			Until = function() return DateTime.GameTime > began + 2 * AddedTicks end,
			Sprang = { ["timer-over"] = 1 }
		},
		{
			After = "it was started once more",
			Act = function()
				began = DateTime.GameTime
				Mission.Force("timer-start")
			end,
			Until = function() return #Springs["timer-over"] == 2 end,
			Holds = function() return overAfter(AddedTicks) end
		}
	})
end

-- Each house's plant stands where only its own house sees.
MakesAllies = function()
	local seesTheOther = function() return Red.HasExplored(BlueHall.Location), Blue.HasExplored(RedHall.Location) end
	local health, began
	PlaySteps("makes-allies", {
		{
			After = "the soldiers of the two houses hurt each other",
			Until = function() return TestMap.IsHurt(RedRifle) and TestMap.IsHurt(BlueRifle) end,
			Holds = function()
				local redSees, blueSees = seesTheOther()
				return not Red.IsAlliedWith(Blue) and not Blue.IsAlliedWith(Red) and not redSees and not blueSees
			end
		},
		{
			After = "the houses were made allies",
			Act = function() Mission.Force("makes-allies") end,
			Holds = function()
				local redSees, blueSees = seesTheOther()
				return Red.IsAlliedWith(Blue) and Blue.IsAlliedWith(Red) and redSees and blueSees
			end
		},
		{
			After = "they had been allies for a while",
			Act = function()
				health = { RedRifle.Health, BlueRifle.Health }
				began = DateTime.GameTime
			end,
			Until = function() return DateTime.GameTime > began + StillTicks end,
			Holds = function() return RedRifle.Health == health[1] and BlueRifle.Health == health[2] end
		}
	})
end

TurnsOff = function()
	local health, began
	local beginStill = function()
		health = { PreyOfTurnedOff.Health, PreyOfOther.Health }
		began = DateTime.GameTime
	end
	local onlyTheOtherStrikes = function()
		return PreyOfTurnedOff.Health == health[1] and PreyOfOther.Health < health[2]
	end
	PlaySteps("turns-off", {
		{
			After = "both coils struck their vehicles",
			Until = function() return TestMap.IsHurt(PreyOfTurnedOff) and TestMap.IsHurt(PreyOfOther) end
		},
		{
			After = "the one coil was turned off",
			Act = function() Mission.Force("turns-off") end
		},
		{
			After = "it had been off for a while",
			Act = beginStill,
			Until = function() return DateTime.GameTime > began + StillTicks end,
			Holds = onlyTheOtherStrikes
		},
		{
			After = "it had been another house's for a while",
			Act = function()
				Mission.Force("changes-hands")
				beginStill()
			end,
			Until = function() return DateTime.GameTime > began + StillTicks end,
			Holds = function() return TurnedOffCoil.Owner == Amp and onlyTheOtherStrikes() end
		}
	})
end

-- The silo stands nearer to the cheaper plant than to the dearer one.
AimsAtKind = function()
	local dearPlant
	local anyHurt = function(...) return Utils.Any({ ... }, TestMap.IsHurt) end
	PlaySteps("aims-at-kind", {
		{
			After = "the house preferred power plants and its missile was ready",
			Act = function()
				Mission.Force("prefers-plants")
				Mission.Force("charge")
			end,
			Until = function() return anyHurt(CheapPlant, DearPlant, DearWorks) end,
			Holds = function() return TestMap.IsHurt(DearPlant) and not anyHurt(CheapPlant, DearWorks) end
		},
		{
			After = "it preferred base defences, which the enemy has none of, and its missile was ready again",
			Act = function()
				dearPlant = DearPlant.Health
				Mission.Force("prefers-defences")
				Mission.Force("recharge")
			end,
			Until = function() return anyHurt(CheapPlant, DearWorks) or DearPlant.Health < dearPlant end,
			Holds = function()
				return TestMap.IsHurt(DearWorks) and not TestMap.IsHurt(CheapPlant) and DearPlant.Health == dearPlant
			end
		}
	})
end

WorldLoaded = function()
	TestMap.Start("mission-later-houses", { "extends-countdown", "makes-allies", "turns-off", "aims-at-kind" })

	-- So a run can be watched, and pictured: the coils, of which the one turned off stands dark. The camera lets the
	-- tester see them, and no house sees through it.
	local coils = CPos.New(86, -45)
	TestMap.Look(coils)
	Actor.Create("camera", true, { Owner = Player.GetPlayer("Tester"), Location = coils })

	-- The mission begins in the tick after the one that loads the script.
	Trigger.AfterDelay(1, function()
		Utils.Do({ ExtendsCountdown, MakesAllies, TurnsOff, AimsAtKind }, function(scene) scene() end)
	end)
end
