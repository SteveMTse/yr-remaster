--[[
	perf-skirmish: benchmark map for renderer_bench.py.
	Four AI players ("AI1".."AI4") fight each other on a large skirmish map.
	The local player "Observer" watches the whole map.
	The camera tours the map and each base in turn, so both renderers draw
	new terrain and every base, as a player does.
	The map's rules end the game at tick 18000 (12 minutes at 25 ticks/s). The script runs
	again when the replay is played back, so it only ever reads the game's own ticks.
]]

-- Every AI starts rich, so that 12 minutes reach late-game armies.
StartingCash = 50000

-- Each AI starts from a construction yard in its own corner. Given MCVs instead, the AIs drive them
-- towards the middle of the map before deploying, away from where the camera looks.
Bases = {
	{ Player = "AI1", Yard = "gacnst", Cell = CPos.New(27, -9) },
	{ Player = "AI2", Yard = "gacnst", Cell = CPos.New(119, -101) },
	{ Player = "AI3", Yard = "nacnst", Cell = CPos.New(81, 45) },
	{ Player = "AI4", Yard = "nacnst", Cell = CPos.New(173, -47) },
}

Tour = {
	CPos.New(100, -28),
	Bases[1].Cell,
	Bases[2].Cell,
	Bases[3].Cell,
	Bases[4].Cell,
}

-- Scrolling makes both renderers draw new terrain and every base, as a player does.
TourStep = DateTime.Seconds(30)

ShowNext = function(index)
	Camera.Position = Map.CenterOfCell(Tour[index])
	Trigger.AfterDelay(TourStep, function() ShowNext(index % #Tour + 1) end)
end

WorldLoaded = function()
	for _, base in ipairs(Bases) do
		local player = Player.GetPlayer(base.Player)
		player.Cash = StartingCash
		Actor.Create(base.Yard, true, { Owner = player, Location = base.Cell })
	end

	ShowNext(1)

	-- A save of the map runs this again as it loads: the iOS app's life-cycle test (platform/ios/device-test.sh)
	-- finds the line in the log of the start that resumed the game.
	print("perf-skirmish started")
end
