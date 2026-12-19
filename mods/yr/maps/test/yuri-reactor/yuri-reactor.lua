--[[
   Regression test for the bio reactor (yapowr): the power each soldier aboard adds, its places, how its occupants
   leave it and whether they live or die with it, and what happens to them and their power when the reactor or an
   occupant changes owner, when an outage cuts it off or it is damaged, and whether they fire from it. Who may board
   it, the engine checks only when a player orders a soldier in, which a script can't do; its rules say it.

   It plays itself. Run
     tools/testmaps/run_test_map.py yuri-reactor
   which starts the game on this map and prints the "TEST yuri-reactor" lines of the lua log.
   The map's reactor has its own power, health and three places, so each case checks exact sums of power. Tester, of
   the Yuri side, has a reactor in each case; Ally is allied with Tester, and Enemy is at war with both:
     power-follows-occupants   three engineers board one at a time, each adding its power;
     full-refuses-one-more     a reactor holding three refuses a fourth and keeps the power of its three;
     unload-order              two engineers aboard, unloaded, come out alive, and the reactor has its own power;
     sale-ejects-alive         a sold reactor puts both engineers out alive;
     death-kills-occupants     a killed reactor takes both engineers down with it;
     capture-moves-occupants   Enemy's engineer takes a reactor, its two occupants and their power;
     ally-soldier-enters       Ally's rifleman boards, stays Ally's, and adds its power to Tester alone;
     outage-stops-occupants    an outage stops the reactor's own power and its occupants', and its end brings both
                               back;
     damage-scales-occupants   at half health, its own power and its occupant's are each halved;
     occupants-hold-fire       the reactor has no attack of its own, so two initiates aboard can't fire out of it,
                               and an enemy conscript beside it takes no harm;
     held-occupant-freed       a conscript under Tester's control boards and adds its power to Tester; when its
                               controller dies, it is Enemy's again, aboard and once out, and its power stays Tester's.
   The cases run one after another, each on its own lane, and each clears what it created, so no player has power but
   its own case's. A failed case ends the run, and every case without a verdict then fails as not run. Each case looks
   at its lane first, so a run can also be watched.
]]

Tester = Player.GetPlayer("Tester")
Ally = Player.GetPlayer("Ally")
Enemy = Player.GetPlayer("Enemy")

-- The reactor's own power, which it gives with nobody aboard.
OwnPower = 120

-- What one soldier aboard adds to the reactor's power.
OccupantPower = 35

-- Half of the reactor's 1000 health, for the damage case.
HalfHealth = 500

-- What a reactor at half health gives: half of its own 120 is 60 and half of an occupant's 35 rounds down to 17.
HalfHealthPower = 77

-- An actor the script creates joins the world, and a change of power reaches its owner, within this.
SettleDelay = DateTime.Seconds(1)

-- Each far longer than the boarding, the unloading, the sale or the capture takes; a case that never sees it done
-- fails after it.
BoardTimeout = DateTime.Seconds(30)
UnloadTimeout = DateTime.Seconds(20)
SellTimeout = DateTime.Seconds(30)
CaptureTimeout = DateTime.Seconds(45)
ControlTimeout = DateTime.Seconds(30)

-- Long enough for an order to board to be tried and refused, the soldier standing where it was.
RefuseWait = DateTime.Seconds(10)

-- Long enough for initiates aboard a reactor to fire at an enemy within their reach if they could.
HoldFireWait = DateTime.Seconds(8)

-- One cell per case, in case order, so no actor of one case stands in another's way; each case creates its reactor
-- here and looks at it first. All lie well inside the map, whose cells are those whose x is at least y + 2 and x + y
-- at most 144.
Lanes = {
	CPos.New(48, 10), CPos.New(60, 10), CPos.New(72, 10), CPos.New(84, 10),
	CPos.New(48, 24), CPos.New(60, 24), CPos.New(72, 24), CPos.New(84, 24),
	CPos.New(48, 38), CPos.New(60, 38), CPos.New(72, 38)
}

-- Creates the case's bio reactor for Tester on its lane: its own power, three places and a thousand health.
CreateReactor = function(lane)
	return Actor.Create("reactortest", true, { Owner = Tester, Location = lane })
end

