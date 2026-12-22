--[[
   Regression test for soldiers who garrison neutral buildings (docs/design/civilian-garrisons.md).

   It plays itself. Run
     tools/testmaps/run_test_map.py garrison
   which starts the game on this map and prints the "TEST garrison" lines of the lua log.
   Every building stands in a lane of its own, sixteen cells from the next, and the lanes run at the same time:
     takes              three soldiers sent in together all board a neutral building, which becomes their player's;
     gives-back         it unloads, and once the last is out it is the neutral player's again;
     full               a building for one keeps the second soldier out;
     beaten             an enemy sent in from beyond his sight comes to a building that was taken before he saw it,
                        and stays outside;
     beaten-in-sight    one whose player sees the building taken gives up on the way;
     refuses-enemy      a click on it with his soldier selected gives another order;
     one-fires          a soldier alone fires once in his reload;
     three-fire         three fire three times as often, one shot at a time;
     far-port           a soldier whose port is on the far side reaches as far as the building does;
     passes-over        one whose weapon can't hurt the target leaves the shots to his comrade;
     out-of-reach       a target farther from the walls than their reach isn't hit;
     promoted           a soldier whose gun becomes one of a longer range inside reaches no farther, nor less far;
     evicts             a building that turns red puts its garrison out unhurt, and is neutral again;
     closed             it takes no one in while it is red;
     reopens            repaired, it does;
     post-keeps         a player's own post keeps its garrison when it turns red, and takes no more in;
     post-destroyed     its garrison survives its destruction;
     hut-destroyed      so does a civilian building's;
     sold               and a post's that is sold;
     erased             a building that a temporal beam takes out of time takes its garrison with it;
     no-room            a soldier for whom there is no cell round a building that turns red dies;
     captured           a building that changes hands takes its garrison along, and is the neutral player's again
                        once it is empty;
     defeated           a defeated player's garrison dies, and his building is the neutral player's again;
     refuses-ally       an ally's soldier can't go into a garrisoned building;
     refuses-others     nor can a soldier who may not occupy buildings go into a neutral one, nor one who has
                        deployed;
     freed              a soldier under control loses his controller inside, and leaves for his own player;
     attacked           an enemy fires by himself at a building once it is garrisoned, and not before;
     stopped            a soldier told to stop on his way doesn't go in;
     stopped-inside     nor does one who is told to within the walls.
]]

-- The buildings map.yaml names.
-- luacheck: read globals TakenHut SmallHut BeatenHut SingleHut TripleHut ReachHut DestroyedHut SoldPost FriendHut
-- luacheck: read globals RefusingHut FreedHut AttackedHut StoppedHut DoorHut PortHut ErasedHut WatchedHut
-- luacheck: read globals DoomedHut MixedHut PromotedHut
-- luacheck: globals DamagedHut Post CapturedHut WalledHut

Tester = Player.GetPlayer("Tester")
Friend = Player.GetPlayer("Friend")
Enemy = Player.GetPlayer("Enemy")
Doomed = Player.GetPlayer("Doomed")
Neutral = Player.GetPlayer("Neutral")

-- Long enough for a soldier to walk the few cells to his building and go in, and for one who is sent out to be back
-- on his feet.
EnterDelay = DateTime.Seconds(8)
LeaveDelay = DateTime.Seconds(3)

-- What a shot takes, and how long a soldier's gun reloads inside: the map's rules double the one and halve the other.
ShotDamage = 20
Reload = 60

-- A building's cell and the ones around it, by their distance from its top-left cell.
Beside = function(building, x, y)
	return building.Location + CVec.New(x, y)
end

-- So many of the player's soldiers to the west of the building.
Soldiers = function(building, count, owner, type)
	local soldiers = { }
	for i = 1, count do
		soldiers[i] = Actor.Create(type or "rifle", true, { Owner = owner, Location = Beside(building, -3, i - 1) })
	end

	return soldiers
end

Garrison = function(building, count, owner)
	local soldiers = Soldiers(building, count, owner)
	for _, soldier in ipairs(soldiers) do
		soldier.Garrison(building)
	end

	return soldiers
end

-- How many of the soldiers stand on the field alive and unhurt.
Outside = function(soldiers)
	local count = 0
	for _, soldier in ipairs(soldiers) do
		if not soldier.IsDead and soldier.IsInWorld and soldier.Health == soldier.MaxHealth then
			count = count + 1
		end
	end

	return count
