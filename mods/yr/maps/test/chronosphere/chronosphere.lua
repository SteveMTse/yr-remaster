--[[
   Regression test for the chronosphere: charged, it moves the vehicles in the three by three cells around one cell to
   the same places around another, kills the infantry it would move, and leaves the vehicles where they landed.

   It plays itself. Run
     tools/testmaps/run_test_map.py chronosphere
   which starts the game on this map and prints the "TEST chronosphere" lines of the lua log.
   Tester, Allied, with two power plants, a chronosphere, and a tank with a GI beside it, and another tank and GI
   beside them that a temporal beam holds:
     charges  the power is not ready at first, and it charges;
     shifts   used to move the tank's cells to others far off, it spends its charge and moves the tank there;
     kills    the GI it would have moved with the tank dies instead;
     held     the held tank and GI, in the cells it moved, are where they stood, and alive;
     stays    the tank is still there after the time a shifted unit could come back.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at the
   destination once the power is used, so a run can also be watched.

   The map's rules cut the power's charge to ten seconds, and the time a shifted unit could come back to ten. The power
   is used as a player uses it (OrderSupportPower), through its charge. The script holds the second tank and GI by
   granting them a temporal beam's frozen condition, as the beam's hold does.
]]

Tester = Player.GetPlayer("Tester")

PowerOrderName = "Chronoshift"

-- A cell is on this isometric map only where its x is well above its y. The tank and the GI stand in the three by
-- three cells around the source cell, which the power moves; the destination is open ground far from them.
PlantCells = { CPos.New(36, 20), CPos.New(40, 20) }
ChronosphereCell = CPos.New(45, 20)
SourceCell = CPos.New(60, 20)
InfantryCell = CPos.New(61, 20)
DestinationCell = CPos.New(80, 30)

-- Actors a script creates join the world only at the end of the tick, so the power is first read, and what it did, a
-- second later.
SettleDelay = DateTime.Seconds(1)

-- Five seconds past the ten after which a shifted unit could come back.
StaySeconds = 15
StayDelay = DateTime.Seconds(StaySeconds)

-- The tank and the GI that the power moves, placed by WorldLoaded.
Tank = nil
Infantry = nil

-- The tank and the GI that a beam holds, placed by WorldLoaded in the three by three cells around the source cell,
-- where the power would move the tank and kill the GI were they not held.
HeldTankCell = CPos.New(59, 20)
HeldInfantryCell = CPos.New(60, 21)
HeldTank = nil
HeldInfantry = nil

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

local function RunShifts(onDone)
	TestMap.Look(DestinationCell)
	Tester.OrderSupportPower(PowerOrderName, DestinationCell, SourceCell)

	Trigger.AfterDelay(SettleDelay, function()
		local spent = not Tester.IsSupportPowerReady(PowerOrderName)
		local charge = "spent"
		if not spent then
			charge = "still ready"
		end

		local place = "dead"
		if not Tank.IsDead then
			place = "on " .. tostring(Tank.Location)
		end

		local passed = spent and not Tank.IsDead and Tank.Location == DestinationCell
		TestMap.Report("shifts", passed, "the tank is " .. place .. ", and the power's charge is " .. charge)
		if passed then
			onDone()
		end
	end)
end

local function RunKills(onDone)
	if not Infantry.IsDead then
		TestMap.Report("kills", false, "the GI is alive on " .. tostring(Infantry.Location))
		return
	end

	TestMap.Report("kills", true, "the GI died in the shift")
	onDone()
end

-- Where a held actor is, for the held case's detail.
local function Whereabouts(actor)
	if actor.IsDead then
		return "dead"
	end

	local cell = actor.Location
	return "on " .. cell.X .. "," .. cell.Y
end

-- The power has moved the cells the held tank and GI stand in, as shifts and kills show, and left both where they
-- stood, alive.
local function RunHeld(onDone)
	local passed = not HeldTank.IsDead and HeldTank.Location == HeldTankCell
		and not HeldInfantry.IsDead and HeldInfantry.Location == HeldInfantryCell
	TestMap.Report("held", passed, "the held tank is " .. Whereabouts(HeldTank) .. ", the held GI "
		.. Whereabouts(HeldInfantry))
	if passed then
		onDone()
	end
end

local function RunStays()
	Trigger.AfterDelay(StayDelay, function()
		local after = StaySeconds .. " seconds after the shift the tank "
		if Tank.IsDead then
			TestMap.Report("stays", false, after .. "is dead")
		elseif Tank.Location == DestinationCell then
			TestMap.Report("stays", true, after .. "is still on " .. tostring(Tank.Location))
		else
			TestMap.Report("stays", false, after .. "has moved to " .. tostring(Tank.Location))
		end
	end)
end

WorldLoaded = function()
	TestMap.Start("chronosphere", { "charges", "shifts", "kills", "held", "stays" })

	for _, cell in ipairs(PlantCells) do
		Actor.Create("gapowr", true, { Owner = Tester, Location = cell })
	end

	Actor.Create("gacsph", true, { Owner = Tester, Location = ChronosphereCell })
	Tank = Actor.Create("mtnk", true, { Owner = Tester, Location = SourceCell })
	Infantry = Actor.Create("e1", true, { Owner = Tester, Location = InfantryCell })
	HeldTank = Actor.Create("mtnk", true, { Owner = Tester, Location = HeldTankCell })
	HeldInfantry = Actor.Create("e1", true, { Owner = Tester, Location = HeldInfantryCell })

	Trigger.AfterDelay(SettleDelay, function()
		HeldTank.GrantCondition("chronodisable")
		HeldInfantry.GrantCondition("chronodisable")
		RunCharges(function()
			RunShifts(function()
				RunKills(function()
					RunHeld(RunStays)
				end)
			end)
		end)
	end)
end
