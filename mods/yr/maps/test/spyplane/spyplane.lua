--[[
   Regression test for the Soviet spy plane power: a radar charges it, and used on a cell it sends a plane from an
   edge of the map over that cell and on off the map, and leaves a camera there that reveals the area around it
   until a few seconds after the plane has gone.

   It plays itself. Run
     tools/testmaps/run_test_map.py spyplane
   which starts the game on this map and prints the "TEST spyplane" lines of the lua log.
   Tester, Soviet, with two reactors and a radar; Enemy, Allied, with one power plant far from them:
     hidden        five seconds in, Tester has not discovered the plant;
     charges       the power is not ready at first, and it charges;
     flies         used on the plant's cell, it spends its charge and sends one plane;
     reveals       within a minute Tester discovers the plant, with the power's camera on the plant's cell;
     camera-goes   within a minute after that the camera is gone.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at the
   plant's cell once the power is used, so a run can also be watched.

   Unlike the other test maps, this one keeps the fog and the shroud, so the script can tell what Tester sees. Its
   rules shorten the power's charge to ten seconds and make the engine report when Tester first sees the plant
   (Trigger.OnDiscovered). The power is used as a player uses it (OrderSupportPower), through its charge.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

PowerOrderName = "SovietSpyPlane"
PlaneType = "spyp"
CameraType = "camera.spyplane"

-- A cell is on this isometric map only where its x is well above its y. Tester's base stands along row 20, and the
-- plant far east of it, outside what Tester's buildings see.
ReactorCells = { CPos.New(36, 20), CPos.New(40, 20) }
RadarCell = CPos.New(45, 20)
TargetCell = CPos.New(90, 30)

-- Actors a script creates join the world only at the end of the tick, so the plant is watched, and the power's plane
-- counted, a second after they are placed.
SettleDelay = DateTime.Seconds(1)

-- The engine looks for discoveries once a second, so five seconds show what Tester sees at the start, and they end
-- well before the power's ten-second charge does.
HiddenDelay = DateTime.Seconds(5)

-- The plane crosses the map in far less than a minute, and the camera goes a few seconds after it.
RevealTimeout = DateTime.Minutes(1)
CameraTimeout = DateTime.Minutes(1)
PollDelay = DateTime.Seconds(1)

-- Tester may discover the plant at any time, so the discovery trigger records it, with the cell of the camera that
-- was up at that moment (nil if none was), for the cases to read.
PlantSeen = false
CameraCellWhenSeen = nil

local function Count(number, noun)
	if number == 1 then
		return "1 " .. noun
	end

	return number .. " " .. noun .. "s"
end

-- The cell of Tester's spy plane camera, or nil while it has none.
local function CameraCell()
	local cameras = Tester.GetActorsByType(CameraType)
	if #cameras == 0 then
		return nil
	end

	return cameras[1].Location
end

local function WatchForDiscovery(plant)
	Trigger.OnDiscovered(plant, function(_, discoverer)
		if discoverer == Tester then
			PlantSeen = true
			CameraCellWhenSeen = CameraCell()
		end
	end)
end

local function RunHidden(onDone)
	Trigger.AfterDelay(HiddenDelay, function()
		if PlantSeen then
			TestMap.Report("hidden", false, "Tester saw the plant before the power was used")
			return
		end

		TestMap.Report("hidden", true, "the plant is hidden from Tester")
		onDone()
	end)
end

local function RunCharges(onDone)
	if Tester.IsSupportPowerReady(PowerOrderName) then
		TestMap.Report("charges", false, "the power was ready before its charge had run")
		return
	end

	TestMap.WhenPowerReady(Tester, PowerOrderName, "charges", function()
		TestMap.Report("charges", true, "the power was not ready at first, and charged")
		onDone()
	end)
end

local function RunFlies(onDone)
	TestMap.Look(TargetCell)
	Tester.OrderSupportPower(PowerOrderName, TargetCell)

	Trigger.AfterDelay(SettleDelay, function()
		local planes = #Tester.GetActorsByType(PlaneType)
		local ready = Tester.IsSupportPowerReady(PowerOrderName)
		local charge = "spent"
		if ready then
			charge = "still ready"
		end

		local passed = planes == 1 and not ready
		TestMap.Report("flies", passed, "Tester has " .. Count(planes, "spy plane") .. ", and the power's charge is "
			.. charge)
		if passed then
			onDone()
		end
	end)
end

local function RunReveals(onDone)
	local waited = 0

	local function Check()
		if PlantSeen then
			if CameraCellWhenSeen == nil then
				TestMap.Report("reveals", false, "Tester saw the plant with no spy plane camera up")
			elseif CameraCellWhenSeen ~= TargetCell then
				TestMap.Report("reveals", false, "Tester saw the plant with the camera on " .. tostring(CameraCellWhenSeen))
			else
				TestMap.Report("reveals", true, "Tester saw the plant with the camera on " .. tostring(TargetCell))
				onDone()
			end
		elseif waited >= RevealTimeout then
			TestMap.Report("reveals", false, "Tester has not seen the plant a minute after using the power")
		else
			waited = waited + PollDelay
			Trigger.AfterDelay(PollDelay, Check)
		end
	end

	Check()
end

local function RunCameraGoes()
	local waited = 0

	local function Check()
		if CameraCell() == nil then
			TestMap.Report("camera-goes", true, "the camera is gone")
		elseif waited >= CameraTimeout then
			TestMap.Report("camera-goes", false, "the camera is still up a minute after Tester saw the plant")
		else
			waited = waited + PollDelay
			Trigger.AfterDelay(PollDelay, Check)
		end
	end

	Check()
end

WorldLoaded = function()
	TestMap.Start("spyplane", { "hidden", "charges", "flies", "reveals", "camera-goes" })

	for _, cell in ipairs(ReactorCells) do
		Actor.Create("napowr", true, { Owner = Tester, Location = cell })
	end

	Actor.Create("naradr", true, { Owner = Tester, Location = RadarCell })
	local plant = Actor.Create("gapowr", true, { Owner = Enemy, Location = TargetCell })

	Trigger.AfterDelay(SettleDelay, function()
		WatchForDiscovery(plant)
	end)

	RunHidden(function()
		RunCharges(function()
			RunFlies(function()
				RunReveals(RunCameraGoes)
			end)
		end)
	end)
end
