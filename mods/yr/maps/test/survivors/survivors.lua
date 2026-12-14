--[[
   Regression test for building survivors (OpenRA.Mods.RA2 SpawnSurvivors).

   It plays itself. Run
     tools/testmaps/run_test_map.py survivors
   which starts the game on this map and prints the "TEST survivors" lines of the lua log.
   Three cases:
     spawned    a building killed by a damage type it lists leaves its three survivors on its
                footprint, and each is nudged to a cell next to it;
     deathtype  a building killed by a damage type it does not list leaves none;
     immobile   a survivor that cannot move stays where it appeared, and the game goes on.
   The cases run one after another. The map is revealed and the camera looks at the buildings,
   so a run can also be watched. If the game crashes, no verdict line is printed: the missing
   line is the failure.
]]

Tester = Player.GetPlayer("Tester")

-- Three 2x2 footprints whose top-left cell is the spot, far enough apart that a survivor
-- nudged one cell off one footprint never reaches another.
SpotSpawned = CPos.New(70, 10)
SpotDeathType = CPos.New(80, 10)
SpotImmobile = CPos.New(90, 10)

-- Where the camera looks, on the middle building's footprint.
View = CPos.New(80, 10)

-- A nudge is one cell, so the survivors are idle long before this.
SettleTime = DateTime.Seconds(5)

-- survivortest's survivors, set in the map's rules.
SurvivorCount = 3

-- Half the distance between opposite sides of a cell, so a point closer than this to a cell's
-- centre is inside the cell.
CellRadius = 512

-- True when `cell` is one of the four cells of a 2x2 footprint.
InFootprint = function(cell, spot)
	local d = cell - spot
	return d.X >= 0 and d.X <= 1 and d.Y >= 0 and d.Y <= 1
end

-- True when `cell` is on the footprint or touches it: a survivor that only nudged once.
NextToFootprint = function(cell, spot)
	local d = cell - spot
	return d.X >= -1 and d.X <= 2 and d.Y >= -1 and d.Y <= 2
end

-- Survivors are checked by position, not cell, in the tick after they appear: by then a survivor
-- may have taken its first step, and a moving actor's cell is the one it is moving into.
NearFootprint = function(pos, spot)
	for dx = 0, 1 do
		for dy = 0, 1 do
			local d = pos - Map.CenterOfCell(spot + CVec.New(dx, dy))
			if d.X * d.X + d.Y * d.Y < CellRadius * CellRadius then
				return true
			end
		end
	end

	return false
end

-- The survivortest building lists ExplosionDeath, so the explosion spawns its e1 survivors.
RunSpawned = function(building, deathTypeBuilding, immobileBuilding)
	local finish = function(passed, detail)
		TestMap.Report("spawned", passed, detail)
		RunDeathType(deathTypeBuilding, immobileBuilding)
	end

	building.Kill("ExplosionDeath")

	-- The trait creates the survivors at the end of the tick in which the building dies.
	Trigger.AfterDelay(1, function()
		local survivors = Tester.GetActorsByType("e1")
		if #survivors ~= SurvivorCount then
			finish(false, "expected " .. SurvivorCount .. " survivors, found " .. #survivors)
			return
		end

		local appeared = { }
		for i, survivor in ipairs(survivors) do
			if not NearFootprint(survivor.CenterPosition, SpotSpawned) then
				finish(false, "a survivor appeared off the footprint")
				return
			end

			appeared[i] = survivor.CenterPosition
		end

		Trigger.AfterDelay(SettleTime, function()
			for i, survivor in ipairs(survivors) do
				if survivor.IsDead then
					finish(false, "a survivor died")
					return
				end

				if not NextToFootprint(survivor.Location, SpotSpawned) then
					finish(false, "a survivor walked away from the building")
					return
				end

				if not survivor.IsIdle then
					finish(false, "a survivor is still moving")
					return
				end

				-- An idle survivor that never left the spot where it appeared was not nudged.
				if survivor.CenterPosition == appeared[i] then
					finish(false, "a survivor was not nudged")
					return
				end
			end

			finish(true, SurvivorCount .. " survivors were nudged next to the building")
		end)
	end)
end

-- A second `survivortest`, killed by a damage type it does not list, leaves no survivors.
RunDeathType = function(building, immobileBuilding)
	local before = #Tester.GetActorsByType("e1")
	building.Kill("UnlistedDeath")

	Trigger.AfterDelay(1, function()
		local spawned = #Tester.GetActorsByType("e1") - before
		if spawned == 0 then
			TestMap.Report("deathtype", true, "no survivors")
		else
			TestMap.Report("deathtype", false, spawned .. " survivors for a damage type the building does not list")
		end

		RunImmobile(immobileBuilding)
	end)
end

-- The immobiletest building's only survivor is a camera, which cannot move: nudging it must not
-- crash the game.
RunImmobile = function(building)
	building.Kill("ExplosionDeath")

	Trigger.AfterDelay(1, function()
		local cameras = Tester.GetActorsByType("camera")
		if #cameras ~= 1 then
			TestMap.Report("immobile", false, "expected one survivor, found " .. #cameras)
			return
		end

		local camera = cameras[1]
		if not InFootprint(camera.Location, SpotImmobile) then
			TestMap.Report("immobile", false, "the survivor appeared off the footprint")
			return
		end

		Trigger.AfterDelay(SettleTime, function()
			if not camera.IsDead and InFootprint(camera.Location, SpotImmobile) then
				TestMap.Report("immobile", true, "it stayed on the footprint")
			else
				TestMap.Report("immobile", false, "it moved or was removed")
			end
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("survivors", { "spawned", "deathtype", "immobile" })
	TestMap.Look(View)

	local spawnedBuilding = Actor.Create("survivortest", true, { Owner = Tester, Location = SpotSpawned })
	local deathTypeBuilding = Actor.Create("survivortest", true, { Owner = Tester, Location = SpotDeathType })
	local immobileBuilding = Actor.Create("immobiletest", true, { Owner = Tester, Location = SpotImmobile })

	-- Let the buildings finish being created before killing the first one.
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		RunSpawned(spawnedBuilding, deathTypeBuilding, immobileBuilding)
	end)
end