end

-- Reports the case by who has the building, how many are in it and how many of the soldiers are outside.
ReportHolds = function(case, building, owner, inside, soldiers, outside)
	local out = Outside(soldiers)
	TestMap.Report(case, building.Owner == owner and building.PassengerCount == inside and out == outside,
		building.Owner.InternalName .. "'s with " .. building.PassengerCount .. " inside and " .. out .. " outside")
end

-- Whether the case may go on: the building holds so many, or the case fails.
Holds = function(case, building, count)
	if building.PassengerCount == count then
		return true
	end

	TestMap.Report(case, false, building.PassengerCount .. " inside instead of " .. count)
	return false
end

RunTakes = function()
	local soldiers = Garrison(TakenHut, 3, Tester)
	Trigger.AfterDelay(EnterDelay, function()
		ReportHolds("takes", TakenHut, Tester, 3, soldiers, 0)
		TakenHut.UnloadPassengers()
		Trigger.AfterDelay(EnterDelay, function()
			ReportHolds("gives-back", TakenHut, Neutral, 0, soldiers, 3)
		end)
	end)
end

RunFull = function()
	local soldiers = Garrison(SmallHut, 2, Tester)
	Trigger.AfterDelay(EnterDelay, function() ReportHolds("full", SmallHut, Tester, 1, soldiers, 1) end)
end

RunBeaten = function()
	Garrison(BeatenHut, 1, Tester)
	local start = Beside(BeatenHut, 11, 0)
	local enemy = Actor.Create("rifle", true, { Owner = Enemy, Location = start })
	enemy.Garrison(BeatenHut)

	Trigger.AfterDelay(EnterDelay * 2, function()
		local walked = start.X - enemy.Location.X
		TestMap.Report("beaten", BeatenHut.Owner == Tester and BeatenHut.PassengerCount == 1 and enemy.IsInWorld
			and walked > 4, "the enemy walked " .. walked .. " cells, and the building is "
			.. BeatenHut.Owner.InternalName .. "'s with " .. BeatenHut.PassengerCount .. " inside")

		local order = enemy.ClickOn(BeatenHut)
		TestMap.Report("refuses-enemy", order ~= "Garrison", "his order is " .. tostring(order))
	end)
end

-- As beaten, but a comrade of the enemy's stands by, so that his player sees the building change hands.
RunBeatenInSight = function()
	Garrison(WatchedHut, 1, Tester)
	Actor.Create("rifle", true, { Owner = Enemy, Location = Beside(WatchedHut, 0, -2) })
	local start = Beside(WatchedHut, 11, 0)
	local enemy = Actor.Create("rifle", true, { Owner = Enemy, Location = start })
	enemy.Garrison(WatchedHut)

	Trigger.AfterDelay(EnterDelay * 2, function()
		local walked = start.X - enemy.Location.X
		TestMap.Report("beaten-in-sight", WatchedHut.Owner == Tester and walked > 0 and walked < 7,
			"the enemy walked " .. walked .. " of 11 cells, and the building is " .. WatchedHut.Owner.InternalName .. "'s")
	end)
end

-- Watches the target for five reloads from its first loss, and reports how much it lost altogether, and at once.
CountShots = function(case, hut, garrison, least, most, comrade)
	Garrison(hut, garrison, Tester)
	if comrade then
		Soldiers(hut, 1, Tester, comrade)[1].Garrison(hut)
		garrison = garrison + 1
	end

	Trigger.AfterDelay(EnterDelay, function()
		if not Holds(case, hut, garrison) then
			return
		end

		local target = Actor.Create("dummy", true, { Owner = Enemy, Location = Beside(hut, 5, 0) })
		local health = target.Health
		local lost, worst, left = 0, 0, Reload * 5
		local function Watch()
			local now = target.Health
			lost, worst, health = lost + health - now, math.max(worst, health - now), now
			if lost > 0 then
				left = left - 1
			end

			if left > 0 then
				Trigger.AfterDelay(1, Watch)
				return
			end

			local shots = lost / ShotDamage
			TestMap.Report(case, shots >= least and shots <= most and worst == ShotDamage,
				shots .. " shots, " .. worst / ShotDamage .. " at once")
		end

		Watch()
	end)
