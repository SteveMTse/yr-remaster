--[[
   Regression test for the slave miner's work, its deaths and its transforms (smin, yarefn and slav): what
   becomes of a miner's slaves when their miner is killed, deployed into a yarefn or ordered away from ore,
   and that no transport takes the miner for now.

   It plays itself. Run
     tools/testmaps/run_test_map.py slave-miner
   which starts the game on this map and prints the "TEST slave-miner" lines of the lua log.
   Tester owns every miner; Enemy owns the two tanks that shoot one smin down, so its slaves go to Enemy;
   Neutral takes the slaves of a death no player's unit caused, and owns ore-turns-up's oredrop. Every case has a lane
   of its own, out of reach of the others' ore, but for left-ore, which plays on alone-on-ore's lane once that case is
   done, and berserk-slave and berserk-unloading, which play on killed-by-no-one's and moving-away's, whose ore those
   cases hardly touch. The ore a case needs is laid in the map beside its lane:
     freed-with-ore       a carrying slave is freed to Neutral by its miner's death, and it stops gathering;
     killed-inside        tanks kill an smin whose slaves never left it; they come out at the wreck for Enemy;
     killed-by-no-one     a death no player caused frees a carrying smin's slaves to Neutral;
     transform-out        a deploying smin hands its gathering slaves to the yarefn it becomes, which they unload at;
     side-by-side         two miners whose slaves share the ore between them keep their loads at their own doors,
                          though the ore lies nearer the east one;
     transform-in         the slaves inside an smin go into the yarefn it becomes and come back out for it again;
     transform-returning  a full slave walking home unloads at the yarefn its miner became;
     moving-away          an smin ordered away from every ore calls all its slaves in as it goes;
     berserk-slave        a slave whose berserk has ended still answers that call;
     berserk-unloading    so does one whose berserk ends while it unloads;
     ran-dry              an smin standing by ore that runs out takes its slaves back in;
     standing-on-ore      an smin driven onto a lone cell of ore, with a patch of ore a few cells off, takes its
                          slaves back in once the patch runs out, still standing on that cell: none goes for the ore
                          under it, which none could reach without nudging the smin aside;
     alone-on-ore         an smin driven onto a lone cell of ore, with no other ore within its slaves' reach, lets no
                          slave out: none could gather the ore under it;
     left-ore             an smin driven onto alone-on-ore's cell and then a cell back, off the ore, lets its slaves
                          gather the ore it left: its claim on that cell goes as it leaves;
     ore-turns-up         an smin standing beside ore its slaves gather, on a cell that holds none, claims ore that
                          turns up under it, which the case lays there as an ore drill might: once the ore beside it is
                          gone, it takes its slaves back in, still standing on that cell;
     undeploy-lacking     a yarefn undeployed while slaves that found no ore are out hands them to the smin, which
                          takes them in once none finds ore;
     no-transport         a click on a transport that takes tanks gives an smin no order to go in.
   No number of slaves is written here: each case reads them from #miner.Slaves through the shared helpers.
   The cases run one after another through TestMap.RunInTurn, the camera looking at a case's lane as it starts;
   a failed case ends the run and the later ones fail as not run. The waits for work are slave-miner-test.lua's.
]]

-- Far enough apart that no slave of one lane reaches another's ore, though side-by-side's two miners share theirs: a
-- cell is on this map only where its x is above its y and the two add up to less than 146.
FreedWithOreLane = CPos.New(16, 8)
KilledInsideLane = CPos.New(40, 8)
KilledByNoOneLane = CPos.New(64, 8)
TransformOutLane = CPos.New(88, 8)
SideBySideWestLane = CPos.New(112, 8)
SideBySideEastLane = CPos.New(123, 8)
TransformInLane = CPos.New(40, 32)
TransformReturningLane = CPos.New(64, 32)
MovingAwayLane = CPos.New(88, 32)
RanDryLane = CPos.New(112, 32)
UndeployLackingLane = CPos.New(64, 56)
NoTransportLane = CPos.New(84, 48)
StandingOnOreLane = CPos.New(88, -10)
AloneOnOreLane = CPos.New(60, -30)
OreTurnsUpLane = CPos.New(100, -50)

