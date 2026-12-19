--[[
   Regression test for what changes hands around a slave miner (smin) and its deployed form (yarefn): a miner
   handed over takes its slaves with it, still its slaves; a slave taken alone leaves for good as ordinary
   infantry of its new owner; a miner sold or ground frees its slaves to its owner; and a chrono legionnaire's
   hold stops a yarefn from taking loads, letting slaves out and making new ones, and an smin from taking slaves
   in. How many slaves a miner has is read from #miner.Slaves, never written here.

   It plays itself. Run
     tools/testmaps/run_test_map.py slave-miner-hands
   which starts the game on this map and prints the "TEST slave-miner-hands" lines of the lua log.
   Tester is a human player and Enemy its enemy; the cases' lanes lie 24 cells or more apart, so no slave reaches
   another lane's ore:
     taken-over           an smin handed to Enemy keeps its slaves as its slaves, working on for it;
     released             that same smin handed back to Tester works for them again (the two share a lane);
     deployed-taken-over  the same handing over of a yarefn, whose slaves are already out;
     slave-taken-alone    one slave taken by itself drops its load and becomes ordinary infantry of Enemy, while
                          the yarefn makes another in its place after a delay;
     chrono-hold          a yarefn held from the start lets no slave out; let go, and held again while its
                          slaves work, it takes no load and makes no slave; let go, it works again;
     held-unloading       a yarefn held while a slave unloads at it takes no more of that load, and the rest once
                          let go, and that slave still answers the call of the smin it then undeploys into;
     held-lacking         an smin held while its slaves come to find no ore takes none of them in, and takes
                          them all in once let go;
     miner-sold           a sold smin frees its slaves to Tester, put out first if they were inside;
     yarefn-sold          the same for a deployed one;
     miner-ground         an smin put into a grinder frees its slaves to Tester, as a sold one does, rather than
                          taking them with it (it shares miner-sold's lane);
     slave-no-grind       a click on its owner's grinder gives a slave at work no order to go in, which it would
                          turn away, though it gives a slave of no miner's that order (it shares miner-sold's
                          lane and miner-ground's grinder cell).
   The cases run one after another through TestMap.RunInTurn, the camera looking at a case's lane as it starts;
   a failed case ends the run and the later ones fail as not run. The waits, the checks on freed and linked
   slaves and the watch on unloads are slave-miner-test.lua's.
]]

-- Apart from each other, so that no slave of one lane reaches another's ore. taken-over leaves its smin and its
-- slaves for released to hand back, which is why those two cases share a lane.
TakenOverLane = CPos.New(16, 8)
DeployedTakenOverLane = CPos.New(40, 8)
SlaveTakenAloneLane = CPos.New(64, 8)
ChronoHoldLane = CPos.New(88, 8)
MinerSoldLane = CPos.New(112, 8)
YarefnSoldLane = CPos.New(40, 32)
HeldUnloadingLane = CPos.New(64, 32)

-- Where held-unloading sends its smin at the end, past every ore on the map, so that no slave can reach any from there.
HeldUnloadingDestination = CPos.New(76, 52)
HeldLackingLane = CPos.New(100, 40)

-- Where miner-ground's grinder stands: west of the lane it shares with miner-sold, away from that lane's ore.
MinerGroundGrinder = CPos.New(104, 5)

-- Where slave-no-grind's slave of no miner's stands: west of that grinder, away from every lane's ore.
SlaveNoGrindUnbound = CPos.New(100, 12)

-- The smin taken over by the first case and its slaves, kept for released to hand back and check.
TakenOverMiner = nil
TakenOverSlaves = nil

-- How long the chrono hold lasts: longer than the delay the rules give a miner to make a new slave, so that a
-- held yarefn which made one anyway would show it.
HoldLength = DateTime.Seconds(10)

-- How long held-unloading holds its yarefn: far longer than the rest of a load takes to unload, a bale a tick.
UnloadHold = DateTime.Seconds(3)

RunTakenOver = function(onDone)
	TestMap.Look(TakenOverLane)

	local miner = CreateMiner("smin", TakenOverLane)

	WhenCarrying("taken-over", miner, function(_)
		local slaves = miner.Slaves
		miner.Owner = Enemy

		Trigger.AfterDelay(SettleDelay, function()
			local problem = LinkProblem(slaves, miner, Enemy)
			TestMap.Report("taken-over", problem == nil, problem or "the smin and its slaves changed hands together")
			if problem == nil then
				-- Left for released to hand back rather than cleared here.
				TakenOverMiner = miner
				TakenOverSlaves = slaves
				onDone()
			end
		end)
	end)
end

RunReleased = function(onDone)
	TestMap.Look(TakenOverLane)

	local miner = TakenOverMiner
	local slaves = TakenOverSlaves
	miner.Owner = Tester

	Trigger.AfterDelay(SettleDelay, function()
		local problem = LinkProblem(slaves, miner, Tester)
		if problem ~= nil then
			TestMap.Report("released", false, problem)
			return
		end

		-- They work for Tester again: a slave unloads its load at the miner.
		local unloaded = false
		local stopWatch = WatchUnloads(slaves, function()
			unloaded = true
		end)

		TestMap.WaitFor("released", function() return unloaded end, WorkTimeout, function()
			stopWatch()
			TestMap.Report("released", true, "back with Tester, its slaves unloaded at it again")
			Clear(slaves)
			Clear({ miner })
			onDone()
		end, "the slaves never unloaded at the smin once it was Tester's again")
	end)
end

RunDeployedTakenOver = function(onDone)
	TestMap.Look(DeployedTakenOverLane)

	local miner = CreateMiner("yarefn", DeployedTakenOverLane)

	WhenCarrying("deployed-taken-over", miner, function(_)
		local slaves = miner.Slaves
		miner.Owner = Enemy

		Trigger.AfterDelay(SettleDelay, function()
			local problem = LinkProblem(slaves, miner, Enemy)
			TestMap.Report("deployed-taken-over", problem == nil,
				problem or "the yarefn and its slaves changed hands together")
			if problem == nil then
				Clear(slaves)
				Clear({ miner })
				onDone()
			end
		end)
	end)
end

RunSlaveTakenAlone = function(onDone)
	TestMap.Look(SlaveTakenAloneLane)

	local miner = CreateMiner("yarefn", SlaveTakenAloneLane)

	WhenCarrying("slave-taken-alone", miner, function(slave)
		local count = #miner.Slaves

		-- A slave taken by itself is no longer the miner's: it leaves for good and drops its load.
		slave.Owner = Enemy

		Trigger.AfterDelay(SettleDelay, function()
			local problem = FreedProblem({ slave }, Enemy)
			if problem == nil and Contains(miner.Slaves, slave) then
				problem = "the taken slave was still one of the yarefn's"
			end

			if problem ~= nil then
				TestMap.Report("slave-taken-alone", false, problem)
				return
			end

			-- The miner makes a new slave in place of the one it lost.
			TestMap.WaitFor("slave-taken-alone", function()
				return #miner.Slaves == count and not Contains(miner.Slaves, slave)
			end, RespawnTimeout, function()
				TestMap.Report("slave-taken-alone", true, "the taken slave left for good and the yarefn made another")
				Clear({ slave })
				Clear(miner.Slaves)
				Clear({ miner })
				onDone()
			end, "the yarefn never made a slave in place of the one taken")
		end)
	end)
end

-- Held while its slaves work, the yarefn takes no load and makes no slave in place of one killed; let go, it works
-- again.
HoldWorking = function(miner, onDone)
	WhenCarrying("chrono-hold", miner, function(slave)
		local slaves = miner.Slaves
		local count = #slaves
		local unloaded = false
		local stopWatch = WatchUnloads(slaves, function()
			unloaded = true
		end)

		-- One slave killed now is one the miner owes itself a new one of; the hold must keep it owing.
		slave.Kill()
		local token = miner.GrantCondition("chronodisable")

		local waited = 0

		local function Fail(detail)
			stopWatch()
			TestMap.Report("chrono-hold", false, detail)
		end

		local function CheckHold()
			if unloaded then
				Fail("a slave unloaded while the yarefn was held")
			elseif #miner.Slaves ~= count - 1 then
				Fail("the yarefn made a slave while held")
			elseif waited >= HoldLength then
				miner.RevokeCondition(token)
				unloaded = false

				-- Let go: it takes a load again and makes the slave it owed.
				TestMap.WaitFor("chrono-hold", function()
					return unloaded and #miner.Slaves == count
				end, WorkTimeout, function()
					stopWatch()
					TestMap.Report("chrono-hold", true, "held from the start, it let no slave out; held while its"
						.. " slaves worked, it took no load and made none; let go, it worked again")
					Clear(miner.Slaves)
					Clear({ miner })
					onDone()
				end, "the yarefn never worked again once the hold ended")
			else
				waited = waited + PollInterval
				Trigger.AfterDelay(PollInterval, CheckHold)
			end
		end

		-- The first look is a poll later, so that the slave killed above is already gone from the miner.
		Trigger.AfterDelay(PollInterval, CheckHold)
	end)
end

RunChronoHold = function(onDone)
	TestMap.Look(ChronoHoldLane)

	-- Held as it is made, before its first tick, the yarefn has every slave it made still inside.
	local miner = CreateMiner("yarefn", ChronoHoldLane)
	local token = miner.GrantCondition("chronodisable")

	TestMap.Poll(PollInterval, HoldLength, function()
		return Utils.Any(miner.Slaves, IsOut)
	end, function()
		TestMap.Report("chrono-hold", false, "a slave went out while the yarefn was held")
	end, function()
		miner.RevokeCondition(token)
		HoldWorking(miner, onDone)
	end)
end

RunHeldUnloading = function(onDone)
	TestMap.Look(HeldUnloadingLane)

	local miner = CreateMiner("yarefn", HeldUnloadingLane)

	WhenAll("held-unloading", miner, IsOut, "went out", function(slaves)
		-- Each slave's load at the last look, which is every tick: a slave unloads a bale a tick, so one whose load has
		-- just dropped is still unloading.
		local loads = { }
		local unloading = nil

		local function Look()
			for _, slave in ipairs(slaves) do
				if not slave.IsDead then
					loads[slave] = slave.Fullness
				end
			end
		end

		local function Dropped()
			for _, slave in ipairs(slaves) do
				if not slave.IsDead and slave.Fullness < loads[slave] then
					unloading = slave
					return true
				end
			end

			Look()
			return false
		end

		Look()
		TestMap.Poll(1, WorkTimeout, Dropped, function()
			-- The hold is measured from the loads as it begins, the unloading slave's drop included.
			local token = miner.GrantCondition("chronodisable")
			Look()
			local load = unloading.Fullness
			if load == 0 then
				TestMap.Report("held-unloading", false, "the slave had unloaded all of its load before the hold began")
				return
			end

			-- A load that drops while the yarefn is held went into it.
			TestMap.Poll(1, UnloadHold, Dropped, function()
				TestMap.Report("held-unloading", false, "a slave unloaded while the yarefn was held")
			end, function()
				miner.RevokeCondition(token)
				local function Unloaded()
					return unloading.Fullness < load
				end

				TestMap.WaitFor("held-unloading", Unloaded, WorkTimeout, function()
					miner.Deploy()
					WhenTransformed("held-unloading", miner, HeldUnloadingLane, function(smin)
						TakesSlavesAlong("held-unloading", smin, HeldUnloadingDestination, "held while a slave"
							.. " unloaded, it took no more of that load; let go, it took the rest, and that slave"
							.. " followed in the smin it undeployed into", onDone)
					end)
				end, "the slave the hold stopped never unloaded once the yarefn was let go")
			end)
		end, function()
			TestMap.Report("held-unloading", false, "no slave of the yarefn unloaded")
		end)
	end)
end

RunHeldLacking = function(onDone)
	TestMap.Look(HeldLackingLane)

	-- The lane's one cell of ore lies four cells off and holds the least a cell can: one slave sets off for it, and
	-- the others, finding it taken, find none. The hold begins as that slave sets off, so every slave comes to lack
	-- ore while the smin is held, which calls them in once it is let go.
	local miner = CreateMiner("smin", HeldLackingLane)

	WhenSetOff("held-lacking", miner, 3, function()
		local token = miner.GrantCondition("chronodisable")
		local slaves = miner.Slaves

		TestMap.Poll(PollInterval, HoldLength, function()
			return Utils.Any(slaves, IsInside)
		end, function()
			TestMap.Report("held-lacking", false, "a slave went into the smin while it was held")
		end, function()
			miner.RevokeCondition(token)
			WhenAll("held-lacking", miner, IsInside, "went in once the hold ended", function()
				TestMap.Report("held-lacking", true, "held while its slaves found no ore, it took none of them in;"
					.. " let go, it took them all in")
				Clear(miner.Slaves)
				Clear({ miner })
				onDone()
			end)
		end)
	end)
end

RunMinerSold = function(onDone)
	TestMap.Look(MinerSoldLane)

	local miner = CreateMiner("smin", MinerSoldLane)

	WhenCarrying("miner-sold", miner, function(_)
		local slaves = miner.Slaves
		miner.Sell()

		-- A sold miner is gone at once; its slaves are freed to the owner that sold it.
		TestMap.WaitFor("miner-sold", function() return miner.IsDead end, DateTime.Seconds(30), function()
			Trigger.AfterDelay(SettleDelay, function()
				local problem = FreedProblem(slaves, Tester)
				TestMap.Report("miner-sold", problem == nil, problem or "sold, and its slaves were freed to Tester")
				if problem == nil then
					Clear(slaves)
					onDone()
				end
			end)
		end, "the smin was never sold")
	end)
end

RunYarefnSold = function(onDone)
	TestMap.Look(YarefnSoldLane)

	local miner = CreateMiner("yarefn", YarefnSoldLane)

	WhenCarrying("yarefn-sold", miner, function(_)
		local slaves = miner.Slaves
		miner.Sell()

		TestMap.WaitFor("yarefn-sold", function() return miner.IsDead end, DateTime.Seconds(30), function()
			Trigger.AfterDelay(SettleDelay, function()
				local problem = FreedProblem(slaves, Tester)
				TestMap.Report("yarefn-sold", problem == nil, problem or "sold, and its slaves were freed to Tester")
				if problem == nil then
					Clear(slaves)
					onDone()
				end
			end)
		end, "the yarefn was never sold")
	end)
end

-- The grinder takes the smin in and pays for it, and so disposes of it, which mustn't dispose of its slaves with it.
-- What the grinder pays isn't checked: the slaves' ore earns money too.
RunMinerGround = function(onDone)
	TestMap.Look(MinerSoldLane)

	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = MinerGroundGrinder })
	local miner = CreateMiner("smin", MinerSoldLane)

	WhenCarrying("miner-ground", miner, function(_)
		local slaves = miner.Slaves
		GrindThen("miner-ground", miner, grinder, function(_)
			Trigger.AfterDelay(SettleDelay, function()
				local problem = FreedProblem(slaves, Tester)
				TestMap.Report("miner-ground", problem == nil, problem or "ground, and its slaves were freed to Tester")
				if problem == nil then
					Clear(slaves)
					Clear({ grinder })
					onDone()
				end
			end)
		end)
	end)