end

RunOutOfReach = function()
	Garrison(ReachHut, 1, Tester)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("out-of-reach", ReachHut, 1) then
			return
		end

		local target = Actor.Create("dummy", true, { Owner = Enemy, Location = Beside(ReachHut, 6, 0) })
		Trigger.AfterDelay(Reload * 3, function()
			TestMap.Report("out-of-reach", target.Health == target.MaxHealth, "it lost " .. target.MaxHealth - target.Health)
		end)
	end)
end

RunPromoted = function()
	local soldier = Garrison(PromotedHut, 1, Tester)[1]
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("promoted", PromotedHut, 1) then
			return
		end

		soldier.GrantCondition("promoted")
		local far = Actor.Create("dummy", true, { Owner = Enemy, Location = Beside(PromotedHut, 6, 0) })
		Trigger.AfterDelay(Reload * 3, function()
			local untouched = far.Health == far.MaxHealth
			local near = Actor.Create("dummy", true, { Owner = Enemy, Location = Beside(PromotedHut, 5, 0) })
			Trigger.AfterDelay(Reload * 3, function()
				TestMap.Report("promoted", untouched and near.Health < near.MaxHealth, "the far target was "
					.. (untouched and "whole" or "hit") .. ", and the near one lost " .. near.MaxHealth - near.Health)
			end)
		end)
	end)
end

RunDamaged = function()
	local soldiers = Garrison(DamagedHut, 2, Tester)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("evicts", DamagedHut, 2) then
			return
		end

		DamagedHut.Health = DamagedHut.MaxHealth / 5
		Trigger.AfterDelay(LeaveDelay, function()
			ReportHolds("evicts", DamagedHut, Neutral, 0, soldiers, 2)
			soldiers[1].Garrison(DamagedHut)
			Trigger.AfterDelay(EnterDelay, function()
				ReportHolds("closed", DamagedHut, Neutral, 0, soldiers, 2)
				DamagedHut.Health = DamagedHut.MaxHealth
				soldiers[1].Garrison(DamagedHut)
				Trigger.AfterDelay(EnterDelay, function()
					ReportHolds("reopens", DamagedHut, Tester, 1, soldiers, 1)
				end)
			end)
		end)
	end)
end

RunPost = function()
	local soldiers = Garrison(Post, 2, Tester)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("post-keeps", Post, 2) then
			return
		end

		Post.Health = Post.MaxHealth / 5
		soldiers[3] = Actor.Create("rifle", true, { Owner = Tester, Location = Beside(Post, -3, 0) })
		soldiers[3].Garrison(Post)
		Trigger.AfterDelay(EnterDelay, function()
			ReportHolds("post-keeps", Post, Tester, 2, soldiers, 1)
			Post.Kill()
			Trigger.AfterDelay(LeaveDelay, function()
				TestMap.Report("post-destroyed", Post.IsDead and Outside(soldiers) == 3, Outside(soldiers) .. " of 3 outside")
			end)
		end)
	end)
end

-- Fills the building, does something to it that ends it, and reports whether its three soldiers came out unhurt.
RunEnded = function(case, building, finish)
	local soldiers = Garrison(building, 3, Tester)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds(case, building, 3) then
			return
		end

		finish()
		Trigger.AfterDelay(LeaveDelay, function()
			TestMap.Report(case, not building.IsInWorld and Outside(soldiers) == 3, Outside(soldiers) .. " of 3 outside")
		end)
	end)
end

-- What the temporal beam erases never comes back, so its soldiers must have died.
RunErased = function()
	local soldiers = Garrison(ErasedHut, 3, Tester)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("erased", ErasedHut, 3) then
			return
		end

		local legionnaire = Actor.Create("cleg", true, { Owner = Enemy, Location = Beside(ErasedHut, 4, 0) })
		Trigger.AfterDelay(1, function() legionnaire.Attack(ErasedHut, true, true) end)
		TestMap.WaitFor("erased", function() return ErasedHut.IsDead end, DateTime.Minutes(3), function()
			Trigger.AfterDelay(LeaveDelay, function()
				local dead = 0
				for _, soldier in ipairs(soldiers) do
					dead = dead + (soldier.IsDead and 1 or 0)
				end

				TestMap.Report("erased", dead == 3, dead .. " of 3 went with it")
			end)
		end, "the building was never erased")
	end)