-- Creates count engineers for Tester and loads them into the reactor at once, and returns them in a list.
LoadEngineers = function(reactor, count)
	local passengers = {}

	for i = 1, count do
		local engineer = Actor.Create("yengineer", false, { Owner = Tester })
		reactor.LoadPassenger(engineer)
		passengers[i] = engineer
	end

	return passengers
end

-- Checks the player's power against what it should be and reports what was seen; true once they agree.
ExpectPower = function(case, player, expected, what)
	local seen = player.PowerProvided

	if seen ~= expected then
		TestMap.Report(case, false, what .. " has " .. seen .. ", expected " .. expected)
		return false
	end

	return true
end

-- Offers the building's sale every second until it is sold. A building can't be sold during its build-up, whose length
-- comes from the import, and an offer it can't take does nothing; once the sale has begun, its build-up played
-- backwards refuses every later offer until the building is gone.
OfferSale = function(building)
	if building.IsDead then
		return
	end

	building.Sell()
	Trigger.AfterDelay(DateTime.Seconds(1), function() OfferSale(building) end)
end

-- Destroys every actor of the list that is still standing, so the next case starts with no power for any player.
Clear = function(actors)
	for _, actor in ipairs(actors) do
		if not actor.IsDead then
			actor.Destroy()
		end
	end
end