end

-- A slave at work takes no order from its owner (D-076), so the cursor over its owner's grinder mustn't offer one.
RunSlaveNoGrind = function(onDone)
	local case = "slave-no-grind"
	TestMap.Look(MinerSoldLane)

	-- A slave of no miner's takes orders, so a click on the grinder gives it the order to go in once the grinder has
	-- built up. Only then is the slave at work clicked: a grinder that would take no slave in, or not yet, would
	-- give it no order whatever its bond.
	local grinder = Actor.Create("yagrnd", true, { Owner = Tester, Location = MinerGroundGrinder })
	local unbound = Actor.Create("slav", true, { Owner = Tester, Location = SlaveNoGrindUnbound })
	local miner = CreateMiner("smin", MinerSoldLane)

	TestMap.WaitFor(case, function() return unbound.ClickOrderFor(grinder) == "Grind" end, ReadyTimeout, function()
		WhenCarrying(case, miner, function(slave)
			if slave.ClickOrderFor(grinder) == "Grind" then
				TestMap.Report(case, false, "a click on its owner's grinder gives a slave at work the order to go in")
				return
			end

			TestMap.Report(case, true, "a click on its owner's grinder gives a slave at work no order to go in, though"
				.. " it gives one of no miner's")
			Clear(miner.Slaves)
			Clear({ miner, grinder, unbound })
			onDone()
		end)
	end, "a click on its owner's grinder never gave a slave of no miner's the order to go in")
end

WorldLoaded = function()
	TestMap.Start("slave-miner-hands", { "taken-over", "released", "deployed-taken-over", "slave-taken-alone",
		"chrono-hold", "held-unloading", "held-lacking", "miner-sold", "yarefn-sold", "miner-ground",
		"slave-no-grind" })

	TestMap.RunInTurn({ RunTakenOver, RunReleased, RunDeployedTakenOver, RunSlaveTakenAlone, RunChronoHold,
		RunHeldUnloading, RunHeldLacking, RunMinerSold, RunYarefnSold, RunMinerGround, RunSlaveNoGrind })
end
