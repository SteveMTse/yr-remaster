--[[
   The combat map plays every duel of cases.lua at once and logs, for each, how many times its target
   took harm, and the ticks of the first hit and of its death; tools/fidelity/combat.py judges the log
   against the game's formula (docs/design/fidelity-harness.md, "The combat map in detail").
   It plays itself. Run tools/testmaps/run_test_map.py combat, then tools/fidelity/fidelity.py combat.
]]

-- The arenas are laid out in map positions (u across, v down), which the isometric grid turns into
-- cells: a step of one u is a cell diagonally, a step of two v one cell down and one across. The
-- spacing keeps an arena's units about 15 cells or more from any other arena's, past every case's
-- weapon range.
ArenaColumns = 9 -- arenas per row before the layout wraps to a new row
ArenaRows = 6 -- rows of arenas, so that the last stays inside the map's bounds
ColumnSpacing = 13 -- map positions across between neighbouring arenas
RowSpacing = 24 -- map positions down between rows; even, so every origin is on an even row
FirstArena = { U = 6, V = 8 } -- map position of case 1's origin
SettleDelay = DateTime.Seconds(5) -- lets every actor finish appearing before any shot
DuelLimit = DateTime.Seconds(180) -- the longest a duel may take, counted from the attack order

Duels = {} -- by case name: its two actors, the hits so far, the first hit's tick and whether it is over

local total = #CombatCases
local timeouts = 0
local died = 0

-- ArenaOrigin returns the cell of the 1-based case index's arena origin: its map position, laid out
-- in rows, turned into a cell as the engine's MPos.ToCPos does for an even row.
function ArenaOrigin(index)
	local u = FirstArena.U + ((index - 1) % ArenaColumns) * ColumnSpacing
	local v = FirstArena.V + math.floor((index - 1) / ArenaColumns) * RowSpacing
	local y = v / 2 - u
	return CPos.New(v - y, y)
end

-- CaseDone closes one duel exactly once and reports the map result when the last one ends.
local function CaseDone(duel)
	if duel.Done then
		return
	end
	duel.Done = true
	if died + timeouts == total then
		print("COMBAT done")
		TestMap.Report("duels", timeouts == 0, died .. " of " .. total .. " targets died")
	end
end

-- Closes a case whose target outlived the limit or its attacker, and logs it as a timeout.
local function TimeOut(name, duel)
	timeouts = timeouts + 1
	print("COMBAT " .. name .. " timeout hits=" .. duel.Hits)
	CaseDone(duel)
end

-- HoldAllFire keeps every unit of both players from choosing targets of its own, the ones that join
-- them during the game too (a wreck's crew, a miner's slaves), and sweeps again a second later.
local function HoldAllFire(players)
	for _, player in ipairs(players) do
		for _, actor in ipairs(player.GetActors()) do
			actor.Stance = "HoldFire"
		end
	end
	Trigger.AfterDelay(DateTime.Seconds(1), function() HoldAllFire(players) end)
end

-- WorldLoaded builds every arena, wires the duel bookkeeping and schedules the fight.
function WorldLoaded()
	local attackers = Player.GetPlayer("Attackers")
	local targets = Player.GetPlayer("Targets")

	TestMap.Start("combat", { "duels" })
	if total > ArenaColumns * ArenaRows then
		TestMap.Report("duels", false, total .. " cases for " .. ArenaColumns * ArenaRows .. " arenas")
		return
	end

	for index, case in ipairs(CombatCases) do
		local origin = ArenaOrigin(index)
		local target = Actor.Create(case.Target, true, {
			Owner = targets,
			Location = origin,
			Facing = Angle.West,
		})
		local attacker = Actor.Create(case.Attacker, true, {
			Owner = attackers,
			Location = origin - CVec.New(case.Distance, 0),
			Facing = Angle.East,
		})
		local duel = { Attacker = attacker, Target = target, Hits = 0, Done = false }
		Duels[case.Name] = duel

		-- They join the world at the end of this tick, so HoldAllFire finds them a second later only.
		attacker.Stance = "HoldFire"
		target.Stance = "HoldFire"

		Trigger.OnDamaged(target, function(_, _, damage)
			if damage > 0 and not duel.Done then
				duel.Hits = duel.Hits + 1
				if duel.First == nil then
					duel.First = DateTime.GameTime
				end
			end
		end)

		Trigger.OnKilled(target, function()
			if not duel.Done then
				died = died + 1
				local first = duel.First or "none"
				print("COMBAT " .. case.Name .. " hits=" .. duel.Hits ..
					" first=" .. first .. " dead=" .. DateTime.GameTime)
				CaseDone(duel)
			end
		end)

		Trigger.OnKilled(attacker, function()
			if not duel.Done then
				TimeOut(case.Name, duel)
			end
		end)
	end

	HoldAllFire({ attackers, targets })

	Trigger.AfterDelay(SettleDelay, function()
		for _, case in ipairs(CombatCases) do
			local duel = Duels[case.Name]
			if not duel.Done then
				duel.Attacker.Attack(duel.Target, true, true)
			end
		end
	end)

	Trigger.AfterDelay(SettleDelay + DuelLimit, function()
		for _, case in ipairs(CombatCases) do
			local duel = Duels[case.Name]
			if not duel.Done then
				TimeOut(case.Name, duel)
			end
		end
	end)
end
