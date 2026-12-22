--[[
   Regression test for the types only one country may build: each country builds its own special and none of another's,
   whichever country built the buildings it holds, and Korea builds its black eagle in place of the harrier.

   It plays itself. Run
     tools/testmaps/run_test_map.py countries
   which starts the game on this map and prints the "TEST countries" lines of the lua log.
   Each player is one country, with its side's production buildings; Tester is America. The next country of its side
   built them, and the first country the last one's, so that each holds another's. Fifteen cases:
     america, germany, england, france, korea, cuba, libya, iraq, russia
                       the country's own queue takes its special, and every other country of its side refuses it;
     korea-no-harrier  Korea refuses the harrier, and the other Allied countries take it;
     air-command       America refuses the air force command, whose place its special takes, and Korea, whose buildings
                       America built, takes it;
     seal              Germany, whose own special leaves its barracks idle, takes the SEAL, and the Soviets refuse it;
     any-radar         Cuba, whose radar is an Allied one, takes its special all the same;
     taken-airfield    that radar is an airfield that Korea built: Cuba takes the harrier, and refuses the black eagle;
     stolen            France, Tester and Libya each hold the technology of another tech centre, as if a spy had stolen
                       it, and take its commando; Korea, which holds none, refuses all three.
   A second after the map starts, once orders work, every refusal is ordered, and then every take. A queue takes an
   order or drops it before Build returns, and IsProducing tells whether the queue is busy, not with what, so a
   refusal shows only on an idle queue: hence the refusals first. The verdicts follow at once. The first order that
   went wrong fails its case, which ends the run, and every other case then fails as not run; with none, every case
   passes, in the order above. The camera looks at Tester's buildings, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Germany = Player.GetPlayer("Germany")
England = Player.GetPlayer("England")
France = Player.GetPlayer("France")
Korea = Player.GetPlayer("Korea")
Cuba = Player.GetPlayer("Cuba")
Libya = Player.GetPlayer("Libya")
Iraq = Player.GetPlayer("Iraq")
Russia = Player.GetPlayer("Russia")

-- Each side's countries in the order of their cases, which are named after them: the player that is the country,
-- its special, and the cell its buildings start from. The rows of buildings stand seven cells apart.
Sides = {
	{
		Countries = {
			{ Name = "america", Player = Tester, Special = "amradr", Origin = CPos.New(14, 6) },
			{ Name = "germany", Player = Germany, Special = "tnkd", Origin = CPos.New(21, 13) },
			{ Name = "england", Player = England, Special = "snipe", Origin = CPos.New(28, 20) },
			{ Name = "france", Player = France, Special = "gtgcan", Origin = CPos.New(35, 27) },
			{ Name = "korea", Player = Korea, Special = "beag", Origin = CPos.New(42, 34) },
		},

		-- A construction yard, barracks, war factory and air force command, which is also the Allies' radar, and the
		-- ore refinery that America's special needs, each with its offset from the origin, so that no building
		-- overlaps another.
		Buildings = {
			{ Type = "gacnst", Offset = CVec.New(0, 0) },
			{ Type = "gapile", Offset = CVec.New(6, 0) },
			{ Type = "gaweap", Offset = CVec.New(11, 0) },
			{ Type = "gaairc", Offset = CVec.New(18, 0) },
			{ Type = "garefn", Offset = CVec.New(23, 0) },
		},
	},
	{
		Countries = {
			{ Name = "cuba", Player = Cuba, Special = "terror", Origin = CPos.New(60, 6), Airfield = "korea" },
			{ Name = "libya", Player = Libya, Special = "dtruck", Origin = CPos.New(67, 13) },
			{ Name = "iraq", Player = Iraq, Special = "deso", Origin = CPos.New(74, 20) },
			{ Name = "russia", Player = Russia, Special = "ttnk", Origin = CPos.New(81, 27) },
		},

		-- A barracks, war factory and radar: no Soviet special needs a construction yard. A country with an `Airfield`
		-- has one that the country named there built, in place of its side's radar.
		Buildings = {
			{ Type = "nahand", Offset = CVec.New(0, 0) },
			{ Type = "naweap", Offset = CVec.New(4, 0) },
			{ Type = "naradr", Offset = CVec.New(11, 0), IsRadar = true },
		},
	},
}

Allies = Sides[1].Countries

-- The harrier, and the one Allied country that doesn't build it but a plane of its own.
Harrier = "orca"
NoHarrier = "korea"
BlackEagle = "beag"

-- The country of another side that holds an airfield.
AirfieldHolder = Sides[2].Countries[1]

-- The air force command, which every Allied country but America builds, and one whose building queue is free.
AirCommand = "gaairc"
CommandTaker = Allies[5]

-- The soldier that every Allied country trains, and the country that is asked for one.
Seal = "ghost"
SealTrainer = Allies[2]

-- The three commandos, each with the technology it comes of and a country that holds it.
Stolen = {
	{ Type = "ccomand", Technology = "allies.tech.infiltrated", Country = Allies[1] },
	{ Type = "civan", Technology = "soviets.tech.infiltrated", Country = Sides[2].Countries[2] },
	{ Type = "ptroop", Technology = "yuri.tech.infiltrated", Country = Allies[4] },
}
NoSpy = Allies[5]

-- The orders that went wrong, in the order they were given, each with its case. A queue that wrongly takes an order
-- stays busy, so a later order to it goes wrong as well: only the first tells what broke.
Failures = { }

-- Orders one of the type from the country's queue, and records a failure for the case unless the queue took the
-- order when it must, and dropped it when it mustn't. An order to a busy queue would tell nothing, so it fails the
-- case too. No function is passed to Build: its handler would stay registered for a unit that never comes, and
-- block the queue.
Order = function(case, country, type, mustTake)
	local player = country.Player
	local failure
	if player.IsProducing(type) then
		failure = country.Name .. "'s queue was busy before " .. type .. " was ordered"
	else
		player.Build({ type })
		if player.IsProducing(type) ~= mustTake then
			failure = country.Name .. (mustTake and " refused " or " took ") .. type
		end
	end

	if failure then
		Failures[#Failures + 1] = { Case = case, Text = failure }
	end
end

-- Every refusal is ordered before any take, since a queue that takes an order stays busy with it. No queue takes
-- more than one order.
RunOrders = function()
	for _, side in ipairs(Sides) do
		for _, country in ipairs(side.Countries) do
			for _, other in ipairs(side.Countries) do
				if other ~= country then
					Order(country.Name, other, country.Special, false)
				end
			end
		end
	end

	for _, country in ipairs(Allies) do
		if country.Name == NoHarrier then
			Order("korea-no-harrier", country, Harrier, false)
		end
	end

	for _, country in ipairs(Sides[2].Countries) do
		Order("seal", country, Seal, false)
	end

	for _, stolen in ipairs(Stolen) do
		Order("stolen", NoSpy, stolen.Type, false)
	end

	Order("taken-airfield", AirfieldHolder, BlackEagle, false)
	Order("air-command", Allies[1], AirCommand, false)

	for _, side in ipairs(Sides) do
		for _, country in ipairs(side.Countries) do
			Order(country.Name, country, country.Special, true)
		end
	end

	for _, country in ipairs(Allies) do
		if country.Name ~= NoHarrier then
			Order("korea-no-harrier", country, Harrier, true)
		end
	end

	Order("seal", SealTrainer, Seal, true)
	Order("taken-airfield", AirfieldHolder, Harrier, true)
	Order("air-command", CommandTaker, AirCommand, true)

	for _, stolen in ipairs(Stolen) do
		Order("stolen", stolen.Country, stolen.Type, true)
	end

	local first = Failures[1]
	if first then
		TestMap.Report(first.Case, false, first.Text)
		return
	end

	for _, side in ipairs(Sides) do
		for _, country in ipairs(side.Countries) do
			local took = country.Name .. " took " .. country.Special
			TestMap.Report(country.Name, true, took .. ", and its side's other countries refused it")
		end
	end

	local refused = NoHarrier .. " refused " .. Harrier
	TestMap.Report("korea-no-harrier", true, refused .. ", and the other Allied countries took it")
	local command = Allies[1].Name .. " refused " .. AirCommand .. ", and " .. CommandTaker.Name .. " took it"
	TestMap.Report("air-command", true, command)
	TestMap.Report("seal", true, SealTrainer.Name .. " took " .. Seal .. ", and the Soviet countries refused it")
	TestMap.Report("any-radar", true, "cuba took terror with an Allied radar")
	TestMap.Report("taken-airfield", true, AirfieldHolder.Name .. " took " .. Harrier .. " and refused " .. BlackEagle)
	TestMap.Report("stolen", true, "three countries took a commando each, and " .. NoSpy.Name .. " refused all three")
end

WorldLoaded = function()
	TestMap.Start("countries", { "america", "germany", "england", "france", "korea", "cuba", "libya", "iraq", "russia",
		"korea-no-harrier", "air-command", "seal", "any-radar", "taken-airfield", "stolen" })

	for _, side in ipairs(Sides) do
		for i, country in ipairs(side.Countries) do
			local builder = side.Countries[i % #side.Countries + 1].Name
			for _, building in ipairs(side.Buildings) do
				local airfield = building.IsRadar and country.Airfield
				Actor.Create(airfield and AirCommand or building.Type, true, {
					Owner = country.Player,
					Location = country.Origin + building.Offset,
					Faction = airfield or builder,
				})
			end
		end
	end

	for _, stolen in ipairs(Stolen) do
		Actor.Create(stolen.Technology, true, { Owner = stolen.Country.Player })
	end

	TestMap.Look(Allies[1].Origin)

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(DateTime.Seconds(1), RunOrders)
end
