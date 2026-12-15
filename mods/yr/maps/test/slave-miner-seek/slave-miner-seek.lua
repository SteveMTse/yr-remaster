--[[
   Regression test for how the slave miner seeks ore (smin, yarefn and slav): an idle smin drives to ore its
   slaves cannot reach and deploys over it, a yarefn whose ore runs out undeploys and moves on to the next ore,
   a yarefn whose ore lies more than a few cells off moves up to that ore, an smin ordered to deploy among
   slaves that found no ore deploys all the same and moves on, a yarefn whose only ore lies under it moves on
   rather than deploying over that ore again, a yarefn stopped as it begins to undeploy to seek ore seeks only
   after the idle wait once it is ordered to undeploy, an smin goes only for ore it can reach, and an smin hemmed
   in by water lets no slave out across it.

   It plays itself. Run
     tools/testmaps/run_test_map.py slave-miner-seek
   which starts the game on this map and prints the "TEST slave-miner-seek" lines of the lua log.
   Only Tester plays, owning every miner; each case but stopped-undeploy has a lane of its own, far enough from
   the others that no miner seeks another's ore, with the ore it needs, and for unreachable and hemmed-in the
   water, laid in the map beside it:
     seek-ore        an smin whose ore lies beyond its slaves' reach drives to it and deploys over it;
     ore-gone        a yarefn whose one cell of ore runs out undeploys and moves on to the next ore;
     move-up         a yarefn whose ore its slaves reach, but more than 4 cells off, moves up to that ore;
     deploy-lacking  an smin ordered to deploy while slaves that found no ore stand by is not stopped by them,
                     and the yarefn it becomes moves on to the next ore once none finds any;
     moves-on        an smin that deployed over ore no slave could then reach undeploys and moves on to the
                     next ore, rather than deploying over the same ore again;
     stopped-undeploy
                     a yarefn stopped on the tick it begins to undeploy to seek ore and then ordered to undeploy
                     turns into an smin that seeks only after the idle wait, as after any undeploy of a player's;
                     it plays on moves-on's ore, once moves-on is done;
     unreachable     an smin whose nearest ore lies across water lets no slave out for it, and drives instead to
                     ore it can reach;
     hemmed-in       an smin alone on a cell of ore with water all around lets no slave out across the water,
                     where none could walk back from.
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
MovesOnLane = CPos.New(93, 46)
UnreachableLane = CPos.New(73, 58)
HemmedInLane = CPos.New(60, -12)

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
MovesOnFirstFrom = CPos.New(89, 29)
MovesOnFirstTo = CPos.New(98, 38)
MovesOnFrom = CPos.New(103, 27)
MovesOnTo = CPos.New(113, 38)
UnreachableFrom = CPos.New(56, 52)
UnreachableTo = CPos.New(67, 62)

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

-- Fails the case if a slave of the smin goes out before the smin sets off by itself.
FailIfLetOutBeforeSetOff = function(case, smin)
	TestMap.Poll(1, WorkTimeout, function()
		return smin.IsDead or not smin.IsIdle or Utils.Any(smin.Slaves, IsOut)
	end, function()
		if not smin.IsDead and Utils.Any(smin.Slaves, IsOut) then
			TestMap.Report(case, false, "a slave went out for ore it could not reach")
		end
	end, function() end)
end

-- The one cell of ore that moves-on's smin first deploys over, where stopped-undeploy's starts.
MovesOnOre = CPos.New(93, 33)

-- Shorter than the idle wait this map's rules give an smin before it seeks, and far longer than an smin that seeks at
-- once takes to drive off its cell.
StayTime = DateTime.Seconds(5)

-- A miner lets its slaves out on its first ticks, so one that has let none out by then never will.
HemmedInWait = DateTime.Seconds(5)

RunMovesOn = function(onDone)
	TestMap.Look(MovesOnLane)

	-- The one cell of ore north lies beyond its slaves' reach, so the smin drives to it and deploys over it, where
	-- no slave can reach it. The next ore lies north-east, beyond their reach from wherever they come out, as a slave
	-- that has yet to unload searches from where it stands, but within the smin's reach from the cells it leaves.
	CreateMiner("smin", MovesOnLane)

	WhenDeployedIn("moves-on", MovesOnFirstFrom, MovesOnFirstTo, "the first ore", function()
		WhenDeployedIn("moves-on", MovesOnFrom, MovesOnTo, "the next ore", function(yarefn)
			WhenCarrying("moves-on", yarefn, function()
				TestMap.Report("moves-on", true, "deployed over ore no slave could reach, it moved on to the next ore,"
					.. " and its slaves gathered there")
				Clear(yarefn.Slaves)
				Clear({ yarefn })
				onDone()
			end)
		end)
	end)
end

-- The yarefn's slaves find no ore, so it calls them in and, on the tick the last is inside, begins to undeploy to
-- seek ore. A stop then, before the undeploy has begun to play, leaves it standing, and an undeploy ordered after is
-- a player's: the smin must wait the idle time before it seeks, as it does after any.
RunStoppedUndeploy = function(onDone)
	local case = "stopped-undeploy"
	TestMap.Look(MovesOnOre)

	local smin = CreateMiner("smin", MovesOnOre)
	Trigger.AfterDelay(SettleDelay, function() smin.Deploy() end)

	WhenDeployedIn(case, MovesOnFirstFrom, MovesOnFirstTo, "the first ore", function(yarefn)
		local wentOut = false
		TestMap.Poll(1, WorkTimeout, function()
			wentOut = wentOut or Utils.Any(yarefn.Slaves, IsOut)
			return wentOut and Utils.All(yarefn.Slaves, IsInside) and not yarefn.IsIdle
		end, function()
			yarefn.Stop()

			-- Two ticks on, the stop has taken effect, and the yarefn takes stock again only after its kick delay.
			Trigger.AfterDelay(2, function()
				if yarefn.IsDead then
					TestMap.Report(case, false, "the yarefn undeployed though it was stopped")
					return
				end

				yarefn.Deploy()
				WhenTransformed(case, yarefn, MovesOnOre, function(undeployed)
					TestMap.Poll(1, StayTime, function()
						return undeployed.IsDead or undeployed.Location ~= MovesOnOre
					end, function()
						TestMap.Report(case, false, "the smin it was ordered to undeploy into sought ore at once")
					end, function()
						TestMap.Report(case, true, "stopped as it began to undeploy to seek ore and then ordered to"
							.. " undeploy, it sought ore only after the idle wait")
						Clear(undeployed.Slaves)
						Clear({ undeployed })
						onDone()
					end)
				end)
			end)
		end, function()
			TestMap.Report(case, false, "the yarefn never began to undeploy to seek ore")
		end)
	end)
end

RunUnreachable = function(onDone)
	TestMap.Look(UnreachableLane)

	-- The nearest ore lies south, within its slaves' scan, on land that water cuts off; the next lies west, beyond
	-- their scan, where the smin can drive. No slave may go out for the ore across the water, and the smin must
	-- drive to the ore it can reach.
	local smin = CreateMiner("smin", UnreachableLane)
	FailIfLetOutBeforeSetOff("unreachable", smin)

	WhenDeployedIn("unreachable", UnreachableFrom, UnreachableTo, "the ore it could reach", function(yarefn)
		WhenCarrying("unreachable", yarefn, function()
			TestMap.Report("unreachable", true, "it let no slave out for ore across water, drove to ore it could"
				.. " reach instead, and its slaves gathered there")
			Clear(yarefn.Slaves)
			Clear({ yarefn })
			onDone()
		end)
	end)
end

RunHemmedIn = function(onDone)
	TestMap.Look(HemmedInLane)

	-- The smin stands alone on its cell of ore, with water all around it, so every free cell it could put a slave
	-- out on lies across the water.
	local smin = CreateMiner("smin", HemmedInLane)

	TestMap.Poll(1, HemmedInWait, function()
		return Utils.Any(smin.Slaves, IsOut)
	end, function()
		TestMap.Report("hemmed-in", false, "a slave came out across the water")
	end, function()
		if #smin.Slaves == 0 or not Utils.All(smin.Slaves, IsInside) then
			TestMap.Report("hemmed-in", false, "the smin held no slaves inside")
			return
		end

		TestMap.Report("hemmed-in", true, "hemmed in by water, the smin let no slave out across it")
		Clear(smin.Slaves)
		Clear({ smin })
		onDone()
	end)
end

WorldLoaded = function()
	TestMap.Start("slave-miner-seek", { "seek-ore", "ore-gone", "move-up", "deploy-lacking", "moves-on",
		"stopped-undeploy", "unreachable", "hemmed-in" })

	TestMap.RunInTurn({ RunSeekOre, RunOreGone, RunMoveUp, RunDeployLacking, RunMovesOn, RunStoppedUndeploy,
		RunUnreachable, RunHemmedIn })
end
