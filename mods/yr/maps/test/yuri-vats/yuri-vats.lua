--[[
   Regression test for the cloning vats (naclon): each soldier a barracks of the vats' owner trains comes out of
   every vats the owner has, once more, while a tank, a soldier another player trains and a copy itself are not
   copied; the vats copy with low power, for whoever has taken them, and not at all when no exit is free.

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-vats
   which starts the game on this map and prints the "TEST yuri-vats" lines of the lua log.
   Tester, of the Yuri side, has a barracks, a vats, a war factory and a nuclear reactor; Enemy has a barracks and a
   power plant. Training is fast here:
     barracks-soldier-copied          an initiate trained at the barracks comes out again beside the vats;
     two-vats-two-copies              with a second vats, two copies come out, and none of a copy;
     vehicle-not-copied               a tank trained at the war factory is not copied;
     low-power-still-copies           with the reactor gone, both vats still copy;
     other-owner-barracks             a conscript Enemy trains is not copied for Tester;
     captured-vats-copies-for-captor  Enemy's engineer takes the second vats, which copies Enemy's next conscript;
     blocked-exits-copy-nothing       a new vats walled in on every side copies nothing, then or once the walls are
                                      gone, and copies the next initiate trained.
   The cases run one after another, and each clears the units it trained, so no soldier of one side shoots one of
   the other's and changes a count. A failed case ends the run, and every case without a verdict then fails as not
   run. The camera looks at the vats, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Enemy = Player.GetPlayer("Enemy")

-- An actor the script creates joins the world at the end of the tick, so the script waits before counting.
SettleDelay = DateTime.Seconds(1)

-- Enough for every unit trained here.
StartingCash = 50000

-- Far longer than a stopped unit takes to leave the world.
ClearTimeout = DateTime.Seconds(10)

-- A copy comes out the moment the original does; this is far longer, so a copy that comes late is counted too.
CopyWait = DateTime.Seconds(5)

-- The reactor's loss lowers Tester's power well within this.
PowerTimeout = DateTime.Seconds(10)

-- The engineer walks to the vats and takes it well within this.
CaptureTimeout = DateTime.Seconds(45)

-- A copy stands within this many cells of its vats' cell in x and in y.
CopyReach = 4

-- Tester's first vats, placed by WorldLoaded.
FirstVats = nil

-- Tester's reactor, placed by WorldLoaded; the low-power case destroys it and then places a new one.
TesterPower = nil

-- Tester's second vats, created by the two-vats-two-copies case and taken by Enemy in
-- captured-vats-copies-for-captor.
SecondVats = nil

-- Returns the number of actors of the type the player owns.
CountOf = function(player, actorType)
	return #player.GetActorsByType(actorType)
end

-- Destroys every unit trained so far, so no soldier of one side shoots one of the other's in a later case, and
-- calls onCleared() once they have left the world, so no count of the next case includes them. A unit leaves only
-- once it has stopped, so one still walking out of its barracks is stopped first; the case fails if one stays.
ClearUnits = function(case, onCleared)
	local units = { }
	for _, player in ipairs({ Tester, Enemy }) do
		for _, actorType in ipairs({ "init", "ltnk", "e2" }) do
			for _, unit in ipairs(player.GetActorsByType(actorType)) do
				unit.Stop()
				unit.Destroy()
				units[#units + 1] = unit
			end
		end
	end

	TestMap.WaitFor(case, function()
		for _, unit in ipairs(units) do
			if unit.IsInWorld then
				return false
			end
		end

		return true
	end, ClearTimeout, onCleared, "a unit trained here never left the world")
end

-- Returns true when the actor stands within reach cells of the cell in x and in y.
Near = function(actor, cell, reach)
	return math.abs(actor.Location.X - cell.X) <= reach and
		math.abs(actor.Location.Y - cell.Y) <= reach
end

-- A soldier trained at Tester's barracks comes out again next to the vats.
RunBarracksSoldierCopied = function(onDone)
	local case = "barracks-soldier-copied"
	local before = CountOf(Tester, "init")

	TestMap.Train(Tester, "init", case, function(trained)
		Trigger.AfterDelay(CopyWait, function()
			local more = CountOf(Tester, "init") - before

			if more ~= 2 then
				TestMap.Report(case, false, "Tester has " .. more .. " more init, expected 2")
				return
			end

			-- Every init but the trained one is its copy, which comes out of the vats.
			for _, actor in ipairs(Tester.GetActorsByType("init")) do
				if actor ~= trained and not Near(actor, FirstVats.Location, CopyReach) then
					TestMap.Report(case, false, "the copy of the init stands too far from the vats")
					return
				end
			end

			TestMap.Report(case, true, "the init came out again next to the vats")
			ClearUnits(case, onDone)
		end)
	end)
end

-- A second vats copies the same soldier, and a copy is not copied again.
RunTwoVatsTwoCopies = function(onDone)
	local case = "two-vats-two-copies"

	SecondVats = Actor.Create("naclon", true, { Owner = Tester, Location = CPos.New(66, 22) })

	Trigger.AfterDelay(SettleDelay, function()
		local before = CountOf(Tester, "init")

		TestMap.Train(Tester, "init", case, function()
			Trigger.AfterDelay(CopyWait, function()
				local more = CountOf(Tester, "init") - before

				if more ~= 3 then
					TestMap.Report(case, false, "Tester has " .. more .. " more init, expected 3")
					return
				end

				Trigger.AfterDelay(CopyWait, function()
					local later = CountOf(Tester, "init") - before

					if later ~= 3 then
						TestMap.Report(case, false, "Tester has " .. later ..
							" more init after the second wait, expected 3")
						return
					end

					TestMap.Report(case, true, "both vats copied the init and no copy of a copy came out")
					ClearUnits(case, onDone)
				end)
			end)
		end)
	end)
end

-- A tank trained at Tester's war factory is not copied by the vats.
RunVehicleNotCopied = function(onDone)
	local case = "vehicle-not-copied"
	local before = CountOf(Tester, "ltnk")

	TestMap.Train(Tester, "ltnk", case, function()
		Trigger.AfterDelay(CopyWait, function()
			local more = CountOf(Tester, "ltnk") - before

			if more ~= 1 then
				TestMap.Report(case, false, "Tester has " .. more .. " more ltnk, expected 1")
				return
			end

			TestMap.Report(case, true, "the ltnk was not copied")
			ClearUnits(case, onDone)
		end)
	end)
end

-- The vats keep copying with Tester's reactor gone and its power low.
RunLowPowerStillCopies = function(onDone)
	local case = "low-power-still-copies"

	TesterPower.Destroy()

	TestMap.WaitFor(case, function() return Tester.PowerState ~= "Normal" end, PowerTimeout,
		function()
			local before = CountOf(Tester, "init")

			TestMap.Train(Tester, "init", case, function()
				Trigger.AfterDelay(CopyWait, function()
					local more = CountOf(Tester, "init") - before

					if more ~= 3 then
						TestMap.Report(case, false, "Tester has " .. more .. " more init with no power, expected 3")
						return
					end

					-- The cases that follow need Tester's power back.
					TesterPower = Actor.Create("nanrct", true, { Owner = Tester, Location = CPos.New(54, 22) })

					TestMap.Report(case, true, "both vats copied the init with no power")
					ClearUnits(case, onDone)
				end)
			end)
		end,
		"Tester's power never went down")
end

-- A soldier trained at Enemy's barracks is not copied by Tester's vats.
RunOtherOwnerBarracks = function(onDone)
	local case = "other-owner-barracks"
	local enemyBefore = CountOf(Enemy, "e2")
	local testerBefore = CountOf(Tester, "e2")

	TestMap.Train(Enemy, "e2", case, function()
		Trigger.AfterDelay(CopyWait, function()
			local more = CountOf(Enemy, "e2") - enemyBefore

			if more ~= 1 then
				TestMap.Report(case, false, "Enemy has " .. more .. " more e2, expected 1")
				return
			end

			local copied = CountOf(Tester, "e2") - testerBefore

			if copied ~= 0 then
				TestMap.Report(case, false, "Tester has " .. copied .. " more e2, expected 0")
				return
			end

			TestMap.Report(case, true, "the e2 was not copied by Tester's vats")
			ClearUnits(case, onDone)
		end)
	end)
end

-- A captured vats copies for its new owner.
RunCapturedVatsCopiesForCaptor = function(onDone)
	local case = "captured-vats-copies-for-captor"
	local engineer = Actor.Create("sengineer", true, { Owner = Enemy, Location = CPos.New(68, 26) })

	engineer.Capture(SecondVats)

	TestMap.WaitFor(case, function() return SecondVats.Owner == Enemy end, CaptureTimeout,
		function()
			local before = CountOf(Enemy, "e2")

			TestMap.Train(Enemy, "e2", case, function()
				Trigger.AfterDelay(CopyWait, function()
					local more = CountOf(Enemy, "e2") - before

					if more ~= 2 then
						TestMap.Report(case, false, "Enemy has " .. more .. " more e2, expected 2")
						return
					end

					TestMap.Report(case, true, "the captured vats copied the e2 for Enemy")
					ClearUnits(case, onDone)
				end)
			end)
		end,
		"the engineer never took the vats")
end

-- Walls on every exit cell stop the vats from copying, and no copy comes out once they are gone; the next initiate
-- trained then is copied, so it was the walls that stopped the vats. The first vats is destroyed here and Enemy has
-- taken the second, so the walled vats is Tester's only one.
RunBlockedExitsCopyNothing = function(onDone)
	local case = "blocked-exits-copy-nothing"
	local walls = {}

	FirstVats.Destroy()

	local vats = Actor.Create("naclon", true, { Owner = Tester, Location = CPos.New(90, 14) })

	-- The vats is 2x2 cells, so its exits are the twelve cells around it: every offset from (-1, -1) to (2, 2)
	-- that is not part of the vats' own footprint.
	for dx = -1, 2 do
		for dy = -1, 2 do
			if not (dx >= 0 and dx <= 1 and dy >= 0 and dy <= 1) then
				local cell = vats.Location + CVec.New(dx, dy)

				walls[#walls + 1] = Actor.Create("gafwll", true, { Owner = Tester, Location = cell })
			end
		end
	end

	Trigger.AfterDelay(SettleDelay, function()
		local before = CountOf(Tester, "init")

		TestMap.Train(Tester, "init", case, function()
			Trigger.AfterDelay(CopyWait, function()
				local more = CountOf(Tester, "init") - before

				if more ~= 1 then
					TestMap.Report(case, false, "Tester has " .. more ..
						" more init with the exits walled, expected 1")
					return
				end

				for _, wall in ipairs(walls) do
					wall.Destroy()
				end

				Trigger.AfterDelay(CopyWait, function()
					local later = CountOf(Tester, "init") - before

					if later ~= 1 then
						TestMap.Report(case, false, "Tester has " .. later ..
							" more init after the walls fell, expected 1")
						return
					end

					local unwalled = CountOf(Tester, "init")

					TestMap.Train(Tester, "init", case, function()
						Trigger.AfterDelay(CopyWait, function()
							local copied = CountOf(Tester, "init") - unwalled

							if copied ~= 2 then
								TestMap.Report(case, false, "Tester has " .. copied ..
									" more init once the walls were gone, expected 2")
								return
							end

							TestMap.Report(case, true,
								"no init came out with the exits walled or later, and the next one was copied")
							ClearUnits(case, onDone)
						end)
					end)
				end)
			end)
		end)
	end)
end

WorldLoaded = function()
	Actor.Create("yabrck", true, { Owner = Tester, Location = CPos.New(60, 14) })
	FirstVats = Actor.Create("naclon", true, { Owner = Tester, Location = CPos.New(66, 14) })
	Actor.Create("yaweap", true, { Owner = Tester, Location = CPos.New(72, 22) })
	TesterPower = Actor.Create("nanrct", true, { Owner = Tester, Location = CPos.New(54, 22) })

	Actor.Create("nahand", true, { Owner = Enemy, Location = CPos.New(60, 34) })
	Actor.Create("napowr", true, { Owner = Enemy, Location = CPos.New(66, 34) })

	Tester.Cash = StartingCash
	Enemy.Cash = StartingCash

	TestMap.Start("yuri-vats", {
		"barracks-soldier-copied",
		"two-vats-two-copies",
		"vehicle-not-copied",
		"low-power-still-copies",
		"other-owner-barracks",
		"captured-vats-copies-for-captor",
		"blocked-exits-copy-nothing"
	})

	TestMap.Look(CPos.New(66, 18))

	-- The buildings join the world at the end of this tick, so the cases start after SettleDelay.
	Trigger.AfterDelay(SettleDelay, function()
		TestMap.RunInTurn({
			RunBarracksSoldierCopied,
			RunTwoVatsTwoCopies,
			RunVehicleNotCopied,
			RunLowPowerStillCopies,
			RunOtherOwnerBarracks,
			RunCapturedVatsCopiesForCaptor,
			RunBlockedExitsCopyNothing
		})
	end)
end
