--[[
   Regression test for how the slave miner seeks ore (smin, yarefn and slav): an idle smin drives to ore its
   slaves cannot reach and deploys over it, a yarefn whose ore runs out undeploys and moves on to the next ore,
   a yarefn whose ore lies more than a few cells off moves up to that ore, and an smin ordered to deploy among
   slaves that found no ore deploys all the same and moves on.

   It plays itself. Run
     tools/testmaps/run_test_map.py slave-miner-seek
   which starts the game on this map and prints the "TEST slave-miner-seek" lines of the lua log.
   Only Tester plays, owning every miner; each case has a lane of its own on the rows y = 8 and y = 37, far
   enough from the next that no miner seeks another's ore, with the ore it needs laid in the map beside its lane:
     seek-ore        an smin whose ore lies beyond its slaves' reach drives to it and deploys over it;
     ore-gone        a yarefn whose one cell of ore runs out undeploys and moves on to the next ore;
     move-up         a yarefn whose ore its slaves reach, but more than 4 cells off, moves up to that ore;
     deploy-lacking  an smin ordered to deploy while slaves that found no ore stand by is not stopped by them,
                     and the yarefn it becomes moves on to the next ore once none finds any.
   How far a miner seeks is set by this map's rules, and no number of slaves is written here. The cases run one
   after another through TestMap.RunInTurn, the camera looking at a case's lane as it starts; a failed case ends
   the run and the later ones fail as not run. The waits for work are slave-miner-test.lua's.
]]

-- Each lane's ore lies more than 16 cells from every other lane's miners, so no miner seeks another lane's ore: a
-- cell is on this map only where its x is above its y and the two add up to less than 146.
SeekOreLane = CPos.New(14, 9)
OreGoneLane = CPos.New(58, 8)
MoveUpLane = CPos.New(100, 8)
DeployLackingLane = CPos.New(52, 37)

-- Where each case's yarefn must come to stand: by the ore its miner drives to, from the first cell up to but not
-- including the second.
SeekOreFrom = CPos.New(24, 3)
SeekOreTo = CPos.New(36, 14)
OreGoneFrom = CPos.New(70, 3)
OreGoneTo = CPos.New(82, 14)
MoveUpFrom = CPos.New(104, 3)
MoveUpTo = CPos.New(116, 14)
DeployLackingFrom = CPos.New(62, 31)
DeployLackingTo = CPos.New(74, 44)

-- Calls onDeployed with the yarefn of Tester that first stands in the area from `from` up to but not including
-- `to`, so a case waits for its miner to have driven and deployed wherever this map's rules sent it. The lane a
-- case starts its own yarefn on lies outside every such area, so only the one it moved can answer.
WhenDeployedIn = function(case, from, to, where, onDeployed)
	local found = nil

	local function Within(cell)
		return cell.X >= from.X and cell.X < to.X and cell.Y >= from.Y and cell.Y < to.Y
	end

	TestMap.Poll(DateTime.Seconds(1), WorkTimeout, function()
		for _, yarefn in ipairs(Tester.GetActorsByType("yarefn")) do
			if Within(yarefn.Location) then
				found = yarefn
				return true
			end
		end

		return false
	end, function() onDeployed(found) end, function()
		TestMap.Report(case, false, "no yarefn of Tester ever stood at " .. where)
	end)
end

-- Fails the case if the miner drops the deploy it has just been ordered: the engine ends a deploy whose cells
-- something stands on and leaves the miner idle where it stood, whereas one that goes ahead leaves it idle only
-- for the rest of the tick in which its deployed form replaces it.
FailIfDeployDropped = function(case, miner)
	local wasIdle = false
	TestMap.Poll(1, WorkTimeout, function()
		if miner.IsDead then
			return true
		end

		local dropped = wasIdle and miner.IsIdle
		wasIdle = miner.IsIdle
		return dropped
	end, function()
		if not miner.IsDead then
			TestMap.Report(case, false, "the " .. miner.Type .. " dropped the deploy it was ordered")
		end
	end, function() end)
end

RunSeekOre = function(onDone)
	TestMap.Look(SeekOreLane)

	-- The ore lies 14 cells east, past its slaves' reach, so no slave comes out and only the smin can go for it.
	CreateMiner("smin", SeekOreLane)

	WhenDeployedIn("seek-ore", SeekOreFrom, SeekOreTo, "the ore beyond its slaves' reach", function(yarefn)
		WhenCarrying("seek-ore", yarefn, function()
			TestMap.Report("seek-ore", true,
				"the smin drove to ore beyond its slaves' reach, deployed over it, and its slaves gathered it")
			Clear(yarefn.Slaves)
			Clear({ yarefn })
			onDone()
		end)
	end)
end

RunOreGone = function(onDone)
	TestMap.Look(OreGoneLane)

	-- The one cell of ore just west holds the least a cell can, so once its slave has taken it there is none left.
	CreateMiner("yarefn", OreGoneLane)

	WhenDeployedIn("ore-gone", OreGoneFrom, OreGoneTo, "the next ore", function(yarefn)
		WhenCarrying("ore-gone", yarefn, function()
			TestMap.Report("ore-gone", true,
				"with its ore gone, the yarefn moved on to the next ore, and its slaves gathered there")
			Clear(yarefn.Slaves)
			Clear({ yarefn })
			onDone()
		end)
	end)
end

RunMoveUp = function(onDone)
	TestMap.Look(MoveUpLane)

	-- Its ore lies east, within its slaves' reach but more than 4 cells off, so the yarefn moves up to it.
	CreateMiner("yarefn", MoveUpLane)

	WhenDeployedIn("move-up", MoveUpFrom, MoveUpTo, "the ore it moved up to", function(yarefn)
		TestMap.Report("move-up", true, "the yarefn moved up to ore its slaves had to walk to")
		Clear(yarefn.Slaves)
		Clear({ yarefn })
		onDone()
	end)
end

RunDeployLacking = function(onDone)
	TestMap.Look(DeployLackingLane)

	-- It faces the way it deploys, so a deploy it is ordered goes ahead, or is dropped, on the next tick.
	local smin = CreateMiner("smin", DeployLackingLane, Angle.SouthWest)

	-- The lane's one cell of ore lies four cells off and holds the least a cell can: one slave sets off for it, and
	-- the others, finding it taken, stand by the smin. The deploy is ordered as that slave nears the ore, since once
	-- it has taken it the cell is empty and the smin takes the others in. The smin must not be stopped by those
	-- standing by, and the yarefn must learn at once that they found none: the next ore lies beyond their reach, so
	-- it moves on to it.
	WhenSetOff("deploy-lacking", smin, 3, function(standingBy)
		if standingBy == 0 then
			TestMap.Report("deploy-lacking", false, "no slave stood by the smin when it was ordered to deploy")
			return
		end

		smin.Deploy()
		FailIfDeployDropped("deploy-lacking", smin)
		WhenTransformed("deploy-lacking", smin, DeployLackingLane, function()
			WhenDeployedIn("deploy-lacking", DeployLackingFrom, DeployLackingTo, "the next ore", function(yarefn)
				TestMap.Report("deploy-lacking", true, "deployed with slaves that had found no ore standing by, it"
					.. " moved on to the next ore once none found any")
				Clear(yarefn.Slaves)
				Clear({ yarefn })
				onDone()
			end)
		end)
	end)
end

WorldLoaded = function()
	TestMap.Start("slave-miner-seek", { "seek-ore", "ore-gone", "move-up", "deploy-lacking" })

	TestMap.RunInTurn({ RunSeekOre, RunOreGone, RunMoveUp, RunDeployLacking })
end
