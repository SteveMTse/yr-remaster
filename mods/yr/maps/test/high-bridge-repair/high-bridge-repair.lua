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
     once      two engineers whom clicks send into two huts on the bridge in one tick, whose repairs reach each
               fallen section in one tick, bring it back once;
     healed    the repair heals a section that stood, damaged;
     repaired  every fallen section is back, and the tank crosses;
     demolished C4 on a hut brings down every section, and the tank on the deck with them.
]]

-- luacheck: read globals Deck59 Deck62 Deck65 Deck68 Deck71

Tester = Player.GetPlayer("Tester")
Neutral = Player.GetPlayer("Neutral")

-- Two huts on the bridge's western end, one on each side of the deck and three cells from its first section, as far
-- as a mission's huts stand, each with an engineer at the same place beside it, so that both get into their huts in
-- the same tick.
HutCells = { CPos.New(56, 24), CPos.New(56, 20) }
EngineerOffset = CVec.New(-1, 3)
FallenCells = { CPos.New(62, 22), CPos.New(68, 22) }
StartCell = CPos.New(60, 22)
FarCell = CPos.New(65, 22)

-- The tank that tries to cross, and the huts, which the later cases share.
Crosser = nil
Huts = nil

-- Far more than a few shells, a walk to the hut or a drive along a few cells of the deck take.
ActTimeout = DateTime.Seconds(60)

-- The actors of the type that lie at the cell.
PiecesAt = function(type, cell)
	local pieces = {}
	for _, piece in ipairs(Neutral.GetActorsByType(type)) do
		if piece.Location.X == cell.X and piece.Location.Y == cell.Y then
			pieces[#pieces + 1] = piece
		end
	end

	return pieces
end

-- The actor of the type that lies at the cell, or nil.
PieceAt = function(type, cell)
	return PiecesAt(type, cell)[1]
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

-- Every fallen section stands again, once.
SectionsBack = function()
	for _, cell in ipairs(FallenCells) do
		if #PiecesAt("bridge1", cell) ~= 1 or PieceAt("bridge1.dead", cell) ~= nil then
			return false
		end
	end

	return true
end

CheckOnce = function(onDone)
	local case = "once"
	local damaged = Deck65
	damaged.Health = math.floor(damaged.MaxHealth / 2)
	Huts = {}
	local engineers = {}
	for i, cell in ipairs(HutCells) do
		Huts[i] = Actor.Create("cabhut", true, { Owner = Neutral, Location = cell })
		engineers[i] = Actor.Create("engineer", true, { Owner = Tester, Location = cell + EngineerOffset })
	end

	Trigger.AfterDelay(DateTime.Seconds(1), function()
		for i, engineer in ipairs(engineers) do
			local order = engineer.ClickOn(Huts[i])
			if order ~= "RepairBridge" then
				TestMap.Report(case, false, "a click on a hut gives an engineer " .. tostring(order))
				return
			end
		end

		local function Done()
			return SectionsBack() or #PiecesAt("bridge1", FallenCells[1]) > 1 or #PiecesAt("bridge1", FallenCells[2]) > 1
		end

		TestMap.WaitFor(case, Done, ActTimeout, function()
			-- Let a second section that a later step would make show, as it would the next tick.
			Trigger.AfterDelay(DateTime.Seconds(3), function()
				local first, second = #PiecesAt("bridge1", FallenCells[1]), #PiecesAt("bridge1", FallenCells[2])
				local passed = SectionsBack()
				TestMap.Report(case, passed, "the fallen sections stand " .. first .. " and " .. second .. " times")
				if passed then
					onDone()
				end
			end)
		end, "the fallen sections never came back")
	end)
end

CheckHealed = function(onDone)
	local case = "healed"
	TestMap.WaitFor(case, function() return Deck65.Health == Deck65.MaxHealth end, ActTimeout, function()
		TestMap.Report(case, true, "the damaged section is whole")
		onDone()
	end, "the damaged section was never healed")
end

CheckRepaired = function(onDone)
	local case = "repaired"
	Crosser.Move(OnDeck(FarCell))
	TestMap.WaitFor(case, function() return Crosser.Location == OnDeck(FarCell) end, ActTimeout, function()
		TestMap.Report(case, true, "both sections are back, and the tank crossed")
		onDone()
	end, "the sections are back, but the tank never crossed")
end

CheckDemolished = function()
	local case = "demolished"
	local commando = Actor.Create("tany", true, { Owner = Tester, Location = HutCells[1] + EngineerOffset })
	commando.Demolish(Huts[1])
	local sections = { Deck59, Deck65, Deck71 }
	local function Down()
		for _, section in ipairs(sections) do
			if not section.IsDead then
				return false
			end
		end

		return Crosser.IsDead
	end

	TestMap.WaitFor(case, Down, ActTimeout, function()
		TestMap.Report(case, true, "the sections at both ends and in the middle fell, with the tank on the deck")
	end, "a section stands, or the tank on the deck, after a minute")
end

WorldLoaded = function()
	TestMap.Start("high-bridge-repair", { "hit", "falls", "blocked", "once", "healed", "repaired", "demolished" })
	TestMap.Look(StartCell)
	TestMap.RunInTurn({ CheckHit, CheckFalls, CheckBlocked, CheckOnce, CheckHealed, CheckRepaired, CheckDemolished })
end
