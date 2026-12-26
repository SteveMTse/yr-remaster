--[[
   Saving a game and loading it back (D-416): the in-game menu's Save and the Load menu, as GameSaves does them.

   Two AIs build their bases while the tester's tanks drive across the map. Half a minute in, the game is saved and
   the save loaded in its place; the engine then replays the saved game's orders up to the moment of the save and
   checks that the replay reached the same state. This one script runs in both games, so each case reports from the
   game that can see it:
     saved     the first game's save is written to disk.
     loaded    the loaded game replays to the moment of the save and, once Resume is pressed in the game menu that a
               loaded game opens with, goes on from there.
     same      the replay reaches the state that the save recorded: the game didn't go out of step.
     goes-on   after loading, the tanks still finish the drive that they began before the save, and the AIs go on
               building.
     checkpoints  the game saves itself every ten seconds here, and never more than the newest three of those
               saves are on disk, though both games together write many more.
   Run it headless: tools/testmaps/run_test_map.py --headless game-saves
]]

SaveName = "game-saves-round-trip"
SaveTick = DateTime.Seconds(30)
SaveTimeout = DateTime.Seconds(20)
LoadTimeout = DateTime.Minutes(2)
DriveTimeout = DateTime.Minutes(4)
BuildWatch = DateTime.Minutes(1)

CheckpointPrefix = "test-checkpoint-"
CheckpointsKept = 3

StartingCash = 50000
Bases = {
	{ Player = "AI1", Yard = "gacnst", Cell = CPos.New(27, -9) },
	{ Player = "AI3", Yard = "nacnst", Cell = CPos.New(81, 45) },
}

TesterYard = CPos.New(119, -101)
TankStarts = { CPos.New(114, -96), CPos.New(116, -96), CPos.New(118, -96) }
DriveGoal = CPos.New(70, -40)

-- Runs in both games alike before the save, so that the loaded game's replay sets the same scene.
SetScene = function()
	local tester = Player.GetPlayer("Tester")
	Actor.Create("gacnst", true, { Owner = tester, Location = TesterYard })

	for _, base in ipairs(Bases) do
		local ai = Player.GetPlayer(base.Player)
		ai.Cash = StartingCash
		Actor.Create(base.Yard, true, { Owner = ai, Location = base.Cell })
	end

	local tanks = { }
	for _, cell in ipairs(TankStarts) do
		local tank = Actor.Create("mtnk", true, { Owner = tester, Location = cell })
		tank.Move(DriveGoal, 2)
		tanks[#tanks + 1] = tank
	end

	TestMap.Look(TesterYard)
	return tanks
end

-- Everything the AIs own, buildings and units alike, which grows while they build.
HoldingsOfAIs = function()
	local count = 0
	for _, base in ipairs(Bases) do
		count = count + #Player.GetPlayer(base.Player).GetActors()
	end
	return count
end

AllArrived = function(tanks)
	for _, tank in ipairs(tanks) do
		if tank.IsDead or (tank.Location - DriveGoal).Length > 3 then
			return false
		end
	end
	return true
end

SaveAndLoad = function()
	Trigger.AfterDelay(SaveTick, function()
		if not GameSaves.Save(SaveName) then
			TestMap.Report("saved", false, "the game refused to be saved")
			return
		end

		TestMap.WaitFor("saved", function() return GameSaves.Exists(SaveName) end, SaveTimeout, function()
			TestMap.Report("saved", true, "the save was written at tick " .. SaveTick)
			GameSaves.Load(SaveName)
		end, "no save was written")
	end)
end

-- Counts the checkpoints on disk every second from the load on, and gives the verdict once the loaded game has run
-- for longer than enough checkpoints to have outnumbered those kept.
WatchCheckpoints = function()
	local most = 0
	local watched = 0
	local function Count()
		most = math.max(most, GameSaves.Count(CheckpointPrefix))
		watched = watched + DateTime.Seconds(1)
		if watched < BuildWatch then
			Trigger.AfterDelay(DateTime.Seconds(1), Count)
			return
		end

		local last = GameSaves.Count(CheckpointPrefix)
		TestMap.Report("checkpoints", most == CheckpointsKept and last == CheckpointsKept, "at most " .. most
			.. " checkpoints were on disk at once, and " .. last .. " at the end, of " .. CheckpointsKept .. " kept")
	end

	Count()
end

CheckLoadedGame = function(tanks)
	TestMap.WaitFor("loaded", function() return not GameSaves.Loading end, LoadTimeout, function()
		local tick = DateTime.GameTime
		if tick < SaveTick then
			TestMap.Report("loaded", false, "the replay stopped at tick " .. tick .. ", before the save")
			return
		end

		TestMap.Report("loaded", true, "the replay reached tick " .. tick)

		-- The engine compares the replay with the save as it replays the save's last frames. A replay that goes
		-- out of step ends the game there, and a game that has ended can't be resumed, so this script never sees
		-- the end of the load either; the runner fails the cases that are left once its timeout is over.
		TestMap.Report("same", not GameSaves.GameOver, "the replay kept in step with the save")

		WatchCheckpoints()

		local holdingsAtLoad = HoldingsOfAIs()
		TestMap.WaitFor("goes-on", function() return AllArrived(tanks) end, DriveTimeout, function()
			Trigger.AfterDelay(BuildWatch, function()
				local holdings = HoldingsOfAIs()
				TestMap.Report("goes-on", holdings > holdingsAtLoad, "the tanks finished their drive; the AIs had "
					.. holdingsAtLoad .. " actors at the load and " .. holdings .. " a minute after the tanks arrived")
			end)
		end, "the tanks didn't finish their drive after the load")
	end, "the save never finished loading")
end

WorldLoaded = function()
	TestMap.Start("game-saves", { "saved", "loaded", "same", "goes-on", "checkpoints" })
	local tanks = SetScene()

	if GameSaves.FromSave then
		-- The first game's verdict is the one that counts; the loaded game's script starts afresh, and needs every
		-- case's verdict of its own to finish.
		TestMap.Report("saved", GameSaves.Exists(SaveName), "the loaded game's save is on disk")
		GameSaves.ResumeWhenLoaded()
		CheckLoadedGame(tanks)
	else
		SaveAndLoad()
	end
end
