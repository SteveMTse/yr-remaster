--[[
   The score table at a game's end (GameScoreLogic, D-418). Tanks destroy an enemy soldier and power plant, the
   tester's objective, so the game is won and over; the game menu then opens on the game info window, whose panel
   shows the table in place of its own lists. Cases:
     kills    the tanks destroyed both, and the statistics counted a unit and a building on each side
     over     the victory ended the game
     rows     the table lists the tester first, then the enemy, by name, and no one else
     counts   each row's columns are its player's statistics: units and buildings destroyed and lost, credits earned
     time     the table says how long the game took
     hidden   the panel's own player list is out of sight while the table shows
]]

local PlantCell = CPos.New(100, -82)
local SoldierCell = CPos.New(104, -86)
local TankCells = { CPos.New(114, -96), CPos.New(116, -96), CPos.New(118, -96) }

-- The tester's row comes first, then the enemy's: the columns in the order the table has them.
local function ExpectedCounts(tester, enemy)
	local function Of(player)
		return { player.UnitsKilled, player.UnitsLost, player.BuildingsKilled, player.BuildingsLost, 0 }
	end
	return { Of(tester), Of(enemy) }
end

local Columns = { "UNITS_KILLED", "UNITS_LOST", "BUILDINGS_KILLED", "BUILDINGS_LOST", "EARNED" }

-- The rows of a column, without its header: the header's label shares the rows' id and comes first.
local function RowsOf(column)
	local texts = Controls.VisibleTexts(column)
	local rows = { }
	for i = 2, #texts do
		rows[#rows + 1] = texts[i]
	end
	return rows
end

local function CheckTable(tester, enemy)
	local names = RowsOf("NAME")
	TestMap.Report("rows", #names == 2 and names[1] == tester.Name and names[2] == enemy.Name,
		"the table's names were " .. table.concat(names, ", ") .. "; the tester's and the enemy's were wanted")

	local expected = ExpectedCounts(tester, enemy)
	local wrong = { }
	for c, column in ipairs(Columns) do
		local rows = RowsOf(column)
		for r = 1, 2 do
			if rows[r] ~= tostring(expected[r][c]) then
				wrong[#wrong + 1] = column .. " row " .. r .. " showed " .. tostring(rows[r]) .. " for " .. expected[r][c]
			end
		end
	end
	TestMap.Report("counts", #wrong == 0, #wrong == 0 and "every column showed its player's statistics"
		or table.concat(wrong, "; "))

	local time = Controls.VisibleTexts("TIME")
	TestMap.Report("time", #time == 1 and time[1] ~= "", "the table's time line was " .. tostring(time[1]))

	TestMap.Report("hidden", #Controls.VisibleTexts("ACTIONS") == 0,
		"the panel's own player list, whose header has the actions column, is out of sight")
end

WorldLoaded = function()
	local tester = Player.GetPlayer("Tester")
	local enemy = Player.GetPlayer("AI1")
	TestMap.Start("game-score", { "kills", "over", "rows", "counts", "time", "hidden" })
	TestMap.Look(SoldierCell)

	local plant = Actor.Create("napowr", true, { Owner = enemy, Location = PlantCell })
	local soldier = Actor.Create("e1", true, { Owner = enemy, Location = SoldierCell })
	local objective = tester.AddPrimaryObjective("Destroy the enemy's soldier and power plant.")
	local tanks = { }
	for _, cell in ipairs(TankCells) do
		tanks[#tanks + 1] = Actor.Create("mtnk", true, { Owner = tester, Location = cell })
	end

	-- Actors created as the world loads join it at the end of the tick, and only then can they be attacked.
	Trigger.AfterDelay(1, function()
		Utils.Do(tanks, function(tank)
			tank.Attack(soldier)
			tank.Attack(plant)
		end)
	end)

	Trigger.OnAllKilled({ plant, soldier }, function()
		TestMap.Report("kills", tester.UnitsKilled == 1 and tester.BuildingsKilled == 1 and enemy.UnitsLost == 1
			and enemy.BuildingsLost == 1, "the tester destroyed " .. tester.UnitsKilled .. " units and "
			.. tester.BuildingsKilled .. " buildings; the enemy lost " .. enemy.UnitsLost .. " and " .. enemy.BuildingsLost)
		tester.MarkCompletedObjective(objective)
	end)

	-- The world pauses as the game ends, and the triggers with it: the table is read once the game's end has opened it.
	Controls.OnGameOver(function()
		TestMap.Report("over", #RowsOf("NAME") > 0, "the victory ended the game and the score table showed")
		CheckTable(tester, enemy)
	end)
end