-- Three engineers board one at a time, and each adds its power.
RunPowerFollowsOccupants = function(onDone)
	local case = "power-follows-occupants"
	local aboard = { "one", "two", "three" }
	local seen = {}

	TestMap.Look(Lanes[1])

	local reactor = CreateReactor(Lanes[1])
	local engineers = {}

	for i, offset in ipairs({ CVec.New(-2, 5), CVec.New(0, 5), CVec.New(2, 5) }) do
		engineers[i] = Actor.Create("yengineer", true, { Owner = Tester, Location = Lanes[1] + offset })
	end

	local function Board(i)
		if engineers[i] ~= nil then
			engineers[i].EnterTransport(reactor)

			TestMap.WaitFor(case, function() return reactor.PassengerCount == i end, BoardTimeout, function()
				if not ExpectPower(case, Tester, OwnPower + OccupantPower * i, "with " .. aboard[i] .. " aboard Tester") then
					return
				end

				seen[#seen + 1] = Tester.PowerProvided
				Board(i + 1)
			end, "engineer " .. i .. " of three never boarded")

			return
		end

		TestMap.Report(case, true, "power " .. OwnPower .. ", then " .. table.concat(seen, ", ")
			.. " with one to three aboard")
		Clear({ reactor, engineers[1], engineers[2], engineers[3] })
		onDone()
	end

	Trigger.AfterDelay(SettleDelay, function()
		if not ExpectPower(case, Tester, OwnPower, "with none aboard Tester") then
			return
		end

		Board(1)
	end)
end

-- A reactor that already holds three refuses a fourth and keeps the power of its three.
RunFullRefusesOneMore = function(onDone)
	local case = "full-refuses-one-more"

	TestMap.Look(Lanes[2])

	local reactor = CreateReactor(Lanes[2])
	local engineers = LoadEngineers(reactor, 3)
	local fourth = Actor.Create("yengineer", true, { Owner = Tester, Location = Lanes[2] + CVec.New(0, 5) })

	Trigger.AfterDelay(SettleDelay, function()
		fourth.EnterTransport(reactor)

		Trigger.AfterDelay(RefuseWait, function()
			if reactor.PassengerCount ~= 3 then
				TestMap.Report(case, false, "the full reactor held " .. reactor.PassengerCount .. ", expected 3")
				return
			end

			if not fourth.IsInWorld or fourth.IsDead then
				TestMap.Report(case, false, "the refused engineer was neither in the world nor alive")
				return
			end

			if not ExpectPower(case, Tester, OwnPower + OccupantPower * 3, "with three aboard Tester") then
				return
			end

			TestMap.Report(case, true, "a full reactor refused a fourth engineer and kept the power of its three")
			Clear({ reactor, engineers[1], engineers[2], engineers[3], fourth })
			onDone()
		end)
	end)
end

-- Two engineers aboard are unloaded: both come out alive and leave the reactor at its own power.
RunUnloadOrder = function(onDone)
	local case = "unload-order"

	TestMap.Look(Lanes[3])

	local reactor = CreateReactor(Lanes[3])
	local engineers = LoadEngineers(reactor, 2)

	Trigger.AfterDelay(SettleDelay, function()
		if not ExpectPower(case, Tester, OwnPower + OccupantPower * 2, "with two aboard Tester") then
			return
		end

		reactor.UnloadPassengers()

		TestMap.WaitFor(case, function()
			if reactor.PassengerCount ~= 0 then
				return false
			end

			for _, engineer in ipairs(engineers) do
				if not engineer.IsInWorld or engineer.IsDead then
					return false
				end
			end

			return true
		end, UnloadTimeout, function()
			if not ExpectPower(case, Tester, OwnPower, "with none aboard Tester") then
				return
			end

			TestMap.Report(case, true, "unloading put both engineers out alive and left the reactor its own power")
			Clear({ reactor, engineers[1], engineers[2] })
			onDone()
		end, "the reactor never put its two engineers out")
	end)
end

-- A sold reactor ejects its engineers alive rather than leaving no crew of its own.
RunSaleEjectsAlive = function(onDone)
	local case = "sale-ejects-alive"

	TestMap.Look(Lanes[4])

	local reactor = CreateReactor(Lanes[4])
	local engineers = LoadEngineers(reactor, 2)

	OfferSale(reactor)

	TestMap.WaitFor(case, function() return reactor.IsDead end, SellTimeout, function()
		for _, engineer in ipairs(engineers) do
			if not engineer.IsInWorld or engineer.IsDead then
				TestMap.Report(case, false, "the sold reactor did not put both engineers out alive")
				return
			end
		end

		TestMap.Report(case, true, "the sold reactor died and put both engineers out alive")
		Clear({ reactor, engineers[1], engineers[2] })
		onDone()
	end, "a sold reactor never died")
end

-- A killed reactor takes its two engineers down with it.
RunDeathKillsOccupants = function(onDone)
	local case = "death-kills-occupants"

	TestMap.Look(Lanes[5])

	local reactor = CreateReactor(Lanes[5])
	local engineers = LoadEngineers(reactor, 2)

	Trigger.AfterDelay(SettleDelay, function()
		reactor.Kill("ExplosionDeath")

		Trigger.AfterDelay(SettleDelay, function()
			for _, engineer in ipairs(engineers) do
				if not engineer.IsDead then
					TestMap.Report(case, false, "an engineer aboard outlived the reactor's death")
					return
				end
			end

			TestMap.Report(case, true, "the reactor died with both engineers aboard")
			Clear({ reactor, engineers[1], engineers[2] })
			onDone()
		end)
	end)
end

-- An enemy engineer who takes the reactor takes its occupants and their power over to Enemy.
RunCaptureMovesOccupants = function(onDone)
	local case = "capture-moves-occupants"

	TestMap.Look(Lanes[6])

	local reactor = CreateReactor(Lanes[6])
	local engineers = LoadEngineers(reactor, 2)
	local sengineer = Actor.Create("sengineer", true, { Owner = Enemy, Location = Lanes[6] + CVec.New(0, 6) })

	Trigger.AfterDelay(SettleDelay, function()
		if not ExpectPower(case, Tester, OwnPower + OccupantPower * 2, "with two aboard Tester") then
			return
		end

		if Enemy.PowerProvided ~= 0 then
			TestMap.Report(case, false, "Enemy had " .. Enemy.PowerProvided .. " power before the capture")
			return
		end

		sengineer.Capture(reactor)

		TestMap.WaitFor(case, function() return reactor.Owner == Enemy end, CaptureTimeout, function()
			if reactor.PassengerCount ~= 2 then
				TestMap.Report(case, false, "the captured reactor held " .. reactor.PassengerCount .. ", expected 2")
				return
			end

			for _, passenger in ipairs(reactor.Passengers) do
				if passenger.Owner ~= Enemy then
					TestMap.Report(case, false, "an occupant of the captured reactor was not Enemy's")
					return
				end
			end

			if not ExpectPower(case, Enemy, OwnPower + OccupantPower * 2, "with two aboard Enemy") then
				return
			end

			if Tester.PowerProvided ~= 0 then
				TestMap.Report(case, false, "Tester had " .. Tester.PowerProvided .. " power after the capture")
				return
			end

			TestMap.Report(case, true, "the enemy engineer took the reactor and both engineers with it")
			Clear({ reactor, engineers[1], engineers[2], sengineer })
			onDone()
		end, "the enemy engineer never took the reactor")
	end)
end

-- Ally's rifleman boards Tester's reactor: it stays Ally's and adds its power to Tester alone.
RunAllySoldierEnters = function(onDone)
	local case = "ally-soldier-enters"

	TestMap.Look(Lanes[7])

	local reactor = CreateReactor(Lanes[7])
	local rifleman = Actor.Create("e1", true, { Owner = Ally, Location = Lanes[7] + CVec.New(0, 5) })

	Trigger.AfterDelay(SettleDelay, function()
		rifleman.EnterTransport(reactor)

		TestMap.WaitFor(case, function() return reactor.PassengerCount == 1 end, BoardTimeout, function()
			if rifleman.Owner ~= Ally then
				TestMap.Report(case, false, "the ally's rifleman boarded as Tester's")
				return
			end

			if not ExpectPower(case, Tester, OwnPower + OccupantPower, "with one aboard Tester") then
				return
			end

			if Ally.PowerProvided ~= 0 then
				TestMap.Report(case, false, "Ally had " .. Ally.PowerProvided .. " power from the rifleman aboard")
				return
			end

			TestMap.Report(case, true, "the ally's rifleman boarded and added its power to Tester alone")
			Clear({ reactor, rifleman })
			onDone()
		end, "the ally's rifleman never boarded")
	end)
end

-- The outage condition turns off the reactor's own power and its occupants', and revoking it brings both back.
RunOutageStopsOccupants = function(onDone)
	local case = "outage-stops-occupants"

	TestMap.Look(Lanes[8])

	local reactor = CreateReactor(Lanes[8])
	local engineers = LoadEngineers(reactor, 2)

	Trigger.AfterDelay(SettleDelay, function()
		if not ExpectPower(case, Tester, OwnPower + OccupantPower * 2, "with two aboard Tester") then
			return
		end

		local outage = reactor.GrantCondition("power-outage")

		Trigger.AfterDelay(SettleDelay, function()
			if Tester.PowerProvided ~= 0 then
				TestMap.Report(case, false, "the outage left Tester with " .. Tester.PowerProvided .. " power")
				return
			end

			reactor.RevokeCondition(outage)

			Trigger.AfterDelay(SettleDelay, function()
				if not ExpectPower(case, Tester, OwnPower + OccupantPower * 2, "with two aboard Tester") then
					return
				end

				TestMap.Report(case, true, "the outage stopped the reactor's power and its occupants', and its end restored both")
				Clear({ reactor, engineers[1], engineers[2] })
				onDone()
			end)
		end)
	end)
end

-- A reactor at half health halves each of its powers: 60 of its own and 17 for the engineer aboard.
RunDamageScalesOccupants = function(onDone)
	local case = "damage-scales-occupants"

	TestMap.Look(Lanes[9])

	local reactor = CreateReactor(Lanes[9])
	local engineers = LoadEngineers(reactor, 1)

	Trigger.AfterDelay(SettleDelay, function()
		if not ExpectPower(case, Tester, OwnPower + OccupantPower, "with one aboard Tester") then
			return
		end

		reactor.Health = HalfHealth

		Trigger.AfterDelay(SettleDelay, function()
			if not ExpectPower(case, Tester, HalfHealthPower, "at half health with one aboard Tester") then
				return
			end

			TestMap.Report(case, true, "at half health the reactor gave " .. HalfHealthPower .. " with one aboard")
			Clear({ reactor, engineers[1] })
			onDone()
		end)
	end)
end

-- Two initiates aboard hold their fire on an enemy conscript beside the reactor. Soldiers aboard fire out of a
-- building only through an attack of the building's own, as a garrison's, and the reactor has none. That is the
-- check that counts: the reactor's size comes from the import, so the conscript may stand beyond their reach.
RunOccupantsHoldFire = function(onDone)
	local case = "occupants-hold-fire"

	TestMap.Look(Lanes[10])

	local reactor = CreateReactor(Lanes[10])
	if reactor.HasProperty("Attack") then
		TestMap.Report(case, false, "the reactor has an attack, through which its occupants could fire")
		return
	end

	local initiates = {}

	for i = 1, 2 do
		initiates[i] = Actor.Create("init", false, { Owner = Tester })
		reactor.LoadPassenger(initiates[i])
	end

	local conscript = Actor.Create("e2", true, { Owner = Enemy, Location = Lanes[10] + CVec.New(1, 4) })
	conscript.Stance = "HoldFire"
	local health = conscript.Health

	Trigger.AfterDelay(HoldFireWait, function()
		if conscript.IsDead then
			TestMap.Report(case, false, "the initiates aboard shot the conscript beside them dead")
			return
		end

		if conscript.Health ~= health then
			TestMap.Report(case, false, "the conscript was down to " .. conscript.Health .. " of its " .. health
				.. " health")
			return
		end

		TestMap.Report(case, true, "the reactor has no attack, and the conscript beside it took no harm from the "
			.. "initiates aboard")
		Clear({ reactor, initiates[1], initiates[2], conscript })
		onDone()
	end)
end

-- A conscript taken under Tester's yuri boards and adds its power to Tester; when the yuri dies it goes back to Enemy
-- and comes out of the reactor Enemy's.
RunHeldOccupantFreed = function(onDone)
	local case = "held-occupant-freed"

	TestMap.Look(Lanes[11])

	local reactor = CreateReactor(Lanes[11])
	local conscript = Actor.Create("e2", true, { Owner = Enemy, Location = Lanes[11] + CVec.New(0, 6) })
	-- A shot of its own at the reactor before it is taken would lower the reactor's health, and with it the power.
	conscript.Stance = "HoldFire"

	local yuri = Actor.Create("yuri", true, { Owner = Tester, Location = Lanes[11] + CVec.New(3, 6) })

	Trigger.AfterDelay(SettleDelay, function()
		yuri.Attack(conscript, true, true)

		TestMap.WaitFor(case, function() return conscript.Owner == Tester end, ControlTimeout, function()
			conscript.EnterTransport(reactor)

			TestMap.WaitFor(case, function() return reactor.PassengerCount == 1 end, BoardTimeout, function()
				if not ExpectPower(case, Tester, OwnPower + OccupantPower, "with one aboard Tester") then
					return
				end

				yuri.Kill("ExplosionDeath")

				Trigger.AfterDelay(SettleDelay, function()
					local freed = reactor.Passengers[1]

					if freed == nil then
						TestMap.Report(case, false, "the occupant was out of the reactor once its controller died")
						return
					end

					if freed.Owner ~= Enemy then
						TestMap.Report(case, false, "the freed occupant was still Tester's after its controller died")
						return
					end

					if not ExpectPower(case, Tester, OwnPower + OccupantPower, "with one aboard Tester") then
						return
					end

					reactor.UnloadPassengers()

					TestMap.WaitFor(case, function() return conscript.IsInWorld end, UnloadTimeout, function()
						if conscript.Owner ~= Enemy then
							TestMap.Report(case, false, "the freed occupant came out of the reactor not Enemy's")
							return
						end

						TestMap.Report(case, true, "the freed conscript was Enemy's again, aboard and out, and its power stayed Tester's")
						Clear({ reactor, conscript, yuri })
						onDone()
					end, "the freed occupant never came out of the reactor")
				end)
			end, "the freed occupant never boarded")
		end, "the yuri never took the conscript under its control")
	end)
end

WorldLoaded = function()
	TestMap.Start("yuri-reactor", { "power-follows-occupants", "full-refuses-one-more", "unload-order",
		"sale-ejects-alive", "death-kills-occupants", "capture-moves-occupants", "ally-soldier-enters",
		"outage-stops-occupants", "damage-scales-occupants", "occupants-hold-fire", "held-occupant-freed" })

	TestMap.RunInTurn({ RunPowerFollowsOccupants, RunFullRefusesOneMore, RunUnloadOrder,
		RunSaleEjectsAlive, RunDeathKillsOccupants, RunCaptureMovesOccupants, RunAllySoldierEnters,
		RunOutageStopsOccupants, RunDamageScalesOccupants, RunOccupantsHoldFire, RunHeldOccupantFreed })
end
