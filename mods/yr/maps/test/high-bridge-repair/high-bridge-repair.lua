--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   A high bridge's deck destroyed and repaired (docs/design/original-mechanics.md, D-415). The deck leads along x on
   the map's middle row, a section on each step, and the repairers' hut stands by its western end. The cases, one
   after another:
     hit       a tank that fires at a section brings it down, and the section's dead actor takes its place;
     falls     a section that falls takes with it the soldier and the tank on its cells, and not the soldier on
               another section, nor the one on the ground beneath it;
     blocked   a tank on the deck can't cross where a section has fallen;
     repaired  an engineer whom a click sends into the hut brings every fallen section back, and the tank crosses.
]]

-- luacheck: read globals Deck62 Deck68

Tester = Player.GetPlayer("Tester")
Neutral = Player.GetPlayer("Neutral")

HutCell = CPos.New(57, 24)
FallenCells = { CPos.New(62, 22), CPos.New(68, 22) }
StartCell = CPos.New(60, 22)
FarCell = CPos.New(65, 22)

-- The tank that tries to cross, which the last two cases share.
Crosser = nil

-- Far more than a few shells, a walk to the hut or a drive along a few cells of the deck take.
ActTimeout = DateTime.Seconds(60)

-- The actor of the type that lies at the cell, or nil.
PieceAt = function(type, cell)
	for _, piece in ipairs(Neutral.GetActorsByType(type)) do
		if piece.Location.X == cell.X and piece.Location.Y == cell.Y then
			return piece
		end
	end

	return nil
end

CheckHit = function(onDone)
	local case = "hit"
	local tank = Actor.Create("htnk", true, { Owner = Tester, Location = CPos.New(68, 27), Facing = Angle.North })
	tank.Attack(Deck68, true, true)
	TestMap.WaitFor(case, function() return Deck68.IsDead and PieceAt("bridge1.dead", FallenCells[2]) ~= nil end,
		ActTimeout, function()
			tank.Stop()
			TestMap.Report(case, true, "the section fell and its dead actor lies in its place")
			onDone()
		end, "the section stands after a minute of fire")
end

CheckFalls = function(onDone)
	local case = "falls"
	local soldier = CreateOnDeck("e1", Tester, CPos.New(62, 21))
	local tank = CreateOnDeck("htnk", Tester, CPos.New(62, 23))
	local other = CreateOnDeck("e1", Tester, CPos.New(65, 22))
	local beneath = CreateHoldingFire("e1", Tester, CPos.New(62, 22))
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		Deck62.Kill()
		Trigger.AfterDelay(DateTime.Seconds(1), function()
			local passed = soldier.IsDead and tank.IsDead and not other.IsDead and not beneath.IsDead
				and PieceAt("bridge1.dead", FallenCells[1]) ~= nil
			TestMap.Report(case, passed, "on the section: soldier dead " .. tostring(soldier.IsDead) .. ", tank dead "
				.. tostring(tank.IsDead) .. "; another section's soldier dead " .. tostring(other.IsDead)
				.. ", the one beneath dead " .. tostring(beneath.IsDead))
			if passed then
				other.Destroy()
				beneath.Destroy()
				onDone()
			end
		end)
	end)
end

CheckBlocked = function(onDone)
	local case = "blocked"
	Crosser = CreateOnDeck("htnk", Tester, StartCell)
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		Crosser.Move(OnDeck(FarCell))
		Trigger.AfterDelay(DateTime.Seconds(20), function()
			local location = Crosser.Location
			local passed = not Crosser.IsDead and location.X < FallenCells[1].X and location.Layer == DeckLayer
			TestMap.Report(case, passed, "the tank stands at " .. location.X .. "," .. location.Y .. " on layer "
				.. location.Layer)
			if passed then
				onDone()
			end
		end)
	end)
end

CheckRepaired = function()
	local case = "repaired"
	local hut = Actor.Create("cabhut", true, { Owner = Neutral, Location = HutCell })
	local engineer = Actor.Create("engineer", true, { Owner = Tester, Location = HutCell + CVec.New(-1, 3) })
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		local order = engineer.ClickOn(hut)
		if order ~= "RepairBridge" then
			TestMap.Report(case, false, "a click on the hut gives the engineer " .. tostring(order))
			return
		end

		local function Repaired()
			for _, cell in ipairs(FallenCells) do
				if PieceAt("bridge1", cell) == nil or PieceAt("bridge1.dead", cell) ~= nil then
					return false
				end
			end

			return true
		end

		TestMap.WaitFor(case, Repaired, ActTimeout, function()
			Crosser.Move(OnDeck(FarCell))
			TestMap.WaitFor(case, function() return Crosser.Location == OnDeck(FarCell) end, ActTimeout, function()
				TestMap.Report(case, true, "both sections are back, and the tank crossed")
			end, "the sections are back, but the tank never crossed")
		end, "the fallen sections never came back")
	end)
end

WorldLoaded = function()
	TestMap.Start("high-bridge-repair", { "hit", "falls", "blocked", "repaired" })
	TestMap.Look(StartCell)
	TestMap.RunInTurn({ CheckHit, CheckFalls, CheckBlocked, CheckRepaired })
end
