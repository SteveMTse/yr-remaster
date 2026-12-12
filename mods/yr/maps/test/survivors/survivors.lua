--[[
   Regression test for building survivors (OpenRA.Mods.RA2 SpawnSurvivors).

   It plays itself. Run
     ./launch-game.sh Game.Mod=yr Launch.Map=survivors Graphics.VSync=False
   and read the "TEST survivors" lines in the lua log. Three cases:
     spawned    a power plant killed by an explosion leaves survivors on its footprint,
                and they stay next to it;
     deathtype  a power plant killed by a damage type it does not list leaves none;
     immobile   a survivor that cannot move stays where it was created, and the game goes on.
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

Results = { }

Report = function(name, passed, detail)
	if Results[name] ~= nil then
		return
	end

	Results[name] = passed
	local verdict = "FAIL"
	if passed then
		verdict = "PASS"
	end

	print("TEST survivors " .. name .. ": " .. verdict .. " (" .. detail .. ")")
	if Results.spawned ~= nil and Results.deathtype ~= nil and Results.immobile ~= nil then
		print("TEST survivors done")
	end
end

Look = function(cell)
	Camera.Position = Map.CenterOfCell(cell)
end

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

-- The power plant lists ExplosionDeath, so the explosion spawns its e1 survivors.
RunSpawned = function(building, deathTypeBuilding, immobileBuilding)
	local before = #Tester.GetActorsByType("e1")
	building.Kill("ExplosionDeath")

	-- The trait creates the survivors at the end of the tick in which the building dies.
	Trigger.AfterDelay(1, function()
		local survivors = Tester.GetActorsByType("e1")
		if #survivors - before < 1 then
			Report("spawned", false, "no survivors")
			RunDeathType(deathTypeBuilding, immobileBuilding)
			return
		end

		for _, survivor in ipairs(survivors) do
			if not InFootprint(survivor.Location, SpotSpawned) then
				Report("spawned", false, "a survivor appeared off the footprint")
				RunDeathType(deathTypeBuilding, immobileBuilding)
				return
			end
		end

		Trigger.AfterDelay(SettleTime, function()
			for _, survivor in ipairs(survivors) do
				if survivor.IsDead or not NextToFootprint(survivor.Location, SpotSpawned) then
					Report("spawned", false, "a survivor walked away from the building")
					RunDeathType(deathTypeBuilding, immobileBuilding)
					return
				end

				if not survivor.IsIdle then
					Report("spawned", false, "a survivor is still moving")
					RunDeathType(deathTypeBuilding, immobileBuilding)
					return
				end
			end

			Report("spawned", true, #survivors .. " survivors stayed next to the building")
			RunDeathType(deathTypeBuilding, immobileBuilding)
		end)
	end)
end

-- A second power plant, killed by a damage type it does not list, leaves no survivors.
RunDeathType = function(building, immobileBuilding)
	local before = #Tester.GetActorsByType("e1")
	building.Kill("UnlistedDeath")

	Trigger.AfterDelay(1, function()
		local spawned = #Tester.GetActorsByType("e1") - before
		if spawned == 0 then
			Report("deathtype", true, "no survivors")
		else
			Report("deathtype", false, spawned .. " survivors for a damage type the building does not list")
		end

		RunImmobile(immobileBuilding)
	end)
end

-- The survivortest building's only survivor is a camera, which cannot move: nudging it must not
-- crash the game.
RunImmobile = function(building)
	building.Kill("ExplosionDeath")

	Trigger.AfterDelay(1, function()
		local cameras = Tester.GetActorsByType("camera")
		if #cameras ~= 1 or not InFootprint(cameras[1].Location, SpotImmobile) then
			Report("immobile", false, "expected one survivor on the footprint, found " .. #cameras)
			return
		end

		local camera = cameras[1]
		Trigger.AfterDelay(SettleTime, function()
			if not camera.IsDead and InFootprint(camera.Location, SpotImmobile) then
				Report("immobile", true, "it stayed on the footprint")
			else
				Report("immobile", false, "it moved or was removed")
			end
		end)
	end)
end

WorldLoaded = function()
	print("TEST survivors started")
	Look(View)

	local spawnedBuilding = Actor.Create("gapowr", true, { Owner = Tester, Location = SpotSpawned })
	local deathTypeBuilding = Actor.Create("gapowr", true, { Owner = Tester, Location = SpotDeathType })
	local immobileBuilding = Actor.Create("survivortest", true, { Owner = Tester, Location = SpotImmobile })

	-- Let the buildings finish being created before killing the first one.
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		RunSpawned(spawnedBuilding, deathTypeBuilding, immobileBuilding)
	end)
end
