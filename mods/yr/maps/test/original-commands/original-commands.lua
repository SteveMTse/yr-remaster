--[[
   Copyright (c) The OpenRA Developers and Contributors
   This file is part of OpenRA, which is free software. It is made
   available to you under the terms of the GNU General Public License
   as published by the Free Software Foundation, either version 3 of
   the License, or (at your option) any later version. For more
   information, see COPYING.

   The original's commands, each given through its key in the original's layout by the map's InterfaceSteps, as a
   player gives it (docs/design/original-commands.md). The script places the units and checks what they do; each
   check waits on its own, as the steps go on in the clock's time. The cases:
   - next-unit: N with the follower selected selects the leader, the unit of the next id;
   - previous-unit: M then selects the follower again;
   - follows: F and a tap on the leader have the follower follow it across the map;
   - guards-area-chases: G has the guard attack an enemy that comes near and follow it from its post;
   - guards-area-returns: the guard comes back to its post once the enemy has gone;
   - guard-area-ends: the stop key ends the guard, and the guard gets back the stance it had before;
   - guard-area-stops: the guard area order, as G gives it, stops a walking unit where it stands;
   - waypoints-loop: after a plain move, Z and taps on three cells, then on the first again, send the looping tank round
     the path twice: the plain move's cell is no waypoint of the path.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- The units' cells, which rules.yaml's taps and drags name too. They are made in this order, so their ids rise in it.
-- Soldiers stand off their cell's centre, so the steps select them with a short drag across the cell; the leader is a
-- tank, which fills its cell, so that a tap at the centre finds it.
GuardCell = CPos.New(40, 8)
FollowerCell = CPos.New(42, 8)
LeaderCell = CPos.New(44, 8)
LooperCell = CPos.New(46, 10)

-- A unit that walks west when the guard area order reaches it, made after the others so as not to come between them.
WalkerCell = CPos.New(36, 16)
WalkerGoal = CPos.New(16, 16)

-- The path the looping tank is given, and where the leader goes.
Path = { CPos.New(46, 14), CPos.New(50, 14), CPos.New(50, 10) }
LeaderGoal = CPos.New(44, 24)

-- Where the enemy appears, near the guard, and where it drives off to.
EnemyCell = CPos.New(38, 8)
EnemyGoal = CPos.New(12, 8)

-- The steps take about fifteen seconds of the clock from tick 75 (rules.yaml); each check waits well beyond its step.
KeyTimeout = DateTime.Seconds(40)
FollowTimeout = DateTime.Seconds(45)
GuardTimeout = DateTime.Seconds(60)
LoopTimeout = DateTime.Seconds(120)

-- Within so many cells of its post the guard has come home, as AreaGuard counts it.
HomeRange = 2

Distance = function(a, b)
	local x = a.X - b.X
	local y = a.Y - b.Y
	return math.sqrt(x * x + y * y)
end

IsSelectedAlone = function(actor)
	local selected = Controls.Selected
	return #selected == 1 and selected[1] == actor
end

RunNextAndPrevious = function(follower, leader)
	TestMap.Poll(1, KeyTimeout, function() return IsSelectedAlone(leader) end, function()
		TestMap.Report("next-unit", true, "N selected the leader")
		TestMap.Poll(1, KeyTimeout, function() return IsSelectedAlone(follower) end, function()
			TestMap.Report("previous-unit", true, "M selected the follower again")
		end, function()
			TestMap.Report("previous-unit", false, "M didn't select the follower alone")
		end)
	end, function()
		TestMap.Report("next-unit", false, "N didn't select the leader alone")
	end)
end

RunFollows = function(follower, leader, guard)
	-- The steps press G after F and the tap on the leader, so the guard's stance shows that the follower has its order.
	TestMap.Poll(1, KeyTimeout, function() return guard.Stance == "AttackAnything" end, function()
		leader.Move(LeaderGoal)
		TestMap.Poll(1, FollowTimeout, function()
			return leader.Location == LeaderGoal and Distance(follower.Location, leader.Location) <= 3
		end, function()
			TestMap.Report("follows", true, "the follower kept up with the leader")
		end, function()
			TestMap.Report("follows", false, "the follower stood " .. Distance(follower.Location, leader.Location)
				.. " cells from the leader")
		end)
	end, function()
		TestMap.Report("follows", false, "the steps never reached G")
	end)
end

RunGuardsArea = function(guard)
	TestMap.Poll(1, KeyTimeout, function() return guard.Stance == "AttackAnything" end, function()
		local enemy = Actor.Create("htnk", true, { Owner = Enemy, Location = EnemyCell, Facing = Angle.East })
		enemy.Stance = "HoldFire"
		local farthest = 0
		Trigger.AfterDelay(DateTime.Seconds(2), function() enemy.Move(EnemyGoal) end)
		TestMap.Poll(1, GuardTimeout, function()
			farthest = math.max(farthest, Distance(guard.Location, GuardCell))
			return farthest > HomeRange + 1
		end, function()
			TestMap.Report("guards-area-chases", true, "the guard went after the enemy")
			TestMap.Poll(1, GuardTimeout, function()
				return enemy.Location == EnemyGoal and guard.IsIdle and Distance(guard.Location, GuardCell) <= HomeRange
			end, function()
				TestMap.Report("guards-area-returns", true, "the guard came back to its post")
				guard.PressStop()
				TestMap.Report("guard-area-ends", guard.Stance == "Defend", "the guard's stance: " .. guard.Stance)
			end, function()
				TestMap.Report("guards-area-returns", false, "the guard stood " .. Distance(guard.Location, GuardCell)
					.. " cells from its post")
				TestMap.Report("guard-area-ends", false, "not run: the guard never came back")
			end)
		end, function()
			TestMap.Report("guards-area-chases", false, "the guard never left its post")
			TestMap.Report("guards-area-returns", false, "the guard never went after the enemy")
			TestMap.Report("guard-area-ends", false, "not run: the guard never went after the enemy")
		end)
	end, function()
		TestMap.Report("guards-area-chases", false, "G didn't set the guard to guard its area")
		TestMap.Report("guards-area-returns", false, "G didn't set the guard to guard its area")
		TestMap.Report("guard-area-ends", false, "G didn't set the guard to guard its area")
	end)
end

-- The order reaches the walker on its way, two seconds after it sets off, long before it could arrive.
RunGuardAreaStops = function(walker)
	walker.Move(WalkerGoal)
	Trigger.AfterDelay(DateTime.Seconds(2), function()
		local post = walker.Location
		if not walker.OrderGuardArea(post) then
			TestMap.Report("guard-area-stops", false, "the walker refused the order")
			return
		end

		TestMap.Poll(1, DateTime.Seconds(10), function()
			return walker.IsIdle and Distance(walker.Location, post) <= HomeRange
		end, function()
			TestMap.Report("guard-area-stops", true, "the walker stopped where the order reached it")
		end, function()
			TestMap.Report("guard-area-stops", false, "the walker stood " .. Distance(walker.Location, post)
				.. " cells from where the order reached it")
		end)
	end)
end

-- The tank's visits to the path's cells, in order: a cell is visited when the tank comes within a cell of it from
-- elsewhere.
RunWaypointsLoop = function(looper)
	local visits = { }
	local at = nil
	TestMap.Poll(1, LoopTimeout, function()
		local now = nil
		for i, cell in ipairs(Path) do
			if Distance(looper.Location, cell) <= 1 then
				now = i
			end
		end

		if now and now ~= at then
			visits[#visits + 1] = now
		end

		at = now
		-- Twice round after the first pass: the first cell, then the path's three cells two more times in order.
		local laps = 0
		for i = 1, #visits - 2 do
			if visits[i] == 1 and visits[i + 1] == 2 and visits[i + 2] == 3 then
				laps = laps + 1
			end
		end

		return laps >= 3
	end, function()
		TestMap.Report("waypoints-loop", true, "the tank went round its path")
	end, function()
		TestMap.Report("waypoints-loop", false, "the tank's visits: " .. table.concat(visits, " "))
	end)
end

WorldLoaded = function()
	TestMap.Start("original-commands", { "next-unit", "previous-unit", "follows", "guards-area-chases",
		"guards-area-returns", "guard-area-ends", "guard-area-stops", "waypoints-loop" })

	local guard = Actor.Create("e1", true, { Owner = Tester, Location = GuardCell, Facing = Angle.West })
	-- Not the stance the guard sets, so that the stance shows the guard begin and end.
	guard.Stance = "Defend"
	local follower = Actor.Create("e1", true, { Owner = Tester, Location = FollowerCell, Facing = Angle.East })
	local leader = Actor.Create("mtnk", true, { Owner = Tester, Location = LeaderCell, Facing = Angle.East })
	local looper = Actor.Create("mtnk", true, { Owner = Tester, Location = LooperCell, Facing = Angle.South })
	local walker = Actor.Create("e1", true, { Owner = Tester, Location = WalkerCell, Facing = Angle.West })
	Camera.Position = Map.CenterOfCell(CPos.New(44, 11))

	RunNextAndPrevious(follower, leader)
	RunFollows(follower, leader, guard)
	RunGuardsArea(guard)
	RunGuardAreaStops(walker)
	RunWaypointsLoop(looper)
end
