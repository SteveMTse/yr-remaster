--[[
   Regression test for the Yuri side's country, MCV and buildings (player.yaml, yuri-structures.yaml and
   yuri-vehicles.yaml): a player of the Yuri country has its side's prerequisite alone; its MCV unfolds into the
   side's construction yard, which packs up into it again, and a yard killed halfway either way leaves nothing
   behind; and the side's buildings listed below are built and placed as a player places them, the naval yard on water
   but not on land and the wall as a line, the barracks and the refinery giving what the side's other buildings ask
   for. The reactor, the cloning vats, the gattling cannon, the tank bunker and the genetic mutator have maps of
   their own.

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-base
   which starts the game on this map and prints the "TEST yuri-base" lines of the lua log.
   Tester, of the Yuri country, is the only player:
     country           Tester's country is yuri, and it has the prerequisite player.yuri but neither other side's;
     deploy            a Yuri MCV unfolds into a Yuri construction yard, which gives Tester the side's structures
                       but not the Soviet side's;
     pack              that yard packs up into a Yuri MCV, and the side's structures go with it;
     killed-deploying  a yard killed as it unfolds leaves neither an MCV nor a yard;
     killed-packing    a yard killed as it packs up leaves no MCV.
   Then Tester gets a construction yard, a nuclear reactor, a radar and a psychic sensor, and builds, one after
   another, these of the side's buildings, placing each through the call a player's click makes, beside what stands:
     refinery          the slave miner's refinery form, built while Tester has no refinery;
     refinery-grant    with it, Tester has the prerequisite refinery;
     barracks          the barracks, built while Tester has no barracks;
     barracks-grant    with it, Tester has the prerequisite barracks;
     war-factory       the war factory;
     grinder           the grinder;
     tech-centre       the tech centre;
     naval-yard-land   the naval yard, which is refused on land;
     naval-yard-water  and placed on water;
     psychic-tower     the psychic tower;
     wall-line         a wall, and a second five cells along the row, which joins the first with walls between;
     dominator         the psychic dominator;
     lost-key          a building of this map's rules that asks for a key, which a stand-in gives Tester: with the
                       stand-in gone while the building waits done, the call that places it refuses it, as the engine
                       drops the order; with the key back, the building is placed on the same cell.
   The cases run one after another, since each building's queue holds one at a time and the later buildings ask
   for the earlier, and a failed case ends the run; every case without a verdict then fails as not run. The map is
   revealed and the camera looks at each case's place, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")

-- Where each MCV case unfolds or packs up, apart from each other and from the base. A cell is on this isometric
-- map only where its x is well above its y, and water covers the cells from x 92 to x 104 between y 4 and y 36.
DeployLane = CPos.New(40, 16)
KilledDeployingLane = CPos.New(52, 16)
KilledPackingCell = CPos.New(39, 28)

-- What the script gives Tester, and where each building it builds goes: apart from each other, each beside a
-- building that lets its owner build next to it, the walls in one row and the naval yard tried on land and then
-- placed on water.
BaseYardCell = CPos.New(80, 20)
ReactorCell = CPos.New(74, 20)
RadarCell = CPos.New(86, 20)
PsychicSensorCell = CPos.New(86, 24)
RefineryCell = CPos.New(80, 25)
BarracksCell = CPos.New(83, 25)
WarFactoryCell = CPos.New(74, 25)
GrinderCell = CPos.New(74, 29)
TechCentreCell = CPos.New(80, 28)
NavalYardLandCell = CPos.New(86, 14)
NavalYardWaterCell = CPos.New(94, 14)
PsychicTowerCell = CPos.New(89, 25)
WallStartCell = CPos.New(74, 34)
WallEndCell = CPos.New(79, 34)
DominatorCell = CPos.New(84, 28)

-- Where the lost-key case's stand-in gives Tester the key, apart from the base, and where the building that asks for
-- it goes, between the reactor and the yard.
KeyCell = CPos.New(60, 30)
LockCell = CPos.New(78, 21)

-- Enough for every building Tester builds here.
StartingCash = 100000

-- The yard the deploy case unfolds, which the pack case packs up.
DeployedYard = nil

-- An actor the script creates joins the world, and the prerequisites it gives with it, at the end of the tick; a
-- second is far longer.
SettleDelay = DateTime.Seconds(1)

-- A building's make animation, during which a construction yard can't pack up, is over well within this.
MakeDelay = DateTime.Seconds(3)

-- A yard told to pack up plays its make animation backwards first, for far longer than this, so it is killed while
-- it packs up.
PackKillDelay = 5

-- What a killed yard would leave behind is there well within this.
KillDelay = DateTime.Seconds(2)

-- Each far longer than what it waits for takes: an MCV turns to unfold first, and this map's rules build every
-- building in seconds. A case that never sees it fails after it.
TransformTimeout = DateTime.Seconds(30)
BuildTimeout = DateTime.Seconds(60)
PlaceTimeout = DateTime.Seconds(5)
GrantTimeout = DateTime.Seconds(10)

-- The first of Tester's actors of the type within two cells of cell in both x and y, or nil.
FindNear = function(type, cell)
	for _, actor in ipairs(Tester.GetActorsByType(type)) do
		if math.abs(actor.Location.X - cell.X) <= 2 and math.abs(actor.Location.Y - cell.Y) <= 2 then
			return actor
		end
	end

	return nil
end

-- Calls onTransformed with the actor's new form once it has turned into one near the cell. It polls every tick, so a
-- case can act on the new actor in the tick it appears, and takes the old type while the actor still lives.
WhenTransformed = function(case, actor, into, cell, onTransformed)
	local from = actor.Type
	local found = nil

	TestMap.Poll(1, TransformTimeout, function()
		if not actor.IsDead then
			return false
		end

		found = FindNear(into, cell)
		return found ~= nil
	end, function()
		onTransformed(found)
	end, function()
		TestMap.Report(case, false, "the " .. from .. " never became a " .. into)
	end)
end

-- Waits for one of Tester's actors of the type to stand at cell and calls onStanding with it.
WhenStanding = function(type, cell, case, onStanding)
	local found = nil

	TestMap.WaitFor(case, function()
		for _, actor in ipairs(Tester.GetActorsByType(type)) do
			if actor.Location == cell then
				found = actor
				return true
			end
		end

		return false
	end, PlaceTimeout, function()
		onStanding(found)
	end, "no " .. type .. " stands at " .. tostring(cell))
end

-- Builds a type through Tester's queue and places it at cell; no function is passed to Build, since a building's
-- handler would wait for a unit that never comes.
BuildAndPlace = function(type, cell, case, onPlaced)
	if not Tester.Build({ type }) then
		TestMap.Report(case, false, "the queue was busy before " .. type .. " was tried")
		return
	end

	TestMap.WaitFor(case, function() return Tester.IsBuildingReady(type) end, BuildTimeout, function()
		if not Tester.PlaceBuilding(type, cell) then
			TestMap.Report(case, false, "a " .. type .. " can't be placed at " .. tostring(cell))
			return
		end

		WhenStanding(type, cell, case, onPlaced)
	end, "no " .. type .. " was ever ready")
end

-- Fails the case if Tester has the prerequisite already, so a grant can't pass on what Tester had before.
CheckLacks = function(prerequisite, case, onLacking)
	if Tester.HasPrerequisites({ prerequisite }) then
		TestMap.Report(case, false, "Tester had " .. prerequisite .. " already")
		return
	end

	onLacking()
end

-- A step that waits for Tester to have the prerequisite and reports its case passed with it.
CheckGrant = function(prerequisite, case)
	return function(onDone)
		TestMap.WaitFor(case, function() return Tester.HasPrerequisites({ prerequisite }) end, GrantTimeout,
			function()
				TestMap.Report(case, true, "Tester has " .. prerequisite .. " now")
				onDone()
			end, "Tester never got " .. prerequisite)
	end
end

-- A step that looks at cell and places the type there, first checking a prerequisite is lacking when one is given.
Placed = function(case, type, cell, lacking)
	local function Place(onDone)
		BuildAndPlace(type, cell, case, function()
			TestMap.Report(case, true, "a " .. type .. " stands at " .. tostring(cell))
			onDone()
		end)
	end

	return function(onDone)
		TestMap.Look(cell)

		if lacking ~= nil then
			CheckLacks(lacking, case, function() Place(onDone) end)
			return
		end

		Place(onDone)
	end
end

-- Tester's country is the Yuri one, and its side's prerequisite alone.
RunCountry = function(onDone)
	local case = "country"

	if Tester.Faction ~= "yuri" then
		TestMap.Report(case, false, "Tester's country is " .. Tester.Faction)
		return
	end

	if not Tester.HasPrerequisites({ "player.yuri" }) then
		TestMap.Report(case, false, "Tester lacks player.yuri")
		return
	end

	if Tester.HasPrerequisites({ "player.soviets" }) or Tester.HasPrerequisites({ "player.allies" }) then
		TestMap.Report(case, false, "Tester has another side's prerequisite")
		return
	end

	TestMap.Report(case, true, "the Yuri country, with its side's prerequisite alone")
	onDone()
end

-- A Yuri MCV unfolds into a Yuri construction yard, which gives the side's structures and not the Soviet side's.
RunDeploy = function(onDone)
	local case = "deploy"

	TestMap.Look(DeployLane)

	CheckLacks("structures.yuri", case, function()
		local mcv = Actor.Create("pcv", true, { Owner = Tester, Location = DeployLane })

		Trigger.AfterDelay(SettleDelay, function()
			mcv.Deploy()

			WhenTransformed(case, mcv, "yacnst", DeployLane, function(yard)
				DeployedYard = yard

				TestMap.WaitFor(case, function() return Tester.HasPrerequisites({ "structures.yuri" }) end, GrantTimeout,
					function()
						if Tester.HasPrerequisites({ "structures.soviets" }) then
							TestMap.Report(case, false, "the yard gave the Soviet side's structures")
							return
						end

						TestMap.Report(case, true,
							"the Yuri MCV unfolded into a Yuri construction yard, which gives the side's structures")
						onDone()
					end, "the yard never gave the side's structures")
			end)
		end)
	end)
end

-- That yard packs up into an MCV again, and the side's structures go with it.
RunPack = function(onDone)
	local case = "pack"

	Trigger.AfterDelay(MakeDelay, function()
		DeployedYard.Deploy()

		WhenTransformed(case, DeployedYard, "pcv", DeployLane, function()
			TestMap.WaitFor(case, function() return not Tester.HasPrerequisites({ "structures.yuri" }) end, GrantTimeout,
				function()
					TestMap.Report(case, true, "the yard packed up into a Yuri MCV, and the side's structures went with it")
					onDone()
				end, "the side's structures outlived the yard")
		end)
	end)
end

-- A yard killed as it unfolds leaves neither an MCV nor a yard.
RunKilledDeploying = function(onDone)
	local case = "killed-deploying"

	TestMap.Look(KilledDeployingLane)

	local mcv = Actor.Create("pcv", true, { Owner = Tester, Location = KilledDeployingLane })

	Trigger.AfterDelay(SettleDelay, function()
		mcv.Deploy()

		WhenTransformed(case, mcv, "yacnst", KilledDeployingLane, function(yard)
			yard.Kill()

			Trigger.AfterDelay(KillDelay, function()
				if FindNear("pcv", KilledDeployingLane) ~= nil then
					TestMap.Report(case, false, "the killed yard left an MCV")
					return
				end

				if FindNear("yacnst", KilledDeployingLane) ~= nil then
					TestMap.Report(case, false, "the killed yard still stands")
					return
				end

				TestMap.Report(case, true, "killed as it unfolded, the yard left nothing behind")
				onDone()
			end)
		end)
	end)
end

-- A yard killed as it packs up leaves no MCV.
RunKilledPacking = function(onDone)
	local case = "killed-packing"

	TestMap.Look(KilledPackingCell)

	local yard = Actor.Create("yacnst", true, { Owner = Tester, Location = KilledPackingCell, Faction = "yuri" })

	Trigger.AfterDelay(MakeDelay, function()
		yard.Deploy()

		Trigger.AfterDelay(PackKillDelay, function()
			if yard.IsDead then
				TestMap.Report(case, false, "the yard had packed up before it could be killed")
				return
			end

			if yard.IsIdle then
				TestMap.Report(case, false, "the yard never began to pack up")
				return
			end

			yard.Kill()

			Trigger.AfterDelay(KillDelay, function()
				if FindNear("pcv", KilledPackingCell) ~= nil then
					TestMap.Report(case, false, "the killed yard left an MCV")
					return
				end

				TestMap.Report(case, true, "killed as it packed up, the yard left no MCV")
				onDone()
			end)
		end)
	end)
end

-- The base the side's buildings are built in. Its power plant and radar are the Soviets', since it stands for what
-- it gives the side's buildings, not for the side's own, which yuri-reactor and psychic-reveal build.
SetUpBase = function(onDone)
	TestMap.Look(BaseYardCell)

	Actor.Create("yacnst", true, { Owner = Tester, Location = BaseYardCell, Faction = "yuri" })
	Actor.Create("nanrct", true, { Owner = Tester, Location = ReactorCell, Faction = "russia" })
	Actor.Create("naradr", true, { Owner = Tester, Location = RadarCell, Faction = "russia" })
	Actor.Create("napsis", true, { Owner = Tester, Location = PsychicSensorCell, Faction = "russia" })

	Trigger.AfterDelay(SettleDelay, onDone)
end

-- Builds one naval yard and tries it on land, which must refuse it, and then on water, where it must stand.
RunNavalYard = function(onDone)
	local land = "naval-yard-land"
	local water = "naval-yard-water"

	TestMap.Look(NavalYardWaterCell)

	if not Tester.Build({ "yayard" }) then
		TestMap.Report(land, false, "the queue was busy before yayard was tried")
		return
	end

	TestMap.WaitFor(land, function() return Tester.IsBuildingReady("yayard") end, BuildTimeout, function()
		if Tester.PlaceBuilding("yayard", NavalYardLandCell) then
			TestMap.Report(land, false, "the naval yard was placed on land")
			return
		end

		TestMap.Report(land, true, "the naval yard was refused on land")

		if not Tester.PlaceBuilding("yayard", NavalYardWaterCell) then
			TestMap.Report(water, false, "the naval yard was refused on water")
			return
		end

		WhenStanding("yayard", NavalYardWaterCell, water, function()
			TestMap.Report(water, true, "a yayard stands on water at " .. tostring(NavalYardWaterCell))
			onDone()
		end)
	end, "no yayard was ever ready")
end

-- A wall and a second five cells along the row join with walls between.
RunWallLine = function(onDone)
	local case = "wall-line"

	TestMap.Look(WallStartCell)

	BuildAndPlace("gafwll", WallStartCell, case, function()
		BuildAndPlace("gafwll", WallEndCell, case, function()
			Trigger.AfterDelay(SettleDelay, function()
				local count = 0
				for _, actor in ipairs(Tester.GetActorsByType("gafwll")) do
					if actor.Location.Y == WallStartCell.Y and actor.Location.X >= WallStartCell.X
						and actor.Location.X <= WallEndCell.X then
						count = count + 1
					end
				end

				local expected = WallEndCell.X - WallStartCell.X + 1
				if count ~= expected then
					TestMap.Report(case, false, "the row holds " .. count .. " walls, not " .. expected)
					return
				end

				TestMap.Report(case, true, "the second wall joined the first with " .. (expected - 2) .. " walls between")
				onDone()
			end)
		end)
	end)
end

-- Builds the map's test building while the stand-in gives Tester its key, and takes the key away while the building
-- waits done: the call that places it must refuse it then, as the engine drops the order of a queue that may no
-- longer build it. Given the key again, Tester builds it once more and places it on the same cell, which shows that
-- the cell was not the reason.
RunLostKey = function(onDone)
	local case = "lost-key"
	local key = Actor.Create("test.key", true, { Owner = Tester, Location = KeyCell, Faction = "russia" })

	TestMap.Look(LockCell)

	Trigger.AfterDelay(SettleDelay, function()
		if not Tester.Build({ "test.lock" }) then
			TestMap.Report(case, false, "the queue was busy before test.lock was tried")
			return
		end

		TestMap.WaitFor(case, function() return Tester.IsBuildingReady("test.lock") end, BuildTimeout, function()
			-- The key leaves Tester's prerequisites before the stand-in's removal triggers run, and the queue gives the
			-- building up only on its next tick: the one moment a queue holds a building it may no longer build.
			Trigger.OnRemovedFromWorld(key, function()
				if Tester.IsBuildingReady("test.lock") then
					TestMap.Report(case, false, "test.lock counted as ready after its key was lost")
					return
				end

				if Tester.PlaceBuilding("test.lock", LockCell) then
					TestMap.Report(case, false, "test.lock was placed after its key was lost")
					return
				end

				Trigger.AfterDelay(1, function()
					Actor.Create("test.key", true, { Owner = Tester, Location = KeyCell, Faction = "russia" })

					Trigger.AfterDelay(SettleDelay, function()
						BuildAndPlace("test.lock", LockCell, case, function()
							TestMap.Report(case, true, "refused while its key was lost, and placed on the cell once it was back")
							onDone()
						end)
					end)
				end)
			end)

			key.Destroy()
		end, "no test.lock was ever ready")
	end)
end

WorldLoaded = function()
	TestMap.Start("yuri-base", { "country", "deploy", "pack", "killed-deploying", "killed-packing", "refinery",
		"refinery-grant", "barracks", "barracks-grant", "war-factory", "grinder", "tech-centre", "naval-yard-land",
		"naval-yard-water", "psychic-tower", "wall-line", "dominator", "lost-key" })

	Tester.Cash = StartingCash

	-- Build doesn't work in the first tick.
	Trigger.AfterDelay(1, function()
		TestMap.RunInTurn({
			RunCountry,
			RunDeploy,
			RunPack,
			RunKilledDeploying,
			RunKilledPacking,
			SetUpBase,
			Placed("refinery", "yarefn", RefineryCell, "refinery"),
			CheckGrant("refinery", "refinery-grant"),
			Placed("barracks", "yabrck", BarracksCell, "barracks"),
			CheckGrant("barracks", "barracks-grant"),
			Placed("war-factory", "yaweap", WarFactoryCell),
			Placed("grinder", "yagrnd", GrinderCell),
			Placed("tech-centre", "yatech", TechCentreCell),
			RunNavalYard,
			Placed("psychic-tower", "yapsyt", PsychicTowerCell),
			RunWallLine,
			Placed("dominator", "yappet", DominatorCell),
			RunLostKey
		})
	end)
end