-- The lone cell of ore that standing-on-ore's smin drives onto, beyond its slaves' reach from its lane, and the patch
-- of ore a few cells east of it that they gather once it stands there, from the first cell up to but not including
-- the second.
StandingOnOreCell = CPos.New(100, -10)
StandingOnOrePatchFrom = CPos.New(103, -11)
StandingOnOrePatchTo = CPos.New(105, -8)

-- The lone cell of ore that alone-on-ore's smin drives onto, beyond its slaves' reach from its lane, with no other ore
-- within their reach of it.
AloneOnOreCell = CPos.New(72, -30)

-- How long alone-on-ore's smin must stand idle on its cell with no slave out: far longer than an smin that comes to
-- rest by ore takes to let its slaves out.
AloneOnOreWatch = DateTime.Seconds(5)

-- The cell next to alone-on-ore's cell of ore, toward its lane, that left-ore's smin drives back onto: it holds no ore,
-- and the ore it left lies within its slaves' reach of it.
LeftOreCell = CPos.New(71, -30)

-- The patch of ore a few cells east of ore-turns-up's lane that its smin's slaves gather, from the first cell up to but
-- not including the second. The lane's own cell holds no ore until the case lays some there.
OreTurnsUpPatchFrom = CPos.New(103, -51)
OreTurnsUpPatchTo = CPos.New(105, -48)

-- The two transports that take vehicles, and the tank that shows they do, beside no-transport's smin.
NoTransportTypes = { "lcrf", "sapc" }
NoTransportOffsets = { CVec.New(4, -2), CVec.New(4, 2) }
ProbeOffset = CVec.New(0, 3)

-- Where moving-away sends its smin, past every ore rectangle on the map, so no slave can reach ore from there.
MovingAwayDestination = CPos.New(76, 52)

-- Where berserk-slave sends its smin, whose slaves find no ore within their ten cells of it there, and how many ticks
-- the slave is berserk.
BerserkSlaveDestination = CPos.New(52, 8)
BerserkSlaveTime = 50

-- The two Enemy tanks of killed-inside, east of that lane's smin and close enough to shoot it down at once.
TankCells = { CPos.New(46, 7), CPos.New(46, 10) }

-- Slaves freed by a death are put out beside the wreck, so each must still stand within this many cells of its lane.
WreckRadius = 3

-- How long killed-inside gives its tanks to shoot the smin down before it fails the case.
KillTimeout = DateTime.Seconds(60)

-- How long side-by-side watches its two miners' slaves, and how many unloads each must have taken by then. The west
-- miner's slaves walk to the ore nearer the east one, so they take longer.
SideBySideWatch = DateTime.Seconds(90)
SideBySideUnloads = 2

RunFreedWithOre = function(onDone)
	TestMap.Look(FreedWithOreLane)

	local miner = CreateMiner("yarefn", FreedWithOreLane)

	WhenCarrying("freed-with-ore", miner, function(slave)
		miner.Kill()
		Trigger.AfterDelay(SettleDelay, function()
			local problem = FreedProblem({ slave }, Neutral)
			if problem ~= nil then
				TestMap.Report("freed-with-ore", false, "the freed slave was not free: " .. problem)
				return
			end

			-- A freed slave drops its load and no longer gathers, so five seconds after the wreck it is still empty.
			Trigger.AfterDelay(DateTime.Seconds(5), function()
				local empty = slave.Fullness == 0
				local detail = "the freed slave went back to gathering"
				if empty then
					detail = "freed to Neutral without its load, and it gathered no more"
				end

				TestMap.Report("freed-with-ore", empty, detail)
				if empty then
					Clear({ miner, slave })
					onDone()
				end
			end)
		end)
	end)
end

