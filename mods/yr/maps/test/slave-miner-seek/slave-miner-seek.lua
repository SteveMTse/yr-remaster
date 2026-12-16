--[[
   Regression test for how the slave miner seeks ore (smin, yarefn and slav): an idle smin drives to ore its
   slaves cannot reach and deploys over it, a yarefn whose ore runs out undeploys and moves on to the next ore,
   a yarefn whose ore lies more than a few cells off moves up to that ore, an smin ordered to deploy among
   slaves that found no ore deploys all the same and moves on, a yarefn whose only nearby ore is walled off moves
   on rather than deploying where it stood again, a yarefn stopped as it begins to undeploy to seek ore seeks only after
   the idle wait, once it is ordered to undeploy, an smin goes only for ore it can reach, an smin hemmed in by walls
   and water lets no slave out across the water, an smin never deploys where its yarefn's slaves would find no ore, a
   yarefn whose slaves find nowhere to come out undeploys to seek ore, an smin with nowhere its yarefn would stay
   deploys where its slaves would still gather, but prefers a place where its yarefn would stay to nearer ore, an
   smin goes back to no site it left until its slaves have found ore again, a yarefn with nowhere ahead to deploy
   comes down where it stood and stays, a yarefn a player deploys short of ore moves up to it all the same, a yarefn
   standing over ore moves on once its slaves have gathered the ore they can reach, a yarefn that a script deploys
   once the script has called off the deploy at the end of an smin's seek moves up all the same, and an smin carries
   out a move queued behind its seek rather than deploying where the move ends: one given the move as it sets off,
   one that comes to its site already facing the way it deploys, and one that, given the move as it turns to deploy,
   calls the deploy off.

   It plays itself. Run
     tools/testmaps/run_test_map.py slave-miner-seek
   which starts the game on this map and prints the "TEST slave-miner-seek" lines of the lua log.
   Only Tester plays, owning every miner; moves-on and stopped-undeploy share a lane and its walls, seek-ore,
   queued-order and queued-facing a lane and its ore, move-up, deployed-short, called-off and queued-turning another,
   and each other case has a lane of its own, far enough from the others that no miner seeks another's ore, with the
   ore it needs, and for unreachable and hemmed-in the water, laid in the map beside it:
     seek-ore        an smin whose ore lies beyond its slaves' reach drives to it and deploys over it;
     queued-order    an smin given a move queued behind its seek, as it sets off for seek-ore's ore, carries the move
                     out and doesn't deploy where it ends; it plays on seek-ore's lane, once seek-ore is done;
     queued-facing   an smin.noturn given such a move, which comes to the site its seek chose already facing the way
                     it deploys, so that its deploy has no turn to make, carries the move out and doesn't deploy where
                     it ends until told to, and then deploys there at once; it plays on seek-ore's lane, once
                     queued-order is done;
     ore-gone        a yarefn whose one cell of ore runs out undeploys and moves on to the next ore;
     move-up         a yarefn whose ore its slaves reach, but more than 4 cells off, moves up to that ore;
     deployed-short  an smin deployed short of move-up's ore, as a player may deploy it, turns into a yarefn that
                     moves up to that ore as move-up's does: only a yarefn its own seek brought down stays where it
                     would move up; it plays on move-up's lane, once move-up is done;
     called-off      an smin.slowturn whose deploy at the end of its seek toward move-up's ore a script calls off as the
                     smin turns to deploy, and which the script then deploys where deployed-short's smin stood, turns
                     into a yarefn that moves up to that ore as deployed-short's does: the deploy called off doesn't
                     make the later one the seek's; it plays on move-up's lane, once deployed-short is done;
     queued-turning  an smin.slowturn given a move queued behind its seek as it turns to deploy at the end of it, by
                     move-up's ore, calls the deploy off, carries the move out and stays undeployed where it ends; it
                     plays on move-up's lane, once called-off is done;
     deploy-lacking  an smin ordered to deploy while slaves that found no ore stand by is not stopped by them,
                     and the yarefn it becomes moves on to the next ore once none finds any;
     moves-on        an smin that deploys by a cell of ore its slaves cannot reach, a gawall standing on each cell
                     around it, undeploys once they find none and moves on to the next ore rather than deploy where
                     it stood again;
     stopped-undeploy
                     a yarefn stopped on the tick it begins to undeploy to seek ore and then ordered to undeploy
                     turns into an smin that seeks only after the idle wait, as after any undeploy of a player's;
                     it plays on moves-on's ore, once moves-on is done;
     unreachable     an smin whose nearest ore lies across water lets no slave out for it, and drives instead to
                     ore it can reach;
     hemmed-in       an smin beside the water round an island of ore, with a gawall on each cell of dry land no
                     farther from it than the island, lets its slaves out for the ore past the water, which they
                     walk round to, and never on the island, the nearest free cell, where none could walk back
                     from;
     lone-cells      an smin by two lone cells of ore too far apart for one yarefn to work both never deploys by
                     either, from which its yarefn's slaves would find no ore, while its own slaves gather the
                     near one;
     no-way-out      a yarefn whose slaves can only swim, as this map's rules give them, stands on dry ground where
                     no cell around it lets one out, and undeploys to seek ore;
     sparse          an smin.sparse by two lone cells of ore, nine cells apart, which its yarefn would move up from,
                     deploys by the nearer, where its slaves gather the other;
     stay-first      an smin.sparse by such a lone cell and a field a little farther off deploys in the field, where
                     its yarefn would stay;
     no-return       an smin.noreturn that leaves two sites, each by ore walled off as moves-on's is, deploys at
                     neither again, nor once a player has deployed it by the second and undeployed it; once its slaves
                     find ore at the second, the walls there knocked down, it goes back to the first when that ore
                     runs out;
     no-site-ahead   a yarefn.sparse that the map makes by a row of ore it would move up to, along which a wall leaves
                     no yarefn room to stand, undeploys and finds nowhere ahead to deploy; once its slaves have found
                     that ore, it comes back down where it stood and stays there while they gather;
     ore-underneath  an smin.underneath that drives into a small field of ore and deploys in its middle, with a
                     patch of ore a few cells off, turns into a yarefn.underneath that undeploys to seek more once its
                     slaves have gathered the ore they can reach: none goes for the ore under it, which none could
                     reach.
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
UnreachableLane = CPos.New(73, 58)
HemmedInLane = CPos.New(62, -12)
LoneCellsLane = CPos.New(53, -30)
NoWayOutLane = CPos.New(76, -30)
SparseLane = CPos.New(110, -25)
StayFirstLane = CPos.New(127, -90)
NoReturnLane = CPos.New(95, -45)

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
SparseFrom = CPos.New(121, -29)
SparseTo = CPos.New(130, -20)
StayFirstFrom = CPos.New(100, -97)
StayFirstTo = CPos.New(120, -82)
NoReturnFrom = CPos.New(91, -49)
NoReturnTo = CPos.New(100, -40)
NoReturnNextFrom = CPos.New(105, -49)
NoReturnNextTo = CPos.New(114, -40)

-- stay-first's yarefn must stand in its field, but would stand by the lone cell east of its lane were the case to
-- fail, so the case waits for one anywhere from the field to past that cell. sparse's yarefn, gone only at the end
-- of the tick in which stay-first begins, stands outside that area.
StayFirstSitesFrom = CPos.New(100, -97)
StayFirstSitesTo = CPos.New(152, -82)

-- Whether cell lies in the area from `from` up to but not including `to`.
Within = function(cell, from, to)
	return cell.X >= from.X and cell.X < to.X and cell.Y >= from.Y and cell.Y < to.Y
end

-- Calls onDeployed with the yarefn of Tester, or the deployed form type names, that first stands in the area from
-- `from` up to but not including `to`, so a case waits for its miner to have driven and deployed wherever this map's
-- rules sent it. The lane a case starts its own yarefn on lies outside every such area, so only the one it moved
-- can answer.
WhenDeployedIn = function(case, from, to, where, onDeployed, type)
	local found = nil

	TestMap.Poll(DateTime.Seconds(1), WorkTimeout, function()
		for _, yarefn in ipairs(Tester.GetActorsByType(type or "yarefn")) do
			if Within(yarefn.Location, from, to) then
				found = yarefn
				return true
			end
		end

		return false
	end, function() onDeployed(found) end, function()
		TestMap.Report(case, false, "no " .. (type or "yarefn") .. " of Tester ever stood at " .. where)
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

-- Queues behind the smin's seek, as the seek sets off, a move back to where the smin started, and checks that the smin
-- carries the move out and stays undeployed where it ends, as CarriesOutQueuedMove does, whose passed, facing and
-- onCarriedOut these are.
QueueMoveBehindSeek = function(case, smin, passed, onDone, facing, onCarriedOut)
	local start = smin.Location
	TestMap.Poll(1, WorkTimeout, function()
		return not smin.IsIdle
	end, function()
		smin.Move(start)
		TestMap.Poll(1, WorkTimeout, function()
			return smin.IsDead or smin.Location ~= start
		end, function()
			CarriesOutQueuedMove(case, smin, start, "behind its seek", passed, onDone, facing, onCarriedOut)
		end, function()
			TestMap.Report(case, false, "the smin never left on its seek")
		end)
	end, function()
		TestMap.Report(case, false, "the smin never set off to seek ore")
	end)
end

-- Checks that the smin carries out the move to cell that the case has just queued behind its seek, as queued tells, and
-- stays there undeployed for QueuedOrderWatch, rather than deploy at the site the seek chose or where the move ends, or
-- move on. facing, if given, is the way the smin deploys, which it must face until the move ends, so that its deploy at
-- that site has no turn to make. Then onCarriedOut, or PassesUndeployed if not given, ends the case, and reports passed
-- if it passes.
CarriesOutQueuedMove = function(case, smin, cell, queued, passed, onDone, facing, onCarriedOut)
	onCarriedOut = onCarriedOut or PassesUndeployed
	local facedAway = false
	TestMap.Poll(1, WorkTimeout, function()
		if smin.IsDead then
			return true
		end

		facedAway = facing ~= nil and smin.Facing.Angle ~= facing.Angle
		return facedAway or smin.Location == cell
	end, function()
		if facedAway then
			TestMap.Report(case, false, "the smin faced away from the way it deploys before the queued move ended")
			return
		end

		if smin.IsDead then
			TestMap.Report(case, false, "the smin deployed at the site its seek chose, and dropped the move queued "
				.. queued)
			return
		end

		Trigger.AfterDelay(QueuedOrderWatch, function()
			if smin.IsDead then
				TestMap.Report(case, false, "the smin deployed where the move queued " .. queued .. " ended")
				return
			end

			if smin.Location ~= cell then
				TestMap.Report(case, false, "the smin moved on from where the move queued " .. queued .. " ended")
				return
			end

			onCarriedOut(case, smin, passed, onDone)
		end)
	end, function()
		TestMap.Report(case, false, "the smin never came back to where the queued move took it")
	end)
end

-- How a case that queued a move behind its smin's seek ends once the smin has carried the move out and stayed
-- undeployed where it ended, unless the case gives an end of its own: it reports passed and clears the smin away.
PassesUndeployed = function(case, smin, passed, onDone)
	TestMap.Report(case, true, passed)
	Clear(smin.Slaves)
	Clear({ smin })
	onDone()
end

-- queued-facing's end, once its smin has carried out the move queued behind its seek, facing the way it deploys, and
-- stayed where the move ended: tells the smin to deploy there, and reports passed once it has become a yarefn, which it
-- must within NoTurnDeployTicks, as it does with no turn to make. Were its deploy facing in the map's rules another
-- way, it would turn for ever at its speed of 0, and the case would have shown nothing about a deploy with no turn to
-- make.
DeploysAtOnce = function(case, smin, passed, onDone)
	smin.Deploy()
	WhenTransformed(case, smin, smin.Location, function(yarefn)
		TestMap.Report(case, true, passed)
		Clear(yarefn.Slaves)
		Clear({ yarefn })
		onDone()
	end, "yarefn")

	-- WhenTransformed looks only once a second, so the case checks the smin with a timer of its own, NoTurnDeployTicks
	-- after it was told.
	Trigger.AfterDelay(NoTurnDeployTicks, function()
		if smin.IsDead then
			return
		end

		if smin.IsIdle then
			TestMap.Report(case, false, "told to deploy where the queued move ended, the smin couldn't")
			return
		end

		TestMap.Report(case, false, "told to deploy where the queued move ended, the smin was still busy "
			.. NoTurnDeployTicks .. " ticks later, as it is when its deploy facing in the map's rules isn't"
			.. " NoTurnDeployFacing")
	end)
end

RunQueuedOrder = function(onDone)
	TestMap.Look(SeekOreLane)

	-- Its seek sets off for seek-ore's ore once it has stood idle for its kick delay. A move back to where it started,
	-- queued behind the seek as it sets off, takes over from it: the smin must carry the move out and stay undeployed
	-- where it ends, rather than deploy there, as it would if the seek's deploy waited behind the move.
	local smin = CreateMiner("smin", SeekOreLane)
	QueueMoveBehindSeek("queued-order", smin, "the smin carried out the move queued behind its seek, and stayed"
		.. " undeployed where it ended", onDone)
end

RunQueuedFacing = function(onDone)
	TestMap.Look(SeekOreLane)

	-- As queued-order's, but its smin comes to the site its seek chose already facing the way it deploys, so its deploy
	-- has no turn to make, and would replace the smin within the tick it began, too soon to be called off for the move:
	-- the deploy must not begin while the move waits behind the seek. The case fails if the smin faces any other way
	-- before the move ends: with a turn to make, its deploy would give way to the move during the turn, and the case would
	-- pass without the check it is for. For the same reason, it ends by checking that the smin deploys at once where it
	-- stands.
	local smin = CreateMiner("smin.noturn", SeekOreLane, NoTurnDeployFacing)
	QueueMoveBehindSeek("queued-facing", smin, "the smin that came to its site facing the way it deploys carried out"
		.. " the move queued behind its seek, stayed undeployed where it ended and, told to, deployed there at once",
		onDone, NoTurnDeployFacing, DeploysAtOnce)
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

RunDeployedShort = function(onDone)
	local case = "deployed-short"
	TestMap.Look(MoveUpLane)

	-- Deployed by a script, as a player deploys it, where move-up's yarefn started, the yarefn it becomes would move up
	-- at once, as move-up's does, and must: only one that its own seek brought down stays where it would move up.
	local smin = CreateMiner("smin", DeployedShortRiding, Angle.SouthWest)
	Trigger.AfterDelay(SettleDelay, function()
		smin.Deploy()
		FailIfDeployDropped(case, smin)
	end)

	WhenTransformed(case, smin, MoveUpLane, function()
		WhenDeployedIn(case, MoveUpFrom, MoveUpTo, "the ore it moved up to", function(yarefn)
			TestMap.Report(case, true, "the yarefn a player deployed short of its ore moved up to it")
			Clear(yarefn.Slaves)
			Clear({ yarefn })
			onDone()
		end)
	end)
end

-- Whether the smin.slowturn of called-off or queued-turning is turning to deploy: it turns where it stands, which its
-- rules let it do only to deploy, and faces near the way it deploys, but not yet that way. lastPosition and lastFacing
-- are where it stood and how it faced a tick before.
TurningToDeploy = function(smin, lastPosition, lastFacing)
	local off = math.abs(smin.Facing.Angle - SlowTurnDeployFacing)
	return smin.CenterPosition == lastPosition and smin.Facing.Angle ~= lastFacing and off > 0 and off <= TurnNear
end

-- Calls onTurning once the smin.slowturn of called-off or queued-turning turns to deploy at the site its seek chose,
-- and fails the case if the smin deploys first; before tells what the case does as it turns, for that report.
WhenTurningToDeploy = function(case, smin, before, onTurning)
	local lastPosition = smin.CenterPosition
	local lastFacing = smin.Facing.Angle
	TestMap.Poll(1, WorkTimeout, function()
		if smin.IsDead then
			return true
		end

		local turning = TurningToDeploy(smin, lastPosition, lastFacing)
		lastPosition = smin.CenterPosition
		lastFacing = smin.Facing.Angle
		return turning
	end, function()
		if smin.IsDead then
			TestMap.Report(case, false, "the smin deployed at the site its seek chose before " .. before)
			return
		end

		onTurning()
	end, function()
		TestMap.Report(case, false, "the smin never turned to deploy at a site its seek chose")
	end)
end

-- Calls onDeployed with the yarefn of Tester that miner deploys into on cell itself, and fails the case if it deploys
-- anywhere else.
WhenDeployedAt = function(case, miner, cell, onDeployed)
	TestMap.Poll(1, WorkTimeout, function()
		return miner.IsDead
	end, function()
		for _, yarefn in ipairs(Tester.GetActorsByType("yarefn")) do
			if yarefn.Location == cell then
				onDeployed(yarefn)
				return
			end
		end

		TestMap.Report(case, false, "the " .. miner.Type .. " deployed somewhere other than where it was deployed")
	end, function()
		TestMap.Report(case, false, "the " .. miner.Type .. " never deployed")
	end)
end

RunCalledOff = function(onDone)
	local case = "called-off"
	TestMap.Look(MoveUpLane)

	-- Its seek drives it toward move-up's ore and turns it to deploy there. As it turns, the script calls the deploy
	-- off and deploys it where deployed-short's smin stood: the yarefn it becomes, which the script's deploy brought
	-- down, not the seek's, must move up to the ore as deployed-short's does.
	local smin = CreateMiner("smin.slowturn", DeployedShortRiding, Angle.East)
	WhenTurningToDeploy(case, smin, "the script called it off", function()
		smin.Stop()
		smin.Move(DeployedShortRiding)
		smin.Deploy()
		FailIfDeployDropped(case, smin)
		WhenDeployedAt(case, smin, MoveUpLane, function()
			WhenDeployedIn(case, MoveUpFrom, MoveUpTo, "the ore it moved up to", function(yarefn)
				TestMap.Report(case, true, "the yarefn a script deployed, once it had called off the deploy at the end"
					.. " of the smin's seek, moved up to its ore")
				Clear(yarefn.Slaves)
				Clear({ yarefn })
				onDone()
			end)
		end)
	end)
end

RunQueuedTurning = function(onDone)
	local case = "queued-turning"
	TestMap.Look(MoveUpLane)

	-- Its seek drives it toward move-up's ore and turns it to deploy there. A move queued as it turns must take over
	-- from the seek, as one queued before the turn does, rather than be lost with the smin the deploy would replace.
	local smin = CreateMiner("smin.slowturn", DeployedShortRiding, Angle.East)
	WhenTurningToDeploy(case, smin, "the script queued its move", function()
		smin.Move(DeployedShortRiding)
		CarriesOutQueuedMove(case, smin, DeployedShortRiding, "as it turned to deploy", "the smin called its deploy off"
			.. " for the move queued as it turned to deploy, carried the move out and stayed undeployed where it ended",
			onDone)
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

-- Where moves-on and stopped-undeploy make their smin, which deploys over the ore here, three cells east of
-- WalledOre.
MovesOnOre = CPos.New(93, 33)

-- The cell of ore that moves-on walls off with a gawall on each of its eight neighbours, for stopped-undeploy too:
-- the yarefn over MovesOnOre stands by ore within its slaves' scan that none of them can reach.
WalledOre = CPos.New(90, 33)

-- Where no-return's second site lies, fourteen cells east of its first, NoReturnLane, beyond the reach this map's
-- rules give its slaves; each site's smin deploys over the ore three cells east of a walled-off cell, as moves-on's.
NoReturnWalledOre = CPos.New(92, -45)
NoReturnNextOre = CPos.New(109, -45)
NoReturnNextWalledOre = CPos.New(106, -45)

-- Longer than an smin that seeks at once takes to drive between no-return's sites and deploy, and than the idle wait
-- after which it seeks again.
NoReturnWatch = DateTime.Seconds(25)

-- How long no-return waits to undeploy the yarefn it has deployed: until its deploy is done, and before it would take
-- stock and leave by itself.
UndeployOrderDelay = DateTime.Seconds(5)

-- How long the smin of queued-order, queued-facing or queued-turning must stay undeployed where the move queued behind
-- its seek ends: less than its kick delay, after which it seeks again.
QueuedOrderWatch = DateTime.Seconds(3)

-- Where deployed-short's smin stands, so that the yarefn it deploys into stands where move-up's started.
DeployedShortRiding = CPos.New(MoveUpLane.X + 1, MoveUpLane.Y + 1)

-- The way the smin.noturn of queued-facing deploys, which must be its Transforms facing in the map's rules: the case
-- makes it facing that way, and as it never turns, its deploy at the site its seek chose has no turn to make. As the
-- case ends, the smin must deploy at once where it stands, which it can only if the two agree.
NoTurnDeployFacing = Angle.East

-- How many ticks after telling the smin.noturn of queued-facing to deploy where it stands the case looks for it to be
-- gone. With no turn to make, its transform runs in the next tick, but the smin is only removed after the case's timers
-- for that tick have run, so the second tick is the first at which the case can see it gone.
NoTurnDeployTicks = 2

-- The way the smin.slowturn of called-off and queued-turning faces to deploy, by the map's rules. It starts facing
-- east, and its drives turn it four at a time toward the ways between cells, so it only ever faces multiples of four,
-- which this isn't.
SlowTurnDeployFacing = 450

-- How near the way it deploys the smin.slowturn must face to be turning to deploy: it takes many ticks to turn through
-- that.
TurnNear = 100

-- Where no-site-ahead makes its yarefn.sparse.
NoSiteAheadLane = CPos.New(130, -62)

-- Where the smin.sparse that its yarefn undeploys into stands, on a cell of ore under the yarefn.
NoSiteAheadRiding = CPos.New(131, -61)

-- no-site-ahead's row of ore: its first cell, more than 4 cells east of the yarefn and within its slaves' reach, and
-- how many cells it runs eastward.
NoSiteAheadRow = CPos.New(139, -61)
NoSiteAheadRowLength = 12

-- How often a yarefn.sparse takes stock, by this map's rules: it first does so this long after it comes down.
SparseStockTake = DateTime.Seconds(10)

-- Longer than two of the stock-takes a yarefn.sparse takes.
SettledWatch = SparseStockTake * 2 + DateTime.Seconds(5)

-- Where ore-underneath's smin starts, beyond its slaves' reach of any ore, and the middle of the small field of ore it
-- drives to and deploys on, which the yarefn it deploys into stands over. Besides the field's cells around the yarefn,
-- its slaves gather a patch of ore a few cells east, from the first cell up to but not including the second.
OreUnderneathLane = CPos.New(148, -33)
OreUnderneathField = CPos.New(160, -33)
OreUnderneathPatchFrom = CPos.New(163, -34)
OreUnderneathPatchTo = CPos.New(165, -31)

-- Time enough, once that patch is gone, for the slaves to gather what is left of the field around the yarefn and bring
-- in their last loads, and for the yarefn to take stock twice and undeploy. One whose slaves went for the ore under it
-- would stay for good.
LeaveWait = DateTime.Seconds(60)

-- Puts a gawall on each of cell's eight neighbours, which keeps every slave off the ore there, and returns them.
WallOff = function(cell)
	local walls = { }
	for x = -1, 1 do
		for y = -1, 1 do
			if not (x == 0 and y == 0) then
				local at = CPos.New(cell.X + x, cell.Y + y)
				walls[#walls + 1] = Actor.Create("gawall", true, { Owner = Neutral, Location = at })
			end
		end
	end

	return walls
end

-- Puts a gawall owned by Neutral on each of count cells eastward from `from`, the cell itself first, and returns them.
WallRow = function(from, count)
	local walls = { }
	for i = 0, count - 1 do
		walls[#walls + 1] = Actor.Create("gawall", true, { Owner = Neutral, Location = CPos.New(from.X + i, from.Y) })
	end

	return walls
end

-- Shorter than the idle wait this map's rules give an smin before it seeks, and far longer than an smin that seeks at
-- once takes to drive off its cell.
StayTime = DateTime.Seconds(5)

-- A miner lets its slaves out on its first ticks, so one that has let none out by then never will.
HemmedInWait = DateTime.Seconds(5)

-- hemmed-in's island of ore, two cells west of its smin across the water round it. The smin's own ore lies past
-- the water, west of the island.
HemmedInIsland = CPos.New(60, -12)

-- Puts a gawall owned by Neutral on each cell of dry land no farther from cell than hemmed-in's island, and returns
-- them. The let-out tries the cells round its miner nearest first, so with these walled the island is the first free
-- cell it comes to. It takes how far to wall from where the island lies, so the two can't drift apart.
WallAsNearAsIsland = function(cell)
	local toIsland = HemmedInIsland - cell
	local farthestSquared = toIsland.X * toIsland.X + toIsland.Y * toIsland.Y

	-- A square this many cells out from cell each way holds every cell as near as the island.
	local span = math.abs(toIsland.X) + math.abs(toIsland.Y)
	local walls = { }
	for x = -span, span do
		for y = -span, span do
			local at = CPos.New(cell.X + x, cell.Y + y)
			if x * x + y * y <= farthestSquared and at ~= cell and at ~= HemmedInIsland and Map.TerrainType(at) ~= "Water" then
				walls[#walls + 1] = Actor.Create("gawall", true, { Owner = Neutral, Location = at })
			end
		end
	end

	return walls
end

-- Whether slave is out of its miner on hemmed-in's island.
OnHemmedInIsland = function(slave)
	return IsOut(slave) and slave.Location == HemmedInIsland
end

-- Longer than two of the idle waits this map's rules give an smin before it seeks, so an smin still on its cell by
-- then has sought ore and found nowhere to deploy.
LoneCellsWatch = DateTime.Seconds(25)

RunMovesOn = function(onDone)
	TestMap.Look(MovesOnOre)

	-- The walls keep every slave off WalledOre, so the yarefn the smin becomes finds no ore it can reach and undeploys
	-- to seek more. Its seek judges WalledOre by the terrain alone, as ore its slaves would reach, so only the cells it
	-- left keep it from deploying there again. The next ore lies north-east, beyond their scan.
	WallOff(WalledOre)

	local smin = CreateMiner("smin", MovesOnOre)
	Trigger.AfterDelay(SettleDelay, function() smin.Deploy() end)

	WhenDeployedIn("moves-on", MovesOnFirstFrom, MovesOnFirstTo, "the first ore", function()
		WhenDeployedIn("moves-on", MovesOnFrom, MovesOnTo, "the next ore", function(yarefn)
			WhenCarrying("moves-on", yarefn, function()
				TestMap.Report("moves-on", true, "deployed by ore its slaves couldn't reach, walled off, it moved on to"
					.. " the next ore rather than deploy where it stood again, and its slaves gathered there")
				Clear(yarefn.Slaves)
				Clear({ yarefn })
				onDone()
			end)
		end)
	end)
end

-- The walls on WalledOre leave the yarefn's slaves no ore to find, so it calls them in and, on the tick the last is
-- inside, begins to undeploy to seek ore. A stop then, before the undeploy has begun to play, leaves it standing,
-- and an undeploy ordered after is a player's: the smin must wait the idle time before it seeks, as it does after any.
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

	-- The smin stands on dry land beside the water, its slaves' ore past the water. Walled in, it has no free cell as
	-- near as the island but the island, so only the let-out's check that a slave could walk back keeps them off it.
	-- It stands on no ore: a riding smin doesn't count the ore under it as its slaves', so one on the island would
	-- let none out at all.
	local walls = WallAsNearAsIsland(HemmedInLane)
	local smin = CreateMiner("smin", HemmedInLane)
	local letOut = false

	TestMap.Poll(1, HemmedInWait, function()
		letOut = letOut or Utils.Any(smin.Slaves, IsOut)
		return Utils.Any(smin.Slaves, OnHemmedInIsland)
	end, function()
		TestMap.Report("hemmed-in", false, "a slave came out on the island across the water")
	end, function()
		if not letOut then
			TestMap.Report("hemmed-in", false, "the smin never let a slave out")
			return
		end

		TestMap.Report("hemmed-in", true, "walled in beside the water, the smin let its slaves out on dry land,"
			.. " none on the island across the water")
		Clear(smin.Slaves)
		Clear({ smin })
		Clear(walls)
		onDone()
	end)
end

RunLoneCells = function(onDone)
	TestMap.Look(LoneCellsLane)

	-- The lone cell three cells east lies within its slaves' reach, so they go out for it; the one farther off lies
	-- within the smin's scan but too far from that cell for one yarefn to work both, so from neither would its
	-- yarefn's slaves find ore.
	local smin = CreateMiner("smin", LoneCellsLane)

	WhenCarrying("lone-cells", smin, function()
		TestMap.Poll(1, LoneCellsWatch, function()
			return smin.IsDead or smin.Location ~= LoneCellsLane
		end, function()
			TestMap.Report("lone-cells", false, "the smin set off to deploy by a lone cell, from which its yarefn's"
				.. " slaves would find no ore")
		end, function()
			TestMap.Report("lone-cells", true, "it never deployed by lone cells too far apart for its slaves to"
				.. " work, and its slaves gathered the one by it")
			Clear(smin.Slaves)
			Clear({ smin })
			onDone()
		end)
	end)
end

RunNoWayOut = function(onDone)
	local case = "no-way-out"
	TestMap.Look(NoWayOutLane)

	-- This map's rules give yarefn.stranded slaves that can only swim, so on this dry ground no cell around it lets one
	-- out: it keeps them inside, counted as having found no ore, and once its kick delay has passed it undeploys to
	-- seek ore. A slave out while it stands fails the case.
	local yarefn = CreateMiner("yarefn.stranded", NoWayOutLane)
	TestMap.Poll(1, WorkTimeout, function()
		return yarefn.IsDead or Utils.Any(yarefn.Slaves, IsOut)
	end, function()
		if not yarefn.IsDead then
			TestMap.Report(case, false, "a slave came out though none could walk anywhere")
		end
	end, function() end)

	WhenTransformed(case, yarefn, NoWayOutLane, function(undeployed)
		TestMap.Report(case, true, "with nowhere for its slaves to come out, the yarefn undeployed to seek ore")
		Clear(undeployed.Slaves)
		Clear({ undeployed })
		onDone()
	end)
end

RunSparse = function(onDone)
	local case = "sparse"
	TestMap.Look(SparseLane)

	-- The smin stands beyond its slaves' reach of both cells, so it lets none out, and the nearer lies within its scan:
	-- nowhere would its yarefn stay, but by the nearer its slaves would gather the other, nine cells off.
	CreateMiner("smin.sparse", SparseLane)

	WhenDeployedIn(case, SparseFrom, SparseTo, "the nearer cell", function(yarefn)
		WhenCarrying(case, yarefn, function()
			TestMap.Report(case, true, "with nowhere its yarefn would stay, it deployed where its slaves would gather,"
				.. " and they gathered there")
			Clear(yarefn.Slaves)
			Clear({ yarefn })
			onDone()
		end)
	end, "yarefn.sparse")
end

RunStayFirst = function(onDone)
	local case = "stay-first"
	TestMap.Look(StayFirstLane)

	-- By the lone cell 14 cells east its yarefn would only gather, the nearest other ore nine cells beyond it; in the
	-- field 15 cells west it would stay. The smin stands beyond its slaves' reach of both, so it lets none out, and
	-- goes to the field though the lone cell lies nearer.
	CreateMiner("smin.sparse", StayFirstLane)

	WhenDeployedIn(case, StayFirstSitesFrom, StayFirstSitesTo, "the field or the lone cell", function(yarefn)
		if not Within(yarefn.Location, StayFirstFrom, StayFirstTo) then
			TestMap.Report(case, false, "it deployed where its yarefn would only gather, though it would stay in the"
				.. " field")
			return
		end

		TestMap.Report(case, true, "it deployed in the field, where its yarefn would stay, rather than by the nearer"
			.. " lone cell")
		Clear(yarefn.Slaves)
		Clear({ yarefn })
		onDone()
	end, "yarefn.sparse")
end

RunNoReturn = function(onDone)
	local case = "no-return"
	TestMap.Look(NoReturnLane)

	-- Its slaves find no ore at either site, so it deploys at the first as ordered, leaves for the second, the only
	-- other ore within its scan, and leaves that too. Its seek judges each by the terrain alone as a site it would stay
	-- at, so only the sites it left keep it from going back and forth between them.
	local walls = WallOff(NoReturnWalledOre)
	local nextWalls = WallOff(NoReturnNextWalledOre)
	local smin = CreateMiner("smin.noreturn", NoReturnLane)
	Trigger.AfterDelay(SettleDelay, function() smin.Deploy() end)

	-- With the walls at the second site knocked down and the smin ordered to deploy there again, its slaves find the
	-- one load of ore there, so the sites it left may draw it again: once that ore is gone, it goes back to the first.
	local function ReturnOnceOreFound(undeployed)
		Clear(nextWalls)
		undeployed.Deploy()
		WhenDeployedIn(case, NoReturnNextFrom, NoReturnNextTo, "the second site again", function(yarefn)
			WhenCarrying(case, yarefn, function()
				WhenDeployedIn(case, NoReturnFrom, NoReturnTo, "the first site again", function(back)
					TestMap.Report(case, true, "it went back to neither site it had left for want of ore, and to the"
						.. " first once its slaves had found ore at the second")
					Clear(back.Slaves)
					Clear({ back })
					Clear(walls)
					onDone()
				end, "yarefn.noreturn")
			end)
		end, "yarefn.noreturn")
	end

	-- Ordered to deploy where it stands and then to undeploy, it keeps the sites it left through both transforms, so
	-- once its idle wait is over it seeks and deploys at neither.
	local function KeepsSitesThroughOrders(undeployed)
		undeployed.Deploy()
		WhenTransformed(case, undeployed, NoReturnNextOre, function(yarefn)
			Trigger.AfterDelay(UndeployOrderDelay, function()
				yarefn.Deploy()
				WhenTransformed(case, yarefn, NoReturnNextOre, function(again)
					TestMap.Poll(1, NoReturnWatch, function()
						return #Tester.GetActorsByType("yarefn.noreturn") > 0
					end, function()
						TestMap.Report(case, false, "it deployed again at a site it had left for want of ore, once a"
							.. " player had undeployed it")
					end, function() ReturnOnceOreFound(again) end)
				end, "smin.noreturn")
			end)
		end, "yarefn.noreturn")
	end

	WhenDeployedIn(case, NoReturnFrom, NoReturnTo, "the first site", function()
		WhenDeployedIn(case, NoReturnNextFrom, NoReturnNextTo, "the second site", function(yarefn)
			WhenTransformed(case, yarefn, NoReturnNextOre, function(undeployed)
				TestMap.Poll(1, NoReturnWatch, function()
					return #Tester.GetActorsByType("yarefn.noreturn") > 0
				end, function()
					TestMap.Report(case, false, "it deployed again at a site it had left for want of ore")
				end, function() KeepsSitesThroughOrders(undeployed) end)
			end, "smin.noreturn")
		end, "yarefn.noreturn")
	end, "yarefn.noreturn")
end

-- Whether a cell of no-site-ahead's row still holds ore where the yarefn's stock-take would move it up to: more than
-- 4 cells off and within its scan of 13, measured from its centre cell. The look measures from its centre position,
-- which lies within that cell, so its bounds lie a cell inside those: a cell it counts is one the stock-take counts.
NoSiteAheadBandHoldsOre = function(yarefn)
	local near = WDist.FromCells(5).Length
	local far = WDist.FromCells(12).Length
	for i = 0, NoSiteAheadRowLength - 1 do
		local cell = CPos.New(NoSiteAheadRow.X + i, NoSiteAheadRow.Y)
		local offset = Map.CenterOfCell(cell) - yarefn.CenterPosition
		local squared = offset.X * offset.X + offset.Y * offset.Y
		if Map.TerrainType(cell) == "Ore" and squared > near * near and squared <= far * far then
			return true
		end
	end

	return false
end

-- A yarefn that its seek brought down where its stock-take would move it up at once never moves up, but stays while
-- its slaves find ore. The one the map makes moves up toward the row; its smin finds nowhere ahead to deploy, so once
-- its slaves have found the row's ore, it comes back down where it stood, and must stay there.
RunNoSiteAhead = function(onDone)
	local case = "no-site-ahead"
	TestMap.Look(NoSiteAheadLane)

	-- A yarefn gone while the row still holds ore moved up.
	local rowEnd = CPos.New(NoSiteAheadRow.X + NoSiteAheadRowLength, NoSiteAheadRow.Y + 1)

	-- The walls along the row above the ore leave no yarefn room to stand over any of it, while the slaves still walk
	-- to it from the west and south.
	local walls = WallRow(CPos.New(NoSiteAheadRow.X - 1, NoSiteAheadRow.Y - 1), 18)

	local yarefn = CreateMiner("yarefn.sparse", NoSiteAheadLane)

	WhenTransformed(case, yarefn, NoSiteAheadRiding, function(smin)
		WhenTransformed(case, smin, NoSiteAheadLane, function(back)
			if back.Location ~= NoSiteAheadLane then
				TestMap.Report(case, false, "it deployed away from where it stood, though nowhere ahead let it stand")
				return
			end

			-- A yarefn that stays only shows that it never moves up while ore it would move up to lies in the row at its
			-- first stock-take, so the case looks a second after: ore still there then was there at the stock-take.
			local wouldMoveUp = false
			Trigger.AfterDelay(SparseStockTake + DateTime.Seconds(1), function()
				wouldMoveUp = not back.IsDead and NoSiteAheadBandHoldsOre(back)
			end)

			TestMap.Poll(1, SettledWatch, function()
				return back.IsDead
			end, function()
				if AreaHoldsOre(NoSiteAheadRow, rowEnd) then
					TestMap.Report(case, false, "it moved up again from where it had come down to gather")
				else
					TestMap.Report(case, false, "its slaves gathered the whole row within the watch, so it may have"
						.. " left for want of ore rather than moved up")
				end
			end, function()
				if not wouldMoveUp then
					TestMap.Report(case, false, "its slaves had gathered the ore it would move up to by its first"
						.. " stock-take, so it may have stayed with none to move up to")
					return
				end

				TestMap.Report(case, true, "with nowhere ahead to stand, it came down where it stood and stayed there"
					.. " while its slaves gathered")
				Clear(back.Slaves)
				Clear({ back })
				Clear(walls)
				onDone()
			end)
		end, "yarefn.sparse")
	end, "smin.sparse")
end

RunOreUnderneath = function(onDone)
	local case = "ore-underneath"
	TestMap.Look(OreUnderneathField)

	-- The smin drives with its slaves inside and deploys as it arrives, before any can come out onto the field and
	-- stand where its deployed form would. The yarefn's slaves gather the field around it and the patch, and unload at
	-- it. Once that ore is gone, a slave that finds no ore searches again from its dock's position, under the yarefn,
	-- and must not go for the ore there, which it could never reach: the yarefn would never learn that its slaves find
	-- none, and would stay for good.
	local smin = CreateMiner("smin.underneath", OreUnderneathLane)
	Trigger.AfterDelay(SettleDelay, function()
		smin.Move(OreUnderneathField)
		smin.Deploy()
		FailIfDeployDropped(case, smin)
	end)

	WhenTransformed(case, smin, OreUnderneathField, function(yarefn)
		TestMap.Poll(PollInterval, WorkTimeout, function()
			return yarefn.IsDead or not AreaHoldsOre(OreUnderneathPatchFrom, OreUnderneathPatchTo)
		end, function()
			if yarefn.IsDead then
				TestMap.Report(case, false, "the yarefn left before its slaves had gathered the ore beside it")
				return
			end

			TestMap.Poll(PollInterval, LeaveWait, function()
				return yarefn.IsDead
			end, function()
				WhenTransformed(case, yarefn, OreUnderneathField, function(undeployed)
					TestMap.Report(case, true, "with the ore its slaves could reach gone, the yarefn standing over ore"
						.. " undeployed to seek more")
					Clear(undeployed.Slaves)
					Clear({ undeployed })
					onDone()
				end, "smin.underneath")
			end, function()
				TestMap.Report(case, false, "the yarefn stayed though its slaves had gathered all the ore they could"
					.. " reach")
			end)
		end, function()
			TestMap.Report(case, false, "the yarefn's slaves never gathered the ore beside it")
		end)
	end, "yarefn.underneath")
end

WorldLoaded = function()
	TestMap.Start("slave-miner-seek", { "seek-ore", "queued-order", "queued-facing", "ore-gone", "move-up",
		"deployed-short", "called-off", "queued-turning", "deploy-lacking", "moves-on", "stopped-undeploy", "unreachable",
		"hemmed-in", "lone-cells", "no-way-out", "sparse", "stay-first", "no-return", "no-site-ahead", "ore-underneath" })

	TestMap.RunInTurn({ RunSeekOre, RunQueuedOrder, RunQueuedFacing, RunOreGone, RunMoveUp, RunDeployedShort,
		RunCalledOff, RunQueuedTurning, RunDeployLacking, RunMovesOn, RunStoppedUndeploy, RunUnreachable, RunHemmedIn,
		RunLoneCells, RunNoWayOut, RunSparse, RunStayFirst, RunNoReturn, RunNoSiteAhead, RunOreUnderneath })
end
