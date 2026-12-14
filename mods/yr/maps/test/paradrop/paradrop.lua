--[[
   Regression test for the paratrooper powers: the American air force command drops GIs, and a tech airport drops
   GIs for an Allied owner and conscripts for a Soviet one.

   It plays itself. Run
     tools/testmaps/run_test_map.py paradrop
   which starts the game on this map and prints the "TEST paradrop" lines of the lua log.
   Tester, American, with two power plants, an air force command and a tech airport; Comrade, Tester's Soviet ally,
   with a tech airport of its own:
     charges         none of the three powers is ready at first, and all three charge;
     american-drops  used on a cell, the air force command's power spends its charge and drops Tester's GIs there;
     allied-drops    Tester's tech airport does the same on another cell;
     soviet-drops    Comrade's tech airport drops Comrade's conscripts on a third.
   Each case starts when the one before it has passed, so a failed case ends the run. The camera looks at each drop's
   cell as its power is used, so a run can also be watched.

   The map's rules cut the powers' charge to ten seconds. Each power is used as a player uses it (OrderSupportPower),
   through its charge.
]]

Tester = Player.GetPlayer("Tester")
Comrade = Player.GetPlayer("Comrade")

-- A cell is on this isometric map only where its x is well above its y. The bases stand along rows 20 and 30, and the
-- drops land on cells ten rows apart, so no drop's troops come near another drop's cell.
PlantCells = { CPos.New(36, 20), CPos.New(40, 20) }
CommandCell = CPos.New(45, 20)
TesterAirportCell = CPos.New(50, 20)
ComradeAirportCell = CPos.New(50, 30)

-- Each drop: its case, the player whose power it is, the power's order name, the cell it is used on, and the troops
-- it brings, by actor type and by name.
Drops = {
	{ Case = "american-drops", Player = Tester, OrderName = "AmericanParatroopers", Cell = CPos.New(80, 20),
		TroopType = "e1", TroopName = "GI" },
	{ Case = "allied-drops", Player = Tester, OrderName = "AlliedParatroopers", Cell = CPos.New(80, 30),
		TroopType = "e1", TroopName = "GI" },
	{ Case = "soviet-drops", Player = Comrade, OrderName = "SovietParatroopers", Cell = CPos.New(80, 40),
		TroopType = "e2", TroopName = "conscript" },
}

-- A drop spreads its troops over the cells around its own, and they count once they are this close to it.
DropRadius = WDist.FromCells(5)

-- Actors a script creates join the world only at the end of the tick, so the powers are first read, and a power's
-- state after its use, a second later.
SettleDelay = DateTime.Seconds(1)

-- The plane flies in from the map's edge and the troops float down, well within a minute.
DropTimeout = DateTime.Minutes(1)
PollDelay = DateTime.Seconds(1)

-- "1 GI" or "4 GIs".
local function Count(number, noun)
	if number == 1 then
		return "1 " .. noun
	end

	return number .. " " .. noun .. "s"
end

local function RunCharges(onDone)
	for _, drop in ipairs(Drops) do
		if drop.Player.IsSupportPowerReady(drop.OrderName) then
			TestMap.Report("charges", false, "the " .. drop.OrderName .. " power was ready before its charge had run")
			return
		end
	end

	-- The powers charge side by side, so once one is ready the others are, or nearly.
	local function WaitFor(index)
		local drop = Drops[index]
		if drop == nil then
			TestMap.Report("charges", true, "none of the powers was ready at first, and all charged")
			onDone()
			return
		end

		TestMap.WhenPowerReady(drop.Player, drop.OrderName, "charges", function()
			WaitFor(index + 1)
		end)
	end

	WaitFor(1)
end

local function CountTroops(drop)
	local troops = Map.ActorsInCircle(Map.CenterOfCell(drop.Cell), DropRadius, function(actor)
		return actor.Owner == drop.Player and actor.Type == drop.TroopType
	end)

	return #troops
end

local function RunDrop(drop, onDone)
	TestMap.Look(drop.Cell)
	drop.Player.OrderSupportPower(drop.OrderName, drop.Cell)

	local waited = SettleDelay
	local function Check()
		local troops = CountTroops(drop)
		if troops > 0 then
			TestMap.Report(drop.Case, true, drop.Player.InternalName .. " has " .. Count(troops, drop.TroopName) .. " around "
				.. tostring(drop.Cell))
			onDone()
		elseif waited >= DropTimeout then
			TestMap.Report(drop.Case, false, "a minute after the power's use no " .. drop.TroopName .. " stands around "
				.. tostring(drop.Cell))
		else
			waited = waited + PollDelay
			Trigger.AfterDelay(PollDelay, Check)
		end
	end

	Trigger.AfterDelay(SettleDelay, function()
		if drop.Player.IsSupportPowerReady(drop.OrderName) then
			TestMap.Report(drop.Case, false, "the power was still ready after its use")
			return
		end

		Check()
	end)
end

-- Runs the drop at this index, and once it has passed, the drops after it.
local function RunDropsFrom(index)
	local drop = Drops[index]
	if drop ~= nil then
		RunDrop(drop, function()
			RunDropsFrom(index + 1)
		end)
	end
end

WorldLoaded = function()
	TestMap.Start("paradrop", { "charges", "american-drops", "allied-drops", "soviet-drops" })

	for _, cell in ipairs(PlantCells) do
		Actor.Create("gapowr", true, { Owner = Tester, Location = cell })
	end

	Actor.Create("amradr", true, { Owner = Tester, Location = CommandCell })
	Actor.Create("caairp", true, { Owner = Tester, Location = TesterAirportCell })
	Actor.Create("caairp", true, { Owner = Comrade, Location = ComradeAirportCell })

	Trigger.AfterDelay(SettleDelay, function()
		RunCharges(function()
			RunDropsFrom(1)
		end)
	end)
end
