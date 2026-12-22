--[[
   The four-player game: four bots, among them every side, build up and fight until one is left.

   It plays itself. Run
     tools/testmaps/run_test_map.py four-sides --timeout 7200
   which starts the game on this map and prints the "TEST four-sides" lines of the lua log. A map launched this way
   plays at the default speed, whatever its options say: the longest game, ninety minutes, takes as many of the clock.
   AI1, Allied, AI2, of the Yuri side, AI3, Soviet, and AI4, Allied, are each other's enemies, and Observer, the local
   player, watches the whole map. The script starts them off and then leaves the game to them:
     every-side-fights  each of the four has had ten units that can fight on the field at once, before it was beaten and
                        within twenty-five minutes;
     ends               one bot is left within ninety minutes, or the last two fell together.
   A bot is beaten, as in a short game, when it has no building left but walls and nothing that makes a yard; what it
   still has then dies, as it does for a player who loses. The log names each beaten bot and its minute.
   The camera tours the map and each base in turn, so a run can also be watched.
]]

-- Every bot starts rich, so that its armies are large while the ore lasts.
StartingCash = 50000

-- Each bot starts from a construction yard in its own corner, as in the skirmish map, with ore mines toward the middle.
-- The map's own two fields feed nobody for long, and bots without money stand about until the time is up.
Bases = {
	{
		Player = "AI1",
		Yard = "gacnst",
		Cell = CPos.New(27, -9),
		Mines = { CPos.New(41, -13), CPos.New(43, -8), CPos.New(41, -3) }
	},
	{
		Player = "AI2",
		Yard = "yacnst",
		Cell = CPos.New(119, -101),
		Mines = { CPos.New(117, -87), CPos.New(112, -85), CPos.New(107, -87) }
	},
	{
		Player = "AI3",
		Yard = "nacnst",
		Cell = CPos.New(81, 45),
		Mines = { CPos.New(83, 31), CPos.New(88, 29), CPos.New(93, 31) }
	},
	{
		Player = "AI4",
		Yard = "gacnst",
		Cell = CPos.New(173, -47),
		Mines = { CPos.New(159, -43), CPos.New(157, -48), CPos.New(159, -53) }
	},
}

Tour = {
	CPos.New(100, -28),
	Bases[1].Cell,
	Bases[2].Cell,
	Bases[3].Cell,
	Bases[4].Cell,
}

TourStep = DateTime.Seconds(30)

Neutral = Player.GetPlayer("Neutral")

-- An army that shows that a bot can use its side.
ArmySize = 10
ArmyTimeout = DateTime.Minutes(25)

-- A unit built and lost between two looks goes uncounted, which only makes the case harder to pass.
LookStep = DateTime.Seconds(5)

-- The yards a script creates join the world after it starts, so nobody has one at first.
FirstLook = DateTime.Minutes(1)
PlayTime = DateTime.Minutes(90)

-- The bots still standing, and the most fighting units each bot had on the field at once, by its name.
Standing = { }
LargestArmy = { }

local function ShowNext(index)
	Camera.Position = Map.CenterOfCell(Tour[index])
	Trigger.AfterDelay(TourStep, function() ShowNext(index % #Tour + 1) end)
end

local function Minute()
	return math.floor(DateTime.GameTime / DateTime.Minutes(1))
end

local function DescribeArmies()
	local counts = { }
	for _, base in ipairs(Bases) do
		counts[#counts + 1] = base.Player .. " " .. LargestArmy[base.Player]
	end

	return "the most units that can fight at once: " .. table.concat(counts, ", ")
end

local function DescribeStanding()
	local names = { }
	for _, ai in ipairs(Standing) do
		names[#names + 1] = ai.InternalName
	end

	return table.concat(names, ", ")
end

local function EveryArmyStood()
	for _, base in ipairs(Bases) do
		if LargestArmy[base.Player] < ArmySize then
			return false
		end
	end

	return true
end

local function LookAtArmies()
	for _, ai in ipairs(Standing) do
		LargestArmy[ai.InternalName] = math.max(LargestArmy[ai.InternalName], #ai.GetGroundAttackers())
	end

	if not TestMap.HasResult("every-side-fights") and EveryArmyStood() then
		TestMap.Report("every-side-fights", true, "by minute " .. Minute() .. ", " .. DescribeArmies())
	end
end

-- The engine kills what a player who loses still has. These rules hold no player to win or lose, so the script does.
local function Beat(ai)
	print("four-sides: " .. ai.InternalName .. " is beaten in minute " .. Minute())
	if LargestArmy[ai.InternalName] < ArmySize then
		TestMap.Report("every-side-fights", false, ai.InternalName .. " was beaten first; " .. DescribeArmies())
	end

	for _, actor in ipairs(ai.GetActors()) do
		if actor.HasProperty("Kill") then
			actor.Kill()
		end
	end
end

local function StrikeTheBeaten()
	local standing = { }
	for _, ai in ipairs(Standing) do
		if ai.HasNoRequiredUnits() then
			Beat(ai)
		else
			standing[#standing + 1] = ai
		end
	end

	Standing = standing
end

local function Look()
	LookAtArmies()
	StrikeTheBeaten()

	if #Standing > 1 then
		Trigger.AfterDelay(LookStep, Look)
	elseif #Standing == 1 then
		TestMap.Report("ends", true, DescribeStanding() .. " won in minute " .. Minute())
	else
		TestMap.Report("ends", true, "a draw: the last two fell together in minute " .. Minute())
	end
end

WorldLoaded = function()
	TestMap.Start("four-sides", { "every-side-fights", "ends" })

	for _, base in ipairs(Bases) do
		local ai = Player.GetPlayer(base.Player)
		ai.Cash = StartingCash
		Actor.Create(base.Yard, true, { Owner = ai, Location = base.Cell })
		for _, cell in ipairs(base.Mines) do
			Actor.Create("tibtre01", true, { Owner = Neutral, Location = cell })
		end

		Standing[#Standing + 1] = ai
		LargestArmy[base.Player] = 0
	end

	Trigger.AfterDelay(FirstLook, Look)
	Trigger.AfterDelay(ArmyTimeout, function()
		if not TestMap.HasResult("every-side-fights") then
			TestMap.Report("every-side-fights", false, DescribeArmies())
		end
	end)

	Trigger.AfterDelay(PlayTime, function()
		if not TestMap.HasResult("ends") then
			TestMap.Report("ends", false, "after ninety minutes these still stand: " .. DescribeStanding())
		end
	end)

	ShowNext(1)
end