end

RunNoRoom = function()
	local soldiers = Garrison(WalledHut, 2, Tester)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("no-room", WalledHut, 2) then
			return
		end

		for x = -1, 2 do
			for y = -1, 2 do
				if x < 0 or x > 1 or y < 0 or y > 1 then
					Actor.Create("gawall", true, { Owner = Neutral, Location = Beside(WalledHut, x, y) })
				end
			end
		end

		Trigger.AfterDelay(1, function() WalledHut.Health = WalledHut.MaxHealth / 5 end)
		Trigger.AfterDelay(LeaveDelay, function()
			TestMap.Report("no-room", soldiers[1].IsDead and soldiers[2].IsDead and WalledHut.PassengerCount == 0,
				Outside(soldiers) .. " outside and " .. WalledHut.PassengerCount .. " inside")
		end)
	end)
end

RunCaptured = function()
	local soldiers = Garrison(CapturedHut, 2, Tester)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("captured", CapturedHut, 2) then
			return
		end

		CapturedHut.Owner = Enemy
		Trigger.AfterDelay(LeaveDelay, function()
			local kept = CapturedHut.PassengerCount
			CapturedHut.UnloadPassengers()
			Trigger.AfterDelay(LeaveDelay * 2, function()
				TestMap.Report("captured", kept == 2 and CapturedHut.Owner == Neutral and Outside(soldiers) == 2
					and soldiers[1].Owner == Enemy and soldiers[2].Owner == Enemy, kept .. " stayed inside; then the building was "
					.. CapturedHut.Owner.InternalName .. "'s and the first soldier " .. soldiers[1].Owner.InternalName .. "'s")
			end)
		end)
	end)
end

RunDefeated = function()
	local soldiers = Garrison(DoomedHut, 2, Doomed)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("defeated", DoomedHut, 2) then
			return
		end

		Doomed.MarkFailedObjective(Doomed.AddPrimaryObjective("Survive the garrison test."))
		Trigger.AfterDelay(LeaveDelay, function()
			TestMap.Report("defeated", soldiers[1].IsDead and soldiers[2].IsDead and not DoomedHut.IsDead
				and DoomedHut.Owner == Neutral, Outside(soldiers) .. " outside, and the building is "
				.. (DoomedHut.IsDead and "gone" or DoomedHut.Owner.InternalName .. "'s"))
		end)
	end)
end

RunRefusesAlly = function()
	Garrison(FriendHut, 1, Friend)
	Trigger.AfterDelay(EnterDelay, function()
		if not Holds("refuses-ally", FriendHut, 1) then
			return
		end

		local soldiers = Soldiers(FriendHut, 1, Tester)
		local order = soldiers[1].ClickOn(FriendHut)
		soldiers[1].Garrison(FriendHut)
		Trigger.AfterDelay(EnterDelay, function()
			TestMap.Report("refuses-ally", order ~= "Garrison" and FriendHut.PassengerCount == 1 and Outside(soldiers) == 1,
				"his order was " .. tostring(order) .. ", and " .. FriendHut.PassengerCount .. " inside")
		end)
	end)
end

RunRefusesOthers = function()
	local others = Soldiers(RefusingHut, 1, Tester, "civilian")
	local order = others[1].ClickOn(RefusingHut)
	others[1].Garrison(RefusingHut)

	local deployed = Actor.Create("e1", true, { Owner = Tester, Location = Beside(RefusingHut, -3, 2) })
	local before = deployed.AcceptsOrder("Garrison")
	deployed.OrderDeploy()
	Trigger.AfterDelay(EnterDelay, function()
		local after = deployed.AcceptsOrder("Garrison")
		TestMap.Report("refuses-others", order ~= "Garrison" and before and not after and RefusingHut.PassengerCount == 0,
			"the civilian's order was " .. tostring(order) .. ", the GI's taken " .. tostring(before) .. ", then "
			.. tostring(after) .. ", and " .. RefusingHut.PassengerCount .. " inside")
	end)
end

