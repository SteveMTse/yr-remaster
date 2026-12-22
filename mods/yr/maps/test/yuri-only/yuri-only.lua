--[[
   Regression test for the Yuri side's types and the other two sides (yuri-structures.yaml, yuri-vehicles.yaml and
   yuri-infantry.yaml): no type of the Yuri side is one another side builds, Yuri and Yuri Prime among them, which
   upstream's rules give the Soviet side; a captured barracks gives a player of another side the types that ask for it,
   but not the engineers and dogs, which go by the player's side, both ways; and so do a captured Yuri war factory and
   tech centre.

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-only
   which starts the game on this map and prints the "TEST yuri-only" lines of the lua log.
   Eight cases:
     soviet-yuri               Soviet, Russian, with every building that the Soviet kinds of the Yuri side's types
                               ask for in upstream's rules, so that only the side refuses them: Yuri, whom
                               upstream's prerequisites would train here, is refused;
     soviet-yuri-prime         with the prize for stealing Soviet technology too: Yuri Prime is refused;
     soviet-refused            every other type of the Yuri side is refused, from every queue; the grinder, the tech
                               centre and the dominator ask for Yuri buildings too, which the captured factory's
                               case gives;
     allied-refused            Allied, American, with a base of every kind of production building: every type of
                               the Yuri side is refused;
     captured-yuri-barracks    Soviet given a captured Yuri barracks: Yuri, the initiate, the brute and the virus are
                               trained, and every other type of the Yuri side still refused, the Yuri engineer among
                               them;
     captured-yuri-factory     Soviet, keeping the captured Yuri barracks, given a captured Yuri war factory and tech
                               centre: the side's buildings, MCV, ships and engineer are still refused, and the light
                               tank, the Mastermind and Yuri Prime built;
     captured-soviet-barracks  Tester, of the Yuri side, with a captured Soviet barracks: the Soviet dog and engineer
                               are refused, and the conscript and the Yuri engineer trained;
     captured-allied-barracks  that barracks gone and a captured Allied one given: the Allied dog and engineer are
                               refused and the GI trained.
   Each player's cases run one after another, since a queue holds one item at a time; the three players' run side
   by side. A failed case ends the run, and every case without a verdict then fails as not run. The map is revealed
   and the camera looks at Tester's barracks, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Soviet = Player.GetPlayer("Soviet")
Allied = Player.GetPlayer("Allied")

-- Each player's buildings in a row of its own, apart from each other, so no building overlaps and no unit leaves
-- into another. A cell is on this isometric map only where its x is well above its y, and water covers the cells
-- from x 92 to x 104 between y 4 and y 36, where the naval yards stand.
SovietBase = {
	{ "nanrct", CPos.New(60, 6) },
	{ "nacnst", CPos.New(66, 6) },
	{ "nahand", CPos.New(72, 6) },
	{ "naweap", CPos.New(76, 6) },
	{ "natech", CPos.New(83, 6) },
	{ "napsis", CPos.New(88, 6) },
	{ "nayard", CPos.New(94, 6) },
	{ "narefn", CPos.New(60, 11) },
	{ "naradr", CPos.New(66, 11) },
	{ "nadept", CPos.New(78, 11) }
}
SovietCapturedBarracksCell = CPos.New(72, 11)
SovietCapturedFactoryCell = CPos.New(80, 21)
SovietCapturedTechCentreCell = CPos.New(87, 21)
AlliedBase = {
	{ "gapowr", CPos.New(60, 16) },
	{ "gacnst", CPos.New(66, 16) },
	{ "gapile", CPos.New(72, 16) },
	{ "gaweap", CPos.New(77, 16) },
	{ "gatech", CPos.New(84, 16) },
	{ "gaairc", CPos.New(89, 16) },
	{ "gayard", CPos.New(94, 16) }
}
TesterPowerCell = CPos.New(60, 26)
TesterSovietBarracksCell = CPos.New(66, 26)
TesterAlliedBarracksCell = CPos.New(72, 26)

-- Every type of the Yuri side but Yuri and Yuri Prime, whom the Soviet player's first two cases refuse on their
-- own, in the order of their queues: buildings, defences, vehicles, ships and infantry.
YuriTypes = {
	"yapowr", "yabrck", "yarefn", "yaweap", "yagrnd", "napsis", "yatech", "naclon", "yayard",
	"gafwll", "natbnk", "yaggun", "yapsyt", "yappet", "yagntc",
	"pcv", "ltnk", "ytnk", "tele", "caos", "mind", "smin", "disk",
	"yhvr", "bsub",
	"init", "ydog", "yadog", "yengineer", "brute", "virus"
}

-- The types of YuriTypes that a captured Yuri barracks gives its captor, the virus with any side's radar.
CapturedBarracksGives = { init = true, brute = true, virus = true }

-- The types of YuriTypes that a captured Yuri war factory and tech centre give their captor, since they ask for no
-- more than those and the Soviet base's psychic sensor: the light tank and the Mastermind, which the case builds, and
-- five that ask for the same buildings as one of the two or for the sensor, so aren't tried.
CapturedFactoryGives = { ltnk = true, ytnk = true, tele = true, caos = true, mind = true, smin = true, disk = true }

-- Enough for every unit a player trains or builds here.
StartingCash = 20000

-- An actor the script creates or destroys joins or leaves the world at the end of the tick, and the prerequisites
-- it gives with it; a second is far longer.
SettleDelay = DateTime.Seconds(1)

-- Tester's captured Soviet barracks, placed by WorldLoaded and destroyed before the Allied one is given.
TesterSovietBarracks = nil

-- Creates each building of the base for the player, of the faction given.
CreateBase = function(player, faction, base)
	for _, entry in ipairs(base) do
		Actor.Create(entry[1], true, { Owner = player, Location = entry[2], Faction = faction })
	end
end

-- Calls onGiven if the player has the prerequisite the script gave it, so a refusal can't pass for want of it.
CheckGiven = function(player, prerequisite, case, onGiven)
	if player.HasPrerequisites({ prerequisite }) then
		onGiven()
	else
		TestMap.Report(case, false, "the player never got " .. prerequisite)
	end
end

-- Calls onRefused once the player's queues have refused each type of the list in turn; it reports nothing itself.
CheckAllRefused = function(player, types, case, onRefused)
	local function From(i)
		if types[i] == nil then
			onRefused()
		else
			TestMap.CheckRefused(player, types[i], case, function()
				From(i + 1)
			end)
		end
	end

	From(1)
end

-- Calls onTrained once the player has trained one of each type of the list in turn; it reports nothing itself.
TrainAll = function(player, types, case, onTrained)
	local function From(i)
		if types[i] == nil then
			onTrained()
		else
			TestMap.Train(player, types[i], case, function()
				From(i + 1)
			end)
		end
	end

	From(1)
end

-- Gives Soviet a captured Yuri barracks: it must train Yuri and the soldiers that ask for no more than the barracks
-- and a radar, and every other type of the Yuri side must still be refused.
RunCapturedYuriBarracks = function()
	local case = "captured-yuri-barracks"
	local given = Utils.Where(YuriTypes, function(name) return CapturedBarracksGives[name] end)
	local refused = Utils.Where(YuriTypes, function(name) return not CapturedBarracksGives[name] end)

	Actor.Create("yabrck", true, { Owner = Soviet, Location = SovietCapturedBarracksCell, Faction = "yuri" })

	Trigger.AfterDelay(SettleDelay, function()
		CheckGiven(Soviet, "yabrck", case, function()
			CheckAllRefused(Soviet, refused, case, function()
				TestMap.Train(Soviet, "yuri", case, function()
					TrainAll(Soviet, given, case, function()
						TestMap.Report(case, true,
							"Yuri and " .. #given .. " soldiers trained, and the " .. #refused .. " other types refused")

						RunCapturedYuriFactory()
					end)
				end)
			end)
		end)
	end)
end

-- Gives Soviet a captured Yuri war factory and tech centre too: the side's buildings, MCV, ships and engineer must
-- still be refused, and the light tank, the Mastermind and Yuri Prime, which ask for nothing more than those and the
-- captured barracks, must be built.
RunCapturedYuriFactory = function()
	local case = "captured-yuri-factory"
	local refused = Utils.Where(YuriTypes, function(name)
		return not CapturedBarracksGives[name] and not CapturedFactoryGives[name]
	end)

	Actor.Create("yaweap", true, { Owner = Soviet, Location = SovietCapturedFactoryCell, Faction = "yuri" })
	Actor.Create("yatech", true, { Owner = Soviet, Location = SovietCapturedTechCentreCell, Faction = "yuri" })

	Trigger.AfterDelay(SettleDelay, function()
		CheckGiven(Soviet, "yaweap", case, function()
			CheckGiven(Soviet, "yatech", case, function()
				CheckAllRefused(Soviet, refused, case, function()
					TestMap.Train(Soviet, "ltnk", case, function()
						TestMap.Train(Soviet, "mind", case, function()
							TestMap.Train(Soviet, "yuripr", case, function()
								TestMap.Report(case, true, "the " .. #refused
									.. " types refused, and the light tank, the Mastermind and Yuri Prime built")
							end)
						end)
					end)
				end)
			end)
		end)
	end)
end

-- Soviet's cases, one after another: Yuri refused, Yuri Prime refused with the stolen technology, every other
-- type of the Yuri side refused, and then the captured Yuri barracks.
RunSoviet = function()
	local yuriCase = "soviet-yuri"
	local primeCase = "soviet-yuri-prime"
	local restCase = "soviet-refused"

	TestMap.CheckRefused(Soviet, "yuri", yuriCase, function()
		TestMap.Report(yuriCase, true, "Yuri refused")

		Actor.Create("soviets.tech.infiltrated", true, { Owner = Soviet })

		Trigger.AfterDelay(SettleDelay, function()
			CheckGiven(Soviet, "soviets.tech.infiltrated", primeCase, function()
				TestMap.CheckRefused(Soviet, "yuripr", primeCase, function()
					TestMap.Report(primeCase, true, "Yuri Prime refused")

					CheckAllRefused(Soviet, YuriTypes, restCase, function()
						TestMap.Report(restCase, true, "all " .. #YuriTypes .. " other types refused")

						RunCapturedYuriBarracks()
					end)
				end)
			end)
		end)
	end)
end

-- Every type of the Yuri side refused to Allied.
RunAllied = function()
	local case = "allied-refused"

	CheckAllRefused(Allied, { "yuri", "yuripr" }, case, function()
		CheckAllRefused(Allied, YuriTypes, case, function()
			TestMap.Report(case, true, "Yuri, Yuri Prime and the " .. #YuriTypes .. " other types refused")
		end)
	end)
end

-- Swaps Tester's captured Soviet barracks for an Allied one, which must not train the Allied dog and engineer but
-- must train the GI.
RunCapturedAlliedBarracks = function()
	local case = "captured-allied-barracks"

	TesterSovietBarracks.Destroy()

	Actor.Create("gapile", true, { Owner = Tester, Location = TesterAlliedBarracksCell, Faction = "america" })

	Trigger.AfterDelay(SettleDelay, function()
		CheckGiven(Tester, "gapile", case, function()
			CheckAllRefused(Tester, { "adog", "engineer" }, case, function()
				TestMap.Train(Tester, "e1", case, function()
					TestMap.Report(case, true, "the Allied dog and engineer refused and the GI trained")
				end)
			end)
		end)
	end)
end

-- Tester's captured Soviet barracks must not train the Soviet dog and engineer but must train the conscript and the
-- Yuri engineer; then the Allied barracks' case.
RunTester = function()
	local case = "captured-soviet-barracks"

	CheckGiven(Tester, "nahand", case, function()
		CheckAllRefused(Tester, { "dog", "sengineer" }, case, function()
			TestMap.Train(Tester, "e2", case, function()
				TestMap.Train(Tester, "yengineer", case, function()
					TestMap.Report(case, true,
						"the Soviet dog and engineer refused, the conscript and the Yuri engineer trained")

					RunCapturedAlliedBarracks()
				end)
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("yuri-only", {
		"soviet-yuri",
		"soviet-yuri-prime",
		"soviet-refused",
		"allied-refused",
		"captured-yuri-barracks",
		"captured-yuri-factory",
		"captured-soviet-barracks",
		"captured-allied-barracks"
	})

	Tester.Cash = StartingCash
	Soviet.Cash = StartingCash
	Allied.Cash = StartingCash

	CreateBase(Soviet, "russia", SovietBase)
	CreateBase(Allied, "america", AlliedBase)

	Actor.Create("napowr", true, { Owner = Tester, Location = TesterPowerCell, Faction = "russia" })

	-- A building keeps the faction it was made by when captured, which the Faction init sets here.
	TesterSovietBarracks = Actor.Create("nahand", true,
		{ Owner = Tester, Location = TesterSovietBarracksCell, Faction = "russia" })

	TestMap.Look(TesterSovietBarracksCell)

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(1, function()
		RunSoviet()
		RunAllied()
		RunTester()
	end)
end