RunKilledInside = function(onDone)
	TestMap.Look(KilledInsideLane)

	local miner = CreateMiner("smin", KilledInsideLane)

	-- No ore on this lane, so the slaves never leave it and are only freed once the tanks have shot it down.
	WhenAll("killed-inside", miner, IsInside, "stayed inside", function(slaves)
		local tanks = { }
		for _, cell in ipairs(TankCells) do
			tanks[#tanks + 1] = Actor.Create("htnk", true, { Owner = Enemy, Location = cell })
		end

		Trigger.OnKilled(miner, function()
			-- The slaves inside are put out at the wreck first, so they are checked once they have settled.
			Trigger.AfterDelay(SettleDelay, function()
				local problem = FreedProblem(slaves, Enemy)
				if problem ~= nil then
					problem = "the smin's slaves were not freed to Enemy: " .. problem
				else
					for _, slave in ipairs(slaves) do
						local x = math.abs(slave.Location.X - KilledInsideLane.X)
						local y = math.abs(slave.Location.Y - KilledInsideLane.Y)
						if x > WreckRadius or y > WreckRadius then
							problem = "a freed slave never came out at the wreck"
						end
					end
				end

				if problem ~= nil then
					TestMap.Report("killed-inside", false, problem)
					return
				end

				TestMap.Report("killed-inside", true, "put out at the wreck and freed to Enemy")
				Clear(tanks)
				Clear(slaves)
				onDone()
			end)
		end)

		Trigger.AfterDelay(SettleDelay, function()
			for _, tank in ipairs(tanks) do
				tank.Attack(miner, true, true)
			end
		end)

		-- A smin still standing after a minute is one the tanks never reached.
		Trigger.AfterDelay(KillTimeout, function()
			if not miner.IsDead then
				TestMap.Report("killed-inside", false, "the tanks never killed the smin")
			end
		end)
	end)
end

RunKilledByNoOne = function(onDone)
	TestMap.Look(KilledByNoOneLane)

	local miner = CreateMiner("smin", KilledByNoOneLane)

	-- Any carrying slave starts it: what is checked is that all of them are freed together.
	WhenCarrying("killed-by-no-one", miner, function()
		local slaves = miner.Slaves
		miner.Kill()

		Trigger.AfterDelay(SettleDelay, function()
			local problem = FreedProblem(slaves, Neutral)
			if problem ~= nil then
				TestMap.Report("killed-by-no-one", false, "the smin's slaves were not freed to Neutral: " .. problem)
				return
			end

			-- No player's unit caused this death, so the wreck sends its slaves to Neutral.
			TestMap.Report("killed-by-no-one", true, "a death no one caused freed its slaves to Neutral")
			Clear(slaves)
			onDone()
		end)
	end)
end

RunTransformOut = function(onDone)
	TestMap.Look(TransformOutLane)

	local miner = CreateMiner("smin", TransformOutLane)

	-- Every slave out and carrying, so the transform is tried on a miner whose slaves are all at work.
	WhenAll("transform-out", miner, function(slave)
		return slave.IsInWorld and slave.Fullness > 0
	end, "all gathered ore", function(slaves)
		miner.Deploy()

		WhenTransformed("transform-out", miner, TransformOutLane, function(yarefn)
			local problem = LinkProblem(slaves, yarefn, Tester)
			if problem ~= nil then
				TestMap.Report("transform-out", false, "the smin's slaves did not go on with the yarefn: " .. problem)
				return
			end

			-- The yarefn lets its slaves out whenever it stands idle, so each of them must take a load back to it.
			local seen = { }
			local unloadedCount = 0
			local stopWatch = WatchUnloads(slaves, function(slave)
				if not seen[slave] then
					seen[slave] = true
					unloadedCount = unloadedCount + 1
				end
			end)

			TestMap.Poll(DateTime.Seconds(1), WorkTimeout, function() return unloadedCount == #slaves end, function()
				stopWatch()
				TestMap.Report("transform-out", true, "the smin's slaves went on working for the yarefn it became")
				Clear(slaves)
				Clear({ yarefn })
				onDone()
			end, function()
				stopWatch()
				TestMap.Report("transform-out", false, "not every slave unloaded at the yarefn the smin became")
			end)
		end)
	end)
end

RunSideBySide = function(onDone)
	TestMap.Look(SideBySideWestLane)

	-- The ore lies nearer the east miner, though within reach of the west one's slaves, so a west slave fills up nearer
	-- the east door than its own: a dock that took another miner's slave would take it there.
	local westMiner = CreateMiner("yarefn", SideBySideWestLane)
	local eastMiner = CreateMiner("yarefn", SideBySideEastLane)

	-- The squared cell distance between an actor and a cell, so two of them compare without a square root.
	local function SquaredDistance(actor, cell)
		local dx = actor.Location.X - cell.X
		local dy = actor.Location.Y - cell.Y
		return dx * dx + dy * dy
	end

	WhenAll("side-by-side", westMiner, IsOut, "went out", function(westSlaves)
		WhenAll("side-by-side", eastMiner, IsOut, "went out", function(eastSlaves)
			local watched = { }
			Utils.Do(westSlaves, function(slave) watched[#watched + 1] = slave end)
			Utils.Do(eastSlaves, function(slave) watched[#watched + 1] = slave end)

			local westUnloads = 0
			local eastUnloads = 0
			local finished = false
			local stopWatch

			-- One verdict only, and the watch stops with it: a slave at the other miner's door fails the case there.
			local function Finish(passed, detail)
				if finished then
					return
				end

				finished = true
				stopWatch()
				TestMap.Report("side-by-side", passed, detail)
				if passed then
					Clear(watched)
					Clear({ westMiner, eastMiner })
					onDone()
				end
			end

			stopWatch = WatchUnloads(watched, function(slave)
				local isWest = Contains(westSlaves, slave)
				local own = isWest and westMiner or eastMiner
				local other = isWest and eastMiner or westMiner

				-- A slave walks its load back to its own miner, so it must be nearer that one than the other.
				if SquaredDistance(slave, other.Location) < SquaredDistance(slave, own.Location) then
					Finish(false, "a slave unloaded at the other miner")
					return
				end

				-- A load goes out over several looks, so only the look that finds it gone counts the unload.
				if slave.Fullness == 0 then
					if isWest then
						westUnloads = westUnloads + 1
					else
						eastUnloads = eastUnloads + 1
					end
				end

				if westUnloads >= SideBySideUnloads and eastUnloads >= SideBySideUnloads then
					Finish(true, "each miner's slaves took their loads back to their own door")
				end
			end)

			-- After the watch, each miner must have taken its unloads.
			Trigger.AfterDelay(SideBySideWatch, function()
				Finish(false, "a miner took fewer than two unloads in the watch")
			end)
		end)
	end)
end

RunTransformIn = function(onDone)
	TestMap.Look(TransformInLane)

	local miner = CreateMiner("smin", TransformInLane)

	-- No ore on this lane, so the slaves are still inside when the smin deploys.
	WhenAll("transform-in", miner, IsInside, "stayed inside", function(slaves)
		miner.Deploy()

		WhenTransformed("transform-in", miner, TransformInLane, function(yarefn)
			local problem = LinkProblem(slaves, yarefn, Tester)
			if problem ~= nil then
				TestMap.Report("transform-in", false, "the slaves inside did not go into the yarefn: " .. problem)
				return
			end

			-- The yarefn lets its slaves out whenever it stands idle, so they come back out for it.
			WhenAll("transform-in", yarefn, IsOut, "came out", function(outSlaves)
				local same = SameActors(slaves, outSlaves)
				local detail = "the yarefn's slaves were not the ones that went in with the smin"
				if same then
					detail = "the slaves inside went into the yarefn and came back out for it"
				end

				TestMap.Report("transform-in", same, detail)
				if same then
					Clear(outSlaves)
					Clear({ yarefn })
					onDone()
				end
			end)
		end)
	end)
end

RunTransformReturning = function(onDone)
	TestMap.Look(TransformReturningLane)

	local miner = CreateMiner("smin", TransformReturningLane)

	WhenFull("transform-returning", miner, function(slave)
		-- It is on its way home with a load, so the smin deploys while that load is still in it. The load must be
		-- dropped at the yarefn the smin becomes, so its watch begins now: a slave drops a load only at its own
		-- miner, and the first drop seen is that load's, made at the yarefn only if the smin is gone by then.
		miner.Deploy()

		local unloaded = false
		local atYarefn = false
		local stopWatch = WatchUnloads({ slave }, function()
			if not unloaded then
				unloaded = true
				atYarefn = miner.IsDead
			end
		end)

		WhenTransformed("transform-returning", miner, TransformReturningLane, function(yarefn)
			if slave.SlaveMiner ~= yarefn then
				stopWatch()
				TestMap.Report("transform-returning", false, "the full slave did not go on working for the yarefn")
				return
			end

			TestMap.Poll(DateTime.Seconds(1), WorkTimeout, function() return unloaded end, function()
				stopWatch()
				local detail = "the full slave dropped its load at the smin before it deployed"
				if atYarefn then
					detail = "the full slave went on working for the yarefn it became and dropped its load there"
				end

				TestMap.Report("transform-returning", atYarefn, detail)
				if atYarefn then
					Clear(yarefn.Slaves)
					Clear({ yarefn })
					onDone()
				end
			end, function()
				stopWatch()
				TestMap.Report("transform-returning", false, "the full slave never unloaded at the yarefn it became")
			end)
		end)
	end)
end

RunMovingAway = function(onDone)
	TestMap.Look(MovingAwayLane)

	local miner = CreateMiner("smin", MovingAwayLane)

	-- Any full slave starts it: what is checked is that every one of them follows the smin in.
	WhenFull("moving-away", miner, function()
		TakesSlavesAlong("moving-away", miner, MovingAwayDestination,
			"every slave followed the smin in as it left the ore behind", onDone)
	end)
end

RunBerserkSlave = function(onDone)
	TestMap.Look(KilledByNoOneLane)

	local miner = CreateMiner("smin", KilledByNoOneLane)

	WhenCarrying("berserk-slave", miner, function(slave)
		-- Berserk as the chaos drone's gas sends it.
		slave.GrantCondition("berserk", BerserkSlaveTime)

		Trigger.AfterDelay(BerserkSlaveTime + SettleDelay, function()
			TakesSlavesAlong("berserk-slave", miner, BerserkSlaveDestination,
				"the slave that had been berserk followed the smin in with the others", onDone)
		end)
	end)
end

-- The engine's dock sequence, cut short as a slave unloads, sends the slave out on the engine's own search for ore, on
-- which it would never answer its miner's call again.
RunBerserkUnloading = function(onDone)
	local case = "berserk-unloading"
	TestMap.Look(MovingAwayLane)

	local miner = CreateMiner("smin", MovingAwayLane)

	WhenFull(case, miner, function(slave)
		-- Berserk as it carries its load home, the slave goes on working, and comes to its senses once it has begun to
		-- unload, a bale a tick.
		local token = slave.GrantCondition("berserk")
		TestMap.Poll(1, WorkTimeout, function() return slave.Fullness < 100 end, function()
			slave.RevokeCondition(token)
			if slave.Fullness == 0 then
				TestMap.Report(case, false, "the slave had unloaded all of its load before its berserk ended")
				return
			end

			-- The slave stands at its miner's door, so it has time to begin on whatever it does next.
			Trigger.AfterDelay(SettleDelay, function()
				TakesSlavesAlong(case, miner, MovingAwayDestination,
					"the slave whose berserk ended as it unloaded followed the smin in with the others", onDone)
			end)
		end, function()
			TestMap.Report(case, false, "the berserk slave never unloaded")
		end)
	end)
end

RunRanDry = function(onDone)
	TestMap.Look(RanDryLane)

	local miner = CreateMiner("smin", RanDryLane)

	-- The lane's one cell of ore holds the least a cell can, so the slave that takes it leaves none for the rest.
	WhenCarrying("ran-dry", miner, function()
		WhenAll("ran-dry", miner, IsInside, "came back in", function(slaves)
			TestMap.Report("ran-dry", true, "with its ore gone, the smin took its slaves back in")
			Clear(slaves)
			Clear({ miner })
			onDone()
		end)
	end)
end

-- Checks that a miner standing on cell, which holds ore, takes its slaves back in only once they have gathered the
-- patch of ore beside it, from patchFrom up to but not including patchTo, and that none went for the ore under the
-- miner, which none could reach without nudging it aside; passed is the case's report if so.
TakesSlavesInOnOre = function(case, miner, cell, patchFrom, patchTo, passed, onDone)
	WhenAll(case, miner, IsInside, "came back in", function(slaves)
		-- A nudge sets the smin moving, which calls in every slave, those still gathering the patch too, so it is looked for
		-- before the patch.
		if miner.Location ~= cell or Map.TerrainType(cell) ~= "Ore" then
			TestMap.Report(case, false, "a slave went for the ore under the smin and nudged it aside")
			return
		end

		if AreaHoldsOre(patchFrom, patchTo) then
			TestMap.Report(case, false, "the smin took its slaves in while the ore beside it lasted")
			return
		end

		TestMap.Report(case, true, passed)
		Clear(slaves)
		Clear({ miner })
		onDone()
	end)
end

RunStandingOnOre = function(onDone)
	local case = "standing-on-ore"
	TestMap.Look(StandingOnOreCell)

	if Map.TerrainType(StandingOnOreCell) ~= "Ore" then
		TestMap.Report(case, false, "the cell the smin is sent onto held no ore")
		return
	end

	-- No ore lies within its slaves' reach of the lane, so they stay in until it has driven onto the ore. They gather
	-- the patch and unload at the smin; once it is gone, a slave that finds no ore searches again from its dock's
	-- position, under the smin, and must not go for the ore there: it could reach that ore only by nudging the smin
	-- aside, which sets it moving and so calls every slave in.
	local miner = CreateMiner("smin", StandingOnOreLane)
	Trigger.AfterDelay(SettleDelay, function() miner.Move(StandingOnOreCell) end)

	WhenCarrying(case, miner, function()
		if miner.Location ~= StandingOnOreCell then
			TestMap.Report(case, false, "the smin stopped short of the ore it was sent onto")
			return
		end

		TakesSlavesInOnOre(case, miner, StandingOnOreCell, StandingOnOrePatchFrom, StandingOnOrePatchTo,
			"with the ore beside it gone, the smin standing on ore took its slaves back in", onDone)
	end)
end

RunAloneOnOre = function(onDone)
	local case = "alone-on-ore"
	TestMap.Look(AloneOnOreCell)

	if Map.TerrainType(AloneOnOreCell) ~= "Ore" then
		TestMap.Report(case, false, "the lone cell held no ore")
		return
	end

	-- Once the smin stands on the cell, the only ore within its slaves' reach is under it, which none can gather, so
	-- none may come out: any that did would find nothing and go back in, each time the smin came to rest.
	local miner = CreateMiner("smin", AloneOnOreLane)
	Trigger.AfterDelay(SettleDelay, function() miner.Move(AloneOnOreCell) end)

	local slaveOut = false
	local noSlave = false
	local restedFor = 0
	TestMap.Poll(1, WorkTimeout, function()
		local slaves = miner.Slaves
		for _, slave in ipairs(slaves) do
			if IsOut(slave) then
				slaveOut = true
				return true
			end
		end

		if miner.Location == AloneOnOreCell and miner.IsIdle then
			if restedFor == 0 and #slaves == 0 then
				noSlave = true
				return true
			end

			restedFor = restedFor + 1
		else
			restedFor = 0
		end

		return restedFor >= AloneOnOreWatch
	end, function()
		if slaveOut then
			TestMap.Report(case, false, "a slave came out of the smin standing alone on ore, which none could gather")
			return
		end

		if noSlave then
			TestMap.Report(case, false, "the smin came to rest on the lone cell with no slave inside to keep in")
			return
		end

		TestMap.Report(case, true, "standing alone on ore, the smin let no slave out for the ore under it")
		Clear(miner.Slaves)
		Clear({ miner })
		onDone()
	end, function()
		TestMap.Report(case, false, "the smin never came to rest on the lone cell of ore")
	end)
end

RunLeftOre = function(onDone)
	local case = "left-ore"
	TestMap.Look(AloneOnOreCell)

	-- On the lone cell, the smin claims the ore under it, which keeps its slaves off that cell. Driven back off it, onto a
	-- cell that holds no ore, it must let the claim go, or its slaves would never gather the ore it left, the only ore
	-- within their reach.
	local miner = CreateMiner("smin", AloneOnOreLane)
	Trigger.AfterDelay(SettleDelay, function() miner.Move(AloneOnOreCell) end)

	TestMap.Poll(1, WorkTimeout, function()
		return miner.Location == AloneOnOreCell and miner.IsIdle
	end, function()
		miner.Move(LeftOreCell)
		WhenCarrying(case, miner, function()
			if miner.Location ~= LeftOreCell then
				TestMap.Report(case, false, "a slave gathered the ore before the smin had left the lone cell")
				return
			end

			TestMap.Report(case, true, "driven off its lone cell of ore, the smin let its slaves gather the ore it left")
			Clear(miner.Slaves)
			Clear({ miner })
			onDone()
		end)
	end, function()
		TestMap.Report(case, false, "the smin never came to rest on the lone cell of ore")
	end)
end

RunOreTurnsUp = function(onDone)
	local case = "ore-turns-up"
	TestMap.Look(OreTurnsUpLane)

	-- With ore under it from the start, the smin would claim that ore as it came into the world, and the case would pass
	-- with a miner that looks for resources under it only as it comes to a cell.
	if Map.TerrainType(OreTurnsUpLane) == "Ore" then
		TestMap.Report(case, false, "the lane held ore before the case laid any there")
		return
	end

	-- The smin stands on a cell that holds no ore, so it claims none there, and lets its slaves out for the patch beside
	-- it. Once one carries ore, the case kills the oredrop under the smin, which lays ore on that cell: the smin must
	-- claim it then, or a slave that found the patch gone would go for that ore and nudge the smin aside.
	local drop = Actor.Create("oredrop", true, { Owner = Neutral, Location = OreTurnsUpLane })
	local miner = CreateMiner("smin", OreTurnsUpLane)

	WhenCarrying(case, miner, function()
		drop.Kill()
		if Map.TerrainType(OreTurnsUpLane) ~= "Ore" then
			TestMap.Report(case, false, "no ore turned up under the smin")
			return
		end

		TakesSlavesInOnOre(case, miner, OreTurnsUpLane, OreTurnsUpPatchFrom, OreTurnsUpPatchTo,
			"with the ore beside it gone, the smin took its slaves back in, still standing on"
				.. " the ore that turned up under it", onDone)
	end)
end

RunUndeployLacking = function(onDone)
	TestMap.Look(UndeployLackingLane)

	local yarefn = CreateMiner("yarefn", UndeployLackingLane)

	-- The lane's one cell of ore holds the least a cell can, so while one slave carries it the others have already
	-- looked for ore and found none. Undeployed now, the yarefn hands the smin slaves that told it so.
	WhenCarrying("undeploy-lacking", yarefn, function()
		yarefn.Deploy()
		WhenTransformed("undeploy-lacking", yarefn, UndeployLackingLane, function(smin)
			WhenAll("undeploy-lacking", smin, IsInside, "came back in", function(slaves)
				TestMap.Report("undeploy-lacking", true, "undeployed with slaves out that had found no ore, the smin"
					.. " took them all back in")
				Clear(slaves)
				Clear({ smin })
				onDone()
			end)
		end)
	end)
end

-- Which transports take the smin in the original, and what then becomes of its slaves out at work, is left for
-- M5's checks against the game; until then none takes it.
RunNoTransport = function(onDone)
	TestMap.Look(NoTransportLane)

	local smin = CreateMiner("smin", NoTransportLane)
	local probe = Actor.Create("htnk", true, { Owner = Tester, Location = NoTransportLane + ProbeOffset })
	local transports = { }
	for i, type in ipairs(NoTransportTypes) do
		transports[i] = Actor.Create(type, true, { Owner = Tester, Location = NoTransportLane + NoTransportOffsets[i] })
	end

	Trigger.AfterDelay(SettleDelay, function()
		for _, transport in ipairs(transports) do
			if probe.ClickOrderFor(transport) ~= "EnterTransport" then
				TestMap.Report("no-transport", false, "a click on the " .. transport.Type .. " doesn't send a tank in")
				return
			end

			if smin.ClickOrderFor(transport) == "EnterTransport" then
				TestMap.Report("no-transport", false, "a click on the " .. transport.Type .. " sends the smin in")
				return
			end
		end

		TestMap.Report("no-transport", true, "a click on a transport that takes tanks gives the smin no order to go in")
		Clear(smin.Slaves)
		Clear({ smin, probe })
		Clear(transports)
		onDone()
	end)
end

WorldLoaded = function()
	TestMap.Start("slave-miner", {
		"freed-with-ore", "killed-inside", "killed-by-no-one", "transform-out", "side-by-side",
		"transform-in", "transform-returning", "moving-away", "berserk-slave", "berserk-unloading", "ran-dry",
		"standing-on-ore", "alone-on-ore", "left-ore", "ore-turns-up", "undeploy-lacking", "no-transport"
	})

	TestMap.RunInTurn({ RunFreedWithOre, RunKilledInside, RunKilledByNoOne, RunTransformOut, RunSideBySide,
		RunTransformIn, RunTransformReturning, RunMovingAway, RunBerserkSlave, RunBerserkUnloading, RunRanDry,
		RunStandingOnOre, RunAloneOnOre, RunLeftOre, RunOreTurnsUp, RunUndeployLacking, RunNoTransport })
end