RunFreed = function()
	local soldiers = Soldiers(FreedHut, 1, Enemy)
	local controller = Actor.Create("controller", true, { Owner = Tester, Location = Beside(FreedHut, -6, 0) })
	-- A target joins the world only at the end of the tick.
	Trigger.AfterDelay(1, function() controller.Attack(soldiers[1], true, true) end)
	TestMap.WaitFor("freed", function() return soldiers[1].Owner == Tester end, EnterDelay, function()
		soldiers[1].Garrison(FreedHut)
		Trigger.AfterDelay(EnterDelay, function()
			if not Holds("freed", FreedHut, 1) then
				return
			end

			local held = FreedHut.Owner == Tester and soldiers[1].Owner == Tester
			controller.Kill()
			Trigger.AfterDelay(LeaveDelay, function()
				TestMap.Report("freed", held and FreedHut.Owner == Neutral and Outside(soldiers) == 1
					and soldiers[1].Owner == Enemy, "inside, both were the controller's: " .. tostring(held)
					.. "; then the building is " .. FreedHut.Owner.InternalName .. "'s and the soldier "
					.. soldiers[1].Owner.InternalName .. "'s")
			end)
		end)
	end, "the soldier was never taken")
end

RunAttacked = function()
	Actor.Create("gunner", true, { Owner = Enemy, Location = Beside(AttackedHut, 5, 0) })
	Trigger.AfterDelay(LeaveDelay, function()
		local empty = AttackedHut.Health
		Garrison(AttackedHut, 1, Tester)
		Trigger.AfterDelay(EnterDelay, function()
			TestMap.Report("attacked", empty == AttackedHut.MaxHealth and AttackedHut.Health < empty,
				"it lost " .. AttackedHut.MaxHealth - empty .. " empty and " .. empty - AttackedHut.Health .. " garrisoned")
		end)
	end)
end

RunStopped = function()
	local soldiers = Garrison(StoppedHut, 1, Tester)
	Trigger.AfterDelay(DateTime.Seconds(1), function()
		soldiers[1].PressStop()
		Trigger.AfterDelay(EnterDelay, function() ReportHolds("stopped", StoppedHut, Neutral, 0, soldiers, 1) end)
	end)
end

-- He is within the walls once he is nearer to the building's centre than any cell beside it is.
RunStoppedInside = function()
	local soldiers = Garrison(DoorHut, 1, Tester)
	local IsWithin = function()
		local way = DoorHut.CenterPosition - soldiers[1].CenterPosition
		return soldiers[1].IsInWorld and way.X * way.X + way.Y * way.Y < 900 * 900
	end

	TestMap.Poll(1, EnterDelay, IsWithin, function()
		soldiers[1].PressStop()
		Trigger.AfterDelay(EnterDelay, function() ReportHolds("stopped-inside", DoorHut, Neutral, 0, soldiers, 1) end)
	end, function()
		TestMap.Report("stopped-inside", false, "the soldier was never seen within the walls")
	end)
end

WorldLoaded = function()
	TestMap.Start("garrison", {
		"takes", "gives-back", "full", "beaten", "beaten-in-sight", "refuses-enemy", "one-fires", "three-fire", "far-port",
		"passes-over", "out-of-reach", "promoted", "evicts", "closed", "reopens", "post-keeps", "post-destroyed",
		"hut-destroyed", "sold", "erased", "no-room", "captured", "defeated", "refuses-ally", "refuses-others", "freed",
		"attacked", "stopped", "stopped-inside"
	})

	TestMap.Look(TripleHut.Location)
	RunTakes()
	RunFull()
	RunBeaten()
	RunBeatenInSight()
	CountShots("one-fires", SingleHut, 1, 5, 6)
	CountShots("three-fire", TripleHut, 3, 15, 16)
	CountShots("far-port", PortHut, 1, 5, 6)
	CountShots("passes-over", MixedHut, 1, 5, 6, "rifle.useless")
	RunOutOfReach()
	RunPromoted()
	RunDamaged()
	RunPost()
	RunEnded("hut-destroyed", DestroyedHut, function() DestroyedHut.Kill() end)
	RunEnded("sold", SoldPost, function() SoldPost.Sell() end)
	RunErased()
	RunNoRoom()
	RunCaptured()
	RunDefeated()
	RunRefusesAlly()
	RunRefusesOthers()
	RunFreed()
	RunAttacked()
	RunStopped()
	RunStoppedInside()
end
