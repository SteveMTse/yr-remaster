--[[
   Regression test for the types that only the missions' maps have (docs/design/mission-maps.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py mission-types
   which starts the game on this map and prints the "TEST mission-types" lines of the lua log. The cases show that
     monument            an armed monument fires at nobody while it is nobody's, though there is power for it, nor for
                         Tester, who took it and has none, but does once it goes to a player with a power plant;
     swimmer             the dinosaur that lives in the water swims through it;
     cosmonaut           a cosmonaut shoots a rocketeer out of the air, and falls out of it himself when he dies there.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at each case's
   place as it starts, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")
Powered = Player.GetPlayer("Powered")

-- What map.yaml names.
-- luacheck: read globals Monument Swimmer

-- Long enough for a monument that fires to have killed a soldier.
WatchDelay = DateTime.Seconds(10)

FarEndOfThePond = CPos.New(84, 16)

CosmonautsPlace = CPos.New(90, -10)

RunMonument = function(onDone)
	local case = "monument"
	local monument = Monument
	TestMap.Look(monument.Location)
	local target = Actor.Create("e1", true, { Owner = Enemy, Location = monument.Location + CVec.New(-4, 0) })
	target.Stance = "HoldFire"
	local WatchTarget = function(whose, onUnharmed)
		Trigger.AfterDelay(WatchDelay, function()
			if target.IsDead or target.Health < target.MaxHealth then
				TestMap.Report(case, false, whose .. " fired at a soldier")
			else
				onUnharmed()
			end
		end)
	end

	WatchTarget("the neutral monument", function()
		local engineer = Actor.Create("sengineer", true, { Owner = Tester, Location = monument.Location + CVec.New(3, 0) })
		engineer.Capture(monument)
		TestMap.WaitFor(case, function() return monument.Owner == Tester end, DateTime.Minutes(1), function()
			WatchTarget("Tester's monument, which had no power,", function()
				monument.Owner = Powered
				TestMap.WaitFor(case, function() return target.IsDead end, DateTime.Minutes(1), function()
					TestMap.Report(case, true, "the monument killed the soldier once it was a player's who had power")
					onDone()
				end, "the monument never killed the soldier for a player with power")
			end)
		end, "the engineer never took the monument")
	end)
end

RunSwimmer = function(onDone)
	local case = "swimmer"
	TestMap.Look(Swimmer.Location)
	Swimmer.Move(FarEndOfThePond)
	TestMap.WaitFor(case, function() return Swimmer.Location == FarEndOfThePond end, DateTime.Minutes(1), function()
		TestMap.Report(case, true, "the dinosaur swam to the other end of the pond")
		onDone()
	end, "the dinosaur never got to the other end of the pond")
end

RunCosmonaut = function(onDone)
	local case = "cosmonaut"
	TestMap.Look(CosmonautsPlace)
	local InTheAir = function(type, owner, cell)
		local above = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude(type))
		return Actor.Create(type, true, { Owner = owner, CenterPosition = above })
	end

	local rocketeer = InTheAir("jumpjet", Enemy, CosmonautsPlace + CVec.New(-4, 0))
	rocketeer.Stance = "HoldFire"
	local cosmonaut = InTheAir("lunr", Tester, CosmonautsPlace)
	TestMap.WaitFor(case, function() return rocketeer.IsDead end, DateTime.Minutes(1), function()
		cosmonaut.Kill()
		Trigger.AfterDelay(1, function()
			local falling = #Tester.GetActorsByType("lunr.husk")
			TestMap.Report(case, falling == 1, "he shot the rocketeer down, and " .. falling .. " of his kind fell as he died")
			onDone()
		end)
	end, "the cosmonaut never shot the rocketeer down")
end

WorldLoaded = function()
	TestMap.Start("mission-types", { "monument", "swimmer", "cosmonaut" })

	TestMap.RunInTurn({ RunMonument, RunSwimmer, RunCosmonaut })
end
