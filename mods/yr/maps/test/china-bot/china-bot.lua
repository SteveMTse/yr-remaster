--[[
   Regression test for a bot of the China side (docs/design/china-side.md; ai.yaml): from a construction yard it
   builds China's base and an army of China's units, as a bot of the Soviet side does with the Soviet types.

   It plays itself. Run
     tools/testmaps/run_test_map.py china-bot --timeout 1800
   which starts the game on this map and prints the "TEST china-bot" lines of the lua log.
   China, a bot of the China country, and Russia, a bot of the Russian country, are each other's enemies, and
   Observer, the local player, watches the whole map. Each starts from a construction yard of its side in its own
   corner, with ore mines toward the middle:
     base     within eight minutes China has a power plant, a refinery, a barracks and a war factory of its side;
     army     within fifteen minutes China has had ten units that can fight on the field at once;
     own      what China has built by then is China's own types and the neutral ones, never a Soviet type, which
              no China player can build.
   The cases are looked at every five seconds; the camera tours both bases, so a run can also be watched.
]]

China = Player.GetPlayer("China")
Russia = Player.GetPlayer("Russia")
Neutral = Player.GetPlayer("Neutral")

StartingCash = 50000

-- Each bot's yard in its own corner, as in the four-sides map, with ore mines toward the middle.
Bases = {
	{ Player = China, Yard = "cncnst", Cell = CPos.New(27, -9),
		Mines = { CPos.New(41, -13), CPos.New(43, -8), CPos.New(41, -3) } },
	{ Player = Russia, Yard = "nacnst", Cell = CPos.New(81, 45),
		Mines = { CPos.New(83, 31), CPos.New(88, 29), CPos.New(93, 31) } },
}

-- China's buildings that make a base, by what each is for.
BaseTypes = { power = "cnpowr", refinery = "cnrefn", barracks = "cnhand", factory = "cnweap" }

-- The Soviet types that China twins, which a China bot must never have (china-*.yaml).
SovietTypes = {
	"nacnst", "napowr", "nahand", "narefn", "naweap", "naradr", "nadept", "natech", "nayard", "naindp", "nanrct",
	"nawall", "nabnkr", "naflak", "nalasr", "tesla", "namisl", "nairon", "e2", "flakt", "shk", "ivan", "boris", "dog",
	"sengineer", "harv", "smcv", "htnk", "apoc", "v3", "htk", "dron", "zep", "schp", "sub", "hyd", "dred", "sapc", "sqd",
}

ArmySize = 10
BaseTimeout = DateTime.Minutes(8)
ArmyTimeout = DateTime.Minutes(15)
LookStep = DateTime.Seconds(5)
TourStep = DateTime.Seconds(30)

LargestArmy = 0

local function Minute()
	return math.floor(DateTime.GameTime / DateTime.Minutes(1))
end

local function MissingBase()
	local missing = { }
	for _, kind in ipairs({ "power", "refinery", "barracks", "factory" }) do
		if #China.GetActorsByType(BaseTypes[kind]) == 0 then
			missing[#missing + 1] = kind
		end
	end

	return missing
end

local function SovietOwned()
	local found = { }
	for _, type in ipairs(SovietTypes) do
		if #China.GetActorsByType(type) > 0 then
			found[#found + 1] = type
		end
	end

	return found
end

local function Look()
	if not TestMap.HasResult("base") and #MissingBase() == 0 then
		TestMap.Report("base", true, "China had its side's base by minute " .. Minute())
	end

	LargestArmy = math.max(LargestArmy, #China.GetGroundAttackers())
	if not TestMap.HasResult("army") and LargestArmy >= ArmySize then
		TestMap.Report("army", true, "China had " .. LargestArmy .. " units that can fight by minute " .. Minute())
	end

	local soviet = SovietOwned()
	if #soviet > 0 then
		TestMap.Report("own", false, "China has the Soviet " .. table.concat(soviet, ", "))
		return
	end

	-- Its army can be ready before its base, its soldiers being cheap: it looks on until both are.
	if not TestMap.HasResult("army") or not TestMap.HasResult("base") then
		Trigger.AfterDelay(LookStep, Look)
	elseif not TestMap.HasResult("own") then
		TestMap.Report("own", true, "China had built none of the Soviet types by minute " .. Minute())
	end
end

local function ShowNext(index)
	Camera.Position = Map.CenterOfCell(Bases[index].Cell)
	Trigger.AfterDelay(TourStep, function() ShowNext(index % #Bases + 1) end)
end

WorldLoaded = function()
	TestMap.Start("china-bot", { "base", "army", "own" })

	for _, base in ipairs(Bases) do
		base.Player.Cash = StartingCash
		Actor.Create(base.Yard, true, { Owner = base.Player, Location = base.Cell })
		for _, cell in ipairs(base.Mines) do
			Actor.Create("tibtre01", true, { Owner = Neutral, Location = cell })
		end
	end

	Trigger.AfterDelay(LookStep, Look)
	Trigger.AfterDelay(BaseTimeout, function()
		if not TestMap.HasResult("base") then
			TestMap.Report("base", false, "China still lacks its " .. table.concat(MissingBase(), ", "))
		end
	end)

	Trigger.AfterDelay(ArmyTimeout, function()
		if not TestMap.HasResult("army") then
			TestMap.Report("army", false, "China had at most " .. LargestArmy .. " units that can fight at once")
		end
	end)

	ShowNext(1)
end
