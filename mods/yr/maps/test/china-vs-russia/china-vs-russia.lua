--[[
   Balance test of China against Russia (docs/design/china-side.md): China's own units and its side's bonus make it
   the stronger side, as the play-testing friend asked.

   It plays itself. Run
     tools/testmaps/run_test_map.py china-vs-russia --runs 5 --min-passed 4 --timeout 3900
   (a timeout past the script's own hour, so that a run without a winner says so) which plays the game on this
   map five times, each with a seed of its own, and prints the "TEST china-vs-russia"
   lines of the lua log. China, a bot of the China country, and Russia, a bot of the Russian country, are each
   other's enemies, and Observer, the local player, watches the whole map. Each starts from a construction yard of its
   side, with ore mines toward the middle; which corner each gets is drawn from the game's seed, so the corners even
   out over many runs, though five can fall in one corner, which each verdict names:
     china-wins   Russia is beaten (no building or unit that counts is left to it) before China, within an hour;
                  both beaten in one look counts for neither.
   China must win at least four runs of five. With China's own units and bonus taken away, China won three of five,
   which a bar of "most" would pass. Five runs measure a side's chances only roughly: the bar fails a China that is
   no stronger than Russia most of the time, not always, and can fail a stronger one on bad luck; a doubtful
   verdict is a reason to play it again.
]]

China = Player.GetPlayer("China")
Russia = Player.GetPlayer("Russia")
Neutral = Player.GetPlayer("Neutral")

StartingCash = 50000

-- The two corners of the four-sides map that china-bot plays, with ore mines toward the middle.
Corners = {
	{ Cell = CPos.New(27, -9), Mines = { CPos.New(41, -13), CPos.New(43, -8), CPos.New(41, -3) } },
	{ Cell = CPos.New(81, 45), Mines = { CPos.New(83, 31), CPos.New(88, 29), CPos.New(93, 31) } },
}

LookStep = DateTime.Seconds(10)
GameTimeout = DateTime.Minutes(60)
TourStep = DateTime.Seconds(30)

-- The corner China starts in, drawn once the world has loaded.
ChinaCorner = 1

local function When()
	return "by minute " .. math.floor(DateTime.GameTime / DateTime.Minutes(1)) .. ", China from corner " .. ChinaCorner
end

local function Look()
	local russiaBeaten, chinaBeaten = Russia.HasNoRequiredUnits(), China.HasNoRequiredUnits()
	if russiaBeaten and chinaBeaten then
		TestMap.Report("china-wins", false, "both sides were beaten at once " .. When())
	elseif russiaBeaten then
		TestMap.Report("china-wins", true, "China beat Russia " .. When())
	elseif chinaBeaten then
		TestMap.Report("china-wins", false, "Russia beat China " .. When())
	elseif DateTime.GameTime >= GameTimeout then
		TestMap.Report("china-wins", false, "neither side was beaten within an hour, China from corner " .. ChinaCorner)
	else
		Trigger.AfterDelay(LookStep, Look)
	end
end

local function ShowNext(index)
	Camera.Position = Map.CenterOfCell(Corners[index].Cell)
	Trigger.AfterDelay(TourStep, function() ShowNext(index % #Corners + 1) end)
end

WorldLoaded = function()
	TestMap.Start("china-vs-russia", { "china-wins" })

	ChinaCorner = Utils.RandomInteger(1, 3)
	local sides = { { China, "cncnst" }, { Russia, "nacnst" } }
	for i, side in ipairs(sides) do
		local corner = Corners[i == 1 and ChinaCorner or 3 - ChinaCorner]
		side[1].Cash = StartingCash
		Actor.Create(side[2], true, { Owner = side[1], Location = corner.Cell })
		for _, cell in ipairs(corner.Mines) do
			Actor.Create("tibtre01", true, { Owner = Neutral, Location = cell })
		end
	end

	Trigger.AfterDelay(LookStep, Look)
	ShowNext(1)
end
