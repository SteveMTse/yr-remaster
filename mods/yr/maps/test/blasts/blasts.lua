--[[
   Regression test for blasts, what lying down saves a soldier, and shrapnel (docs/design/blasts.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py blasts
   which starts the game on this map and prints the "TEST blasts" lines of the lua log.
   Tester owns what fires, Enemy what is fired at, and Friend is Tester's ally. Each case has a lane of its own, whose
   first cell is its target's; what fires stands six columns west of it. Nothing fires but on an order, and once in a
   case. The cases, in the order they run:
     falls-off              a shell harms what it hits by its whole damage, a tank a cell away by the share there, by
                            the distance of their centres, and one beyond its reach not at all;
     nearest-cell           a shell at a tank harms the power plant beside it by the distance to its nearest cell;
     lying-down             a soldier who was hit standing takes the shell's share for those who lie down of the next;
     missile-hits-one       a missile without a spread does its whole damage to the soldier it is fired at, and
                            none to the other in that cell;
     missile-on-the-move    a missile goes off as it reaches a tank that drives away from it, and doesn't ride along;
     stopped-by-a-wall      a soldier's shot that a wall stops harms the wall, even where two of its pieces meet;
     nearest-first          the shrapnel of a prism beam hits the three enemies nearest to its target, not a fourth
                            within reach, the target itself, the tanks of Tester and Friend beside it, nor a tree;
     what-is-left-over      with no other enemy near, every piece lands on a cell within two of the target;
     dead-throws-too        a target that the beam kills throws the shrapnel all the same;
     none-off-a-building    a beam at a power plant throws none at the enemies beside it;
     none-off-a-naval-yard  nor does one at a naval yard, which is no target of the same types;
     off-a-tree             a beam at a tree throws it, as at a unit;
     elite-shards-break-up  what an elite beam throws breaks up once more, and reaches a tank too far from the target;
     elite-bolt-leaps       an elite Tesla Trooper's bolt leaps to the enemy beside its target.
   Each case runs after the last and its verdict starts the next, so a failed case stops the later ones. The map's
   rules and weapons fix every damage, reach and count that the cases check.
]]

-- The power plants the map places, since a building a script creates plays its build-up first.
-- luacheck: read globals BlastedPlant SparedPlant SparedYard

Tester = Player.GetPlayer("Tester")
Friend = Player.GetPlayer("Friend")
Enemy = Player.GetPlayer("Enemy")
Neutral = Player.GetPlayer("Neutral")

-- The target's cell in each case's lane. A cell is on this isometric map only where its x is well above its y.
FallsOffCell = CPos.New(40, 6)
NearestCellCell = CPos.New(81, 6)
LyingDownCell = CPos.New(100, 6)
MissileHitsOneCell = CPos.New(48, 14)
MissileOnTheMoveCell = CPos.New(58, 6)
StoppedByAWallCell = CPos.New(104, 34)
NearestFirstCell = CPos.New(96, 14)
WhatIsLeftOverCell = CPos.New(56, 24)
DeadThrowsTooCell = CPos.New(76, 24)
OffATreeCell = CPos.New(96, 24)
EliteShardsBreakUpCell = CPos.New(64, 34)
EliteBoltLeapsCell = CPos.New(84, 34)

FiresFrom = CVec.New(-6, 0)

-- What the map's weapons do: a shot's whole damage, a shell's a cell from where it hits, at the share its falloff
-- gives there, and to a soldier lying down, and that of one piece of shrapnel.
WholeDamage = 100
DamageACellAway = 60
DamageLyingDown = 30
ShrapnelDamage = 30
ShrapnelCount = 3

-- A cell is a few units short of 1024 from the next, so that a shell harms what stands there by a point more.
Rounding = 1

-- Two levels take a new unit from rookie to elite.
EliteLevels = 2

-- Actors a script creates join the world only at the end of the tick, so a case gives its first order a second after
-- it places them.
SettleDelay = DateTime.Seconds(1)

-- What fires turns to its target and hits it within a few seconds; what the hit throws lands well within the last.
HitTimeout = DateTime.Seconds(15)

-- The turret turns and the missile catches up with the tank on the move well within this. Were it to ride along, it
-- would go off only when the tank stops, or when its fuel is gone, for which the map gives it much longer.
MissileReachesBy = 120
LandingDelay = DateTime.Seconds(1)

Place = function(type, owner, cell, subCell)
	local actor = Actor.Create(type, true, { Owner = owner, Location = cell, SubCell = subCell, Facing = Angle.East })
	if actor.HasProperty("Stance") then
		actor.Stance = "HoldFire"
	end

	return actor
end

Tank = function(owner, cell)
	return Place("htnk", owner, cell)
end

Lost = function(actor)
	return actor.MaxHealth - actor.Health
end

-- Has a new unit of the type fire at the target from the lane's west, and calls onLanded once the target is hurt or
-- dead and all that the hit throws has landed.
Fire = function(case, type, target, cell, onLanded, levels)
	local shooter = Place(type, Tester, cell + FiresFrom)
	TestMap.Look(cell)

	Trigger.AfterDelay(SettleDelay, function()
		if levels ~= nil then
			shooter.GiveLevels(levels, true)
		end

		local before = target.Health
		shooter.Attack(target, true, true)
		TestMap.Poll(1, HitTimeout, function() return target.IsDead or target.Health < before end, function()
			Trigger.AfterDelay(LandingDelay, onLanded)
		end, function()
			TestMap.Report(case, false, "the " .. type .. " never hit its target")
		end)
	end)
end

-- Fails the case unless every actor lost what is expected of it, and says which didn't. Each entry is a name, an actor
-- and its loss, with how far that may be off if it may be.
AllLost = function(case, expected)
	for _, entry in ipairs(expected) do
		local lost = Lost(entry[2])
		if math.abs(lost - entry[3]) > (entry[4] or 0) then
			TestMap.Report(case, false, "the " .. entry[1] .. " lost " .. lost .. ", not " .. entry[3])
			return false
		end
	end

	return true
end

RunFallsOff = function(onDone)
	local case = "falls-off"
	local target = Tank(Enemy, FallsOffCell)
	local beside = Tank(Enemy, FallsOffCell + CVec.New(0, 1))
	local beyond = Tank(Enemy, FallsOffCell + CVec.New(0, 3))

	Fire(case, "mtnk", target, FallsOffCell, function()
		if AllLost(case, {
			{ "target", target, WholeDamage },
			{ "tank a cell away", beside, DamageACellAway, Rounding },
			{ "tank beyond its reach", beyond, 0 }
		}) then
			TestMap.Report(case, true, "a shell harmed the tank a cell away by the share its falloff gives there")
			onDone()
		end
	end)
end

RunNearestCell = function(onDone)
	local case = "nearest-cell"
	local target = Tank(Enemy, NearestCellCell)

	Fire(case, "mtnk", target, NearestCellCell, function()
		if AllLost(case, {
			{ "target", target, WholeDamage },
			{ "power plant", BlastedPlant, DamageACellAway, Rounding }
		}) then
			TestMap.Report(case, true, "the shell harmed the power plant by the distance to its nearest cell")
			onDone()
		end
	end)
end

RunLyingDown = function(onDone)
	local case = "lying-down"
	local soldier = Place("e2", Enemy, LyingDownCell)

	Fire(case, "mtnk", soldier, LyingDownCell, function()
		if not AllLost(case, { { "standing soldier", soldier, WholeDamage } }) then
			return
		end

		Fire(case, "mtnk", soldier, LyingDownCell, function()
			if AllLost(case, { { "soldier hit twice", soldier, WholeDamage + DamageLyingDown } }) then
				TestMap.Report(case, true, "lying down, the soldier took the shell's share for it")
				onDone()
			end
		end)
	end)
end

RunMissileHitsOne = function(onDone)
	local case = "missile-hits-one"
	local target = Place("e2", Enemy, MissileHitsOneCell, 1)
	local other = Place("e2", Enemy, MissileHitsOneCell, 2)
	local plant = Actor.Create("gapowr", true, { Owner = Enemy, Location = MissileHitsOneCell + CVec.New(-2, 0) })

	Fire(case, "fv", target, MissileHitsOneCell, function()
		if AllLost(case, {
			{ "target", target, WholeDamage },
			{ "other soldier", other, 0 },
			{ "power plant beside him", plant, 0 }
		}) then
			TestMap.Report(case, true, "the missile did its whole damage to the one soldier it was fired at")
			onDone()
		end
	end)
end

-- The tank drives on for far longer than the missile takes to reach it.
RunMissileOnTheMove = function(onDone)
	local case = "missile-on-the-move"
	local target = Tank(Enemy, MissileOnTheMoveCell)
	local shooter = Place("fv", Tester, MissileOnTheMoveCell + CVec.New(-3, 0))
	TestMap.Look(MissileOnTheMoveCell)

	Trigger.AfterDelay(SettleDelay, function()
		target.Move(MissileOnTheMoveCell + CVec.New(16, 0))
		shooter.Attack(target, true, true)
		TestMap.Poll(1, MissileReachesBy, function() return Lost(target) > 0 end, function()
			TestMap.Report(case, true, "the missile went off on the tank as it drove")
			onDone()
		end, function()
			TestMap.Report(case, false, "the missile didn't go off as it reached the tank")
		end)
	end)
end

-- The shot goes from one row to the next, and so crosses the wall halfway where two of its pieces meet.
RunStoppedByAWall = function(onDone)
	local case = "stopped-by-a-wall"
	local target = Tank(Enemy, StoppedByAWallCell)
	local shooter = Place("e1", Tester, StoppedByAWallCell + CVec.New(-6, 1))
	local wall = { }
	for y = -1, 2 do
		wall[#wall + 1] = Actor.Create("gawall", true, { Owner = Enemy, Location = StoppedByAWallCell + CVec.New(-3, y) })
	end
	TestMap.Look(StoppedByAWallCell)

	local WallLost = function()
		local lost = 0
		for _, piece in ipairs(wall) do
			lost = lost + Lost(piece)
		end

		return lost
	end

	Trigger.AfterDelay(SettleDelay, function()
		shooter.Attack(target, true, true)
		TestMap.Poll(1, HitTimeout, function() return WallLost() > 0 or Lost(target) > 0 end, function()
			local stopped = Lost(target) == 0
			TestMap.Report(case, stopped, stopped and "the shot harmed the wall" or "the shot passed the wall")
			if stopped then
				onDone()
			end
		end, function()
			TestMap.Report(case, false, "the shot harmed neither the wall nor the tank behind it")
		end)
	end)
end

RunNearestFirst = function(onDone)
	local case = "nearest-first"
	local target = Tank(Enemy, NearestFirstCell)
	local farthest = Tank(Enemy, NearestFirstCell + CVec.New(2, 3))
	local third = Tank(Enemy, NearestFirstCell + CVec.New(3, 0))
	local second = Tank(Enemy, NearestFirstCell + CVec.New(0, 2))
	local first = Tank(Enemy, NearestFirstCell + CVec.New(1, 1))
	Actor.Create("tree01", true, { Owner = Neutral, Location = NearestFirstCell + CVec.New(0, 1) })
	local own = Tank(Tester, NearestFirstCell + CVec.New(0, -1))
	local friend = Tank(Friend, NearestFirstCell + CVec.New(1, 0))

	Fire(case, "sref", target, NearestFirstCell, function()
		if AllLost(case, {
			{ "target", target, WholeDamage },
			{ "nearest enemy", first, ShrapnelDamage },
			{ "second enemy", second, ShrapnelDamage },
			{ "third enemy", third, ShrapnelDamage },
			{ "farthest enemy", farthest, 0 },
			{ "tank of the firer's own", own, 0 },
			{ "ally's tank", friend, 0 }
		}) then
			TestMap.Report(case, true, "the shrapnel hit the three nearest enemies alone")
			onDone()
		end
	end)
end

-- Tester's own tanks fill the cells within two of the target, so every piece harms one of them or the target.
RunWhatIsLeftOver = function(onDone)
	local case = "what-is-left-over"
	local target = Tank(Enemy, WhatIsLeftOverCell)
	local around = { target }
	for x = -2, 2 do
		for y = -2, 2 do
			if x ~= 0 or y ~= 0 then
				around[#around + 1] = Tank(Tester, WhatIsLeftOverCell + CVec.New(x, y))
			end
		end
	end

	Fire(case, "sref", target, WhatIsLeftOverCell, function()
		local lost = 0
		for _, tank in ipairs(around) do
			lost = lost + Lost(tank)
		end

		local pieces = (lost - WholeDamage) / ShrapnelDamage
		local detail = pieces .. " pieces landed within two cells of the target"
		TestMap.Report(case, pieces == ShrapnelCount, detail)
		if pieces == ShrapnelCount then
			onDone()
		end
	end)
end

-- Places as many enemies around the cell as a beam throws pieces, so that none is left over to land where it may, and
-- returns what each is expected to lose.
EnemiesForEachPiece = function(cell)
	local expected = { }
	for piece, offset in ipairs({ CVec.New(0, 1), CVec.New(1, 0), CVec.New(1, 1) }) do
		expected[piece] = { "tank " .. piece .. " beside the target", Tank(Enemy, cell + offset), ShrapnelDamage }
	end

	return expected
end

RunDeadThrowsToo = function(onDone)
	local case = "dead-throws-too"
	local target = Tank(Enemy, DeadThrowsTooCell)
	local beside = EnemiesForEachPiece(DeadThrowsTooCell)
	target.Health = 1

	Fire(case, "sref", target, DeadThrowsTooCell, function()
		if not target.IsDead then
			TestMap.Report(case, false, "the beam didn't kill its target")
		elseif AllLost(case, beside) then
			TestMap.Report(case, true, "the shrapnel hit the tanks beside the one that the beam killed")
			onDone()
		end
	end)
end

ThrowsNothingOff = function(case, building, onDone)
	local beside = Tank(Enemy, building.Location + CVec.New(0, -1))

	Fire(case, "sref", building, building.Location, function()
		if AllLost(case, { { building.Type, building, WholeDamage }, { "tank beside it", beside, 0 } }) then
			TestMap.Report(case, true, "the beam threw nothing off the " .. building.Type)
			onDone()
		end
	end)
end

RunNoneOffABuilding = function(onDone)
	ThrowsNothingOff("none-off-a-building", SparedPlant, onDone)
end

RunNoneOffANavalYard = function(onDone)
	ThrowsNothingOff("none-off-a-naval-yard", SparedYard, onDone)
end

RunOffATree = function(onDone)
	local case = "off-a-tree"
	local tree = Actor.Create("tree01", true, { Owner = Neutral, Location = OffATreeCell })
	local beside = EnemiesForEachPiece(OffATreeCell)

	Fire(case, "sref", tree, OffATreeCell, function()
		if AllLost(case, beside) then
			TestMap.Report(case, true, "the shrapnel hit the tanks beside the tree")
			onDone()
		end
	end)
end

RunEliteShardsBreakUp = function(onDone)
	local case = "elite-shards-break-up"
	local target = Tank(Enemy, EliteShardsBreakUpCell)
	local near = Tank(Enemy, EliteShardsBreakUpCell + CVec.New(2, 0))
	local far = Tank(Enemy, EliteShardsBreakUpCell + CVec.New(4, 0))

	Fire(case, "sref", target, EliteShardsBreakUpCell, function()
		if Lost(near) == 0 then
			TestMap.Report(case, false, "the elite beam threw nothing at the tank near its target")
		elseif Lost(far) == 0 then
			TestMap.Report(case, false, "what the elite beam threw broke up no more")
		else
			TestMap.Report(case, true, "the shrapnel of the elite beam's shrapnel hit the tank beyond its reach")
			onDone()
		end
	end, EliteLevels)
end

RunEliteBoltLeaps = function(onDone)
	local case = "elite-bolt-leaps"
	local target = Tank(Enemy, EliteBoltLeapsCell)
	local beside = Tank(Enemy, EliteBoltLeapsCell + CVec.New(1, 0))

	Fire(case, "shk", target, EliteBoltLeapsCell, function()
		local leapt = Lost(beside) > 0
		TestMap.Report(case, leapt, leapt and "the bolt leapt to the tank beside its target" or "the bolt leapt nowhere")
		if leapt then
			onDone()
		end
	end, EliteLevels)
end

WorldLoaded = function()
	TestMap.Start("blasts", {
		"falls-off", "nearest-cell", "lying-down", "missile-hits-one", "missile-on-the-move", "stopped-by-a-wall",
		"nearest-first", "what-is-left-over", "dead-throws-too", "none-off-a-building", "none-off-a-naval-yard",
		"off-a-tree", "elite-shards-break-up", "elite-bolt-leaps"
	})

	TestMap.RunInTurn({
		RunFallsOff, RunNearestCell, RunLyingDown, RunMissileHitsOne, RunMissileOnTheMove, RunStoppedByAWall,
		RunNearestFirst, RunWhatIsLeftOver, RunDeadThrowsToo, RunNoneOffABuilding, RunNoneOffANavalYard,
		RunOffATree, RunEliteShardsBreakUp, RunEliteBoltLeaps
	})
end
